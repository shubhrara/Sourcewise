"""
negotiation_agent.py

Negotiation Agent for SourceWise AI Procurement Analyst system.
Handles target price computation, walk-away thresholds, and strategy formulation.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from google.adk.agents import LlmAgent
from pydantic import BaseModel, ConfigDict, Field

from backend.llm_models import build_agent_model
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
# Tool schema
# ---------------------------------------------------------------------------


class NegotiationData(BaseModel):
    """The negotiation inputs the model must supply, declared field by field.

    This exists because the tool parameter used to be ``dict[str, Any]``, which
    the generator renders as ``{"type": "object", "additionalProperties": true}``
    with no properties, no required list and no enums. The model then had to
    synthesise a 15-key object from prose alone, and Gemini answered
    MALFORMED_FUNCTION_CALL when its arguments did not decode. A declared model
    gives the decoder a schema to validate against, and gives the model a tool
    error (with the offending field named) instead of a dead end when it guesses
    an enum value wrong.
    """

    model_config = ConfigDict(extra="ignore")

    supplier_id: str = Field(description="Supplier identifier, e.g. 'SUP-001'.")
    supplier_name: str = Field(default="", description="Supplier company name.")
    quoted_unit_price: float = Field(
        description="Current quoted price per unit, in the contract currency."
    )
    benchmark_unit_price: float = Field(
        default=0.0, description="Market or benchmark price per unit."
    )
    annual_volume: int = Field(default=0, description="Annual purchase volume in units.")
    total_contract_value: float = Field(
        default=0.0,
        description="Total contract value; 0 means the engine derives it from price x volume.",
    )
    supplier_score: float = Field(default=75.0, description="Composite scorecard score, 0-100.")
    quality_score: float = Field(default=80.0, description="Quality score, 0-100.")
    delivery_score: float = Field(default=80.0, description="Delivery/OTD score, 0-100.")
    market_structure: Literal["monopoly", "oligopoly", "competitive", "buyers_market"] = Field(
        default="competitive", description="Structure of the supply market."
    )
    switching_cost_level: Literal["low", "medium", "high", "prohibitive"] = Field(
        default="medium", description="Cost and disruption of changing supplier."
    )
    has_alternative_supplier: bool = Field(
        default=True, description="Whether a qualified alternative exists."
    )
    alternative_unit_price: float = Field(
        default=0.0, description="Unit price offered by the best alternative."
    )
    current_payment_terms_days: int = Field(
        default=30, description="Payment terms currently in force, in days."
    )
    target_payment_terms_days: int = Field(
        default=60, description="Payment terms being negotiated for, in days."
    )


def _as_negotiation_data(data: NegotiationData | dict[str, Any]) -> NegotiationData:
    """Coerce whatever the caller (or the model) produced into NegotiationData."""
    if isinstance(data, NegotiationData):
        return data
    return NegotiationData.model_validate(data or {})


# ---------------------------------------------------------------------------
# Helper — construct typed NegotiationInput from raw dict
# ---------------------------------------------------------------------------

def _build_negotiation_input(
    data: NegotiationData | dict[str, Any],
) -> NegotiationInput:
    """Convert negotiation data into the typed NegotiationInput the skill takes.

    Accepts the validated model as well as a plain dict, so direct Python
    callers (tests, Streamlit pages) keep working unchanged.
    """
    parsed = _as_negotiation_data(data)
    return NegotiationInput(
        supplier_id=parsed.supplier_id,
        supplier_name=parsed.supplier_name,
        quoted_unit_price=parsed.quoted_unit_price,
        benchmark_unit_price=parsed.benchmark_unit_price,
        annual_volume=parsed.annual_volume,
        total_contract_value=parsed.total_contract_value,
        supplier_score=parsed.supplier_score,
        quality_score=parsed.quality_score,
        delivery_score=parsed.delivery_score,
        market_structure=parsed.market_structure,
        switching_cost_level=parsed.switching_cost_level,
        has_alternative_supplier=parsed.has_alternative_supplier,
        alternative_unit_price=parsed.alternative_unit_price,
        current_payment_terms_days=parsed.current_payment_terms_days,
        target_payment_terms_days=parsed.target_payment_terms_days,
    )


# ---------------------------------------------------------------------------
# Skill execution wrappers — negotiation_strategy_skill
# ---------------------------------------------------------------------------

def run_negotiation_strategy(
    negotiation_data: NegotiationData,
) -> dict[str, Any]:
    """Formulate a complete negotiation strategy plan for a single supplier.

    Evaluates leverage positioning (Kraljic quadrant), BATNA strength, computes
    target/stretch/walk-away pricing, generates concession plans, selects
    negotiation tactics, and recommends an opening move.

    Args:
        negotiation_data: The supplier's commercial terms and market position.
            Supply `supplier_id` and `quoted_unit_price`; every other field has
            a documented default. `market_structure` and `switching_cost_level`
            accept only the listed enum values.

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
    model=build_agent_model(),
    instruction=_full_instruction,
    tools=[
        read_skill_instruction,
        read_skill_reference,
        run_negotiation_strategy,
        run_negotiation_comparison,
    ],
)
