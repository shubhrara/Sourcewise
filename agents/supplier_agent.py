"""
supplier_agent.py

Supplier Agent for SourceWise AI Procurement Analyst system.
Handles supplier profiling, capability evaluation, comparison, and scoring.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams

from backend.llm_models import build_agent_model
from mcp import StdioServerParameters
from utils.prompt_loader import load_prompt
from utils.skill_loader import (
    build_skill_catalog,
    read_skill_instruction as _read_instruction,
    read_skill_reference as _read_reference,
)

# Skill script imports — profile skill
from skills.supplier_profile_skill.scripts.generate_profile import (
    normalize_supplier_data,
    generate_supplier_profile,
)

# Skill script imports — scoring skill
from skills.supplier_scoring_skill.scripts.weighted_score import (
    ScorecardInput,
    compute_weighted_scorecard,
    compare_and_rank_suppliers,
)

# Project path definitions
_PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
_PROMPT_PATH: Path = _PROJECT_ROOT / "prompts" / "agents" / "supplier_agent_prompt.md"
_SKILLS_DIR: Path = _PROJECT_ROOT / "skills"

logger = logging.getLogger("sourcewise.supplier_agent")

# Read-only MCP tools the Supplier Agent may call. Only the catalogue lookup
# tools are exposed, so the agent cannot mutate data through MCP.
_MCP_TOOL_FILTER: list[str] = [
    "search_suppliers",
    "search_suppliers_for_procurement",
    "get_supplier",
    "get_supplier_products",
    "get_supplier_certifications",
    "get_supplier_procurement_inputs",
]


def _build_supplier_mcp_toolset() -> MCPToolset | None:
    """Attach the SourceWise MCP server as a tool source for this agent.

    The MCP session is established lazily by ADK on first use. A failure to
    build the toolset is logged and the agent still starts: losing catalogue
    lookups degrades the agent, it does not take the service down.
    """
    try:
        return MCPToolset(
            connection_params=StdioConnectionParams(
                server_params=StdioServerParameters(
                    command=sys.executable,
                    args=["-m", "mcp_server.server"],
                    cwd=str(_PROJECT_ROOT),
                ),
                timeout=30.0,
            ),
            tool_filter=_MCP_TOOL_FILTER,
        )
    except Exception as exc:  # noqa: BLE001 - never block agent construction
        logger.warning("Could not initialise MCP toolset: %s", exc)
        return None


_supplier_mcp_toolset = _build_supplier_mcp_toolset()

# Skills required by Supplier Agent
_REQUESTED_SKILLS: list[str] = [
    "supplier_profile_skill",
    "supplier_scoring_skill",
]

# 1. Load base agent system prompt
_base_instruction: str = load_prompt(_PROMPT_PATH)

# 2. Build lightweight skill catalog (Name + Description only)
_skill_catalog: str = build_skill_catalog(_SKILLS_DIR, _REQUESTED_SKILLS)

# 3. Combine base instruction with skill catalog
_full_instruction: str = f"{_base_instruction}\n\n{_skill_catalog}"


# 4. Define agent tool wrappers for skill execution
#
# The supplier_profile_skill returns computed scorecard output only; it does not
# echo the descriptive attributes it was given. The API contract (and the React
# UI) needs those attributes, so they are merged back in here rather than by
# changing the scoring engine.
_SOURCE_CONTEXT_FIELDS: tuple[str, ...] = (
    "country",
    "region",
    "industry",
    "city",
    "years_in_business",
    "annual_revenue_usd",
    "credit_rating",
    "on_time_delivery_pct",
    "defect_rate_pct",
    "current_utilisation_pct",
    "certifications",
    "primary_categories",
    "esg_score",
    "export_control_compliant",
    "single_source_risk",
    "regulatory_violations_last_3y",
    "geographic_risk_score",
    "catalogue_rating",
)

_SOURCE_CONTEXT_DEFAULTS: dict[str, Any] = {
    "country": "Unknown",
    "region": "Unknown",
    "industry": "Unknown",
    "years_in_business": 0,
    "annual_revenue_usd": 0.0,
    "credit_rating": "NR",
    "current_utilisation_pct": 0.0,
    "certifications": [],
}


def _with_source_context(
    profile: dict[str, Any], supplier_data: dict[str, Any]
) -> dict[str, Any]:
    """Merge the caller-supplied descriptive attributes into a profile payload.

    Computed keys are never overwritten; descriptive keys fall back to explicit
    defaults so clients can render the payload without undefined values.
    """
    enriched = dict(profile)
    for key, default in _SOURCE_CONTEXT_DEFAULTS.items():
        enriched.setdefault(key, supplier_data.get(key, default))
    for key in _SOURCE_CONTEXT_FIELDS:
        if key in supplier_data and key not in enriched:
            enriched[key] = supplier_data[key]
    return enriched


def read_skill_instruction(skill_name: str) -> str:
    """Reads and returns the full SKILL.md instructions for a requested skill.

    Args:
        skill_name: Name of the skill directory (e.g. 'supplier_profile_skill').
    """
    if skill_name not in _REQUESTED_SKILLS:
        return (
            f"Error: Access denied. Supplier_Agent is only authorized to access "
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
            f"Error: Access denied. Supplier_Agent is only authorized to access "
            f"the following skills: {_REQUESTED_SKILLS}. Requested skill: '{skill_name}'."
        )
    return _read_reference(skill_name, reference_filename, _SKILLS_DIR)


# ---------------------------------------------------------------------------
# Skill execution wrappers — supplier_profile_skill
# ---------------------------------------------------------------------------

def run_supplier_profile(supplier_data: dict[str, Any]) -> dict[str, Any]:
    """Generate a comprehensive supplier profile from raw supplier data.

    Normalizes raw supplier data, computes delivery/quality/capacity/financial/
    compliance dimension scores, a weighted composite score, risk flags, and a
    procurement recommendation tier.

    Args:
        supplier_data: Raw supplier data dictionary containing fields such as
            supplier_id, supplier_name, on_time_delivery_pct, defect_rate_pct,
            current_utilisation_pct, credit_rating, years_in_business,
            annual_revenue_usd, certifications, regulatory_violations_last_3y,
            export_control_compliant, etc.

    Returns:
        A dictionary containing scores, labels, reasons, benchmarks, risk flags,
        recommendation tier, data completeness, and confidence level.
    """
    normalized = normalize_supplier_data(supplier_data)
    profile = generate_supplier_profile(normalized)
    return _with_source_context(profile.to_dict(), supplier_data)


# ---------------------------------------------------------------------------
# Skill execution wrappers — supplier_scoring_skill
# ---------------------------------------------------------------------------

def run_supplier_scoring(
    supplier_data: dict[str, Any],
    category: str = "general_commodities",
    custom_weights: dict[str, float] | None = None,
    custom_benchmarks: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Compute a weighted scorecard for a single supplier.

    Applies category-specific or custom weights, normalizes dimension scores,
    computes a composite score, and determines a recommendation tier.

    Args:
        supplier_data: Dictionary with keys: supplier_id, supplier_name,
            scores (dict of dimension name to score 0-100), and optionally
            confidence_pct (0-100) and raw_metrics (dict).
        category: Procurement category for weight selection. One of:
            direct_materials, logistics_services, software_it,
            critical_components, general_commodities.
        custom_weights: Optional dict of dimension weights (must sum to 1.0).
        custom_benchmarks: Optional dict of benchmark targets per dimension.

    Returns:
        A dictionary containing dimension scores, composite score, overall label,
        recommendation tier, strengths, and weaknesses.
    """
    scorecard_input = ScorecardInput(
        supplier_id=supplier_data.get("supplier_id", ""),
        supplier_name=supplier_data.get("supplier_name", ""),
        scores=supplier_data.get("scores", {}),
        confidence_pct=supplier_data.get("confidence_pct", 100.0),
        raw_metrics=supplier_data.get("raw_metrics", {}),
    )
    scorecard = compute_weighted_scorecard(
        scorecard_input, category, custom_weights, custom_benchmarks
    )
    return scorecard.to_dict()


