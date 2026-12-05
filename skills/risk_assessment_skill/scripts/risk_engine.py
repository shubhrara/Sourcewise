"""
risk_engine.py

Deterministic risk evaluation engine for the risk_assessment_skill.
Evaluates 10 distinct procurement and supplier risk dimensions:
  1. Financial Risk
  2. Operational Risk
  3. Geographic Risk
  4. Geopolitical Risk
  5. Supplier Dependency Risk
  6. ESG Risk
  7. Compliance Risk
  8. Cybersecurity Risk
  9. Business Continuity Risk
 10. Natural Disaster Exposure

Input contract
--------------
The preferred input is one 0-10 score per dimension, exactly as suppliers
report them (``financial_risk``, ``operational_risk``, ``geographic_risk``,
``political_risk``, ``supply_chain_risk``, ``esg_risk``, ``compliance_risk``,
``cybersecurity_risk``, ``business_continuity_risk`` and
``natural_disaster_risk``). Each score is converted to the engine's 0-100
scale by multiplying by ten.

When a dimension score is absent, the engine may *infer* that one dimension
from documented raw signals (a credit rating, an on-time-delivery percentage,
a certification flag, and so on). Inference is never allowed to fall back to a
default: a missing credit rating, country or operating history stays missing.
Every dimension records whether its value was supplied or inferred and which
inputs were used.

The published dimension weights sum to 1.0. An overall score built from a
partial vector would silently change those weights, so a supplier without a
value for every dimension is rejected with ``InsufficientRiskDataError``
naming the missing dimensions and the inputs that would satisfy each one.

Design principles:
  - Pure Python only. No LLM calls. No API calls. No file I/O.
  - Every function is modular, documented, and independently testable.
  - Uses dataclasses for clean, type-safe structured inputs and outputs.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Literal


# ---------------------------------------------------------------------------
# Section 1 — Dimension Weights & Risk Thresholds
# ---------------------------------------------------------------------------

# Published weights. These are the business rules and must not be adjusted to
# fit a dataset or a desired winner.
DEFAULT_RISK_WEIGHTS: dict[str, float] = {
    "financial_risk": 0.15,
    "operational_risk": 0.15,
    "geographic_risk": 0.10,
    "geopolitical_risk": 0.10,
    "supplier_dependency": 0.10,
    "esg_risk": 0.05,
    "compliance_risk": 0.15,
    "cybersecurity_risk": 0.05,
    "business_continuity_risk": 0.10,
    "natural_disaster_exposure": 0.05,
}

assert abs(sum(DEFAULT_RISK_WEIGHTS.values()) - 1.0) < 1e-6, "Risk weights must sum to 1.0"


# Engine dimension -> RiskInput attribute holding the supplier's 0-10 score.
# The names follow the supplier-facing vocabulary, which differs slightly from
# the engine's internal dimension names (political -> geopolitical,
# supply_chain -> supplier dependency, natural_disaster -> exposure).
SUPPLIED_DIMENSION_FIELDS: dict[str, str] = {
    "financial_risk": "financial_risk",
    "operational_risk": "operational_risk",
    "geographic_risk": "geographic_risk",
    "geopolitical_risk": "political_risk",
    "supplier_dependency": "supply_chain_risk",
    "esg_risk": "esg_risk",
    "compliance_risk": "compliance_risk",
    "cybersecurity_risk": "cybersecurity_risk",
    "business_continuity_risk": "business_continuity_risk",
    "natural_disaster_exposure": "natural_disaster_risk",
}

# What a caller must supply (or infer from) to satisfy each dimension. Used in
# the validation message so a client can fix the payload without reading code.
DIMENSION_REQUIREMENTS: dict[str, list[str]] = {
    "financial_risk": [
        "financial_risk (0-10)",
        "or credit_rating (recognised rating, not NR) and years_in_business",
    ],
    "operational_risk": [
        "operational_risk (0-10)",
        "or on_time_delivery_pct and defect_rate_pct",
    ],
    "geographic_risk": ["geographic_risk (0-10)", "or geographic_risk_score (0-10)"],
    "geopolitical_risk": ["political_risk (0-10)", "or geopolitical_index (0-10)"],
    "supplier_dependency": ["supply_chain_risk (0-10)", "or single_source"],
    "esg_risk": ["esg_risk (0-10)", "or esg_score (0-100)"],
    "compliance_risk": [
        "compliance_risk (0-10)",
        "or regulatory_violations_3y",
    ],
    "cybersecurity_risk": [
        "cybersecurity_risk (0-10)",
        "or has_cyber_cert",
    ],
    "business_continuity_risk": [
        "business_continuity_risk (0-10)",
        "or has_bcp_plan / business_continuity_status",
    ],
    "natural_disaster_exposure": [
        "natural_disaster_risk (0-10)",
        "or natural_disaster_exposure_score (0-10)",
    ],
}

SCALE_NOTE = (
    "Supplier dimension scores are supplied on a 0-10 scale and converted to "
    "the engine's 0-100 scale by multiplying by 10."
)


class InvalidRiskInputError(ValueError):
    """A supplied value is malformed or outside its documented range."""


class InsufficientRiskDataError(ValueError):
    """Not enough information exists to calculate the published composite.

    The engine refuses to substitute defaults for missing dimensions because a
    partial vector cannot be combined with weights that sum to 1.0 without
    changing their meaning.
    """

    def __init__(
        self,
        supplier_id: str,
        supplier_name: str,
        missing_dimensions: dict[str, list[str]],
    ) -> None:
        self.supplier_id = supplier_id
        self.supplier_name = supplier_name
        self.missing_dimensions = list(missing_dimensions)
        self.missing_inputs = missing_dimensions
        name = supplier_name or supplier_id or "the supplier"
        details = "; ".join(
            f"{dimension} (supply {', '.join(requirements)})"
            for dimension, requirements in missing_dimensions.items()
        )
        super().__init__(
            f"Risk assessment for {name} cannot be calculated: no supplied or "
            f"inferable value for {len(self.missing_dimensions)} of 10 risk "
            f"dimensions. No defaults were substituted. Missing: {details}."
        )


# ---------------------------------------------------------------------------
# Section 2 — Input and Output Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class RiskInput:
    """
    Structured supplier and procurement signals for 10-dimension risk evaluation.

    The ten ``*_risk`` / ``political_risk`` / ``supply_chain_risk`` fields are
    the supplier's own 0-10 scores and take precedence. The raw signal fields
    are used only to infer a dimension whose score was not supplied. Every
    raw signal is optional: an absent field stays absent rather than becoming
    a default.
    """

    supplier_id: str
    supplier_name: str
    country: str | None = None

    # Supplier-provided dimension scores (0 safe/strong -> 10 extreme/weak).
    financial_risk: float | None = None
    operational_risk: float | None = None
    geographic_risk: float | None = None
    political_risk: float | None = None
    supply_chain_risk: float | None = None
    esg_risk: float | None = None
    compliance_risk: float | None = None
    cybersecurity_risk: float | None = None
    business_continuity_risk: float | None = None
    natural_disaster_risk: float | None = None

    # Raw signals used only for inference when a dimension score is absent.
    credit_rating: str | None = None
    years_in_business: int | None = None
    annual_revenue_usd: float | None = None
    on_time_delivery_pct: float | None = None
    defect_rate_pct: float | None = None
    capacity_utilisation_pct: float | None = None
    single_source: bool | None = None
    geographic_risk_score: float | None = None    # 0 (safe) to 10 (extreme)
    geopolitical_index: float | None = None       # 0 (stable) to 10 (unstable)
    esg_score: float | None = None                # 0 (poor) to 100 (excellent)
    regulatory_violations_3y: int | None = None
    certifications: list[str] | None = None
    has_cyber_cert: bool | None = None            # ISO 27001 / SOC 2
    has_bcp_plan: bool | None = None              # Business Continuity Plan
    business_continuity_status: str | None = None # Tested / Basic / None
    natural_disaster_exposure_score: float | None = None  # 0 (low) to 10 (high)
    raw_signals: dict[str, Any] = field(default_factory=dict)


@dataclass
class DimensionRiskDetail:
    """
    Risk metrics for a single risk dimension.
    """
    dimension: str
    risk_score: float                # 0 (no risk) to 100 (extreme risk)
    likelihood: int                  # 1 (Rare) to 5 (Almost Certain)
    impact: int                      # 1 (Negligible) to 5 (Catastrophic)
    risk_matrix_score: int           # likelihood * impact (1 to 25)
    severity: Literal["Low", "Medium", "High", "Critical"]
    mitigation_priority: Literal["Low", "Medium", "High", "Critical", "Urgent"]
    primary_driver: str
    recommended_mitigation: str
    score_source: Literal["supplier_provided", "inferred"] = "inferred"
    inputs_used: list[str] = field(default_factory=list)
    imputed_inputs: list[str] = field(default_factory=list)


@dataclass
class SupplierRiskAssessment:
    """
    Complete 10-dimension risk evaluation report for a supplier.
    """
    supplier_id: str
    supplier_name: str
    dimension_risks: dict[str, DimensionRiskDetail]
    overall_risk_score: float        # 0 to 100
    overall_risk_rating: Literal["Low", "Medium", "High", "Critical"]
    max_severity: str
    top_risk_factors: list[str]
    key_mitigations: list[str]
    supplied_dimensions: list[str] = field(default_factory=list)
    inferred_dimensions: list[str] = field(default_factory=list)
    imputed_inputs: list[str] = field(default_factory=list)
    weights: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_RISK_WEIGHTS))
    scale_note: str = SCALE_NOTE

    def to_dict(self) -> dict[str, Any]:
        """
        Convert assessment to dictionary for backward compatibility.
        """
        return {
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier_name,
            "overall_risk_score": self.overall_risk_score,
            "overall_risk_rating": self.overall_risk_rating,
            "max_severity": self.max_severity,
            "top_risk_factors": self.top_risk_factors,
            "key_mitigations": self.key_mitigations,
            "supplied_dimensions": self.supplied_dimensions,
            "inferred_dimensions": self.inferred_dimensions,
            "imputed_inputs": self.imputed_inputs,
            "dimension_weights": self.weights,
            "scale_note": self.scale_note,
            "dimension_risks": {
                k: {
                    "risk_score": v.risk_score,
                    "likelihood": v.likelihood,
                    "impact": v.impact,
                    "risk_matrix_score": v.risk_matrix_score,
                    "severity": v.severity,
                    "mitigation_priority": v.mitigation_priority,
                    "primary_driver": v.primary_driver,
                    "recommended_mitigation": v.recommended_mitigation,
                    "score_source": v.score_source,
                    "inputs_used": v.inputs_used,
                    "imputed_inputs": v.imputed_inputs,
                }
                for k, v in self.dimension_risks.items()
            },
        }


@dataclass
class RiskComparisonReport:
    """
    Comparison and ranking report across multiple supplier risk assessments.
    """
    assessments: list[SupplierRiskAssessment]  # Sorted from lowest risk to highest risk
    rankings: list[dict[str, Any]]
    highest_risk_supplier: str
    lowest_risk_supplier: str
    risk_heat_map: dict[str, dict[str, float]]  # Dimension -> SupplierID -> Score

    def to_dict(self) -> dict[str, Any]:
        """
        Convert report to dictionary for backward compatibility.
        """
        return {
            "assessments": [a.to_dict() for a in self.assessments],
            "rankings": self.rankings,
            "highest_risk_supplier": self.highest_risk_supplier,
            "lowest_risk_supplier": self.lowest_risk_supplier,
            "risk_heat_map": self.risk_heat_map,
        }


# ---------------------------------------------------------------------------
# Section 3 — Likelihood, Impact, & Matrix Helper Functions
# ---------------------------------------------------------------------------

def calculate_likelihood_and_impact(risk_score: float) -> tuple[int, int, int]:
    """
    Convert a 0-100 risk score into Likelihood (1-5), Impact (1-5), and Matrix Score (1-25).
    """
    # Likelihood mapping based on risk score
    if risk_score < 20.0:
        likelihood = 1  # Rare
    elif risk_score < 40.0:
        likelihood = 2  # Unlikely
    elif risk_score < 60.0:
        likelihood = 3  # Possible
    elif risk_score < 80.0:
        likelihood = 4  # Likely
    else:
        likelihood = 5  # Almost Certain

    # Impact mapping based on risk score
    if risk_score < 25.0:
        impact = 1      # Negligible
    elif risk_score < 50.0:
        impact = 2      # Minor
    elif risk_score < 70.0:
        impact = 3      # Moderate
    elif risk_score < 85.0:
        impact = 4      # Major
    else:
        impact = 5      # Catastrophic

    matrix_score = likelihood * impact
    return likelihood, impact, matrix_score


def matrix_score_to_severity(matrix_score: int) -> Literal["Low", "Medium", "High", "Critical"]:
    """
    Map a 5x5 matrix score (1 to 25) to a severity label.
    """
    if matrix_score <= 4:
        return "Low"
    elif matrix_score <= 9:
        return "Medium"
    elif matrix_score <= 15:
        return "High"
    else:
        return "Critical"


def matrix_score_to_priority(matrix_score: int) -> Literal["Low", "Medium", "High", "Critical", "Urgent"]:
    """
    Map a 5x5 matrix score to a mitigation priority.
    """
    if matrix_score <= 4:
        return "Low"
    elif matrix_score <= 9:
        return "Medium"
    elif matrix_score <= 15:
        return "High"
    elif matrix_score <= 20:
        return "Critical"
    else:
        return "Urgent"


def _detail(
    *,
    dimension: str,
    risk_score: float,
    driver: str,
    mitigation: str,
    score_source: Literal["supplier_provided", "inferred"],
    inputs_used: list[str],
    imputed_inputs: list[str] | None = None,
) -> DimensionRiskDetail:
    """Build a dimension detail with consistent matrix and provenance fields."""
    risk_score = round(max(0.0, min(100.0, risk_score)), 1)
    lk, imp, matrix = calculate_likelihood_and_impact(risk_score)
    return DimensionRiskDetail(
        dimension=dimension,
        risk_score=risk_score,
        likelihood=lk,
        impact=imp,
        risk_matrix_score=matrix,
        severity=matrix_score_to_severity(matrix),
        mitigation_priority=matrix_score_to_priority(matrix),
        primary_driver=driver,
        recommended_mitigation=mitigation,
        score_source=score_source,
        inputs_used=inputs_used,
        imputed_inputs=imputed_inputs or [],
    )


# ---------------------------------------------------------------------------
# Section 4 — Individual Risk Dimension Evaluators (10 Dimensions)
# ---------------------------------------------------------------------------
# Each evaluator returns None when the signals required for an honest
# inference are absent. It never substitutes a default.

def eval_financial_risk(inp: RiskInput) -> DimensionRiskDetail | None:
    if inp.credit_rating is None or inp.years_in_business is None:
        return None

    raw = inp.credit_rating.strip().upper()
    # Normalise rating modifiers: AA-, A+, BBB+ describe the same band.
    credit = raw.replace("+", "").replace("-", "")
    if credit in ("AAA", "AA", "A"):
        base_risk = 10.0
    elif credit in ("BBB", "BB"):
        base_risk = 35.0
    elif credit in ("B", "CCC", "CC", "C"):
        base_risk = 65.0
    elif credit == "D":
        base_risk = 85.0
    else:
        # "NR" and unknown labels are not a rating. Inferring 85/100 from an
        # absent rating was the original D9 fabrication.
        return None

    # Longevity adjustment
    if inp.years_in_business < 3:
        base_risk += 15.0
    elif inp.years_in_business < 7:
        base_risk += 5.0

    return _detail(
        dimension="financial_risk",
        risk_score=base_risk,
        driver=(
            f"Credit rating '{raw}' and {inp.years_in_business} years of "
            f"operating history."
        ),
        mitigation=(
            "Require quarterly financial audits, shorter payment terms, or a "
            "parental guarantee."
        ),
        score_source="inferred",
        inputs_used=["credit_rating", "years_in_business"],
    )


def eval_operational_risk(inp: RiskInput) -> DimensionRiskDetail | None:
    if inp.on_time_delivery_pct is None or inp.defect_rate_pct is None:
        return None

    otd_penalty = max(0.0, (95.0 - inp.on_time_delivery_pct) * 2.0)
    defect_penalty = min(50.0, inp.defect_rate_pct * 15.0)
    if inp.capacity_utilisation_pct is None:
        util_penalty = 0.0
        imputed = [
            "capacity_utilisation_pct not supplied; the >90% utilisation "
            "penalty was not applied."
        ]
    else:
        util_penalty = 20.0 if inp.capacity_utilisation_pct > 90.0 else 0.0
        imputed = []

    return _detail(
        dimension="operational_risk",
        risk_score=otd_penalty + defect_penalty + util_penalty,
        driver=(
            f"OTD: {inp.on_time_delivery_pct}%, defect rate: "
            f"{inp.defect_rate_pct}%, utilisation: "
            f"{inp.capacity_utilisation_pct if inp.capacity_utilisation_pct is not None else 'not supplied'}."
        ),
        mitigation=(
            "Implement incoming quality inspections, SLA penalties, and capacity "
            "reservation agreements."
        ),
        score_source="inferred",
        inputs_used=[
            "on_time_delivery_pct",
            "defect_rate_pct",
            *(["capacity_utilisation_pct"] if inp.capacity_utilisation_pct is not None else []),
        ],
        imputed_inputs=imputed,
    )


def eval_geographic_risk(inp: RiskInput) -> DimensionRiskDetail | None:
    if inp.geographic_risk_score is None:
        return None
    country = inp.country or "not supplied"
    return _detail(
        dimension="geographic_risk",
        risk_score=inp.geographic_risk_score * 10.0,
        driver=(
            f"Facility location '{country}' with a geographic risk score of "
            f"{inp.geographic_risk_score}/10."
        ),
        mitigation="Establish regional safety buffer stock and regional dual-sourcing.",
        score_source="inferred",
        inputs_used=["geographic_risk_score", *(["country"] if inp.country else [])],
    )


def eval_geopolitical_risk(inp: RiskInput) -> DimensionRiskDetail | None:
    if inp.geopolitical_index is None:
        return None
    return _detail(
        dimension="geopolitical_risk",
        risk_score=inp.geopolitical_index * 10.0,
        driver=(
            f"Geopolitical instability index of {inp.geopolitical_index}/10 in "
            "the operating region."
        ),
        mitigation=(
            "Monitor trade sanctions and tariffs, secure export licences, and "
            "identify alternate supply nodes."
        ),
        score_source="inferred",
        inputs_used=["geopolitical_index"],
    )


def eval_supplier_dependency(inp: RiskInput) -> DimensionRiskDetail | None:
    if inp.single_source is None:
        return None
    return _detail(
        dimension="supplier_dependency",
        risk_score=85.0 if inp.single_source else 25.0,
        driver=(
            "Sole / single source dependency."
            if inp.single_source
            else "Multiple approved suppliers available."
        ),
        mitigation=(
            "Qualify a secondary supplier and negotiate non-exclusive tooling access."
            if inp.single_source
            else "Maintain secondary supplier allocations."
        ),
        score_source="inferred",
        inputs_used=["single_source"],
    )


def eval_esg_risk(inp: RiskInput) -> DimensionRiskDetail | None:
    if inp.esg_score is None:
        return None
    return _detail(
        dimension="esg_risk",
        risk_score=100.0 - inp.esg_score,
        driver=f"Supplier ESG evaluation score of {inp.esg_score}/100.",
        mitigation=(
            "Mandate supplier code of conduct adherence and an EcoVadis / SA8000 audit."
        ),
        score_source="inferred",
        inputs_used=["esg_score"],
    )


def eval_compliance_risk(inp: RiskInput) -> DimensionRiskDetail | None:
    if inp.regulatory_violations_3y is None:
        return None
    violations = inp.regulatory_violations_3y
    if violations == 0:
        risk_score = 10.0
    elif violations == 1:
        risk_score = 45.0
    elif violations == 2:
        risk_score = 75.0
    else:
        risk_score = 95.0

    return _detail(
        dimension="compliance_risk",
        risk_score=risk_score,
        driver=f"{violations} regulatory violation(s) recorded in the past 3 years.",
        mitigation=(
            "Conduct a mandatory legal and regulatory compliance audit before award."
        ),
        score_source="inferred",
        inputs_used=["regulatory_violations_3y"],
    )


def eval_cybersecurity_risk(inp: RiskInput) -> DimensionRiskDetail | None:
    if inp.has_cyber_cert is None:
        return None
    return _detail(
        dimension="cybersecurity_risk",
        risk_score=20.0 if inp.has_cyber_cert else 75.0,
        driver=(
            "ISO 27001 / SOC 2 cybersecurity certification present."
            if inp.has_cyber_cert
            else "No verified cybersecurity accreditation."
        ),
        mitigation=(
            "Maintain annual audit verification."
            if inp.has_cyber_cert
            else "Require a third-party security risk assessment and data protection agreement."
        ),
        score_source="inferred",
        inputs_used=["has_cyber_cert"],
    )


_BCP_TRUE_STATUSES = {"tested", "certified", "documented", "audited"}
_BCP_FALSE_STATUSES = {"basic", "none", "not documented", "absent"}


def eval_business_continuity_risk(inp: RiskInput) -> DimensionRiskDetail | None:
    has_plan = inp.has_bcp_plan
    used = ["has_bcp_plan"]
    if has_plan is None and inp.business_continuity_status is not None:
        status = inp.business_continuity_status.strip().lower()
        if status in _BCP_TRUE_STATUSES:
            has_plan = True
        elif status in _BCP_FALSE_STATUSES:
            has_plan = False
        used = ["business_continuity_status"]
    if has_plan is None:
        return None

    return _detail(
        dimension="business_continuity_risk",
        risk_score=25.0 if has_plan else 80.0,
        driver=(
            "Documented and tested Business Continuity Plan (BCP) available."
            if has_plan
            else "No formal Business Continuity Plan (BCP)."
        ),
        mitigation=(
            "Review annual BCP simulation results."
            if has_plan
            else "Require the supplier to develop and audit a continuity and disaster recovery plan."
        ),
        score_source="inferred",
        inputs_used=used,
    )


def eval_natural_disaster_exposure(inp: RiskInput) -> DimensionRiskDetail | None:
    if inp.natural_disaster_exposure_score is None:
        return None
    return _detail(
        dimension="natural_disaster_exposure",
        risk_score=inp.natural_disaster_exposure_score * 10.0,
        driver=(
            f"Facility located in a region with a disaster exposure rating of "
            f"{inp.natural_disaster_exposure_score}/10."
        ),
        mitigation=(
            "Verify structural seismic/flood fortification and require business "
            "interruption insurance."
        ),
        score_source="inferred",
        inputs_used=["natural_disaster_exposure_score"],
    )


_DIMENSION_EVALUATORS = {
    "financial_risk": eval_financial_risk,
    "operational_risk": eval_operational_risk,
    "geographic_risk": eval_geographic_risk,
    "geopolitical_risk": eval_geopolitical_risk,
    "supplier_dependency": eval_supplier_dependency,
    "esg_risk": eval_esg_risk,
    "compliance_risk": eval_compliance_risk,
    "cybersecurity_risk": eval_cybersecurity_risk,
    "business_continuity_risk": eval_business_continuity_risk,
    "natural_disaster_exposure": eval_natural_disaster_exposure,
}

_DIMENSION_LABELS = {
    "financial_risk": "financial risk",
    "operational_risk": "operational risk",
    "geographic_risk": "geographic risk",
    "geopolitical_risk": "political / geopolitical risk",
    "supplier_dependency": "supply-chain dependency risk",
    "esg_risk": "ESG risk",
    "compliance_risk": "compliance risk",
    "cybersecurity_risk": "cybersecurity risk",
    "business_continuity_risk": "business continuity risk",
    "natural_disaster_exposure": "natural disaster exposure",
}

_DIMENSION_MITIGATIONS = {
    "financial_risk": "Require quarterly financial audits, shorter payment terms, or a parental guarantee.",
    "operational_risk": "Implement incoming quality inspections, SLA penalties, and capacity reservation agreements.",
    "geographic_risk": "Establish regional safety buffer stock and regional dual-sourcing.",
    "geopolitical_risk": "Monitor trade sanctions and tariffs, secure export licences, and identify alternate supply nodes.",
    "supplier_dependency": "Qualify a secondary supplier and negotiate non-exclusive tooling access.",
    "esg_risk": "Mandate supplier code of conduct adherence and an EcoVadis / SA8000 audit.",
    "compliance_risk": "Conduct a mandatory legal and regulatory compliance audit before award.",
    "cybersecurity_risk": "Require a third-party security risk assessment and data protection agreement.",
    "business_continuity_risk": "Require the supplier to develop and audit a continuity and disaster recovery plan.",
    "natural_disaster_exposure": "Verify structural seismic/flood fortification and require business interruption insurance.",
}


def _supplied_dimension_detail(
    dimension: str, supplier_score: float
) -> DimensionRiskDetail:
    """Convert a supplier's 0-10 score into the engine's 0-100 detail."""
    risk_score = supplier_score * 10.0
    return _detail(
        dimension=dimension,
        risk_score=risk_score,
        driver=(
            f"Supplier-reported {_DIMENSION_LABELS[dimension]} of "
            f"{supplier_score}/10 (converted to {round(risk_score, 1)}/100)."
        ),
        mitigation=_DIMENSION_MITIGATIONS[dimension],
        score_source="supplier_provided",
        inputs_used=[SUPPLIED_DIMENSION_FIELDS[dimension]],
    )


# ---------------------------------------------------------------------------
# Section 5 — Validation Helpers
# ---------------------------------------------------------------------------

def _validate_supplied_score(name: str, value: Any) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidRiskInputError(
            f"'{name}' must be a number on the 0-10 scale; received {value!r}."
        )
    if not math.isfinite(float(value)):
        raise InvalidRiskInputError(f"'{name}' must be a finite number; received {value!r}.")
    if value < 0.0 or value > 10.0:
        raise InvalidRiskInputError(
            f"'{name}' must be between 0 and 10 on the supplier scale; received {value}."
        )


def _validate_input(inp: RiskInput) -> None:
    for dimension, attr in SUPPLIED_DIMENSION_FIELDS.items():
        value = getattr(inp, attr)
        if value is not None:
            _validate_supplied_score(attr, value)

    if inp.years_in_business is not None and (
        isinstance(inp.years_in_business, bool)
        or not isinstance(inp.years_in_business, (int, float))
        or inp.years_in_business < 0
    ):
        raise InvalidRiskInputError(
            f"'years_in_business' must be a non-negative number; received "
            f"{inp.years_in_business!r}."
        )
    for name in ("on_time_delivery_pct", "defect_rate_pct", "capacity_utilisation_pct"):
        value = getattr(inp, name)
        if value is not None and (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(float(value))
            or value < 0
            or value > 100
        ):
            raise InvalidRiskInputError(
                f"'{name}' must be a percentage between 0 and 100; received {value!r}."
            )
    if inp.regulatory_violations_3y is not None and (
        isinstance(inp.regulatory_violations_3y, bool)
        or not isinstance(inp.regulatory_violations_3y, int)
        or inp.regulatory_violations_3y < 0
    ):
        raise InvalidRiskInputError(
            "'regulatory_violations_3y' must be a non-negative integer; received "
            f"{inp.regulatory_violations_3y!r}."
        )


def _resolve_weights(custom_weights: dict[str, float] | None) -> dict[str, float]:
    """Return a complete, validated weight vector.

    A partial weight map used to be filled with an invented 0.10 per missing
    dimension, which silently changed the published model. Requiring every
    dimension keeps the published weights intact.
    """
    if custom_weights is None:
        return dict(DEFAULT_RISK_WEIGHTS)
    missing = [d for d in DEFAULT_RISK_WEIGHTS if d not in custom_weights]
    unknown = [d for d in custom_weights if d not in DEFAULT_RISK_WEIGHTS]
    if missing or unknown:
        raise InvalidRiskInputError(
            "custom_weights must cover exactly the ten risk dimensions; missing "
            f"{missing or 'none'}, unknown {unknown or 'none'}."
        )
    for dimension, weight in custom_weights.items():
        if isinstance(weight, bool) or not isinstance(weight, (int, float)) or weight < 0:
            raise InvalidRiskInputError(
                f"custom_weights['{dimension}'] must be a non-negative number."
            )
    if abs(sum(custom_weights.values()) - 1.0) >= 1e-6:
        raise InvalidRiskInputError(
            f"custom_weights must sum to 1.0; received {sum(custom_weights.values()):.6f}."
        )
    return dict(custom_weights)


# ---------------------------------------------------------------------------
# Section 6 — Public Assessment & Comparison Entry Points
# ---------------------------------------------------------------------------

def assess_supplier_risk(
    inp: RiskInput,
    custom_weights: dict[str, float] | None = None,
) -> SupplierRiskAssessment:
    """
    Perform a complete 10-dimension risk evaluation for a supplier.

    Raises:
        InvalidRiskInputError: a supplied value is malformed or out of range.
        InsufficientRiskDataError: a dimension has neither a supplied score nor
            the raw signals needed to infer it honestly.
    """
    _validate_input(inp)
    weights = _resolve_weights(custom_weights)

    dimension_risks: dict[str, DimensionRiskDetail] = {}
    missing: dict[str, list[str]] = {}

    for dimension in DEFAULT_RISK_WEIGHTS:
        supplied = getattr(inp, SUPPLIED_DIMENSION_FIELDS[dimension])
        if supplied is not None:
            dimension_risks[dimension] = _supplied_dimension_detail(dimension, float(supplied))
            continue
        detail = _DIMENSION_EVALUATORS[dimension](inp)
        if detail is None:
            missing[dimension] = DIMENSION_REQUIREMENTS[dimension]
        else:
            dimension_risks[dimension] = detail

    if missing:
        raise InsufficientRiskDataError(
            supplier_id=inp.supplier_id,
            supplier_name=inp.supplier_name,
            missing_dimensions=missing,
        )

    overall_score = round(
        sum(dimension_risks[d].risk_score * weights[d] for d in weights), 1
    )

    # Determine overall rating
    if overall_score >= 70.0:
        rating = "Critical"
    elif overall_score >= 50.0:
        rating = "High"
    elif overall_score >= 30.0:
        rating = "Medium"
    else:
        rating = "Low"

    # Find highest severity across dimensions
    severities = [d.severity for d in dimension_risks.values()]
    if "Critical" in severities:
        max_sev = "Critical"
    elif "High" in severities:
        max_sev = "High"
    elif "Medium" in severities:
        max_sev = "Medium"
    else:
        max_sev = "Low"

    # Identify top risk factors & mitigations
    sorted_dims = sorted(dimension_risks.values(), key=lambda d: d.risk_score, reverse=True)
    top_risk_factors = [
        f"{d.dimension.replace('_', ' ').title()} ({d.risk_score}/100): {d.primary_driver}"
        for d in sorted_dims[:3]
    ]
    key_mitigations = [d.recommended_mitigation for d in sorted_dims[:3]]

    supplied_dimensions = [
        d for d in DEFAULT_RISK_WEIGHTS
        if dimension_risks[d].score_source == "supplier_provided"
    ]
    inferred_dimensions = [
        d for d in DEFAULT_RISK_WEIGHTS
        if dimension_risks[d].score_source == "inferred"
    ]
    imputed_inputs = sorted(
        {
            note
            for d in dimension_risks.values()
            for note in d.imputed_inputs
        }
    )

    return SupplierRiskAssessment(
        supplier_id=inp.supplier_id,
        supplier_name=inp.supplier_name,
        dimension_risks=dimension_risks,
        overall_risk_score=overall_score,
        overall_risk_rating=rating,
        max_severity=max_sev,
        top_risk_factors=top_risk_factors,
        key_mitigations=key_mitigations,
        supplied_dimensions=supplied_dimensions,
        inferred_dimensions=inferred_dimensions,
        imputed_inputs=imputed_inputs,
        weights=weights,
    )


def compare_supplier_risks(
    inputs: list[RiskInput],
    custom_weights: dict[str, float] | None = None,
) -> RiskComparisonReport:
    """
    Assess and compare risk profiles for multiple suppliers, ranking them from lowest to highest risk.
    """
    assessments = [assess_supplier_risk(inp, custom_weights) for inp in inputs]

    # Sort ascending by overall risk score (lowest risk is best)
    assessments.sort(key=lambda a: a.overall_risk_score)

    rankings: list[dict[str, Any]] = []
    for rank, a in enumerate(assessments, start=1):
        rankings.append({
            "rank": rank,
            "supplier_id": a.supplier_id,
            "supplier_name": a.supplier_name,
            "overall_risk_score": a.overall_risk_score,
            "overall_risk_rating": a.overall_risk_rating,
            "max_severity": a.max_severity,
            "supplied_dimensions": a.supplied_dimensions,
            "inferred_dimensions": a.inferred_dimensions,
        })

    lowest_risk = assessments[0].supplier_name if assessments else "N/A"
    highest_risk = assessments[-1].supplier_name if assessments else "N/A"

    # Build risk heat map matrix (Dimension -> Supplier ID -> Risk Score)
    heat_map: dict[str, dict[str, float]] = {}
    if assessments:
        for dim in assessments[0].dimension_risks:
            heat_map[dim] = {}
            for a in assessments:
                heat_map[dim][a.supplier_id] = a.dimension_risks[dim].risk_score

    return RiskComparisonReport(
        assessments=assessments,
        rankings=rankings,
        highest_risk_supplier=highest_risk,
        lowest_risk_supplier=lowest_risk,
        risk_heat_map=heat_map,
    )
