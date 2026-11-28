"""
generate_profile.py

Deterministic helper functions for the supplier_profile_skill.
Accepts structured supplier data (dict or dataclass), performs preprocessing,
score calculation, and summary generation.

Part of the SourceWise AI Procurement Analyst — supplier_profile_skill workflow.

Design principles:
  - Pure Python only. No LLM calls. No API calls. No file I/O.
  - Every function is modular, documented, and independently testable.
  - Designed to be called by the Supplier Agent via the skill loader.
  - All scoring parameters are module-level constants for easy tuning.

Public API surface
------------------
Data types
  NormalizedSupplierData     — cleaned, validated supplier record
  ValidationIssue            — a single pre-normalization validation problem
  DimensionDetail            — score + human reason + benchmark values for one dimension
  RiskDetail                 — flag + severity string for one risk signal
  SupplierProfileSummary     — type-safe, structured output of generate_supplier_profile()

Helpers (pure, deterministic, independently testable)
  validate_supplier_data()   — check raw dict for impossible inputs before normalization
  normalize_supplier_data()  — coerce / clamp / track completeness
  score_to_label()           — numeric score → label string
  completeness_to_confidence()   — completeness % → High/Medium/Low
  classify_supplier()        — composite score + flags → recommendation tier
  calculate_delivery_score()     — OTD dimension score
  calculate_quality_score()      — Quality dimension score
  calculate_capacity_score()     — Capacity dimension score
  calculate_financial_score()    — Financial dimension score
  calculate_compliance_score()   — Compliance dimension score

Entry points
  generate_supplier_profile()  — returns SupplierProfileSummary (type-safe)
  generate_supplier_summary()  — returns dict[str, Any] (backward compatible)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


# ---------------------------------------------------------------------------
# Section 1 — Score label thresholds
# ---------------------------------------------------------------------------
# Centralised thresholds used by score_to_label().
# Adjust these values to change how bands are described across all dimensions.

SCORE_EXCELLENT: float = 85.0
SCORE_GOOD: float = 70.0
SCORE_ACCEPTABLE: float = 50.0
SCORE_POOR: float = 30.0


# ---------------------------------------------------------------------------
# Section 2 — Composite scoring weights
# ---------------------------------------------------------------------------
# Must sum to 1.0.  Adjust here to re-tune the composite without touching
# any calculation logic.

DELIVERY_WEIGHT: float = 0.25
QUALITY_WEIGHT: float = 0.25
CAPACITY_WEIGHT: float = 0.20
FINANCIAL_WEIGHT: float = 0.15
COMPLIANCE_WEIGHT: float = 0.15

# Derived constant — validated at import time so tuning errors surface early.
_WEIGHT_SUM: float = (
    DELIVERY_WEIGHT
    + QUALITY_WEIGHT
    + CAPACITY_WEIGHT
    + FINANCIAL_WEIGHT
    + COMPLIANCE_WEIGHT
)
assert abs(_WEIGHT_SUM - 1.0) < 1e-9, (
    f"Scoring weights must sum to 1.0; current sum = {_WEIGHT_SUM}"
)

# Convenience mapping for iteration and display
SCORING_WEIGHTS: dict[str, float] = {
    "delivery": DELIVERY_WEIGHT,
    "quality": QUALITY_WEIGHT,
    "capacity": CAPACITY_WEIGHT,
    "financial": FINANCIAL_WEIGHT,
    "compliance": COMPLIANCE_WEIGHT,
}


# ---------------------------------------------------------------------------
# Section 3 — Delivery score thresholds
# ---------------------------------------------------------------------------

DELIVERY_EXCELLENT: float = 97.0   # OTD % — maps to base score 100
DELIVERY_GOOD: float = 92.0        # OTD % — maps to base score 80
DELIVERY_ACCEPTABLE: float = 85.0  # OTD % — maps to base score 60
DELIVERY_POOR: float = 75.0        # OTD % — maps to base score 40
# Below DELIVERY_POOR → base score 20

DELIVERY_MAX_DELAY_PENALTY: float = 15.0   # maximum points deducted for avg delay


# ---------------------------------------------------------------------------
# Section 4 — Quality score thresholds
# ---------------------------------------------------------------------------

QUALITY_DEFECT_EXCELLENT: float = 0.5   # defect % — maps to base 100
QUALITY_DEFECT_GOOD: float = 1.5        # defect % — maps to base 80
QUALITY_DEFECT_ACCEPTABLE: float = 3.0  # defect % — maps to base 60
QUALITY_DEFECT_POOR: float = 5.0        # defect % — maps to base 40
# Above QUALITY_DEFECT_POOR → base 20

QUALITY_RETURN_RATE_THRESHOLD: float = 2.0   # % — triggers return-rate penalty
QUALITY_RETURN_RATE_PENALTY: float = 10.0    # points deducted when threshold exceeded
QUALITY_INCIDENT_PENALTY_PER: float = 5.0    # points per quality incident (12 m)
QUALITY_MAX_INCIDENT_PENALTY: float = 20.0   # cap on total incident deduction

# Risk flag threshold (score below this value raises quality_risk flag)
QUALITY_RISK_THRESHOLD: float = SCORE_ACCEPTABLE


# ---------------------------------------------------------------------------
# Section 5 — Capacity score thresholds
# ---------------------------------------------------------------------------

CAPACITY_COMFORTABLE: float = 70.0    # utilisation % — plenty of headroom
CAPACITY_ADEQUATE: float = 85.0       # utilisation % — moderate headroom
CAPACITY_STRAINED: float = 95.0       # utilisation % — very little headroom
# Above CAPACITY_STRAINED → base 20

CAPACITY_LEAD_TIME_BONUS: float = 5.0         # bonus for fast lead time
CAPACITY_LEAD_TIME_BONUS_MAX_DAYS: int = 14   # maximum lead time to earn bonus

# Risk flag threshold
CAPACITY_RISK_THRESHOLD: float = SCORE_ACCEPTABLE


# ---------------------------------------------------------------------------
# Section 6 — Financial score thresholds
# ---------------------------------------------------------------------------

FIN_YEARS_STRONG: int = 15    # ≥ 15 years in business → sub-score 100
FIN_YEARS_MODERATE: int = 7   # ≥  7 years → 70
FIN_YEARS_WEAK: int = 3       # ≥  3 years → 40
# Below FIN_YEARS_WEAK → 10

FIN_REVENUE_LARGE: float = 500_000_000.0    # ≥ $500 M → 100
FIN_REVENUE_MEDIUM: float = 100_000_000.0   # ≥ $100 M → 80
FIN_REVENUE_SMALL: float = 10_000_000.0     # ≥  $10 M → 60
FIN_REVENUE_MICRO: float = 1_000_000.0      # ≥   $1 M → 40
# Below FIN_REVENUE_MICRO → 20

# Risk flag threshold
FINANCIAL_RISK_THRESHOLD: float = SCORE_ACCEPTABLE


# ---------------------------------------------------------------------------
# Section 7 — Credit rating mapping
# ---------------------------------------------------------------------------
# Maps uppercase credit rating strings to a numeric sub-score (0–100).
# Unknown / missing ratings resolve to the fallback value below.

CREDIT_SCORE_MAP: dict[str, float] = {
    "AAA": 100.0,
    "AA+": 100.0,
    "AA":  100.0,
    "AA-": 100.0,
    "A+":  100.0,
    "A":   100.0,
    "A-":  100.0,
    "BBB+": 70.0,
    "BBB":  70.0,
    "BBB-": 70.0,
    "BB+":  70.0,
    "BB":   70.0,
    "BB-":  70.0,
    "B+":   40.0,
    "B":    40.0,
    "B-":   40.0,
    "CCC+": 40.0,
    "CCC":  40.0,
    "CCC-": 40.0,
    "CC":   40.0,
    "C":    40.0,
    "D":    10.0,
}

CREDIT_SCORE_FALLBACK: float = 10.0  # NR, unknown, empty


# ---------------------------------------------------------------------------
# Section 8 — Compliance score thresholds
# ---------------------------------------------------------------------------

CERT_FULL: int = 5    # ≥ 5 certifications → cert sub-score 100
CERT_PARTIAL: int = 2 # 2–4 certifications → cert sub-score 70
# 1 certification → 50;  0 → 20

COMPLIANCE_EXPORT_BONUS: float = 10.0    # bonus for export_control_compliant = True
COMPLIANCE_VIOLATION_THRESHOLDS: dict[int, float] = {
    0: 100.0,  # zero violations
    1: 70.0,   # one violation
    2: 40.0,   # two violations
}
COMPLIANCE_MANY_VIOLATIONS_SCORE: float = 10.0  # ≥ 3 violations

# Risk flag threshold
COMPLIANCE_RISK_THRESHOLD: float = SCORE_ACCEPTABLE


# ---------------------------------------------------------------------------
# Section 9 — Risk flag thresholds
# ---------------------------------------------------------------------------

GEOGRAPHIC_RISK_HIGH_THRESHOLD: float = 7.0   # geographic_risk_score > this → flag
DATA_CONFIDENCE_LOW_THRESHOLD: float = 50.0    # completeness < this % → low confidence
DATA_CONFIDENCE_MEDIUM_THRESHOLD: float = 80.0 # completeness < this % → medium confidence

# Delivery risk flag threshold (below this score → delivery_risk = True)
DELIVERY_RISK_THRESHOLD: float = SCORE_ACCEPTABLE


# ---------------------------------------------------------------------------
# Section 10 — Normalisation — expected tracked field count
# ---------------------------------------------------------------------------

_EXPECTED_FIELD_COUNT: int = 28


# ---------------------------------------------------------------------------
# Section 11 — Supplier recommendation tiers
# ---------------------------------------------------------------------------
# Used by classify_supplier() to map composite score + risk flags to a
# deterministic procurement recommendation.

# Composite score thresholds (can be tuned independently of score labels)
TIER_PREFERRED_MIN_SCORE: float = 85.0    # Preferred Supplier
TIER_APPROVED_MIN_SCORE: float = 70.0     # Approved Supplier
TIER_MONITORING_MIN_SCORE: float = 50.0   # Approved with Monitoring
TIER_CONDITIONAL_MIN_SCORE: float = 30.0  # Conditional Approval
# Below TIER_CONDITIONAL_MIN_SCORE → Do Not Approve

# Critical flags that block Preferred / Approved tiers regardless of score
_BLOCKING_FLAGS_FOR_PREFERRED: tuple[str, ...] = (
    "financial_risk",
    "compliance_risk",
    "high_geographic_risk",
)
_BLOCKING_FLAGS_FOR_APPROVED: tuple[str, ...] = (
    "compliance_risk",
)

# Recommendation labels
RecommendationTier = Literal[
    "Preferred Supplier",
    "Approved Supplier",
    "Approved with Monitoring",
    "Conditional Approval",
    "Do Not Approve",
]

# Risk severity thresholds — score below each boundary → that severity level
# Severity applies per-dimension, derived from the dimension score.
RISK_SEVERITY_HIGH_THRESHOLD: float = SCORE_POOR       # score < 30 → High severity
RISK_SEVERITY_MEDIUM_THRESHOLD: float = SCORE_ACCEPTABLE  # score < 50 → Medium severity
# score ≥ SCORE_ACCEPTABLE → risk flag is False; severity is not shown


# ---------------------------------------------------------------------------
# Public dataclass — ValidationIssue
# ---------------------------------------------------------------------------

@dataclass
class ValidationIssue:
    """
    Describes a single data quality problem found by ``validate_supplier_data()``
    before normalization is attempted.

    Attributes:
        field:    The field name that triggered the issue.
        value:    The raw value supplied by the caller (may be None).
        reason:   Human-readable description of why the value is invalid.
        severity: ``"error"`` for impossible values; ``"warning"`` for suspicious
                  but technically valid values that deserve review.
    """
    field: str
    value: Any
    reason: str
    severity: Literal["error", "warning"] = "error"


# ---------------------------------------------------------------------------
# Internal dataclass — lightweight validated supplier record
# ---------------------------------------------------------------------------

@dataclass
class NormalizedSupplierData:
    """
    Canonical, cleaned representation of a raw supplier record.

    All fields have sensible defaults so callers need only populate the fields
    available to them; missing fields are treated as unknown/zero rather than
    causing errors.
    """
    # Identity
    supplier_id: str = ""
    supplier_name: str = ""
    country: str = ""
    region: str = ""
    years_in_business: int = 0

    # Capability
    primary_categories: list[str] = field(default_factory=list)
    secondary_categories: list[str] = field(default_factory=list)
    manufacturing_processes: list[str] = field(default_factory=list)

    # Capacity
    annual_revenue_usd: float = 0.0
    production_capacity_units_per_month: int = 0
    current_utilisation_pct: float = 0.0   # 0–100
    lead_time_days: int = 0

    # Certifications (list of certification names)
    certifications: list[str] = field(default_factory=list)

    # Quality
    defect_rate_pct: float = 0.0           # 0–100; lower is better
    return_rate_pct: float = 0.0           # 0–100; lower is better
    quality_incidents_last_12m: int = 0

    # Delivery
    on_time_delivery_pct: float = 0.0      # 0–100; higher is better
    avg_delay_days: float = 0.0

    # Financial
    credit_rating: str = ""                # e.g. "A", "BBB", "NR"
    payment_terms_days: int = 30

    # Risk
    single_source_risk: bool = False
    geographic_risk_score: float = 0.0     # 0–10; higher = riskier

    # ESG / Sustainability
    esg_score: float = 0.0                 # 0–100
    sustainability_certifications: list[str] = field(default_factory=list)

    # Compliance
    regulatory_violations_last_3y: int = 0
    export_control_compliant: bool = True

    # Innovation
    r_and_d_investment_pct_revenue: float = 0.0  # 0–100

    # Internal flags — populated by normalize_supplier_data
    data_completeness_pct: float = 0.0     # 0–100
    missing_fields: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Public dataclasses — structured output types
# ---------------------------------------------------------------------------

@dataclass
class DimensionDetail:
    """
    Holds all scoring information for a single evaluation dimension.

    Attributes:
        score:     Computed dimension score in [0, 100].
        label:     Human-readable band (Excellent / Good / Acceptable / Poor / Critical).
        reason:    Deterministic, plain-English explanation of the score.
        benchmark: Industry benchmark or preferred target value for the primary metric.
        actual:    The primary metric value from the supplier record.
        variance:  ``actual - benchmark`` (positive = above target; negative = below).
    """
    score: float
    label: str
    reason: str
    benchmark: float
    actual: float
    variance: float


@dataclass
class RiskDetail:
    """
    Enriched representation of a single procurement risk signal.

    Attributes:
        flag:     Whether the risk is active.
        severity: ``"High"`` | ``"Medium"`` | ``"Low"`` | ``"None"``.
                  ``"None"`` when ``flag`` is ``False``.
        reason:   Plain-English explanation of what triggered the flag.
    """
    flag: bool
    severity: Literal["High", "Medium", "Low", "None"]
    reason: str


@dataclass
class SupplierProfileSummary:
    """
    Fully typed output of ``generate_supplier_profile()``.

    Provides type safety, IDE autocomplete, and cleaner access patterns
    compared to a plain ``dict``.  The ``to_dict()`` method produces the
    same structure as ``generate_supplier_summary()`` for backward
    compatibility with code that expects a plain dictionary.

    Attributes:
        supplier_id:          Unique supplier identifier.
        supplier_name:        Legal or trading name.
        delivery:             Delivery dimension detail.
        quality:              Quality dimension detail.
        capacity:             Capacity dimension detail.
        financial:            Financial dimension detail.
        compliance:           Compliance dimension detail.
        composite_score:      Weighted composite score (0–100).
        overall_label:        Score band label for the composite score.
        recommendation:       Procurement recommendation tier.
        recommendation_reason: Why this tier was assigned.
        data_completeness_pct: Fraction of expected fields present (0–100).
        confidence_level:     ``"High"`` | ``"Medium"`` | ``"Low"``.
        missing_fields:       Field names absent from the raw input.
        risks:                Per-signal risk details (flag + severity + reason).
        scoring_weights:      Weights used in the composite calculation.
    """
    supplier_id: str
    supplier_name: str
    delivery: DimensionDetail
    quality: DimensionDetail
    capacity: DimensionDetail
    financial: DimensionDetail
    compliance: DimensionDetail
    composite_score: float
    overall_label: str
    recommendation: RecommendationTier
    recommendation_reason: str
    data_completeness_pct: float
    confidence_level: str
    missing_fields: list[str]
    risks: dict[str, RiskDetail]
    scoring_weights: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        """
        Convert to a plain dictionary using the same key layout as
        ``generate_supplier_summary()`` for backward compatibility.

        Returns:
            dict with keys: supplier_id, supplier_name, scores, labels,
            reasons, benchmarks, data_completeness_pct, confidence_level,
            missing_fields, flags, risks, recommendation, scoring_weights.
        """
        def _dim(d: DimensionDetail) -> dict[str, Any]:
            return {
                "score": d.score,
                "label": d.label,
                "reason": d.reason,
                "benchmark": d.benchmark,
                "actual": d.actual,
                "variance": d.variance,
            }

        def _risk(r: RiskDetail) -> dict[str, Any]:
            return {"flag": r.flag, "severity": r.severity, "reason": r.reason}

        return {
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier_name,
            "scores": {
                "delivery": self.delivery.score,
                "quality": self.quality.score,
                "capacity": self.capacity.score,
                "financial": self.financial.score,
                "compliance": self.compliance.score,
                "composite": self.composite_score,
            },
            "labels": {
                "delivery": self.delivery.label,
                "quality": self.quality.label,
                "capacity": self.capacity.label,
                "financial": self.financial.label,
                "compliance": self.compliance.label,
                "overall": self.overall_label,
            },
            "reasons": {
                "delivery": self.delivery.reason,
                "quality": self.quality.reason,
                "capacity": self.capacity.reason,
                "financial": self.financial.reason,
                "compliance": self.compliance.reason,
            },
            "benchmarks": {
                "delivery": {
                    "benchmark": self.delivery.benchmark,
                    "actual": self.delivery.actual,
                    "variance": self.delivery.variance,
                },
                "quality": {
                    "benchmark": self.quality.benchmark,
                    "actual": self.quality.actual,
                    "variance": self.quality.variance,
                },
                "capacity": {
                    "benchmark": self.capacity.benchmark,
                    "actual": self.capacity.actual,
                    "variance": self.capacity.variance,
                },
                "financial": {
                    "benchmark": self.financial.benchmark,
                    "actual": self.financial.actual,
                    "variance": self.financial.variance,
                },
                "compliance": {
                    "benchmark": self.compliance.benchmark,
                    "actual": self.compliance.actual,
                    "variance": self.compliance.variance,
                },
            },
            "data_completeness_pct": self.data_completeness_pct,
            "confidence_level": self.confidence_level,
            "missing_fields": self.missing_fields,
            "flags": {k: v.flag for k, v in self.risks.items()},
            "risks": {k: _risk(v) for k, v in self.risks.items()},
            "recommendation": self.recommendation,
            "recommendation_reason": self.recommendation_reason,
            "scoring_weights": self.scoring_weights,
        }


# ---------------------------------------------------------------------------
# Public helper — score label
# ---------------------------------------------------------------------------

def score_to_label(score: float) -> str:
    """
    Convert a numeric score (0–100) into a human-readable performance label.

    This helper is intentionally module-level so it can be reused by any
    procurement skill that produces scores on the same 0–100 scale.

    Thresholds (configurable via module constants):
    - score ≥ ``SCORE_EXCELLENT`` (85) → ``"Excellent"``
    - score ≥ ``SCORE_GOOD``      (70) → ``"Good"``
    - score ≥ ``SCORE_ACCEPTABLE`` (50) → ``"Acceptable"``
    - score ≥ ``SCORE_POOR``      (30) → ``"Poor"``
    - score <  ``SCORE_POOR``          → ``"Critical"``

    Args:
        score: Numeric score in the range [0, 100].

    Returns:
        One of: ``"Excellent"``, ``"Good"``, ``"Acceptable"``,
        ``"Poor"``, ``"Critical"``.

    Example::

        assert score_to_label(90.0) == "Excellent"
        assert score_to_label(72.5) == "Good"
        assert score_to_label(55.0) == "Acceptable"
        assert score_to_label(35.0) == "Poor"
        assert score_to_label(10.0) == "Critical"
    """
    if score >= SCORE_EXCELLENT:
        return "Excellent"
    if score >= SCORE_GOOD:
        return "Good"
    if score >= SCORE_ACCEPTABLE:
        return "Acceptable"
    if score >= SCORE_POOR:
        return "Poor"
    return "Critical"


# ---------------------------------------------------------------------------
# Public helper — confidence label
# ---------------------------------------------------------------------------

def completeness_to_confidence(completeness_pct: float) -> str:
    """
    Derive a deterministic confidence label from a data completeness percentage.

    Thresholds (configurable via module constants):
    - completeness ≥ ``DATA_CONFIDENCE_MEDIUM_THRESHOLD`` (80 %) → ``"High"``
    - completeness ≥ ``DATA_CONFIDENCE_LOW_THRESHOLD``    (50 %) → ``"Medium"``
    - completeness <  ``DATA_CONFIDENCE_LOW_THRESHOLD``           → ``"Low"``

    Args:
        completeness_pct: Data completeness as a percentage in [0, 100].

    Returns:
        One of: ``"High"``, ``"Medium"``, ``"Low"``.

    Example::

        assert completeness_to_confidence(95.0) == "High"
        assert completeness_to_confidence(65.0) == "Medium"
        assert completeness_to_confidence(30.0) == "Low"
    """
    if completeness_pct >= DATA_CONFIDENCE_MEDIUM_THRESHOLD:
        return "High"
    if completeness_pct >= DATA_CONFIDENCE_LOW_THRESHOLD:
        return "Medium"
    return "Low"


# ---------------------------------------------------------------------------
# Public helper — supplier recommendation classifier
# ---------------------------------------------------------------------------

def classify_supplier(
    composite_score: float,
    flags: dict[str, bool],
) -> tuple[RecommendationTier, str]:
    """
    Classify a supplier into a deterministic procurement recommendation tier
    based on their composite score and active risk flags.

    Tiers (highest to lowest):
    - ``"Preferred Supplier"``      — score ≥ 85 and no critical blocking flags
    - ``"Approved Supplier"``       — score ≥ 70 and no compliance risk
    - ``"Approved with Monitoring"`` — score ≥ 50; ongoing performance review required
    - ``"Conditional Approval"``    — score ≥ 30; specific improvement plan required
    - ``"Do Not Approve"``          — score < 30 or multiple critical risk flags

    Blocking flags for ``"Preferred Supplier"``:
    ``financial_risk``, ``compliance_risk``, ``high_geographic_risk``.

    Blocking flags for ``"Approved Supplier"``:
    ``compliance_risk``.

    Args:
        composite_score: Weighted composite score in [0, 100].
        flags:           Risk flags dictionary (``flag_name → bool``).

    Returns:
        A ``(tier, reason)`` tuple where ``tier`` is the recommendation label
        and ``reason`` is a plain-English explanation.

    Example::

        tier, reason = classify_supplier(88.0, {"financial_risk": False,
                                                "compliance_risk": False,
                                                "high_geographic_risk": False})
        assert tier == "Preferred Supplier"

        tier, _ = classify_supplier(88.0, {"compliance_risk": True})
        assert tier == "Approved with Monitoring"
    """
    has_blocking_preferred = any(
        flags.get(f, False) for f in _BLOCKING_FLAGS_FOR_PREFERRED
    )
    has_blocking_approved = any(
        flags.get(f, False) for f in _BLOCKING_FLAGS_FOR_APPROVED
    )

    if composite_score >= TIER_PREFERRED_MIN_SCORE and not has_blocking_preferred:
        return (
            "Preferred Supplier",
            f"Composite score {composite_score} meets the preferred threshold "
            f"({TIER_PREFERRED_MIN_SCORE}) with no critical risk flags active.",
        )

    if composite_score >= TIER_APPROVED_MIN_SCORE and not has_blocking_approved:
        reason_parts = [f"Composite score {composite_score} meets the approved threshold ({TIER_APPROVED_MIN_SCORE})."]
        if has_blocking_preferred:
            blocking = [f for f in _BLOCKING_FLAGS_FOR_PREFERRED if flags.get(f, False)]
            reason_parts.append(f"Preferred status blocked by: {', '.join(blocking)}.")
        return "Approved Supplier", " ".join(reason_parts)

    if composite_score >= TIER_MONITORING_MIN_SCORE:
        reason_parts = [f"Composite score {composite_score} is acceptable but below preferred threshold."]
        if has_blocking_approved:
            blocking = [f for f in _BLOCKING_FLAGS_FOR_APPROVED if flags.get(f, False)]
            reason_parts.append(f"Compliance risk flag(s) active: {', '.join(blocking)}. Ongoing monitoring required.")
        else:
            reason_parts.append("Ongoing performance monitoring is required.")
        return "Approved with Monitoring", " ".join(reason_parts)

    if composite_score >= TIER_CONDITIONAL_MIN_SCORE:
        return (
            "Conditional Approval",
            f"Composite score {composite_score} is below the monitoring threshold "
            f"({TIER_MONITORING_MIN_SCORE}). A formal supplier improvement plan is required "
            "before award.",
        )

    return (
        "Do Not Approve",
        f"Composite score {composite_score} is critically low (below "
        f"{TIER_CONDITIONAL_MIN_SCORE}). This supplier does not meet minimum "
        "procurement standards.",
    )


# ---------------------------------------------------------------------------
# Public helper — pre-normalization validation
# ---------------------------------------------------------------------------

# Known valid credit rating strings (for warning detection)
_KNOWN_CREDIT_RATINGS: frozenset[str] = frozenset(CREDIT_SCORE_MAP.keys()) | {"NR", ""}


def validate_supplier_data(raw: dict[str, Any]) -> list[ValidationIssue]:
    """
    Inspect a raw supplier data dictionary for impossible or suspicious inputs
    *before* normalization is applied.

    Unlike ``normalize_supplier_data()``, which silently clamps bad values,
    this function returns an explicit list of ``ValidationIssue`` objects so
    callers can surface problems to users or log them for debugging.

    Validation checks
    -----------------
    Errors (impossible values):
    - ``annual_revenue_usd`` < 0
    - ``current_utilisation_pct`` outside [0, 100]
    - ``defect_rate_pct`` outside [0, 100]
    - ``return_rate_pct`` outside [0, 100]
    - ``on_time_delivery_pct`` outside [0, 100]
    - ``esg_score`` outside [0, 100]
    - ``geographic_risk_score`` outside [0, 10]
    - ``years_in_business`` < 0
    - ``regulatory_violations_last_3y`` < 0
    - ``r_and_d_investment_pct_revenue`` outside [0, 100]

    Warnings (suspicious but technically parseable):
    - ``credit_rating`` not in ``CREDIT_SCORE_MAP`` (and not empty / 'NR')
    - ``annual_revenue_usd`` == 0 (possible missing data)
    - ``on_time_delivery_pct`` == 0 (possible missing data)
    - ``defect_rate_pct`` > 50 (extreme value; may be a unit error)

    Args:
        raw: Raw supplier data dictionary as supplied by the caller.

    Returns:
        List of ``ValidationIssue`` objects, empty if no issues found.
        Does NOT modify ``raw``.

    Example::

        issues = validate_supplier_data({
            "annual_revenue_usd": -1000,
            "current_utilisation_pct": 150,
            "credit_rating": "X",
        })
        errors   = [i for i in issues if i.severity == "error"]
        warnings = [i for i in issues if i.severity == "warning"]
        assert len(errors) == 2
        assert any(i.field == "credit_rating" for i in warnings)
    """
    issues: list[ValidationIssue] = []

    def _check_range(
        key: str,
        lo: float,
        hi: float,
        lo_inclusive: bool = True,
        hi_inclusive: bool = True,
    ) -> None:
        val = raw.get(key)
        if val is None:
            return
        try:
            v = float(val)
        except (TypeError, ValueError):
            issues.append(ValidationIssue(
                field=key, value=val,
                reason=f"Cannot parse '{val}' as a number.",
                severity="error",
            ))
            return
        lo_fail = v < lo if lo_inclusive else v <= lo
        hi_fail = v > hi if hi_inclusive else v >= hi
        if lo_fail or hi_fail:
            lo_sym = "≥" if lo_inclusive else ">"
            hi_sym = "≤" if hi_inclusive else "<"
            issues.append(ValidationIssue(
                field=key, value=val,
                reason=(
                    f"Value {v} is outside the valid range "
                    f"({lo_sym} {lo} and {hi_sym} {hi})."
                ),
                severity="error",
            ))

    # --- Error checks ---
    _check_range("annual_revenue_usd", lo=0.0, hi=1e15)
    _check_range("current_utilisation_pct", lo=0.0, hi=100.0)
    _check_range("defect_rate_pct", lo=0.0, hi=100.0)
    _check_range("return_rate_pct", lo=0.0, hi=100.0)
    _check_range("on_time_delivery_pct", lo=0.0, hi=100.0)
    _check_range("esg_score", lo=0.0, hi=100.0)
    _check_range("geographic_risk_score", lo=0.0, hi=10.0)
    _check_range("years_in_business", lo=0.0, hi=500.0)
    _check_range("regulatory_violations_last_3y", lo=0.0, hi=1e6)
    _check_range("r_and_d_investment_pct_revenue", lo=0.0, hi=100.0)

    # --- Warning checks ---
    credit = str(raw.get("credit_rating", "")).strip().upper()
    if credit and credit not in _KNOWN_CREDIT_RATINGS:
        issues.append(ValidationIssue(
            field="credit_rating", value=raw.get("credit_rating"),
            reason=(
                f"'{credit}' is not a recognised credit rating. "
                "It will be treated as unknown (sub-score = 10). "
                f"Valid values: {sorted(_KNOWN_CREDIT_RATINGS)}."
            ),
            severity="warning",
        ))

    rev = raw.get("annual_revenue_usd")
    if rev is not None:
        try:
            if float(rev) == 0.0:
                issues.append(ValidationIssue(
                    field="annual_revenue_usd", value=rev,
                    reason="Revenue is 0. This may indicate missing data.",
                    severity="warning",
                ))
        except (TypeError, ValueError):
            pass

    otd = raw.get("on_time_delivery_pct")
    if otd is not None:
        try:
            if float(otd) == 0.0:
                issues.append(ValidationIssue(
                    field="on_time_delivery_pct", value=otd,
                    reason="OTD % is 0. This may indicate missing data rather than zero deliveries.",
                    severity="warning",
                ))
        except (TypeError, ValueError):
            pass

    dr = raw.get("defect_rate_pct")
    if dr is not None:
        try:
            if float(dr) > 50.0:
                issues.append(ValidationIssue(
                    field="defect_rate_pct", value=dr,
                    reason=(
                        f"Defect rate {float(dr)} % is extremely high. "
                        "Verify this is not a unit error (e.g. PPM supplied as %)."
                    ),
                    severity="warning",
                ))
        except (TypeError, ValueError):
            pass

    return issues


# ---------------------------------------------------------------------------
# Internal helpers — normalisation field extractors
# ---------------------------------------------------------------------------
# These are defined at module level (not nested inside normalize_supplier_data)
# to make them independently testable and to avoid recreating closures on every
# call.  They all accept a ``missing`` list and the source ``raw`` dict.

def _extract_str(key: str, raw: dict[str, Any], missing: list[str],
                 default: str = "") -> str:
    """Extract and strip a string field; record key in ``missing`` if absent."""
    val = raw.get(key)
    if val is None or str(val).strip() == "":
        missing.append(key)
        return default
    return str(val).strip()


def _extract_float(key: str, raw: dict[str, Any], missing: list[str],
                   default: float = 0.0,
                   lo: float = 0.0, hi: float = 1e12) -> float:
    """Extract, coerce, and clamp a float field; record key in ``missing`` if absent."""
    val = raw.get(key)
    if val is None:
        missing.append(key)
        return default
    try:
        return max(lo, min(hi, float(val)))
    except (TypeError, ValueError):
        missing.append(key)
        return default


def _extract_int(key: str, raw: dict[str, Any], missing: list[str],
                 default: int = 0, lo: int = 0, hi: int = 10_000_000) -> int:
    """Extract, coerce, and clamp an int field; record key in ``missing`` if absent."""
    val = raw.get(key)
    if val is None:
        missing.append(key)
        return default
    try:
        return max(lo, min(hi, int(float(val))))
    except (TypeError, ValueError):
        missing.append(key)
        return default


def _extract_bool(key: str, raw: dict[str, Any], missing: list[str],
                  default: bool = False) -> bool:
    """Extract and coerce a bool field; record key in ``missing`` if absent."""
    val = raw.get(key)
    if val is None:
        missing.append(key)
        return default
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in ("true", "1", "yes")


def _extract_list(key: str, raw: dict[str, Any], missing: list[str]) -> list[str]:
    """
    Extract a list field from a dict or comma-separated string;
    record key in ``missing`` if absent.
    """
    val = raw.get(key)
    if val is None:
        missing.append(key)
        return []
    if isinstance(val, list):
        return [str(v).strip() for v in val if str(v).strip()]
    return [s.strip() for s in str(val).split(",") if s.strip()]


# ---------------------------------------------------------------------------
# Internal helpers — scoring sub-components
# ---------------------------------------------------------------------------

def _credit_rating_sub_score(credit_rating: str) -> float:
    """
    Map a credit rating string to a numeric sub-score using ``CREDIT_SCORE_MAP``.

    The lookup is normalised to uppercase and strips surrounding whitespace
    before consulting the map.  Unknown ratings fall back to
    ``CREDIT_SCORE_FALLBACK``.

    Args:
        credit_rating: Raw credit rating string (e.g. ``"A"``, ``"BBB-"``).

    Returns:
        Sub-score in [0, 100].

    Example::

        assert _credit_rating_sub_score("A") == 100.0
        assert _credit_rating_sub_score("BBB") == 70.0
        assert _credit_rating_sub_score("NR") == 10.0
        assert _credit_rating_sub_score("") == 10.0
    """
    return CREDIT_SCORE_MAP.get(credit_rating.strip().upper(), CREDIT_SCORE_FALLBACK)


def _years_sub_score(years: int) -> float:
    """
    Map years in business to a financial longevity sub-score.

    Args:
        years: Number of years the supplier has been in business.

    Returns:
        Sub-score in [0, 100].

    Example::

        assert _years_sub_score(20) == 100.0
        assert _years_sub_score(10) == 70.0
        assert _years_sub_score(4)  == 40.0
        assert _years_sub_score(1)  == 10.0
    """
    if years >= FIN_YEARS_STRONG:
        return 100.0
    if years >= FIN_YEARS_MODERATE:
        return 70.0
    if years >= FIN_YEARS_WEAK:
        return 40.0
    return 10.0


def _revenue_sub_score(revenue_usd: float) -> float:
    """
    Map annual revenue (USD) to a financial size sub-score.

    Args:
        revenue_usd: Annual revenue in USD.

    Returns:
        Sub-score in [0, 100].

    Example::

        assert _revenue_sub_score(600_000_000) == 100.0
        assert _revenue_sub_score(150_000_000) == 80.0
        assert _revenue_sub_score(15_000_000)  == 60.0
        assert _revenue_sub_score(2_000_000)   == 40.0
        assert _revenue_sub_score(500_000)     == 20.0
    """
    if revenue_usd >= FIN_REVENUE_LARGE:
        return 100.0
    if revenue_usd >= FIN_REVENUE_MEDIUM:
        return 80.0
    if revenue_usd >= FIN_REVENUE_SMALL:
        return 60.0
    if revenue_usd >= FIN_REVENUE_MICRO:
        return 40.0
    return 20.0


def _violation_sub_score(violations: int) -> float:
    """
    Map the number of regulatory violations (past 3 years) to a sub-score.

    Uses the ``COMPLIANCE_VIOLATION_THRESHOLDS`` mapping; falls back to
    ``COMPLIANCE_MANY_VIOLATIONS_SCORE`` for counts above the mapped range.

    Args:
        violations: Number of regulatory violations in the last 3 years.

    Returns:
        Sub-score in [0, 100].

    Example::

        assert _violation_sub_score(0) == 100.0
        assert _violation_sub_score(1) == 70.0
        assert _violation_sub_score(2) == 40.0
        assert _violation_sub_score(5) == 10.0
    """
    return COMPLIANCE_VIOLATION_THRESHOLDS.get(violations, COMPLIANCE_MANY_VIOLATIONS_SCORE)


# ---------------------------------------------------------------------------
# Public helper — normalisation
# ---------------------------------------------------------------------------

def normalize_supplier_data(raw: dict[str, Any]) -> NormalizedSupplierData:
    """
    Normalize and validate a raw supplier data dictionary into a
    ``NormalizedSupplierData`` dataclass.

    Handles:
    - Type coercion (strings → int/float where expected)
    - Clamping numeric fields to valid ranges
    - Tracking which fields were absent or unparseable

    Args:
        raw: Flat dictionary of raw supplier attributes.  Keys should match
             the field names of ``NormalizedSupplierData``.  Extra keys are
             silently ignored.

    Returns:
        A fully populated ``NormalizedSupplierData`` instance with
        ``data_completeness_pct`` and ``missing_fields`` set.

    Example::

        data = normalize_supplier_data({
            "supplier_id": "SUP-001",
            "supplier_name": "Acme Corp",
            "on_time_delivery_pct": "96.5",
            "defect_rate_pct": 1.2,
        })
        assert data.on_time_delivery_pct == 96.5
        assert "annual_revenue_usd" in data.missing_fields
    """
    missing: list[str] = []

    normalized = NormalizedSupplierData(
        # Identity
        supplier_id=_extract_str("supplier_id", raw, missing),
        supplier_name=_extract_str("supplier_name", raw, missing),
        country=_extract_str("country", raw, missing),
        region=_extract_str("region", raw, missing),
        years_in_business=_extract_int("years_in_business", raw, missing, lo=0, hi=500),

        # Capability
        primary_categories=_extract_list("primary_categories", raw, missing),
        secondary_categories=_extract_list("secondary_categories", raw, missing),
        manufacturing_processes=_extract_list("manufacturing_processes", raw, missing),

        # Capacity
        annual_revenue_usd=_extract_float("annual_revenue_usd", raw, missing),
        production_capacity_units_per_month=_extract_int(
            "production_capacity_units_per_month", raw, missing),
        current_utilisation_pct=_extract_float(
            "current_utilisation_pct", raw, missing, lo=0.0, hi=100.0),
        lead_time_days=_extract_int("lead_time_days", raw, missing, lo=0, hi=3650),

        # Certifications
        certifications=_extract_list("certifications", raw, missing),

        # Quality
        defect_rate_pct=_extract_float("defect_rate_pct", raw, missing, lo=0.0, hi=100.0),
        return_rate_pct=_extract_float("return_rate_pct", raw, missing, lo=0.0, hi=100.0),
        quality_incidents_last_12m=_extract_int("quality_incidents_last_12m", raw, missing),

        # Delivery
        on_time_delivery_pct=_extract_float(
            "on_time_delivery_pct", raw, missing, lo=0.0, hi=100.0),
        avg_delay_days=_extract_float("avg_delay_days", raw, missing, lo=0.0),

        # Financial
        credit_rating=_extract_str("credit_rating", raw, missing),
        payment_terms_days=_extract_int("payment_terms_days", raw, missing, lo=0, hi=365),

        # Risk
        single_source_risk=_extract_bool("single_source_risk", raw, missing),
        geographic_risk_score=_extract_float(
            "geographic_risk_score", raw, missing, lo=0.0, hi=10.0),

        # ESG
        esg_score=_extract_float("esg_score", raw, missing, lo=0.0, hi=100.0),
        sustainability_certifications=_extract_list(
            "sustainability_certifications", raw, missing),

        # Compliance
        regulatory_violations_last_3y=_extract_int(
            "regulatory_violations_last_3y", raw, missing),
        export_control_compliant=_extract_bool(
            "export_control_compliant", raw, missing, default=True),

        # Innovation
        r_and_d_investment_pct_revenue=_extract_float(
            "r_and_d_investment_pct_revenue", raw, missing, lo=0.0, hi=100.0),

        missing_fields=missing,
    )

    # Data completeness: fraction of expected fields that were present
    completeness = max(0.0, 1.0 - len(missing) / _EXPECTED_FIELD_COUNT) * 100.0
    normalized.data_completeness_pct = round(completeness, 1)

    return normalized


# ---------------------------------------------------------------------------
# Public helpers — individual dimension scores (all return float 0–100)
# ---------------------------------------------------------------------------

def calculate_delivery_score(data: NormalizedSupplierData) -> float:
    """
    Calculate an on-time delivery performance score (0–100).

    Scoring logic (thresholds from module constants):
    - OTD ≥ ``DELIVERY_EXCELLENT`` (97 %) → base 100
    - OTD ≥ ``DELIVERY_GOOD``      (92 %) → base 80
    - OTD ≥ ``DELIVERY_ACCEPTABLE``(85 %) → base 60
    - OTD ≥ ``DELIVERY_POOR``      (75 %) → base 40
    - OTD <  ``DELIVERY_POOR``            → base 20

    Delay penalty: each day of average delay deducts 1 point, capped at
    ``DELIVERY_MAX_DELAY_PENALTY`` (15 points).

    Args:
        data: Normalized supplier data.

    Returns:
        Delivery score as a float in [0, 100].

    Example::

        d = NormalizedSupplierData(on_time_delivery_pct=95.0, avg_delay_days=1.5)
        score = calculate_delivery_score(d)
        assert 60.0 <= score <= 100.0
    """
    otd = data.on_time_delivery_pct

    if otd >= DELIVERY_EXCELLENT:
        base = 100.0
    elif otd >= DELIVERY_GOOD:
        base = 80.0
    elif otd >= DELIVERY_ACCEPTABLE:
        base = 60.0
    elif otd >= DELIVERY_POOR:
        base = 40.0
    else:
        base = 20.0

    delay_penalty = min(DELIVERY_MAX_DELAY_PENALTY, max(0.0, data.avg_delay_days))
    return round(max(0.0, base - delay_penalty), 2)


def calculate_quality_score(data: NormalizedSupplierData) -> float:
    """
    Calculate a quality performance score (0–100) based on defect rate,
    return rate, and quality incidents.

    Defect rate drives the base score (lower = better; thresholds from constants):
    - defect ≤ ``QUALITY_DEFECT_EXCELLENT`` (0.5 %) → base 100
    - defect ≤ ``QUALITY_DEFECT_GOOD``      (1.5 %) → base 80
    - defect ≤ ``QUALITY_DEFECT_ACCEPTABLE``(3.0 %) → base 60
    - defect ≤ ``QUALITY_DEFECT_POOR``      (5.0 %) → base 40
    - defect >  ``QUALITY_DEFECT_POOR``             → base 20

    Adjustments:
    - Return rate > ``QUALITY_RETURN_RATE_THRESHOLD`` → −``QUALITY_RETURN_RATE_PENALTY``
    - Incidents × ``QUALITY_INCIDENT_PENALTY_PER``, capped at
      ``QUALITY_MAX_INCIDENT_PENALTY``

    Args:
        data: Normalized supplier data.

    Returns:
        Quality score as a float in [0, 100].

    Example::

        d = NormalizedSupplierData(defect_rate_pct=1.0, return_rate_pct=0.5,
                                   quality_incidents_last_12m=1)
        score = calculate_quality_score(d)
        assert 55.0 <= score <= 100.0
    """
    dr = data.defect_rate_pct

    if dr <= QUALITY_DEFECT_EXCELLENT:
        base = 100.0
    elif dr <= QUALITY_DEFECT_GOOD:
        base = 80.0
    elif dr <= QUALITY_DEFECT_ACCEPTABLE:
        base = 60.0
    elif dr <= QUALITY_DEFECT_POOR:
        base = 40.0
    else:
        base = 20.0

    return_penalty = (
        QUALITY_RETURN_RATE_PENALTY
        if data.return_rate_pct > QUALITY_RETURN_RATE_THRESHOLD
        else 0.0
    )
    incident_penalty = min(
        QUALITY_MAX_INCIDENT_PENALTY,
        data.quality_incidents_last_12m * QUALITY_INCIDENT_PENALTY_PER,
    )
    return round(max(0.0, base - return_penalty - incident_penalty), 2)


def calculate_capacity_score(data: NormalizedSupplierData) -> float:
    """
    Calculate a production capacity adequacy score (0–100).

    Evaluates available headroom based on current utilisation rate.

    Scoring (thresholds from module constants):
    - utilisation ≤ ``CAPACITY_COMFORTABLE`` (70 %) → base 100
    - utilisation ≤ ``CAPACITY_ADEQUATE``    (85 %) → base 80
    - utilisation ≤ ``CAPACITY_STRAINED``    (95 %) → base 50
    - utilisation >  ``CAPACITY_STRAINED``           → base 20

    Lead-time bonus: +``CAPACITY_LEAD_TIME_BONUS`` (5) points when
    ``lead_time_days`` ≤ ``CAPACITY_LEAD_TIME_BONUS_MAX_DAYS`` (14) and > 0.
    Score is capped at 100.

    Args:
        data: Normalized supplier data.

    Returns:
        Capacity score as a float in [0, 100].

    Example::

        d = NormalizedSupplierData(current_utilisation_pct=60.0, lead_time_days=10)
        score = calculate_capacity_score(d)
        assert score == 100.0
    """
    util = data.current_utilisation_pct

    if util <= CAPACITY_COMFORTABLE:
        base = 100.0
    elif util <= CAPACITY_ADEQUATE:
        base = 80.0
    elif util <= CAPACITY_STRAINED:
        base = 50.0
    else:
        base = 20.0

    lead_time_bonus = (
        CAPACITY_LEAD_TIME_BONUS
        if 0 < data.lead_time_days <= CAPACITY_LEAD_TIME_BONUS_MAX_DAYS
        else 0.0
    )
    return round(min(100.0, base + lead_time_bonus), 2)


def calculate_financial_score(data: NormalizedSupplierData) -> float:
    """
    Calculate a financial stability score (0–100).

    Three equally weighted sub-signals (33.3 % each):

    1. **Credit rating** — via ``CREDIT_SCORE_MAP`` lookup.
    2. **Years in business** — via ``_years_sub_score``.
    3. **Annual revenue (USD)** — via ``_revenue_sub_score``.

    Args:
        data: Normalized supplier data.

    Returns:
        Financial score as a float in [0, 100].

    Example::

        d = NormalizedSupplierData(credit_rating="A", years_in_business=20,
                                   annual_revenue_usd=250_000_000)
        score = calculate_financial_score(d)
        assert score >= 80.0
    """
    credit_sub = _credit_rating_sub_score(data.credit_rating)
    years_sub = _years_sub_score(data.years_in_business)
    revenue_sub = _revenue_sub_score(data.annual_revenue_usd)

    composite = (credit_sub + years_sub + revenue_sub) / 3.0
    return round(composite, 2)


def calculate_compliance_score(data: NormalizedSupplierData) -> float:
    """
    Calculate a regulatory and certification compliance score (0–100).

    Two equally weighted sub-signals:

    1. **Certification coverage** — based on number of certifications held:
       - ≥ ``CERT_FULL`` (5) → 100; ≥ ``CERT_PARTIAL`` (2) → 70; 1 → 50; 0 → 20.

    2. **Violation record** — via ``_violation_sub_score``.

    Export control bonus: +``COMPLIANCE_EXPORT_BONUS`` (10) points if
    ``export_control_compliant`` is ``True``.  Score is capped at 100.

    Args:
        data: Normalized supplier data.

    Returns:
        Compliance score as a float in [0, 100].

    Example::

        d = NormalizedSupplierData(certifications=["ISO9001", "ISO14001"],
                                   regulatory_violations_last_3y=0,
                                   export_control_compliant=True)
        score = calculate_compliance_score(d)
        assert score >= 85.0
    """
    num_certs = len(data.certifications)
    if num_certs >= CERT_FULL:
        cert_sub = 100.0
    elif num_certs >= CERT_PARTIAL:
        cert_sub = 70.0
    elif num_certs == 1:
        cert_sub = 50.0
    else:
        cert_sub = 20.0

    violation_sub = _violation_sub_score(data.regulatory_violations_last_3y)
    composite = (cert_sub + violation_sub) / 2.0

    if data.export_control_compliant:
        composite += COMPLIANCE_EXPORT_BONUS

    return round(min(100.0, composite), 2)


# ---------------------------------------------------------------------------
# Internal helpers — dimension detail builders (score + reason + benchmark)
# ---------------------------------------------------------------------------

# Benchmark values — the preferred procurement targets for the primary metric
# of each dimension.  These are the numbers shown in the "benchmark" column
# of a procurement scorecard.
_BENCHMARK_OTD_PCT: float = 97.0          # preferred on-time delivery %
_BENCHMARK_DEFECT_RATE_PCT: float = 0.5   # preferred max defect rate %
_BENCHMARK_UTILISATION_PCT: float = 70.0  # preferred max utilisation %
_BENCHMARK_FINANCIAL_SCORE: float = 80.0  # preferred financial sub-score
_BENCHMARK_COMPLIANCE_SCORE: float = 85.0 # preferred compliance sub-score


def _delivery_detail(data: NormalizedSupplierData, score: float) -> DimensionDetail:
    """Build a DimensionDetail for the delivery dimension."""
    otd = data.on_time_delivery_pct
    delay = data.avg_delay_days
    variance = round(otd - _BENCHMARK_OTD_PCT, 2)

    if otd >= DELIVERY_EXCELLENT:
        reason = (
            f"On-time delivery of {otd} % meets the excellent threshold "
            f"({DELIVERY_EXCELLENT} %)."
        )
    elif otd >= DELIVERY_GOOD:
        reason = (
            f"On-time delivery of {otd} % is good but below the excellent "
            f"threshold ({DELIVERY_EXCELLENT} %)."
        )
    elif otd >= DELIVERY_ACCEPTABLE:
        reason = (
            f"On-time delivery of {otd} % is below the preferred threshold "
            f"({DELIVERY_EXCELLENT} %). Performance improvement is recommended."
        )
    elif otd >= DELIVERY_POOR:
        reason = (
            f"On-time delivery of {otd} % is poor and below the acceptable "
            f"minimum ({DELIVERY_ACCEPTABLE} %). Significant delivery risk present."
        )
    else:
        reason = (
            f"On-time delivery of {otd} % is critically low. "
            "Immediate corrective action is required."
        )

    if delay > 0:
        reason += f" Average delay of {delay} days applied as an additional penalty."

    return DimensionDetail(
        score=score,
        label=score_to_label(score),
        reason=reason,
        benchmark=_BENCHMARK_OTD_PCT,
        actual=otd,
        variance=variance,
    )


def _quality_detail(data: NormalizedSupplierData, score: float) -> DimensionDetail:
    """Build a DimensionDetail for the quality dimension."""
    dr = data.defect_rate_pct
    variance = round(_BENCHMARK_DEFECT_RATE_PCT - dr, 2)  # positive = better than benchmark

    if dr <= QUALITY_DEFECT_EXCELLENT:
        reason = f"Defect rate of {dr} % is excellent (≤ {QUALITY_DEFECT_EXCELLENT} %)."
    elif dr <= QUALITY_DEFECT_GOOD:
        reason = f"Defect rate of {dr} % is good but above the excellent threshold ({QUALITY_DEFECT_EXCELLENT} %)."
    elif dr <= QUALITY_DEFECT_ACCEPTABLE:
        reason = f"Defect rate of {dr} % is acceptable; improvement recommended to reach the preferred target ({QUALITY_DEFECT_EXCELLENT} %)."
    elif dr <= QUALITY_DEFECT_POOR:
        reason = f"Defect rate of {dr} % is poor and above the acceptable ceiling ({QUALITY_DEFECT_ACCEPTABLE} %)."
    else:
        reason = f"Defect rate of {dr} % is critically high and exceeds the maximum threshold ({QUALITY_DEFECT_POOR} %)."

    penalties: list[str] = []
    if data.return_rate_pct > QUALITY_RETURN_RATE_THRESHOLD:
        penalties.append(
            f"return rate of {data.return_rate_pct} % "
            f"exceeds threshold ({QUALITY_RETURN_RATE_THRESHOLD} %)"
        )
    if data.quality_incidents_last_12m > 0:
        penalties.append(
            f"{data.quality_incidents_last_12m} quality incident(s) in the last 12 months"
        )
    if penalties:
        reason += " Additional penalties applied for: " + "; ".join(penalties) + "."

    return DimensionDetail(
        score=score,
        label=score_to_label(score),
        reason=reason,
        benchmark=_BENCHMARK_DEFECT_RATE_PCT,
        actual=dr,
        variance=variance,
    )


def _capacity_detail(data: NormalizedSupplierData, score: float) -> DimensionDetail:
    """Build a DimensionDetail for the capacity dimension."""
    util = data.current_utilisation_pct
    variance = round(_BENCHMARK_UTILISATION_PCT - util, 2)  # positive = below benchmark = good

    if util <= CAPACITY_COMFORTABLE:
        reason = f"Utilisation of {util} % is comfortable, with substantial headroom for demand surges."
    elif util <= CAPACITY_ADEQUATE:
        reason = f"Utilisation of {util} % is adequate but above the preferred level ({CAPACITY_COMFORTABLE} %). Limited headroom for large demand spikes."
    elif util <= CAPACITY_STRAINED:
        reason = f"Utilisation of {util} % is strained. The supplier has very little capacity headroom and is at risk of delivery failures during demand surges."
    else:
        reason = f"Utilisation of {util} % is critical. The supplier is at or near maximum capacity."

    if 0 < data.lead_time_days <= CAPACITY_LEAD_TIME_BONUS_MAX_DAYS:
        reason += f" Short lead time of {data.lead_time_days} days earned a bonus."
    elif data.lead_time_days > CAPACITY_LEAD_TIME_BONUS_MAX_DAYS:
        reason += f" Lead time of {data.lead_time_days} days is above the preferred maximum ({CAPACITY_LEAD_TIME_BONUS_MAX_DAYS} days)."

    return DimensionDetail(
        score=score,
        label=score_to_label(score),
        reason=reason,
        benchmark=_BENCHMARK_UTILISATION_PCT,
        actual=util,
        variance=variance,
    )


def _financial_detail(data: NormalizedSupplierData, score: float) -> DimensionDetail:
    """Build a DimensionDetail for the financial dimension."""
    variance = round(score - _BENCHMARK_FINANCIAL_SCORE, 2)
    credit = data.credit_rating.strip().upper() or "Not Rated"
    years = data.years_in_business
    rev_m = data.annual_revenue_usd / 1_000_000

    parts: list[str] = []
    credit_sub = _credit_rating_sub_score(data.credit_rating)
    if credit_sub >= 100.0:
        parts.append(f"strong credit rating ({credit})")
    elif credit_sub >= 70.0:
        parts.append(f"acceptable credit rating ({credit})")
    else:
        parts.append(f"weak credit rating ({credit})")

    years_sub = _years_sub_score(years)
    if years_sub >= 100.0:
        parts.append(f"strong track record ({years} years in business)")
    elif years_sub >= 70.0:
        parts.append(f"adequate operating history ({years} years)")
    else:
        parts.append(f"limited operating history ({years} years)")

    rev_sub = _revenue_sub_score(data.annual_revenue_usd)
    if rev_sub >= 80.0:
        parts.append(f"large revenue base (${rev_m:.1f} M)")
    elif rev_sub >= 60.0:
        parts.append(f"mid-size revenue (${rev_m:.1f} M)")
    else:
        parts.append(f"small revenue base (${rev_m:.1f} M)")

    reason = "Financial assessment: " + "; ".join(parts) + "."
    if score < SCORE_ACCEPTABLE:
        reason += " Financial risk flag is active — enhanced monitoring required."

    return DimensionDetail(
        score=score,
        label=score_to_label(score),
        reason=reason,
        benchmark=_BENCHMARK_FINANCIAL_SCORE,
        actual=score,
        variance=variance,
    )


def _compliance_detail(data: NormalizedSupplierData, score: float) -> DimensionDetail:
    """Build a DimensionDetail for the compliance dimension."""
    variance = round(score - _BENCHMARK_COMPLIANCE_SCORE, 2)
    num_certs = len(data.certifications)
    violations = data.regulatory_violations_last_3y

    parts: list[str] = []
    if num_certs >= CERT_FULL:
        parts.append(f"{num_certs} certifications held (full coverage)")
    elif num_certs >= CERT_PARTIAL:
        parts.append(f"{num_certs} certifications held (partial coverage)")
    elif num_certs == 1:
        parts.append("only 1 certification held (minimal coverage)")
    else:
        parts.append("no certifications held")

    if violations == 0:
        parts.append("no regulatory violations in the past 3 years")
    elif violations == 1:
        parts.append(f"{violations} regulatory violation in the past 3 years")
    else:
        parts.append(f"{violations} regulatory violations in the past 3 years")

    if data.export_control_compliant:
        parts.append("export control compliant (bonus applied)")
    else:
        parts.append("NOT export control compliant")

    reason = "Compliance assessment: " + "; ".join(parts) + "."

    return DimensionDetail(
        score=score,
        label=score_to_label(score),
        reason=reason,
        benchmark=_BENCHMARK_COMPLIANCE_SCORE,
        actual=score,
        variance=variance,
    )


# ---------------------------------------------------------------------------
# Internal helpers — risk flags and risk details
# ---------------------------------------------------------------------------

def _score_to_severity(score: float) -> Literal["High", "Medium", "None"]:
    """
    Convert a dimension score to a risk severity level.
    Only called when the corresponding risk flag is True (score < threshold).
    """
    if score < RISK_SEVERITY_HIGH_THRESHOLD:
        return "High"
    return "Medium"


def _build_risk_flags(
    data: NormalizedSupplierData,
    delivery: float,
    quality: float,
    capacity: float,
    financial: float,
    compliance: float,
) -> dict[str, bool]:
    """
    Derive a comprehensive set of deterministic procurement risk flags from
    the supplier's data and pre-computed dimension scores.

    All flags are boolean and computed without any LLM involvement.

    Args:
        data:       Normalized supplier data.
        delivery:   Pre-computed delivery score (0–100).
        quality:    Pre-computed quality score (0–100).
        capacity:   Pre-computed capacity score (0–100).
        financial:  Pre-computed financial score (0–100).
        compliance: Pre-computed compliance score (0–100).

    Returns:
        Dictionary of flag_name → bool.
    """
    return {
        # Dimension-level performance risk flags
        "delivery_risk": delivery < DELIVERY_RISK_THRESHOLD,
        "quality_risk": quality < QUALITY_RISK_THRESHOLD,
        "capacity_risk": capacity < CAPACITY_RISK_THRESHOLD,
        "financial_risk": financial < FINANCIAL_RISK_THRESHOLD,
        "compliance_risk": compliance < COMPLIANCE_RISK_THRESHOLD,
        # Structural / contextual risk flags
        "single_source_risk": data.single_source_risk,
        "high_geographic_risk": data.geographic_risk_score > GEOGRAPHIC_RISK_HIGH_THRESHOLD,
        "low_data_confidence": data.data_completeness_pct < DATA_CONFIDENCE_LOW_THRESHOLD,
    }


def _build_risk_details(
    data: NormalizedSupplierData,
    delivery: float,
    quality: float,
    capacity: float,
    financial: float,
    compliance: float,
) -> dict[str, RiskDetail]:
    """
    Build enriched ``RiskDetail`` objects for every procurement risk signal.

    Each detail carries the boolean flag, a severity level, and a plain-English
    reason — all computed deterministically from the input data.

    Args:
        data:       Normalized supplier data.
        delivery / quality / capacity / financial / compliance: dimension scores.

    Returns:
        Dictionary of signal_name → RiskDetail.
    """
    def _dim_detail(
        flag: bool,
        score: float,
        dimension_name: str,
        threshold: float,
    ) -> RiskDetail:
        if not flag:
            return RiskDetail(
                flag=False,
                severity="None",
                reason=f"{dimension_name} score of {score} is above the risk threshold ({threshold}).",
            )
        severity = _score_to_severity(score)
        return RiskDetail(
            flag=True,
            severity=severity,
            reason=(
                f"{dimension_name} score of {score} is below the risk threshold "
                f"({threshold}). Severity: {severity}."
            ),
        )

    delivery_flag = delivery < DELIVERY_RISK_THRESHOLD
    quality_flag = quality < QUALITY_RISK_THRESHOLD
    capacity_flag = capacity < CAPACITY_RISK_THRESHOLD
    financial_flag = financial < FINANCIAL_RISK_THRESHOLD
    compliance_flag = compliance < COMPLIANCE_RISK_THRESHOLD
    single_source = data.single_source_risk
    high_geo = data.geographic_risk_score > GEOGRAPHIC_RISK_HIGH_THRESHOLD
    low_conf = data.data_completeness_pct < DATA_CONFIDENCE_LOW_THRESHOLD

    return {
        "delivery_risk": _dim_detail(
            delivery_flag, delivery, "Delivery", DELIVERY_RISK_THRESHOLD),
        "quality_risk": _dim_detail(
            quality_flag, quality, "Quality", QUALITY_RISK_THRESHOLD),
        "capacity_risk": _dim_detail(
            capacity_flag, capacity, "Capacity", CAPACITY_RISK_THRESHOLD),
        "financial_risk": _dim_detail(
            financial_flag, financial, "Financial", FINANCIAL_RISK_THRESHOLD),
        "compliance_risk": _dim_detail(
            compliance_flag, compliance, "Compliance", COMPLIANCE_RISK_THRESHOLD),
        "single_source_risk": RiskDetail(
            flag=single_source,
            severity="High" if single_source else "None",
            reason=(
                "This supplier is the only approved source for one or more items. "
                "Dual-sourcing is recommended to reduce supply continuity risk."
                if single_source
                else "Multiple approved sources exist for this supplier's categories."
            ),
        ),
        "high_geographic_risk": RiskDetail(
            flag=high_geo,
            severity="High" if data.geographic_risk_score >= 9.0
                     else ("Medium" if high_geo else "None"),
            reason=(
                f"Geographic risk score of {data.geographic_risk_score} / 10 exceeds "
                f"the high-risk threshold ({GEOGRAPHIC_RISK_HIGH_THRESHOLD}). "
                "Consider alternate sourcing regions or enhanced business continuity planning."
                if high_geo
                else f"Geographic risk score of {data.geographic_risk_score} / 10 is within acceptable limits."
            ),
        ),
        "low_data_confidence": RiskDetail(
            flag=low_conf,
            severity="High" if data.data_completeness_pct < 30.0 else ("Medium" if low_conf else "None"),
            reason=(
                f"Data completeness of {data.data_completeness_pct} % is below the "
                f"minimum confidence threshold ({DATA_CONFIDENCE_LOW_THRESHOLD} %). "
                f"Missing fields: {data.missing_fields}. Scores should not be used for "
                "sourcing decisions without data enrichment."
                if low_conf
                else f"Data completeness of {data.data_completeness_pct} % is sufficient for reliable scoring."
            ),
        ),
    }


# ---------------------------------------------------------------------------
# Public helper — composite summary (backward compatible)
# ---------------------------------------------------------------------------

def generate_supplier_summary(data: NormalizedSupplierData) -> dict[str, Any]:
    """
    Generate a structured summary dictionary containing all dimension scores,
    a weighted composite score, performance labels, risk flags, and confidence
    metadata.

    This function is preserved for backward compatibility.  New code should
    prefer ``generate_supplier_profile()`` which returns the type-safe
    ``SupplierProfileSummary`` dataclass.

    Composite score weights are driven by module-level constants
    (``SCORING_WEIGHTS``); adjusting those constants is all that is required
    to re-tune the scoring model.

    Args:
        data: Normalized supplier data (output of ``normalize_supplier_data``).

    Returns:
        A dictionary with the following top-level keys:

        - ``supplier_id`` (str)
        - ``supplier_name`` (str)
        - ``scores`` (dict): per-dimension floats + ``composite`` (all 0–100)
        - ``labels`` (dict): per-dimension + ``overall`` human-readable labels
        - ``data_completeness_pct`` (float): 0–100
        - ``confidence_level`` (str): ``"High"`` | ``"Medium"`` | ``"Low"``
        - ``missing_fields`` (list[str])
        - ``flags`` (dict): eight boolean procurement risk flags
        - ``scoring_weights`` (dict): the weights used for the composite score

    Example::

        raw = {
            "supplier_id": "SUP-001", "supplier_name": "Acme",
            "on_time_delivery_pct": 95, "defect_rate_pct": 1.0,
            "current_utilisation_pct": 65, "credit_rating": "A",
            "years_in_business": 12, "annual_revenue_usd": 80_000_000,
            "certifications": ["ISO9001", "ISO14001", "IATF16949"],
            "regulatory_violations_last_3y": 0,
        }
        summary = generate_supplier_summary(normalize_supplier_data(raw))
        assert summary["scores"]["composite"] > 70
        assert summary["confidence_level"] in ("High", "Medium", "Low")
        assert "delivery_risk" in summary["flags"]
    """
    delivery = calculate_delivery_score(data)
    quality = calculate_quality_score(data)
    capacity = calculate_capacity_score(data)
    financial = calculate_financial_score(data)
    compliance = calculate_compliance_score(data)

    composite = round(
        delivery * DELIVERY_WEIGHT
        + quality * QUALITY_WEIGHT
        + capacity * CAPACITY_WEIGHT
        + financial * FINANCIAL_WEIGHT
        + compliance * COMPLIANCE_WEIGHT,
        2,
    )

    return {
        "supplier_id": data.supplier_id,
        "supplier_name": data.supplier_name,
        "scores": {
            "delivery": delivery,
            "quality": quality,
            "capacity": capacity,
            "financial": financial,
            "compliance": compliance,
            "composite": composite,
        },
        "labels": {
            "delivery": score_to_label(delivery),
            "quality": score_to_label(quality),
            "capacity": score_to_label(capacity),
            "financial": score_to_label(financial),
            "compliance": score_to_label(compliance),
            "overall": score_to_label(composite),
        },
        "data_completeness_pct": data.data_completeness_pct,
        "confidence_level": completeness_to_confidence(data.data_completeness_pct),
        "missing_fields": data.missing_fields,
        "flags": _build_risk_flags(data, delivery, quality, capacity, financial, compliance),
        "scoring_weights": dict(SCORING_WEIGHTS),
    }


# ---------------------------------------------------------------------------
# Public entry point — typed profile (recommended for new code)
# ---------------------------------------------------------------------------

def generate_supplier_profile(data: NormalizedSupplierData) -> SupplierProfileSummary:
    """
    Generate a fully typed ``SupplierProfileSummary`` for a normalized supplier.

    This is the recommended entry point for new code.  It returns a dataclass
    rather than a plain dict, providing:
    - Type safety and IDE autocomplete
    - Deterministic score explanations (``DimensionDetail.reason``)
    - Benchmark and variance values for every dimension
    - Enriched ``RiskDetail`` objects with severity levels and plain-English reasons
    - A deterministic ``recommendation`` tier
    - A ``to_dict()`` method for backward-compatible serialization

    ``generate_supplier_summary()`` continues to work unchanged for existing
    code that consumes plain dictionaries.

    Args:
        data: Normalized supplier data (output of ``normalize_supplier_data``).

    Returns:
        A ``SupplierProfileSummary`` dataclass instance.

    Example::

        raw = {
            "supplier_id": "SUP-001", "supplier_name": "Acme",
            "on_time_delivery_pct": 95, "avg_delay_days": 0.5,
            "defect_rate_pct": 1.0, "return_rate_pct": 0.3,
            "quality_incidents_last_12m": 0,
            "current_utilisation_pct": 65, "lead_time_days": 10,
            "credit_rating": "A", "years_in_business": 12,
            "annual_revenue_usd": 80_000_000,
            "certifications": ["ISO9001", "ISO14001", "IATF16949"],
            "regulatory_violations_last_3y": 0,
            "export_control_compliant": True,
        }
        profile = generate_supplier_profile(normalize_supplier_data(raw))
        assert isinstance(profile, SupplierProfileSummary)
        assert profile.delivery.benchmark == 97.0
        assert profile.risks["delivery_risk"].severity in ("High", "Medium", "None")
        assert profile.recommendation in (
            "Preferred Supplier", "Approved Supplier",
            "Approved with Monitoring", "Conditional Approval", "Do Not Approve"
        )
        # Backward-compatible dict export
        d = profile.to_dict()
        assert "scores" in d and "flags" in d and "reasons" in d
    """
    delivery = calculate_delivery_score(data)
    quality = calculate_quality_score(data)
    capacity = calculate_capacity_score(data)
    financial = calculate_financial_score(data)
    compliance = calculate_compliance_score(data)

    composite = round(
        delivery * DELIVERY_WEIGHT
        + quality * QUALITY_WEIGHT
        + capacity * CAPACITY_WEIGHT
        + financial * FINANCIAL_WEIGHT
        + compliance * COMPLIANCE_WEIGHT,
        2,
    )

    flags_bool = _build_risk_flags(data, delivery, quality, capacity, financial, compliance)
    risk_details = _build_risk_details(data, delivery, quality, capacity, financial, compliance)
    recommendation, recommendation_reason = classify_supplier(composite, flags_bool)

    return SupplierProfileSummary(
        supplier_id=data.supplier_id,
        supplier_name=data.supplier_name,
        delivery=_delivery_detail(data, delivery),
        quality=_quality_detail(data, quality),
        capacity=_capacity_detail(data, capacity),
        financial=_financial_detail(data, financial),
        compliance=_compliance_detail(data, compliance),
        composite_score=composite,
        overall_label=score_to_label(composite),
        recommendation=recommendation,
        recommendation_reason=recommendation_reason,
        data_completeness_pct=data.data_completeness_pct,
        confidence_level=completeness_to_confidence(data.data_completeness_pct),
        missing_fields=data.missing_fields,
        risks=risk_details,
        scoring_weights=dict(SCORING_WEIGHTS),
    )
