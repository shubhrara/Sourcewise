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

Computes likelihood (1-5), impact (1-5), 5x5 risk matrix scores (1-25),
dimension-level severity, mitigation priorities, and overall composite risk ratings.

Design principles:
  - Pure Python only. No LLM calls. No API calls. No file I/O.
  - Every function is modular, documented, and independently testable.
  - Uses dataclasses for clean, type-safe structured inputs and outputs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


# ---------------------------------------------------------------------------
# Section 1 — Dimension Weights & Risk Thresholds
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Section 2 — Input and Output Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class RiskInput:
    """
    Structured supplier & procurement signals required for 10-dimension risk evaluation.
    """
    supplier_id: str
    supplier_name: str
    country: str = "Unknown"
    credit_rating: str = "NR"
    years_in_business: int = 5
    annual_revenue_usd: float = 10_000_000.0
    on_time_delivery_pct: float = 90.0
    defect_rate_pct: float = 2.0
    capacity_utilisation_pct: float = 75.0
    single_source: bool = False
    geographic_risk_score: float = 3.0    # 0 (safe) to 10 (extreme)
    geopolitical_index: float = 3.0       # 0 (stable) to 10 (unstable)
    esg_score: float = 70.0               # 0 (poor) to 100 (excellent)
    regulatory_violations_3y: int = 0
    has_cyber_cert: bool = False          # ISO 27001 / SOC 2
    has_bcp_plan: bool = False            # Business Continuity Plan
    natural_disaster_exposure_score: float = 3.0  # 0 (low) to 10 (high)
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


# ---------------------------------------------------------------------------
# Section 4 — Individual Risk Dimension Evaluators (10 Dimensions)
# ---------------------------------------------------------------------------

def eval_financial_risk(inp: RiskInput) -> DimensionRiskDetail:
    credit = inp.credit_rating.strip().upper()
    if credit in ("AAA", "AA", "A"):
        base_risk = 10.0
    elif credit in ("BBB", "BB"):
        base_risk = 35.0
    elif credit in ("B", "CCC", "CC", "C"):
        base_risk = 65.0
    else:
        base_risk = 85.0  # D or NR

    # Longevity adjustment
    if inp.years_in_business < 3:
        base_risk += 15.0
    elif inp.years_in_business < 7:
        base_risk += 5.0

    risk_score = round(max(0.0, min(100.0, base_risk)), 1)
    lk, imp, matrix = calculate_likelihood_and_impact(risk_score)

    driver = f"Credit rating '{credit}' and {inp.years_in_business} years operating history."
    mitigation = "Require quarterly financial audits, shorter payment terms, or parental guarantee."

    return DimensionRiskDetail(
        dimension="financial_risk",
        risk_score=risk_score,
        likelihood=lk,
        impact=imp,
        risk_matrix_score=matrix,
        severity=matrix_score_to_severity(matrix),
        mitigation_priority=matrix_score_to_priority(matrix),
        primary_driver=driver,
        recommended_mitigation=mitigation,
    )


def eval_operational_risk(inp: RiskInput) -> DimensionRiskDetail:
    otd_penalty = max(0.0, (95.0 - inp.on_time_delivery_pct) * 2.0)
    defect_penalty = min(50.0, inp.defect_rate_pct * 15.0)
    util_penalty = 20.0 if inp.capacity_utilisation_pct > 90.0 else 0.0

    risk_score = round(max(0.0, min(100.0, otd_penalty + defect_penalty + util_penalty)), 1)
    lk, imp, matrix = calculate_likelihood_and_impact(risk_score)

    driver = f"OTD: {inp.on_time_delivery_pct}%, Defect Rate: {inp.defect_rate_pct}%, Utilisation: {inp.capacity_utilisation_pct}%."
    mitigation = "Implement incoming quality inspections, SLA penalties, and capacity reservation agreements."

    return DimensionRiskDetail(
        dimension="operational_risk",
        risk_score=risk_score,
        likelihood=lk,
        impact=imp,
        risk_matrix_score=matrix,
        severity=matrix_score_to_severity(matrix),
        mitigation_priority=matrix_score_to_priority(matrix),
        primary_driver=driver,
        recommended_mitigation=mitigation,
    )


