"""
orchestrator_agent.py

Google ADK 2.3.0 Implementation of the Orchestrator Agent for SourceWise.

Responsibilities:
    - Imports all specialist sub-agents (Supplier, RFQ, Risk, Negotiation, Recommendation).
    - Loads system prompt from prompts/agents/orchestrator_prompt.md using prompt_loader.
    - Registers sub-agents under `sub_agents` for automatic routing/transfer.
    - Does NOT execute skills directly.
    - Does NOT execute MCP tools directly.
"""

from __future__ import annotations

from pathlib import Path
from google.adk.agents import LlmAgent

from backend.llm_models import build_agent_model
from utils.prompt_loader import load_prompt
from agents.supplier_agent import supplier_agent
from agents.rfq_agent import rfq_agent
from agents.risk_agent import risk_agent
from agents.negotiation_agent import negotiation_agent
from agents.recommendation_agent import recommendation_agent

# Path to system prompt 
_PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
_PROMPT_PATH: Path = _PROJECT_ROOT / "prompts" / "agents" / "orchestrator_prompt.md"

_instruction: str = load_prompt(_PROMPT_PATH)

# Configure sub-agents for orchestrated context passing and routing
supplier_agent.output_key = "supplier_agent_output"
rfq_agent.output_key = "rfq_agent_output"
risk_agent.output_key = "risk_agent_output"
negotiation_agent.output_key = "negotiation_agent_output"
recommendation_agent.output_key = "recommendation_agent_output"

for _sub in (supplier_agent, rfq_agent, risk_agent, negotiation_agent, recommendation_agent):
    _sub.disallow_transfer_to_peers = True

orchestrator_agent = LlmAgent(
    name="SourceWise_Orchestrator",
    description=(
        "Root Orchestrator Agent for SourceWise AI Procurement Analyst. "
        "Coordinates specialist procurement sub-agents for single-agent and multi-agent workflows."
    ),
    model=build_agent_model(),
    instruction=_instruction,
    sub_agents=[
        supplier_agent,
        rfq_agent,
        risk_agent,
        negotiation_agent,
        recommendation_agent,
    ],
)

