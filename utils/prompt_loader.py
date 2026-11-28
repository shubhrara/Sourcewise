"""
prompt_loader.py

Utility for loading system prompts from external markdown/text files.
Designed to be generic and reusable across all specialist agents.
"""

import logging
from pathlib import Path
from typing import Union

logger = logging.getLogger(__name__)


def load_prompt(file_path: Union[str, Path]) -> str:
    """Read a UTF-8 text file and return its contents as a string.

    Args:
        file_path: Absolute or relative path to the prompt file.

    Returns:
        The raw, stripped text content of the file.

    Raises:
        FileNotFoundError: If the specified file does not exist.
        OSError: If the file cannot be opened or read.
    """
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Prompt file not found at: {path.absolute()}"
        )

    try:
        prompt_text = path.read_text(encoding="utf-8").strip()
        logger.debug("Successfully loaded prompt from %s (%d characters).", 
                     path.name, len(prompt_text))
        return prompt_text
    except Exception as exc:
        logger.error("Failed to read prompt file at %s: %s", path.absolute(), exc)
        raise
