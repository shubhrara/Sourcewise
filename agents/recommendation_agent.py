"""
recommendation_agent.py

Recommendation Agent for SourceWise AI Procurement Analyst system.
Synthesises specialist findings into final award recommendations and procurement reports.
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

# Skill script imports — procurement_report_skill
from skills.procurement_report_skill.scripts.report_generator import (
    ReportMetadata,
    ConsolidatedSupplierSummary,
    generate_procurement_report,
)

# Project path definitions
_PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
_PROMPT_PATH: Path = _PROJECT_ROOT / "prompts" / "agents" / "recommendation_agent_prompt.md"
_SKILLS_DIR: Path = _PROJECT_ROOT / "skills"

# Skills authorized for Recommendation Agent
_REQUESTED_SKILLS: list[str] = [
    "procurement_report_skill",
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
        skill_name: Name of the skill directory (e.g. 'procurement_report_skill').
    """
    if skill_name not in _REQUESTED_SKILLS:
        return (
            f"Error: Access denied. Recommendation_Agent is only authorized to access "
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
            f"Error: Access denied. Recommendation_Agent is only authorized to access "
            f"the following skills: {_REQUESTED_SKILLS}. Requested skill: '{skill_name}'."
        )
    return _read_reference(skill_name, reference_filename, _SKILLS_DIR)


# ---------------------------------------------------------------------------
# Helpers — construct typed dataclass instances from raw dicts
# ---------------------------------------------------------------------------

def _build_report_metadata(data: dict[str, Any]) -> ReportMetadata:
    """Convert a raw metadata dictionary into a typed ReportMetadata dataclass."""
    return ReportMetadata(
        report_id=data.get("report_id", ""),
        title=data.get("title", ""),
        category=data.get("category", ""),
        author=data.get("author", "SourceWise AI Procurement Analyst"),
        created_date=data.get("created_date", "2026-07-04"),
        version=data.get("version", "1.0"),
    )


def _build_consolidated_supplier(data: dict[str, Any]) -> ConsolidatedSupplierSummary:
    """Convert a raw supplier summary dictionary into a typed ConsolidatedSupplierSummary.

    When the caller attaches the RFQ evaluation for a supplier, its tier and
    breach flags are the authoritative compliance evidence. A hand-entered tier
    that contradicts the evaluation is not allowed to outrank it.
    """
    evaluation = data.get("rfq_evaluation") or {}
    commercial = evaluation.get("commercial_eval") or {}
    delivery = evaluation.get("delivery_eval") or {}
    flags = evaluation.get("flags") or data.get("rfq_flags") or {}

    tier = (
        evaluation.get("recommendation_tier")
        or data.get("rfq_compliance_tier")
        or "Not Evaluated"
    )
    if evaluation:
        basis = "rfq_evaluation"
    elif data.get("rfq_compliance_tier"):
        basis = "caller_supplied"
    else:
        basis = "not_supplied"

    return ConsolidatedSupplierSummary(
        supplier_id=data.get("supplier_id", ""),
        supplier_name=data.get("supplier_name", ""),
        country=data.get("country", "Unknown"),
        years_in_business=data.get("years_in_business", 5),
        annual_revenue_usd=data.get("annual_revenue_usd", 10_000_000.0),
        credit_rating=data.get("credit_rating", "NR"),
        scorecard_score=data.get("scorecard_score", 75.0),
        scorecard_label=data.get("scorecard_label", "Acceptable"),
        rfq_unit_price=data.get("rfq_unit_price", commercial.get("unit_price", 0.0)),
        rfq_total_cost=data.get("rfq_total_cost", commercial.get("total_cost", 0.0)),
        rfq_lead_time_days=data.get(
            "rfq_lead_time_days", delivery.get("quoted_lead_time_days", 0)
        ),
        rfq_compliance_tier=tier,
        rfq_compliance_basis=basis,
        rfq_price_variance_pct=data.get(
            "rfq_price_variance_pct", commercial.get("price_variance_pct")
        ),
        rfq_lead_time_variance_days=data.get(
            "rfq_lead_time_variance_days", delivery.get("lead_time_variance_days")
        ),
        rfq_flags=dict(flags),
        rfq_target_unit_price=data.get("rfq_target_unit_price"),
        rfq_target_lead_time_days=data.get("rfq_target_lead_time_days"),
        overall_risk_score=data.get("overall_risk_score", 30.0),
        overall_risk_rating=data.get("overall_risk_rating", "Medium"),
        max_risk_severity=data.get("max_risk_severity", "Medium"),
        negotiation_target_price=data.get("negotiation_target_price", 0.0),
        negotiation_walk_away=data.get("negotiation_walk_away", 0.0),
        net_leverage=data.get("net_leverage", "balanced"),
        kraljic_quadrant=data.get("kraljic_quadrant", "Leverage"),
        strengths=data.get("strengths", []),
        weaknesses=data.get("weaknesses", []),
        procurement_decision=data.get("procurement_decision", "Conditional Award"),
        approval_route=data.get("approval_route", "Procurement Manager Approval"),
    )


# ---------------------------------------------------------------------------
# Skill execution wrappers — procurement_report_skill
# ---------------------------------------------------------------------------

def run_procurement_report(
    metadata: dict[str, Any],
    suppliers: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generate a comprehensive procurement recommendation report.

    Consolidates outputs from all specialist skills (supplier profiling,
    scoring, RFQ analysis, risk assessment, and negotiation strategy) into a
    structured executive report with award recommendations, approval routing,
    comparison matrices, and publication-ready Markdown content.

    Args:
        metadata: Report metadata dictionary with keys: report_id, title,
            category, and optionally author, created_date, version.
        suppliers: List of consolidated supplier summary dictionaries, each
            with keys: supplier_id, supplier_name, country, years_in_business,
            annual_revenue_usd, credit_rating, scorecard_score, scorecard_label,
            rfq_unit_price, rfq_total_cost, rfq_lead_time_days,
            rfq_compliance_tier, overall_risk_score, overall_risk_rating,
            max_risk_severity, negotiation_target_price, negotiation_walk_away,
            net_leverage, kraljic_quadrant, strengths, weaknesses,
            procurement_decision, approval_route.

    Returns:
        A dictionary containing report metadata, executive recommendation,
        consolidated supplier evaluations, and the full Markdown report content.
    """
    report_metadata = _build_report_metadata(metadata)
    supplier_summaries = [_build_consolidated_supplier(s) for s in suppliers]
    report = generate_procurement_report(report_metadata, supplier_summaries)
    return report.to_dict()


# 5. Instantiate Recommendation Agent
recommendation_agent = LlmAgent(
    name="Recommendation_Agent",
    description="Specialist agent for synthesising specialist findings into final award recommendations and procurement reports.",
    model=build_agent_model(),
    instruction=_full_instruction,
    tools=[
        read_skill_instruction,
        read_skill_reference,
        run_procurement_report,
    ],
)
