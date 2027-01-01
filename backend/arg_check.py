"""
arg_check.py

Checks that the model did not change the user's data.

The model decides which tool to call, and it also writes the tool's arguments.
That means it could drop a supplier, change a price, or follow an instruction
hidden inside a document. This module compares what the model sent to the tool
with what the user submitted. If they differ, ``llm_runner`` throws the tool
result away and runs the same Python engine on the user's real data instead.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

# The value stored in ``_meta.llm_error`` when the check fails.
ARGS_CHANGED = "args_changed"


@dataclass(frozen=True)
class ExpectedArgs:
    """What the tool call must contain for its result to be trusted."""

    args: dict[str, Any]
    # Arguments the model may leave out, because the tool fills in this value.
    defaults: dict[str, Any] = field(default_factory=dict)
    # Optional clean-up applied to both sides before comparing, for a tool whose
    # input model fills in defaults of its own.
    normalise: Callable[[dict[str, Any]], dict[str, Any]] | None = None


def same_data(left: Any, right: Any) -> bool:
    """Compare two JSON values.

    ``5`` equals ``5.0``, and a missing key equals a key set to ``null``. Models
    often rewrite data in those two ways and neither changes its meaning.
    Everything else must match exactly, including text and list order.
    """
    if isinstance(left, dict) and isinstance(right, dict):
        return all(
            same_data(left.get(key), right.get(key)) for key in left.keys() | right.keys()
        )
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            same_data(a, b) for a, b in zip(left, right, strict=True)
        )
    # In Python True == 1, but "certified: true" and "certified: 1" are not the
    # same data, so booleans only match booleans.
    if isinstance(left, bool) or isinstance(right, bool):
        return left is right
    return left == right


def args_match(
    tool_calls: list[dict[str, Any]], tool_names: tuple[str, ...], expected: ExpectedArgs
) -> bool:
    """Return True when the call that produced the result used the user's data.

    The runner keeps the result of the last accepted call, so that is the call
    checked here. No recorded call means nothing can be proved, which fails.
    """
    accepted = [call for call in tool_calls if call.get("tool") in tool_names]
    if not accepted:
        return False
    sent = {**expected.defaults, **(accepted[-1].get("args") or {})}
    wanted = {**expected.defaults, **expected.args}
    if expected.normalise is not None:
        try:
            sent, wanted = expected.normalise(sent), expected.normalise(wanted)
        except (KeyError, TypeError, ValueError):
            return False
    return same_data(sent, wanted)
