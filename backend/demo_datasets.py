"""
demo_datasets.py

Read-only access to the curated JSON datasets in ``data/``.

These files (suppliers, rfqs, quotes, contracts, risk profiles, supplier history)
were generated once by a script that is no longer in the repo, and then never
read by the application - the UI shipped its own hardcoded copies instead. This
module makes the canonical files the single source of demo data.

Only allow-listed dataset names are readable, and every path is resolved inside
``data/`` before being opened.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend.config import DATA_DIR, DEMO_DATASET_ALLOWLIST

_DESCRIPTIONS: dict[str, str] = {
    "suppliers": "Supplier master records with capabilities and dimension scores.",
    "rfqs": "Request-for-quotation documents with commercial targets.",
    "quotes": "Supplier quotations responding to the RFQ set.",
    "contracts": "Active and historical supplier contracts.",
    "risk_profiles": "Ten-dimension risk inputs per supplier.",
    "supplier_history": "Historical performance signals keyed by supplier id.",
}


class UnknownDatasetError(KeyError):
    """Raised when a requested dataset name is not on the allow list."""


def _dataset_path(name: str) -> Path:
    if name not in DEMO_DATASET_ALLOWLIST:
        raise UnknownDatasetError(name)
    path = (DATA_DIR / f"{name}.json").resolve()
    if DATA_DIR.resolve() not in path.parents:
        raise UnknownDatasetError(name)
    return path


def list_datasets() -> list[dict[str, Any]]:
    """Summarise the available demo datasets."""
    summaries: list[dict[str, Any]] = []
    for name in sorted(DEMO_DATASET_ALLOWLIST):
        path = _dataset_path(name)
        summary: dict[str, Any] = {
            "name": name,
            "description": _DESCRIPTIONS.get(name, ""),
            "available": path.is_file(),
        }
        if path.is_file():
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                summary["records"] = len(payload) if hasattr(payload, "__len__") else 0
                summary["kind"] = type(payload).__name__
            except (OSError, ValueError):
                summary["available"] = False
                summary["records"] = 0
        summaries.append(summary)
    return summaries


def load_dataset(name: str) -> Any:
    """Load a dataset by name, raising :class:`UnknownDatasetError` if invalid."""
    path = _dataset_path(name)
    if not path.is_file():
        raise FileNotFoundError(name)
    return json.loads(path.read_text(encoding="utf-8"))