def eval_geographic_risk(inp: RiskInput) -> DimensionRiskDetail:
    risk_score = round(max(0.0, min(100.0, inp.geographic_risk_score * 10.0)), 1)
    lk, imp, matrix = calculate_likelihood_and_impact(risk_score)

    driver = f"Facility location in {inp.country} with geographic risk score {inp.geographic_risk_score}/10."
    mitigation = "Establish regional safety buffer stock and regional dual-sourcing."

    return DimensionRiskDetail(
        dimension="geographic_risk",
        risk_score=risk_score,
        likelihood=lk,
        impact=imp,
        risk_matrix_score=matrix,
        severity=matrix_score_to_severity(matrix),
        mitigation_priority=matrix_score_to_priority(matrix),
        primary_driver=driver,
        recommended_mitigation=mitigation,
    )


def eval_geopolitical_risk(inp: RiskInput) -> DimensionRiskDetail:
    risk_score = round(max(0.0, min(100.0, inp.geopolitical_index * 10.0)), 1)
    lk, imp, matrix = calculate_likelihood_and_impact(risk_score)

    driver = f"Geopolitical instability index of {inp.geopolitical_index}/10 in operating region."
    mitigation = "Monitor trade sanctions/tariffs, secure export licenses, and identify alternate supply nodes."

    return DimensionRiskDetail(
        dimension="geopolitical_risk",
        risk_score=risk_score,
        likelihood=lk,
        impact=imp,
        risk_matrix_score=matrix,
        severity=matrix_score_to_severity(matrix),
        mitigation_priority=matrix_score_to_priority(matrix),
        primary_driver=driver,
        recommended_mitigation=mitigation,
    )


def eval_supplier_dependency(inp: RiskInput) -> DimensionRiskDetail:
    base_risk = 85.0 if inp.single_source else 25.0
    risk_score = round(base_risk, 1)
    lk, imp, matrix = calculate_likelihood_and_impact(risk_score)

    driver = "Sole / Single source dependency." if inp.single_source else "Multiple approved suppliers available."
    mitigation = "Qualify a secondary supplier and negotiate non-exclusive IP tooling access." if inp.single_source else "Maintain secondary supplier allocations."

    return DimensionRiskDetail(
        dimension="supplier_dependency",
        risk_score=risk_score,
        likelihood=lk,
        impact=imp,
        risk_matrix_score=matrix,
        severity=matrix_score_to_severity(matrix),
        mitigation_priority=matrix_score_to_priority(matrix),
        primary_driver=driver,
        recommended_mitigation=mitigation,
    )


def eval_esg_risk(inp: RiskInput) -> DimensionRiskDetail:
    risk_score = round(max(0.0, min(100.0, 100.0 - inp.esg_score)), 1)
    lk, imp, matrix = calculate_likelihood_and_impact(risk_score)

    driver = f"Supplier ESG evaluation score of {inp.esg_score}/100."
    mitigation = "Mandate supplier code of conduct adherence and EcoVadis / SA8000 audit."

    return DimensionRiskDetail(
        dimension="esg_risk",
        risk_score=risk_score,
        likelihood=lk,
        impact=imp,
        risk_matrix_score=matrix,
        severity=matrix_score_to_severity(matrix),
        mitigation_priority=matrix_score_to_priority(matrix),
        primary_driver=driver,
        recommended_mitigation=mitigation,
    )


def eval_compliance_risk(inp: RiskInput) -> DimensionRiskDetail:
    violations = inp.regulatory_violations_3y
    if violations == 0:
        risk_score = 10.0
    elif violations == 1:
        risk_score = 45.0
    elif violations == 2:
        risk_score = 75.0
    else:
        risk_score = 95.0

    lk, imp, matrix = calculate_likelihood_and_impact(risk_score)

    driver = f"{violations} regulatory violation(s) recorded in past 3 years."
    mitigation = "Conduct mandatory legal & regulatory compliance audit before contract award."

    return DimensionRiskDetail(
        dimension="compliance_risk",
        risk_score=risk_score,
        likelihood=lk,
        impact=imp,
        risk_matrix_score=matrix,
        severity=matrix_score_to_severity(matrix),
        mitigation_priority=matrix_score_to_priority(matrix),
        primary_driver=driver,
        recommended_mitigation=mitigation,
    )


