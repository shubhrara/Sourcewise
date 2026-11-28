"""
risk_agent.py

Risk Agent for SourceWise AI Procurement Analyst system.
Handles financial, operational, geopolitical, and compliance risk evaluation.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent

from backend.llm_models import build_agent_model
from utils.prompt_loader import load_prompt
from utils.skill_loader import (
    build_skill_catalog,
    read_skill_instruction as _read_instruction,
    read_skill_reference as _read_reference,
)

# Skill script imports — risk_assessment_skill
from skills.risk_assessment_skill.scripts.risk_engine import (
    RiskInput,
    assess_supplier_risk,
    compare_supplier_risks,
)

# Project path definitions
_PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
_PROMPT_PATH: Path = _PROJECT_ROOT / "prompts" / "agents" / "risk_agent_prompt.md"
_SKILLS_DIR: Path = _PROJECT_ROOT / "skills"

# Skills authorized for Risk Agent
_REQUESTED_SKILLS: list[str] = [
    "risk_assessment_skill",
]

# 1. Load base agent system prompt
_base_instruction: str = load_prompt(_PROMPT_PATH)

# 2. Build lightweight skill catalog (Name + Description only)
_skill_catalog: str = build_skill_catalog(_SKILLS_DIR, _REQUESTED_SKILLS)

# 3. Combine base instruction with skill catalog
_full_instruction: str = f"{_base_instruction}\n\n{_skill_catalog}"


# 4. Define agent tool wrappers for skill execution
def read_skill_instruction(skill_name: str) -> str:
    """Reads and returns the full SKILL.md instructions for a requested skill.

    Args:
        skill_name: Name of the skill directory (e.g. 'risk_assessment_skill').
    """
    if skill_name not in _REQUESTED_SKILLS:
        return (
            f"Error: Access denied. Risk_Agent is only authorized to access "
            f"the following skills: {_REQUESTED_SKILLS}. Requested skill: '{skill_name}'."
        )
    return _read_instruction(skill_name, _SKILLS_DIR)


def read_skill_reference(skill_name: str, reference_filename: str) -> str:
    """Reads a reference document from a skill's references/ folder.

    Args:
        skill_name: Name of the skill directory.
        reference_filename: Filename inside the references folder.
    """
    if skill_name not in _REQUESTED_SKILLS:
        return (
            f"Error: Access denied. Risk_Agent is only authorized to access "
            f"the following skills: {_REQUESTED_SKILLS}. Requested skill: '{skill_name}'."
        )
    return _read_reference(skill_name, reference_filename, _SKILLS_DIR)


# ---------------------------------------------------------------------------
# Helper — construct typed RiskInput from raw dict
# ---------------------------------------------------------------------------

def _build_risk_input(data: dict[str, Any]) -> RiskInput:
    """Convert a raw supplier risk data dictionary into a typed RiskInput dataclass."""
    return RiskInput(
        supplier_id=data.get("supplier_id", ""),
        supplier_name=data.get("supplier_name", ""),
        country=data.get("country", "Unknown"),
        credit_rating=data.get("credit_rating", "NR"),
        years_in_business=data.get("years_in_business", 5),
        annual_revenue_usd=data.get("annual_revenue_usd", 10_000_000.0),
        on_time_delivery_pct=data.get("on_time_delivery_pct", 90.0),
        defect_rate_pct=data.get("defect_rate_pct", 2.0),
        capacity_utilisation_pct=data.get("capacity_utilisation_pct", 75.0),
        single_source=data.get("single_source", False),
        geographic_risk_score=data.get("geographic_risk_score", 3.0),
        geopolitical_index=data.get("geopolitical_index", 3.0),
        esg_score=data.get("esg_score", 70.0),
        regulatory_violations_3y=data.get("regulatory_violations_3y", 0),
        has_cyber_cert=data.get("has_cyber_cert", False),
        has_bcp_plan=data.get("has_bcp_plan", False),
        natural_disaster_exposure_score=data.get("natural_disaster_exposure_score", 3.0),
        raw_signals=data.get("raw_signals", {}),
    )


# ---------------------------------------------------------------------------
# Skill execution wrappers — risk_assessment_skill
# ---------------------------------------------------------------------------

def run_risk_assessment(
    supplier_data: dict[str, Any],
    custom_weights: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Perform a 10-dimension risk assessment for a single supplier.

    Evaluates financial, operational, geographic, geopolitical, supplier
    dependency, ESG, compliance, cybersecurity, business continuity, and
    natural disaster exposure risks. Computes likelihood/impact matrices,
    severity ratings, and mitigation priorities for each dimension.

    Args:
        supplier_data: Supplier risk data dictionary with keys: supplier_id,
            supplier_name, country, credit_rating, years_in_business,
            annual_revenue_usd, on_time_delivery_pct, defect_rate_pct,
            capacity_utilisation_pct, single_source, geographic_risk_score,
            geopolitical_index, esg_score, regulatory_violations_3y,
            has_cyber_cert, has_bcp_plan, natural_disaster_exposure_score.
        custom_weights: Optional dict of dimension weights (must sum to 1.0).

    Returns:
        A dictionary containing dimension-level risk details, overall risk
        score, overall risk rating, max severity, top risk factors, and
        key mitigations.
    """
    risk_input = _build_risk_input(supplier_data)
    assessment = assess_supplier_risk(risk_input, custom_weights)
    return assessment.to_dict()


def run_risk_comparison(
    suppliers: list[dict[str, Any]],
    custom_weights: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Assess and compare risk profiles for multiple suppliers.

    Performs individual risk assessments for all suppliers, ranks them from
    lowest to highest risk, identifies highest/lowest risk suppliers, and
    builds a risk heat map matrix.

    Args:
        suppliers: List of supplier risk data dictionaries (same structure
            as run_risk_assessment supplier_data).
        custom_weights: Optional dict of dimension weights.

    Returns:
        A dictionary containing all assessments, rankings, highest/lowest
        risk suppliers, and a dimension-level risk heat map.
    """
    risk_inputs = [_build_risk_input(s) for s in suppliers]
    report = compare_supplier_risks(risk_inputs, custom_weights)
    return report.to_dict()


# 5. Instantiate Risk Agent
risk_agent = LlmAgent(
    name="Risk_Agent",
    description="Specialist agent for financial, operational, geopolitical, and compliance risk evaluation.",
    model=build_agent_model(),
    instruction=_full_instruction,
    tools=[
        read_skill_instruction,
        read_skill_reference,
        run_risk_assessment,
        run_risk_comparison,
    ],
)
