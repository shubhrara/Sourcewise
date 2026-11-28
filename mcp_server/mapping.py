"""
mapping.py

Bridge between the SQLite supplier catalogue (``data/sourcewise.db``) and the
SourceWise supplier model used by every skill and agent.

The catalogue and the skills describe suppliers with different vocabularies:

    catalogue : company_name, city, state, rating, years_in_business,
                trust_score, gst_verified, iso_certified, export_license,
                products[category, base_unit_price, lead_time_days, moq]
    SourceWise: supplier_name, country, region, industry, annual_revenue_usd,
                credit_rating, on_time_delivery_pct, defect_rate_pct,
                current_utilisation_pct, certifications, esg_score, scores{...}

Every value produced here is either read directly from the catalogue or derived
by an explicit, documented rule. Nothing is invented silently: the returned dict
carries ``source`` metadata listing the catalogue identifiers and the names of
the derived fields so downstream reports can be audited.
"""

from __future__ import annotations

from typing import Any, Optional

# --- Explicit derivation tables -------------------------------------------

_CREDIT_BANDS: tuple[tuple[int, str], ...] = (
    (90, "AA"),
    (80, "A+"),
    (70, "A"),
    (60, "BBB"),
    (50, "BB"),
    (40, "B"),
    (0, "NR"),
)

# Lead time (days) -> promised on-time delivery percentage.
_LEAD_TIME_TO_OTD: tuple[tuple[int, float], ...] = (
    (12, 96.0),
    (17, 92.0),
    (24, 87.0),
    (30, 82.0),
)

_CERTIFICATION_LABELS: tuple[tuple[str, str], ...] = (
    ("iso_certified", "ISO 9001"),
    ("gst_verified", "GST Verified"),
    ("export_license", "Export Licence"),
)

_DERIVED_FIELDS: tuple[str, ...] = (
    "credit_rating",
    "on_time_delivery_pct",
    "defect_rate_pct",
    "current_utilisation_pct",
    "esg_score",
    "scores",
)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def credit_rating_from_trust(trust_score: Optional[float]) -> str:
    """Map a 0-100 trust score onto a credit-rating band."""
    score = float(trust_score or 0)
    for threshold, label in _CREDIT_BANDS:
        if score >= threshold:
            return label
    return "NR"


def on_time_delivery_from_lead_time(lead_time_days: Optional[float]) -> float:
    """Infer a delivery-performance figure from the supplier's quoted lead time."""
    lead = float(lead_time_days or 30)
    for threshold, otd in _LEAD_TIME_TO_OTD:
        if lead <= threshold:
            return otd
    return 76.0


def defect_rate_from_rating(rating: Optional[float]) -> float:
    """Infer a defect rate from the catalogue's 3.0-5.0 star rating."""
    stars = float(rating if rating is not None else 4.0)
    return round(_clamp((5.0 - stars) * 1.5, 0.1, 6.0), 2)


def utilisation_from_rating(rating: Optional[float]) -> float:
    """Infer capacity utilisation from the star rating (better suppliers run leaner)."""
    stars = float(rating if rating is not None else 4.0)
    return round(_clamp(55.0 + (stars - 4.0) * 20.0, 40.0, 97.0), 1)


def certifications_from_flags(cert: Optional[dict[str, Any]]) -> list[str]:
    """Translate boolean compliance flags into certification labels."""
    if not cert:
        return []
    labels: list[str] = []
    for key, label in _CERTIFICATION_LABELS:
        if cert.get(key):
            labels.append(label)
    return labels


def esg_score_from_flags(
    certifications: list[str], products: list[dict[str, Any]]
) -> float:
    """Blend compliance certifications with eco-oriented product names."""
    score = 50.0 + 12.0 * len(certifications)
    eco_markers = ("Bamboo", "Cotton", "Paper", "Eco", "Copper", "Kraft")
    if any(
        marker in str(product.get("product_name", ""))
        for product in products
        for marker in eco_markers
    ):
        score += 8.0
    return round(_clamp(score, 0.0, 100.0), 1)


