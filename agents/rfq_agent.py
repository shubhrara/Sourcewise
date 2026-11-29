"""
rfq_agent.py

RFQ Agent for SourceWise AI Procurement Analyst system.
Handles RFQ document parsing, quote analysis, compliance evaluation, and quote matrices.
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

# Skill script imports — rfq_analysis_skill
from skills.rfq_analysis_skill.scripts.analyze_rfq import (
    RFQDocument,
    RFQRequirement,
    SupplierQuote,
    analyze_single_quote,
    analyze_and_compare_rfq,
)

# Project path definitions
_PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
_PROMPT_PATH: Path = _PROJECT_ROOT / "prompts" / "agents" / "rfq_agent_prompt.md"
_SKILLS_DIR: Path = _PROJECT_ROOT / "skills"

# Skills authorized for RFQ Agent
_REQUESTED_SKILLS: list[str] = [
    "rfq_analysis_skill",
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
        skill_name: Name of the skill directory (e.g. 'rfq_analysis_skill').
    """
    if skill_name not in _REQUESTED_SKILLS:
        return (
            f"Error: Access denied. RFQ_Agent is only authorized to access "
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
            f"Error: Access denied. RFQ_Agent is only authorized to access "
            f"the following skills: {_REQUESTED_SKILLS}. Requested skill: '{skill_name}'."
        )
    return _read_reference(skill_name, reference_filename, _SKILLS_DIR)


# ---------------------------------------------------------------------------
# Helper — construct typed dataclass instances from raw dicts
# ---------------------------------------------------------------------------

def _resolve_required_quantity(rfq_data: dict[str, Any]) -> int:
    """Return the tender quantity from either accepted field name.

    RFQ documents produced by this application (including every dataset it ships
    and the demo data served by ``/api/demo-datasets/rfqs``) carry ``quantity``;
    the skill's own field is ``required_quantity``. Reading only the latter meant
    every real RFQ was scored against the 1,000-unit default, which understated
    total cost (18,100 instead of 452,500 on a 25,000-unit tender) and flagged
    compliant MOQs as breaches.
    """
    for key in ("required_quantity", "quantity"):
        raw = rfq_data.get(key)
        if raw is None or raw == "":
            continue
        try:
            quantity = int(float(raw))
        except (TypeError, ValueError):
            continue
        if quantity > 0:
            return quantity
    return 1000


def _build_rfq_document(rfq_data: dict[str, Any]) -> RFQDocument:
    """Convert a raw RFQ dictionary into a typed RFQDocument dataclass."""
    custom_reqs = [
        RFQRequirement(
            req_id=r.get("req_id", ""),
            category=r.get("category", "technical"),
            description=r.get("description", ""),
            is_mandatory=r.get("is_mandatory", True),
            target_value=r.get("target_value"),
        )
        for r in rfq_data.get("custom_requirements", [])
    ]
    return RFQDocument(
        rfq_id=rfq_data.get("rfq_id", ""),
        title=rfq_data.get("title", ""),
        buyer_name=rfq_data.get("buyer_name", ""),
        target_unit_price=rfq_data.get("target_unit_price", 0.0),
        target_lead_time_days=rfq_data.get("target_lead_time_days", 0),
        target_payment_terms_days=rfq_data.get("target_payment_terms_days", 60),
        required_incoterms=rfq_data.get("required_incoterms", "DDP"),
        required_quantity=_resolve_required_quantity(rfq_data),
        currency=rfq_data.get("currency", "USD"),
        mandatory_fields=rfq_data.get("mandatory_fields", list(RFQDocument.__dataclass_fields__["mandatory_fields"].default_factory())),
        required_certifications=rfq_data.get("required_certifications", []),
        custom_requirements=custom_reqs,
    )


def _build_supplier_quote(quote_data: dict[str, Any]) -> SupplierQuote:
    """Convert a raw quote dictionary into a typed SupplierQuote dataclass."""
    return SupplierQuote(
        quote_id=quote_data.get("quote_id", ""),
        supplier_id=quote_data.get("supplier_id", ""),
        supplier_name=quote_data.get("supplier_name", ""),
        unit_price=quote_data.get("unit_price", 0.0),
        total_price=quote_data.get("total_price", 0.0),
        moq=quote_data.get("moq", 0),
        lead_time_days=quote_data.get("lead_time_days", 0),
        incoterms=quote_data.get("incoterms", ""),
        payment_terms_days=quote_data.get("payment_terms_days", 0),
        currency=quote_data.get("currency", "USD"),
        validity_days=quote_data.get("validity_days", 30),
        certifications_provided=quote_data.get("certifications_provided", []),
        technical_specs=quote_data.get("technical_specs", {}),
        pricing_structure=quote_data.get("pricing_structure", "fixed"),
        additional_terms=quote_data.get("additional_terms", {}),
    )


# ---------------------------------------------------------------------------
# Skill execution wrappers — rfq_analysis_skill
# ---------------------------------------------------------------------------

def run_rfq_analysis(
    rfq_data: dict[str, Any],
    quote_data: dict[str, Any],
) -> dict[str, Any]:
    """Analyze a single supplier quote against an RFQ.

    Performs completeness validation, commercial evaluation, technical compliance
    assessment, delivery evaluation, and produces an overall score with a
    recommendation tier.

    Args:
        rfq_data: RFQ document dictionary with keys: rfq_id, title, buyer_name,
            target_unit_price, target_lead_time_days, target_payment_terms_days,
            required_incoterms, required_quantity, currency, mandatory_fields,
            required_certifications, custom_requirements.
        quote_data: Supplier quote dictionary with keys: quote_id, supplier_id,
            supplier_name, unit_price, total_price, moq, lead_time_days,
            incoterms, payment_terms_days, currency, certifications_provided,
            technical_specs, pricing_structure, additional_terms.

    Returns:
        A dictionary containing completeness audit, commercial evaluation,
        technical evaluation, delivery evaluation, overall score,
        recommendation tier, and compliance flags.
    """
    rfq = _build_rfq_document(rfq_data)
    quote = _build_supplier_quote(quote_data)
    result = analyze_single_quote(rfq, quote)
    return result.to_dict()


def run_rfq_comparison(
    rfq_data: dict[str, Any],
    quotes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Analyze and compare multiple supplier quotes for an RFQ.

    Evaluates all supplier quotes, ranks them by overall score, identifies best
    commercial/technical/overall suppliers, and produces a comparison matrix.

    Args:
        rfq_data: RFQ document dictionary (same structure as run_rfq_analysis).
        quotes: List of supplier quote dictionaries (same structure as
            run_rfq_analysis quote_data).

    Returns:
        A dictionary containing per-quote evaluations, ranked list, best
        supplier identification, and a comparison matrix across all dimensions.
    """
    rfq = _build_rfq_document(rfq_data)
    quote_objects = [_build_supplier_quote(q) for q in quotes]
    report = analyze_and_compare_rfq(rfq, quote_objects)
    return report.to_dict()


# 5. Instantiate RFQ Agent
rfq_agent = LlmAgent(
    name="RFQ_Agent",
    description="Specialist agent for RFQ document parsing, quote analysis, compliance evaluation, and quote matrices.",
    model=build_agent_model(),
    instruction=_full_instruction,
    tools=[
        read_skill_instruction,
        read_skill_reference,
        run_rfq_analysis,
        run_rfq_comparison,
    ],
)