def run_supplier_comparison(
    suppliers: list[dict[str, Any]],
    category: str = "general_commodities",
    custom_weights: dict[str, float] | None = None,
    custom_benchmarks: dict[str, float] | None = None,
    tie_breaker_dimensions: list[str] | None = None,
) -> dict[str, Any]:
    """Compare and rank multiple suppliers using weighted scorecards.

    Computes scorecards for all suppliers, applies tie-breaking rules, ranks
    them, and produces a comparison matrix.

    Args:
        suppliers: List of supplier data dicts, each with keys: supplier_id,
            supplier_name, scores (dict of dimension -> score 0-100), and
            optionally confidence_pct and raw_metrics.
        category: Procurement category for weight selection.
        custom_weights: Optional custom dimension weights.
        custom_benchmarks: Optional custom benchmark targets.
        tie_breaker_dimensions: Optional ordered list of dimensions for
            resolving tied composite scores.

    Returns:
        A dictionary containing ranked scorecards, rankings list, comparison
        matrix, and tie-breaker details.
    """
    # Suppliers that arrive without pre-computed dimension scores (the normal
    # case: the same records that were just evaluated) are scored from their raw
    # metrics instead. An empty ``scores`` dict used to reach the scorecard as
    # zeroes, so every supplier ranked 0.0 / "Do Not Approve" with no error.
    supplier_inputs = []
    derived_from_metrics: list[str] = []
    for s in suppliers:
        scores = s.get("scores") or {}
        if not scores:
            profile = generate_supplier_profile(normalize_supplier_data(s))
            scores = {
                "delivery": profile.delivery.score,
                "quality": profile.quality.score,
                "capacity": profile.capacity.score,
                "financial": profile.financial.score,
                "compliance": profile.compliance.score,
            }
            derived_from_metrics.append(s.get("supplier_id", ""))
        supplier_inputs.append(
            ScorecardInput(
                supplier_id=s.get("supplier_id", ""),
                supplier_name=s.get("supplier_name", ""),
                scores=scores,
                confidence_pct=s.get("confidence_pct", 100.0),
                raw_metrics=s.get("raw_metrics", {}),
            )
        )
    report = compare_and_rank_suppliers(
        supplier_inputs, category, custom_weights, custom_benchmarks,
        tie_breaker_dimensions,
    )
    payload = report.to_dict()
    if derived_from_metrics:
        # Say so explicitly rather than letting a derived score look measured.
        payload["scores_derived_from_metrics"] = derived_from_metrics
    return payload