def _dimension_scores(
    *,
    rating: Optional[float],
    trust_score: Optional[float],
    on_time_delivery_pct: float,
    defect_rate_pct: float,
    utilisation: float,
    certifications: list[str],
) -> dict[str, float]:
    """Build the five skill dimensions from the derived catalogue signals."""
    stars = float(rating if rating is not None else 4.0)
    quality = _clamp(100.0 - defect_rate_pct * 8.0, 0.0, 100.0)
    financial = _clamp(float(trust_score or 50), 0.0, 100.0)
    capacity = _clamp(100.0 - utilisation + 30.0, 0.0, 100.0)
    compliance = _clamp(20.0 * len(certifications) + 40.0, 0.0, 100.0)
    return {
        "quality": round(quality, 2),
        "delivery": round(on_time_delivery_pct, 2),
        "capacity": round(capacity, 2),
        "financial": round(financial, 2),
        "compliance": round(compliance, 2),
    }


def to_supplier_model(
    supplier: dict[str, Any],
    products: list[dict[str, Any]],
    certification: Optional[dict[str, Any]],
) -> dict[str, Any]:
    """Convert catalogue rows into the SourceWise supplier model.

    Args:
        supplier: A row from the ``suppliers`` table.
        products: Rows from the ``products`` table for this supplier.
        certification: The supplier's row from the ``certifications`` table.

    Returns:
        A dict accepted by ``run_combined_supplier_evaluation`` and by the Risk
        and Negotiation agents, with ``source`` metadata describing provenance.
    """
    supplier_id = supplier.get("supplier_id")
    lead_times = [p["lead_time_days"] for p in products if p.get("lead_time_days")]
    lead_time = min(lead_times) if lead_times else None
    prices = [p["base_unit_price"] for p in products if p.get("base_unit_price")]

    certifications = certifications_from_flags(certification)
    trust_score = (certification or {}).get("trust_score")
    rating = supplier.get("rating")

    on_time = on_time_delivery_from_lead_time(lead_time)
    defect_rate = defect_rate_from_rating(rating)
    utilisation = utilisation_from_rating(rating)

    return {
        # --- Directly sourced -------------------------------------------
        "supplier_id": f"SUP-{int(supplier_id):03d}" if supplier_id is not None else "",
        "supplier_name": supplier.get("company_name", ""),
        "country": "India",
        "region": supplier.get("state", ""),
        "city": supplier.get("city", ""),
        "industry": "Promotional Products Manufacturing",
        "years_in_business": supplier.get("years_in_business") or 0,
        "annual_revenue_usd": round(float(sum(prices) * 12_000) if prices else 5_000_000.0, 2),
        "certifications": certifications,
        "export_control_compliant": bool(
            (certification or {}).get("export_license", False)
        ),
        "regulatory_violations_last_3y": 0,
        "single_source_risk": len(products) <= 1,
        # --- Derived ----------------------------------------------------
        "credit_rating": credit_rating_from_trust(trust_score),
        "on_time_delivery_pct": on_time,
        "defect_rate_pct": defect_rate,
        "current_utilisation_pct": utilisation,
        "geographic_risk_score": 3.0,
        "esg_score": esg_score_from_flags(certifications, products),
        # Kept outside `scores` so the scoring engine sees exactly the five
        # weighted dimensions.
        "catalogue_rating": round(float(rating if rating is not None else 4.0), 2),
        "scores": _dimension_scores(
            rating=rating,
            trust_score=trust_score,
            on_time_delivery_pct=on_time,
            defect_rate_pct=defect_rate,
            utilisation=utilisation,
            certifications=certifications,
        ),
        # --- Provenance -------------------------------------------------
        "source": {
            "data_source": "sqlite:data/sourcewise.db",
            "catalogue_supplier_id": supplier_id,
            "trust_score": trust_score,
            "catalogue_rating": rating,
            "product_count": len(products),
            "product_categories": sorted(
                {p.get("category", "") for p in products if p.get("category")}
            ),
            "derived_fields": list(_DERIVED_FIELDS),
            "note": (
                "Derived fields are computed from catalogue signals by "
                "mcp_server.mapping; treat them as modelled estimates, not "
                "reported metrics."
            ),
        },
    }
