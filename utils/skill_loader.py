"""
Skill loader utility for discovering, loading, and parsing Antigravity skills.
This module is generic and intended to be used by any specialist agent.
"""

import re
from pathlib import Path
from typing import List, Tuple, Optional


def parse_skill_frontmatter(skill_md_path: Path) -> Tuple[str, str]:
    """
    Parses the YAML frontmatter of a SKILL.md file to extract its name and description.

    Args:
        skill_md_path: Path to the SKILL.md file.

    Returns:
        A tuple containing the skill name and skill description. If the file cannot
        be read or frontmatter is missing, returns default values based on the directory name.
    """
    default_name = skill_md_path.parent.name
    default_description = "No description provided."

    if not skill_md_path.is_file():
        return default_name, default_description

    try:
        content = skill_md_path.read_text(encoding="utf-8")
        
        # Regex to capture content between the first pair of '---'
        match = re.search(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
        if not match:
            return default_name, default_description
        
        yaml_text = match.group(1)
        
        # Extract name and description using regex
        name_match = re.search(r"^name:\s*(.+)$", yaml_text, re.MULTILINE)
        desc_match = re.search(r"^description:\s*(?:>|\|)?\s*(.+?)(?=\n[a-z]+:|\Z)", yaml_text, re.MULTILINE | re.DOTALL)
        
        name = name_match.group(1).strip() if name_match else default_name
        
        if desc_match:
            # Clean up multi-line descriptions by replacing newlines with spaces
            description = re.sub(r"\s*\n\s*", " ", desc_match.group(1).strip())
        else:
            description = default_description
            
        return name, description
    except Exception:
        return default_name, default_description


def build_skill_catalog(skills_dir: Path, requested_skills: List[str]) -> str:
    """
    Builds a lightweight string catalog of requested skills using only their
    names and descriptions. Does NOT load the full instructions.

    Args:
        skills_dir: The root directory containing all skill folders.
        requested_skills: A list of skill names to include in the catalog.

    Returns:
        A markdown-formatted string listing the available skills and descriptions.
    """
    catalog_lines = ["\n## Available Antigravity Skills"]
    catalog_lines.append(
        "You have access to the following skills. Call `read_skill_instruction` "
        "when you need detailed execution steps:\n"
    )
    
    for skill_name in requested_skills:
        skill_md_path = skills_dir / skill_name / "SKILL.md"
        
        if skill_md_path.is_file():
            name, desc = parse_skill_frontmatter(skill_md_path)
            catalog_lines.append(f"- **{name}**: {desc}")
        else:
            catalog_lines.append(f"- **{skill_name}**: (Skill instructions not found at {skill_md_path})")
            
    return "\n".join(catalog_lines)


def read_skill_instruction(skill_name: str, skills_dir: Path) -> str:
    """
    Reads and returns the full content of a SKILL.md file for a specific skill.

    Args:
        skill_name: The name of the skill directory.
        skills_dir: The root directory containing all skill folders.

    Returns:
        The complete markdown content of the SKILL.md file as a string.
    """
    skill_md_path = skills_dir / skill_name / "SKILL.md"
    
    if not skill_md_path.is_file():
        return f"Error: SKILL.md for skill '{skill_name}' not found at {skill_md_path}."
        
    try:
        return skill_md_path.read_text(encoding="utf-8")
    except Exception as e:
        return f"Error reading SKILL.md for '{skill_name}': {e}"


def read_skill_reference(skill_name: str, reference_filename: str, skills_dir: Path) -> str:
    """
    Reads a specific reference document from a skill's 'references' directory.

    Args:
        skill_name: The name of the skill directory.
        reference_filename: The name of the reference file to read.
        skills_dir: The root directory containing all skill folders.

    Returns:
        The text content of the reference file as a string.
    """
    reference_path = skills_dir / skill_name / "references" / reference_filename
    
    if not reference_path.is_file():
        return f"Error: Reference file '{reference_filename}' not found for skill '{skill_name}'."
        
    try:
        return reference_path.read_text(encoding="utf-8")
    except Exception as e:
        return f"Error reading reference file '{reference_filename}': {e}"


def get_skill_assets(skill_name: str, skills_dir: Path) -> List[Path]:
    """
    Retrieves the paths of all files located within a skill's 'assets' directory.

    Args:
        skill_name: The name of the skill directory.
        skills_dir: The root directory containing all skill folders.

    Returns:
        A list of pathlib.Path objects representing the files in the assets directory.
        Returns an empty list if the assets directory does not exist or is empty.
    """
    assets_dir = skills_dir / skill_name / "assets"
    
    if not assets_dir.is_dir():
        return []
        
    assets = []
    for item in assets_dir.iterdir():
        if item.is_file():
            assets.append(item)
            
    return assets
