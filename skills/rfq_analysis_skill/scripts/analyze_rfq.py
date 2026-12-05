"""
analyze_rfq.py

Deterministic evaluation module for the rfq_analysis_skill.
Analyzes supplier quote responses against Request for Quotation (RFQ) requirements,
performing completeness checks, mandatory field validation, commercial evaluation,
technical compliance assessment, delivery evaluation, ambiguity detection,
pricing structure analysis, and supplier comparison ranking.

Design principles:
  - Pure Python only. No LLM calls. No API calls. No file I/O.
  - Every function is modular, documented, and independently testable.
  - Uses dataclasses for clean, type-safe structured inputs and outputs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


# ---------------------------------------------------------------------------
# Section 1 — Module Constants & Default Configuration
# ---------------------------------------------------------------------------

DEFAULT_MANDATORY_FIELDS: tuple[str, ...] = (
    "unit_price",
    "lead_time_days",
    "incoterms",
    "payment_terms_days",
    "moq",
    "currency",
)

STANDARD_INCOTERMS: tuple[str, ...] = (
    "EXW", "FCA", "CPT", "CIP", "DAP", "DPU", "DDP", "FAS", "FOB", "CFR", "CIF"
)

VALID_CURRENCIES: tuple[str, ...] = ("USD", "EUR", "GBP", "JPY", "CAD", "AUD", "CHF", "CNY", "INR")

# Evaluation weights for RFQ scoring
COMMERCIAL_WEIGHT: float = 0.40
TECHNICAL_WEIGHT: float = 0.35
DELIVERY_WEIGHT: float = 0.25

assert abs(COMMERCIAL_WEIGHT + TECHNICAL_WEIGHT + DELIVERY_WEIGHT - 1.0) < 1e-6, "Weights must sum to 1.0"


# ---------------------------------------------------------------------------
# Section 2 — Input Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class RFQRequirement:
    """
    Individual technical or commercial requirement in an RFQ.
    """
    req_id: str
    category: Literal["technical", "commercial", "delivery", "compliance"]
    description: str
    is_mandatory: bool = True
    target_value: Any = None


@dataclass
class RFQDocument:
    """
    Structured representation of a Request for Quotation (RFQ).
    """
    rfq_id: str
    title: str
    buyer_name: str
    target_unit_price: float
    target_lead_time_days: int
    target_payment_terms_days: int = 60
    required_incoterms: str = "DDP"
    required_quantity: int = 1000
    currency: str = "USD"
    mandatory_fields: list[str] = field(default_factory=lambda: list(DEFAULT_MANDATORY_FIELDS))
    required_certifications: list[str] = field(default_factory=list)
    custom_requirements: list[RFQRequirement] = field(default_factory=list)


@dataclass
class SupplierQuote:
    """
    Structured representation of a supplier's quote response to an RFQ.
    """
    quote_id: str
    supplier_id: str
    supplier_name: str
    unit_price: float = 0.0
    total_price: float = 0.0
    moq: int = 0
    lead_time_days: int = 0
    incoterms: str = ""
    payment_terms_days: int = 0
    currency: str = "USD"
    validity_days: int = 30
    certifications_provided: list[str] = field(default_factory=list)
    technical_specs: dict[str, Any] = field(default_factory=dict)
    pricing_structure: str = "fixed"  # fixed, tiered, indexed, unstructured
    additional_terms: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Section 3 — Output Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class QuoteCompleteness:
    """
    Completeness and validation audit for a supplier quote.
    """
    completeness_pct: float
    missing_mandatory_fields: list[str]
    ambiguities_detected: list[str]
    is_fully_compliant: bool


@dataclass
class CommercialEvaluation:
    """
    Commercial evaluation metrics for a quote.
    """
    unit_price: float
    total_cost: float
    price_variance_pct: float  # (actual - target) / target * 100
    moq_compliance: bool
    moq_comment: str
    payment_term_score: float  # 0 to 100
    payment_term_comment: str
    commercial_score: float    # 0 to 100


@dataclass
class TechnicalEvaluation:
    """
    Technical and certification evaluation metrics for a quote.
    """
    certifications_met: list[str]
    missing_certifications: list[str]
    cert_compliance_pct: float
    spec_compliance_pct: float
    technical_score: float      # 0 to 100
    non_conformance_notes: list[str]


@dataclass
class DeliveryEvaluation:
    """
    Delivery and lead time evaluation metrics for a quote.
    """
    quoted_lead_time_days: int
    lead_time_variance_days: int  # quoted - target
    lead_time_score: float        # 0 to 100
    incoterms_match: bool
    delivery_score: float         # 0 to 100
    delivery_comment: str


@dataclass
class SingleQuoteAnalysis:
    """
    Comprehensive evaluation of a single supplier quote response.
    """
    supplier_id: str
    supplier_name: str
    quote_id: str
    completeness: QuoteCompleteness
    commercial_eval: CommercialEvaluation
    technical_eval: TechnicalEvaluation
    delivery_eval: DeliveryEvaluation
    overall_score: float
    recommendation_tier: Literal["Qualified", "Conditionally Qualified", "Non-Compliant", "Rejected"]
    recommendation_reason: str
    flags: dict[str, bool]

    def to_dict(self) -> dict[str, Any]:
        """
        Convert to a plain dictionary for serialization and backward compatibility.
        """
        return {
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier_name,
            "quote_id": self.quote_id,
            "completeness": {
                "completeness_pct": self.completeness.completeness_pct,
                "missing_mandatory_fields": self.completeness.missing_mandatory_fields,
                "ambiguities_detected": self.completeness.ambiguities_detected,
                "is_fully_compliant": self.completeness.is_fully_compliant,
            },
            "commercial_eval": {
                "unit_price": self.commercial_eval.unit_price,
                "total_cost": self.commercial_eval.total_cost,
                "price_variance_pct": self.commercial_eval.price_variance_pct,
                "moq_compliance": self.commercial_eval.moq_compliance,
                "moq_comment": self.commercial_eval.moq_comment,
                "payment_term_score": self.commercial_eval.payment_term_score,
                "payment_term_comment": self.commercial_eval.payment_term_comment,
                "commercial_score": self.commercial_eval.commercial_score,
            },
            "technical_eval": {
                "certifications_met": self.technical_eval.certifications_met,
                "missing_certifications": self.technical_eval.missing_certifications,
                "cert_compliance_pct": self.technical_eval.cert_compliance_pct,
                "spec_compliance_pct": self.technical_eval.spec_compliance_pct,
                "technical_score": self.technical_eval.technical_score,
                "non_conformance_notes": self.technical_eval.non_conformance_notes,
            },
            "delivery_eval": {
                "quoted_lead_time_days": self.delivery_eval.quoted_lead_time_days,
                "lead_time_variance_days": self.delivery_eval.lead_time_variance_days,
                "lead_time_score": self.delivery_eval.lead_time_score,
                "incoterms_match": self.delivery_eval.incoterms_match,
                "delivery_score": self.delivery_eval.delivery_score,
                "delivery_comment": self.delivery_eval.delivery_comment,
            },
            "overall_score": self.overall_score,
            "recommendation_tier": self.recommendation_tier,
            "recommendation_reason": self.recommendation_reason,
            "flags": self.flags,
        }


@dataclass
class RFQComparisonReport:
    """
    Comparison report ranking multiple supplier quote responses to an RFQ.
    """
    rfq_id: str
    rfq_title: str
    total_quotes_analyzed: int
    evaluations: list[SingleQuoteAnalysis]  # Sorted by overall score descending
    rankings: list[dict[str, Any]]
    best_commercial_supplier: str
    best_technical_supplier: str
    best_overall_supplier: str
    comparison_matrix: dict[str, dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        """
        Convert to a plain dictionary for serialization and backward compatibility.
        """
        return {
            "rfq_id": self.rfq_id,
            "rfq_title": self.rfq_title,
            "total_quotes_analyzed": self.total_quotes_analyzed,
            "evaluations": [e.to_dict() for e in self.evaluations],
            "rankings": self.rankings,
            "best_commercial_supplier": self.best_commercial_supplier,
            "best_technical_supplier": self.best_technical_supplier,
            "best_overall_supplier": self.best_overall_supplier,
            "comparison_matrix": self.comparison_matrix,
        }


# ---------------------------------------------------------------------------
# Section 4 — Validation and Completeness Helpers
# ---------------------------------------------------------------------------

def validate_rfq_document(rfq: RFQDocument) -> list[str]:
    """
    Validate RFQ Document for mandatory parameters. Returns list of error messages.
    """
    errors: list[str] = []
    if not rfq.rfq_id.strip():
        errors.append("RFQ ID cannot be empty.")
    if not rfq.title.strip():
        errors.append("RFQ Title cannot be empty.")
    if rfq.target_unit_price <= 0.0:
        errors.append(f"Target unit price must be positive. Got: {rfq.target_unit_price}")
    if rfq.target_lead_time_days <= 0:
        errors.append(f"Target lead time days must be positive. Got: {rfq.target_lead_time_days}")
    if rfq.required_quantity <= 0:
        errors.append(f"Required quantity must be positive. Got: {rfq.required_quantity}")
    return errors


def validate_supplier_quote(quote: SupplierQuote) -> list[str]:
    """
    Validate Supplier Quote data format. Returns list of error messages.
    """
    errors: list[str] = []
    if not quote.quote_id.strip():
        errors.append("Quote ID cannot be empty.")
    if not quote.supplier_id.strip():
        errors.append("Supplier ID cannot be empty.")
    if quote.unit_price < 0.0:
        errors.append(f"Unit price cannot be negative. Got: {quote.unit_price}")
    if quote.lead_time_days < 0:
        errors.append(f"Lead time days cannot be negative. Got: {quote.lead_time_days}")
    if quote.moq < 0:
        errors.append(f"MOQ cannot be negative. Got: {quote.moq}")
    return errors


def check_quote_completeness(rfq: RFQDocument, quote: SupplierQuote) -> QuoteCompleteness:
    """
    Check if supplier quote populated all mandatory fields and flag ambiguities.
    """
    missing_fields: list[str] = []
    ambiguities: list[str] = []

    for field_name in rfq.mandatory_fields:
        val = getattr(quote, field_name, None)
        if val is None or (isinstance(val, (int, float)) and val <= 0) or (isinstance(val, str) and not val.strip()):
            missing_fields.append(field_name)

    # Detect ambiguity conditions
    if quote.currency.strip().upper() != rfq.currency.strip().upper():
        ambiguities.append(f"Currency mismatch: Quote is in {quote.currency}, RFQ is in {rfq.currency}.")
    
    if quote.validity_days < 30:
        ambiguities.append(f"Short quote validity period: {quote.validity_days} days (recommended minimum 30 days).")

    if quote.incoterms.strip().upper() not in STANDARD_INCOTERMS:
        ambiguities.append(f"Non-standard or unrecognised Incoterm: '{quote.incoterms}'.")

    if quote.moq > rfq.required_quantity:
        ambiguities.append(f"MOQ ({quote.moq}) exceeds total required quantity ({rfq.required_quantity}).")

    if quote.pricing_structure == "unstructured":
        ambiguities.append("Pricing structure is marked as unstructured or variable.")

    total_mandatory = len(rfq.mandatory_fields)
    present_mandatory = total_mandatory - len(missing_fields)
    completeness_pct = (present_mandatory / total_mandatory * 100.0) if total_mandatory > 0 else 100.0

    is_fully_compliant = (len(missing_fields) == 0 and len(ambiguities) == 0)

    return QuoteCompleteness(
        completeness_pct=round(completeness_pct, 1),
        missing_mandatory_fields=missing_fields,
        ambiguities_detected=ambiguities,
        is_fully_compliant=is_fully_compliant,
    )


# ---------------------------------------------------------------------------
# Section 5 — Evaluation Sub-engines (Commercial, Technical, Delivery)
# ---------------------------------------------------------------------------

def evaluate_commercial(rfq: RFQDocument, quote: SupplierQuote) -> CommercialEvaluation:
    """
    Evaluate commercial terms: unit price, price variance vs target, MOQ, payment terms, TCO.
    """
    unit_price = quote.unit_price
    total_cost = quote.total_price if quote.total_price > 0 else (unit_price * rfq.required_quantity)

    # Price variance
    if rfq.target_unit_price > 0:
        price_var_pct = round(((unit_price - rfq.target_unit_price) / rfq.target_unit_price) * 100.0, 2)
    else:
        price_var_pct = 0.0

    # Base price score (100 is target price, +/- score based on variance)
    if price_var_pct <= 0:
        # Savings bonus: +1 point per 1% savings, max 115
        price_score = min(115.0, 100.0 + abs(price_var_pct) * 1.0)
    else:
        # Premium penalty: -2 points per 1% above target, min 0
        price_score = max(0.0, 100.0 - price_var_pct * 2.0)

    # MOQ compliance
    if quote.moq == 0 or quote.moq <= rfq.required_quantity:
        moq_comp = True
        moq_comment = f"MOQ ({quote.moq}) is within required batch size."
        moq_score = 100.0
    else:
        moq_comp = False
        moq_comment = f"MOQ ({quote.moq}) exceeds required quantity ({rfq.required_quantity})."
        moq_score = 50.0

    # Payment terms evaluation
    pay_days = quote.payment_terms_days
    target_pay = rfq.target_payment_terms_days
    if pay_days >= target_pay:
        pay_score = min(100.0, 100.0 + (pay_days - target_pay) * 0.5)
        pay_comment = f"Payment terms of Net {pay_days} meet or exceed target (Net {target_pay})."
    else:
        pay_score = max(20.0, 100.0 - (target_pay - pay_days) * 1.5)
        pay_comment = f"Payment terms of Net {pay_days} fall short of target (Net {target_pay})."

    # Weighted commercial score
    commercial_score = round(price_score * 0.70 + pay_score * 0.20 + moq_score * 0.10, 2)

    return CommercialEvaluation(
        unit_price=unit_price,
        total_cost=total_cost,
        price_variance_pct=price_var_pct,
        moq_compliance=moq_comp,
        moq_comment=moq_comment,
        payment_term_score=round(pay_score, 2),
        payment_term_comment=pay_comment,
        commercial_score=min(100.0, commercial_score),
    )


def evaluate_technical(rfq: RFQDocument, quote: SupplierQuote) -> TechnicalEvaluation:
    """
    Evaluate technical specification match and certification compliance.
    """
    required_certs = set(s.upper() for s in rfq.required_certifications)
    provided_certs = set(s.upper() for s in quote.certifications_provided)

    met_certs = sorted(list(required_certs.intersection(provided_certs)))
    missing_certs = sorted(list(required_certs - provided_certs))

    if required_certs:
        cert_compliance_pct = round(len(met_certs) / len(required_certs) * 100.0, 1)
    else:
        cert_compliance_pct = 100.0

    # Technical requirements evaluation
    non_conformance: list[str] = []
    custom_reqs = [r for r in rfq.custom_requirements if r.category == "technical"]
    met_custom_count = 0

    for req in custom_reqs:
        actual_val = quote.technical_specs.get(req.req_id)
        if actual_val is None:
            if req.is_mandatory:
                non_conformance.append(f"Missing mandatory technical requirement: {req.description}")
        else:
            if req.target_value is not None and str(actual_val).strip() != str(req.target_value).strip():
                non_conformance.append(
                    f"Technical mismatch for {req.description}: Quoted '{actual_val}', Required '{req.target_value}'"
                )
            else:
                met_custom_count += 1

    if custom_reqs:
        spec_compliance_pct = round(met_custom_count / len(custom_reqs) * 100.0, 1)
    else:
        spec_compliance_pct = 100.0

    technical_score = round(cert_compliance_pct * 0.5 + spec_compliance_pct * 0.5, 2)

    return TechnicalEvaluation(
        certifications_met=met_certs,
        missing_certifications=missing_certs,
        cert_compliance_pct=cert_compliance_pct,
        spec_compliance_pct=spec_compliance_pct,
        technical_score=technical_score,
        non_conformance_notes=non_conformance,
    )


def evaluate_delivery(rfq: RFQDocument, quote: SupplierQuote) -> DeliveryEvaluation:
    """
    Evaluate lead time, delivery schedule feasibility, and Incoterms compliance.
    """
    quoted_lt = quote.lead_time_days
    target_lt = rfq.target_lead_time_days
    variance_days = quoted_lt - target_lt

    if variance_days <= 0:
        # Met or beat lead time
        lead_time_score = min(110.0, 100.0 + abs(variance_days) * 1.0)
        lt_comment = f"Quoted lead time ({quoted_lt} days) meets target ({target_lt} days)."
    else:
        # Delays penalised
        lead_time_score = max(0.0, 100.0 - variance_days * 3.0)
        lt_comment = f"Quoted lead time ({quoted_lt} days) exceeds target by {variance_days} days."

    incoterms_match = quote.incoterms.strip().upper() == rfq.required_incoterms.strip().upper()
    inco_score = 100.0 if incoterms_match else 70.0

    delivery_score = round(lead_time_score * 0.75 + inco_score * 0.25, 2)

    return DeliveryEvaluation(
        quoted_lead_time_days=quoted_lt,
        lead_time_variance_days=variance_days,
        lead_time_score=round(lead_time_score, 2),
        incoterms_match=incoterms_match,
        delivery_score=min(100.0, delivery_score),
        delivery_comment=lt_comment,
    )


# ---------------------------------------------------------------------------
# Section 6 — Public Analysis Entry Points
# ---------------------------------------------------------------------------

def analyze_single_quote(rfq: RFQDocument, quote: SupplierQuote) -> SingleQuoteAnalysis:
    """
    Perform a full analysis of a single supplier quote against an RFQ.
    """
    completeness = check_quote_completeness(rfq, quote)
    commercial = evaluate_commercial(rfq, quote)
    technical = evaluate_technical(rfq, quote)
    delivery = evaluate_delivery(rfq, quote)

    # Compute overall score
    overall_score = round(
        commercial.commercial_score * COMMERCIAL_WEIGHT
        + technical.technical_score * TECHNICAL_WEIGHT
        + delivery.delivery_score * DELIVERY_WEIGHT,
        2,
    )

    # Recommendation determination
    missing_mandatory = len(completeness.missing_mandatory_fields) > 0
    missing_certs = len(technical.missing_certifications) > 0

    flags = {
        "missing_mandatory_fields": missing_mandatory,
        "missing_certifications": missing_certs,
        "price_exceeds_target": commercial.price_variance_pct > 0,
        "lead_time_exceeds_target": delivery.lead_time_variance_days > 0,
        "moq_exceeds_requirement": not commercial.moq_compliance,
        "ambiguities_present": len(completeness.ambiguities_detected) > 0,
    }

    if missing_mandatory or overall_score < 40.0:
        tier = "Rejected"
        reason = f"Quote rejected due to missing mandatory fields ({completeness.missing_mandatory_fields}) or critically low overall score ({overall_score})."
    elif missing_certs or len(technical.non_conformance_notes) > 0 or overall_score < 60.0:
        tier = "Non-Compliant"
        reason = f"Quote is non-compliant with technical/certification requirements or has low score ({overall_score})."
    elif flags["ambiguities_present"] or commercial.price_variance_pct > 15.0 or overall_score < 75.0:
        tier = "Conditionally Qualified"
        variances: list[str] = []
        if flags["price_exceeds_target"]:
            variances.append(f"price {commercial.price_variance_pct:+.2f}% vs target")
        if flags["lead_time_exceeds_target"]:
            variances.append(
                f"lead time {delivery.lead_time_variance_days:+d} days vs target"
            )
        if flags["ambiguities_present"]:
            variances.append("quote ambiguities need clarification")
        detail = f" Disclosed variances: {'; '.join(variances)}." if variances else ""
        reason = (
            f"Quote conditionally qualified ({overall_score}/100). "
            "Requires clarification or commercial negotiation."
            f"{detail}"
        )
    else:
        tier = "Qualified"
        # Do not describe a quote as fully compliant when a target was missed.
        # The flags are the source of truth, so the reason reports them too.
        variances = []
        if flags["price_exceeds_target"]:
            variances.append(f"price {commercial.price_variance_pct:+.2f}% vs target")
        if flags["lead_time_exceeds_target"]:
            variances.append(
                f"lead time {delivery.lead_time_variance_days:+d} days vs target"
            )
        if variances:
            reason = (
                f"Quote qualified ({overall_score}/100): mandatory requirements "
                f"met; disclosed variances: {'; '.join(variances)}."
            )
        else:
            reason = (
                f"Quote fully qualified ({overall_score}/100) with no price or "
                "lead-time variance."
            )

    return SingleQuoteAnalysis(
        supplier_id=quote.supplier_id,
        supplier_name=quote.supplier_name,
        quote_id=quote.quote_id,
        completeness=completeness,
        commercial_eval=commercial,
        technical_eval=technical,
        delivery_eval=delivery,
        overall_score=overall_score,
        recommendation_tier=tier,
        recommendation_reason=reason,
        flags=flags,
    )


def analyze_and_compare_rfq(rfq: RFQDocument, quotes: list[SupplierQuote]) -> RFQComparisonReport:
    """
    Analyze all supplier quotes submitted for an RFQ, rank them, and produce a comparison matrix.
    """
    evaluations = [analyze_single_quote(rfq, q) for q in quotes]

    # Rank descending by overall score
    evaluations.sort(key=lambda e: (e.overall_score, -len(e.completeness.missing_mandatory_fields)), reverse=True)

    rankings: list[dict[str, Any]] = []
    for rank, ev in enumerate(evaluations, start=1):
        rankings.append({
            "rank": rank,
            "supplier_id": ev.supplier_id,
            "supplier_name": ev.supplier_name,
            "quote_id": ev.quote_id,
            "overall_score": ev.overall_score,
            "recommendation_tier": ev.recommendation_tier,
            "unit_price": ev.commercial_eval.unit_price,
            "price_variance_pct": ev.commercial_eval.price_variance_pct,
            "lead_time_days": ev.delivery_eval.quoted_lead_time_days,
        })

    # Best performers in sub-categories
    valid_comm_evals = [e for e in evaluations if e.commercial_eval.unit_price > 0 and e.recommendation_tier != "Rejected"]
    best_commercial = min(valid_comm_evals, key=lambda e: e.commercial_eval.unit_price).supplier_name if valid_comm_evals else (evaluations[0].supplier_name if evaluations else "N/A")
    best_technical = max(evaluations, key=lambda e: e.technical_eval.technical_score).supplier_name if evaluations else "N/A"
    best_overall = evaluations[0].supplier_name if evaluations else "N/A"

    # Build Comparison Matrix
    comparison_matrix: dict[str, dict[str, Any]] = {
        "unit_price": {},
        "total_cost": {},
        "price_variance_pct": {},
        "lead_time_days": {},
        "commercial_score": {},
        "technical_score": {},
        "delivery_score": {},
        "overall_score": {},
        "recommendation_tier": {},
    }

    for ev in evaluations:
        sid = ev.supplier_id
        comparison_matrix["unit_price"][sid] = ev.commercial_eval.unit_price
        comparison_matrix["total_cost"][sid] = ev.commercial_eval.total_cost
        comparison_matrix["price_variance_pct"][sid] = ev.commercial_eval.price_variance_pct
        comparison_matrix["lead_time_days"][sid] = ev.delivery_eval.quoted_lead_time_days
        comparison_matrix["commercial_score"][sid] = ev.commercial_eval.commercial_score
        comparison_matrix["technical_score"][sid] = ev.technical_eval.technical_score
        comparison_matrix["delivery_score"][sid] = ev.delivery_eval.delivery_score
        comparison_matrix["overall_score"][sid] = ev.overall_score
        comparison_matrix["recommendation_tier"][sid] = ev.recommendation_tier

    return RFQComparisonReport(
        rfq_id=rfq.rfq_id,
        rfq_title=rfq.title,
        total_quotes_analyzed=len(quotes),
        evaluations=evaluations,
        rankings=rankings,
        best_commercial_supplier=best_commercial,
        best_technical_supplier=best_technical,
        best_overall_supplier=best_overall,
        comparison_matrix=comparison_matrix,
    )