def eval_cybersecurity_risk(inp: RiskInput) -> DimensionRiskDetail:
    risk_score = 20.0 if inp.has_cyber_cert else 75.0
    lk, imp, matrix = calculate_likelihood_and_impact(risk_score)

    driver = "ISO 27001 / SOC 2 cybersecurity certification present." if inp.has_cyber_cert else "No verified cybersecurity accreditation."
    mitigation = "Maintain annual audit verification." if inp.has_cyber_cert else "Require third-party security risk assessment and data protection agreement."

    return DimensionRiskDetail(
        dimension="cybersecurity_risk",
        risk_score=risk_score,
        likelihood=lk,
        impact=imp,
        risk_matrix_score=matrix,
        severity=matrix_score_to_severity(matrix),
        mitigation_priority=matrix_score_to_priority(matrix),
        primary_driver=driver,
        recommended_mitigation=mitigation,
    )


def eval_business_continuity_risk(inp: RiskInput) -> DimensionRiskDetail:
    risk_score = 25.0 if inp.has_bcp_plan else 80.0
    lk, imp, matrix = calculate_likelihood_and_impact(risk_score)

    driver = "Documented & tested Business Continuity Plan (BCP) available." if inp.has_bcp_plan else "Lack of formal Business Continuity Plan (BCP)."
    mitigation = "Review annual BCP simulation results." if inp.has_bcp_plan else "Require supplier to develop and audit a disaster recovery and continuity plan."

    return DimensionRiskDetail(
        dimension="business_continuity_risk",
        risk_score=risk_score,
        likelihood=lk,
        impact=imp,
        risk_matrix_score=matrix,
        severity=matrix_score_to_severity(matrix),
        mitigation_priority=matrix_score_to_priority(matrix),
        primary_driver=driver,
        recommended_mitigation=mitigation,
    )


def eval_natural_disaster_exposure(inp: RiskInput) -> DimensionRiskDetail:
    risk_score = round(max(0.0, min(100.0, inp.natural_disaster_exposure_score * 10.0)), 1)
    lk, imp, matrix = calculate_likelihood_and_impact(risk_score)

    driver = f"Facility located in region with disaster exposure rating {inp.natural_disaster_exposure_score}/10."
    mitigation = "Verify facility structural seismic/flood fortification and require business interruption insurance."

    return DimensionRiskDetail(
        dimension="natural_disaster_exposure",
        risk_score=risk_score,
        likelihood=lk,
        impact=imp,
        risk_matrix_score=matrix,
        severity=matrix_score_to_severity(matrix),
        mitigation_priority=matrix_score_to_priority(matrix),
        primary_driver=driver,
        recommended_mitigation=mitigation,
    )


# ---------------------------------------------------------------------------
# Section 5 — Public Assessment & Comparison Entry Points
# ---------------------------------------------------------------------------

def assess_supplier_risk(
    inp: RiskInput,
    custom_weights: dict[str, float] | None = None,
) -> SupplierRiskAssessment:
    """
    Perform a complete 10-dimension risk evaluation for a supplier.
    """
    weights = custom_weights or DEFAULT_RISK_WEIGHTS

    dim_evaluators = {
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

    dimension_risks: dict[str, DimensionRiskDetail] = {}
    overall_score = 0.0

    for dim_name, eval_func in dim_evaluators.items():
        detail = eval_func(inp)
        dimension_risks[dim_name] = detail
        w = weights.get(dim_name, 0.10)
        overall_score += detail.risk_score * w

    overall_score = round(overall_score, 1)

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
    top_risk_factors = [f"{d.dimension.replace('_', ' ').title()} ({d.risk_score}/100): {d.primary_driver}" for d in sorted_dims[:3]]
    key_mitigations = [d.recommended_mitigation for d in sorted_dims[:3]]

    return SupplierRiskAssessment(
        supplier_id=inp.supplier_id,
        supplier_name=inp.supplier_name,
        dimension_risks=dimension_risks,
        overall_risk_score=overall_score,
        overall_risk_rating=rating,
        max_severity=max_sev,
        top_risk_factors=top_risk_factors,
        key_mitigations=key_mitigations,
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
