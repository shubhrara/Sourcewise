"""
adk_app/agent.py

ADK entry point for the SourceWise AI Procurement Analyst system.

Exposes the root Orchestrator Agent for Google ADK runtime (CLI/Web).
"""

from agents.orchestrator_agent import orchestrator_agent

# Export root agent for ADK CLI (`adk run`, `adk web`)
agent = orchestrator_agent
root_agent = orchestrator_agent