# ---------------------------------------------------------------------------
# Combined evaluation wrapper
# ---------------------------------------------------------------------------

def run_combined_supplier_evaluation(
    supplier_data: dict[str, Any],
    category: str = "general_commodities",
    custom_weights: dict[str, float] | None = None,
    custom_benchmarks: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Run both supplier profile and scoring analysis, returning combined results.

    This convenience tool invokes both the supplier_profile_skill and the
    supplier_scoring_skill for a single supplier and merges the outputs.

    Args:
        supplier_data: Raw supplier data dictionary. Must contain supplier_id
            and supplier_name. For the profile skill, include fields like
            on_time_delivery_pct, defect_rate_pct, etc. For the scoring skill,
            include a 'scores' key with dimension scores.
        category: Procurement category for scoring weight selection.
        custom_weights: Optional custom dimension weights for scoring.
        custom_benchmarks: Optional custom benchmark targets for scoring.

    Returns:
        A dictionary with 'profile' and 'scorecard' keys containing the
        respective skill outputs.
    """
    # Run profile skill
    normalized = normalize_supplier_data(supplier_data)
    profile = generate_supplier_profile(normalized)

    # The scorecard is always built from the profile engine's scores.
    #
    # A caller-supplied ``scores`` block used to take precedence, which produced
    # two different composites for one supplier in a single response: the profile
    # (rendered as the headline score and the dimension tiles) was computed from
    # the raw metrics, while the scorecard, its tier and its strengths were
    # computed from the supplied block. They could disagree by two points and the
    # tier text quoted a number the UI never displayed. Raw metrics are the only
    # evidence-backed input, so they now drive both halves of the payload.
    scores_input = {
        "delivery": profile.delivery.score,
        "quality": profile.quality.score,
        "capacity": profile.capacity.score,
        "financial": profile.financial.score,
        "compliance": profile.compliance.score,
    }

    scorecard_input = ScorecardInput(
        supplier_id=supplier_data.get("supplier_id", normalized.supplier_id),
        supplier_name=supplier_data.get("supplier_name", normalized.supplier_name),
        scores=scores_input,
        confidence_pct=profile.data_completeness_pct,
    )
    scorecard = compute_weighted_scorecard(
        scorecard_input, category, custom_weights, custom_benchmarks
    )

    return {
        "profile": _with_source_context(profile.to_dict(), supplier_data),
        "scorecard": scorecard.to_dict(),
    }


# 5. Instantiate Supplier Agent
supplier_agent = LlmAgent(
    name="Supplier_Agent",
    description="Specialist agent for supplier profiling, capability evaluation, comparison, and scoring.",
    model=build_agent_model(),
    instruction=_full_instruction,
    tools=[
        read_skill_instruction,
        read_skill_reference,
        run_supplier_profile,
        run_supplier_scoring,
        run_supplier_comparison,
        run_combined_supplier_evaluation,
    ]
    + ([_supplier_mcp_toolset] if _supplier_mcp_toolset is not None else []),
)
