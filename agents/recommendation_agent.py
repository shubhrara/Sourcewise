"""
recommendation_agent.py

Recommendation Agent for SourceWise AI Procurement Analyst system.
Synthesises specialist findings into final award recommendations and procurement reports.
"""

from __future__ import annotations

from pathlib import Path
from google.adk.agents import LlmAgent
from utils.prompt_loader import load_prompt
from utils.skill_loader import (
    build_skill_catalog,
    read_skill_instruction as _read_instruction,
    read_skill_reference as _read_reference,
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


# 5. Instantiate Recommendation Agent
recommendation_agent = LlmAgent(
    name="Recommendation_Agent",
    description="Specialist agent for synthesising specialist findings into final award recommendations and procurement reports.",
    model="gemini-2.5-flash",
    instruction=_full_instruction,
    tools=[
        read_skill_instruction,
        read_skill_reference,
    ],
)

