"""
negotiation_agent.py

Negotiation Agent for SourceWise AI Procurement Analyst system.
Handles target price computation, walk-away thresholds, and strategy formulation.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from utils.prompt_loader import load_prompt
from utils.skill_loader import (
    build_skill_catalog,
    read_skill_instruction as _read_instruction,
    read_skill_reference as _read_reference,
)

# Skill script imports — negotiation_strategy_skill
from skills.negotiation_strategy_skill.scripts.negotiation_engine import (
    NegotiationInput,
    generate_negotiation_strategy,
    compare_negotiation_strategies,
)

# Project path definitions
_PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
_PROMPT_PATH: Path = _PROJECT_ROOT / "prompts" / "agents" / "negotiation_agent_prompt.md"
_SKILLS_DIR: Path = _PROJECT_ROOT / "skills"

# Skills authorized for Negotiation Agent
_REQUESTED_SKILLS: list[str] = [
    "negotiation_strategy_skill",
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
        skill_name: Name of the skill directory (e.g. 'negotiation_strategy_skill').
    """
    if skill_name not in _REQUESTED_SKILLS:
        return (
            f"Error: Access denied. Negotiation_Agent is only authorized to access "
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
            f"Error: Access denied. Negotiation_Agent is only authorized to access "
            f"the following skills: {_REQUESTED_SKILLS}. Requested skill: '{skill_name}'."
        )
    return _read_reference(skill_name, reference_filename, _SKILLS_DIR)


# ---------------------------------------------------------------------------
# Helper — construct typed NegotiationInput from raw dict
# ---------------------------------------------------------------------------

def _build_negotiation_input(data: dict[str, Any]) -> NegotiationInput:
    """Convert a raw negotiation data dictionary into a typed NegotiationInput dataclass."""
    return NegotiationInput(
        supplier_id=data.get("supplier_id", ""),
        supplier_name=data.get("supplier_name", ""),
        quoted_unit_price=data.get("quoted_unit_price", 0.0),
        benchmark_unit_price=data.get("benchmark_unit_price", 0.0),
        annual_volume=data.get("annual_volume", 0),
        total_contract_value=data.get("total_contract_value", 0.0),
        supplier_score=data.get("supplier_score", 75.0),
        quality_score=data.get("quality_score", 80.0),
        delivery_score=data.get("delivery_score", 80.0),
        market_structure=data.get("market_structure", "competitive"),
        switching_cost_level=data.get("switching_cost_level", "medium"),
        has_alternative_supplier=data.get("has_alternative_supplier", True),
        alternative_unit_price=data.get("alternative_unit_price", 0.0),
        current_payment_terms_days=data.get("current_payment_terms_days", 30),
        target_payment_terms_days=data.get("target_payment_terms_days", 60),
    )


# ---------------------------------------------------------------------------
# Skill execution wrappers — negotiation_strategy_skill
# ---------------------------------------------------------------------------

def run_negotiation_strategy(
    negotiation_data: dict[str, Any],
) -> dict[str, Any]:
    """Formulate a complete negotiation strategy plan for a single supplier.

    Evaluates leverage positioning (Kraljic quadrant), BATNA strength, computes
    target/stretch/walk-away pricing, generates concession plans, selects
    negotiation tactics, and recommends an opening move.

    Args:
        negotiation_data: Dictionary with keys: supplier_id, supplier_name,
            quoted_unit_price, benchmark_unit_price, annual_volume,
            total_contract_value, supplier_score, quality_score,
            delivery_score, market_structure, switching_cost_level,
            has_alternative_supplier, alternative_unit_price,
            current_payment_terms_days, target_payment_terms_days.

    Returns:
        A dictionary containing leverage analysis, BATNA assessment,
        negotiation objectives, primary tactics, concession plan,
        priority matrix, and recommended opening move.
    """
    neg_input = _build_negotiation_input(negotiation_data)
    strategy = generate_negotiation_strategy(neg_input)
    return strategy.to_dict()


def run_negotiation_comparison(
    suppliers: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generate and compare negotiation strategies for multiple suppliers.

    Produces individual strategy plans for all suppliers and a summary
    comparison table.

    Args:
        suppliers: List of negotiation data dictionaries (same structure
            as run_negotiation_strategy negotiation_data).

    Returns:
        A dictionary containing all strategy plans and a summary comparison
        table with target prices, leverage, and BATNA strength per supplier.
    """
    neg_inputs = [_build_negotiation_input(s) for s in suppliers]
    report = compare_negotiation_strategies(neg_inputs)
    return report.to_dict()


# 5. Instantiate Negotiation Agent
negotiation_agent = LlmAgent(
    name="Negotiation_Agent",
    description="Specialist agent for target price computation, walk-away thresholds, and negotiation strategy formulation.",
    model="gemini-2.5-flash",
    instruction=_full_instruction,
    tools=[
        read_skill_instruction,
        read_skill_reference,
        run_negotiation_strategy,
        run_negotiation_comparison,
    ],
)
