"""
seed_mcp_data.py

Populate the artefacts the MCP filesystem tools serve:

    data/supplier_profiles/<supplier_id>.md   read by get_supplier_profile
    data/rfq_templates/<name>.md              read by load_rfq_template

Both directories were empty, so two of the six MCP tools could only ever return
"not found". The generated profiles are derived from the same catalogue mapping
used by ``get_supplier_procurement_inputs``, so the narrative and structured
views of a supplier cannot drift apart.

The script is idempotent: re-running it rewrites the files in place.

Usage:
    python scripts/seed_mcp_data.py
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.database import get_db_connection  # noqa: E402
from mcp_server.config import RFQ_TEMPLATES_DIR, SUPPLIER_PROFILES_DIR  # noqa: E402
from mcp_server.db_service import get_supplier_procurement_inputs  # noqa: E402


def _all_supplier_ids() -> list[int]:
    with get_db_connection() as conn:
        rows = conn.execute("SELECT supplier_id FROM suppliers ORDER BY supplier_id").fetchall()
    return [row[0] for row in rows]


def _profile_markdown(model: dict) -> str:
    scores = model["scores"]
    certs = "\n".join(f"- {c}" for c in model["certifications"]) or "- None on record"
    source = model["source"]
    return f"""# {model['supplier_name']}

**Supplier ID:** {model['supplier_id']}
**Location:** {model['city']}, {model['region']}, {model['country']}
**Industry:** {model['industry']}
**Years in business:** {model['years_in_business']}
**Credit rating (derived):** {model['credit_rating']}
**Trust score:** {source['trust_score']}

## Capability scores

| Dimension | Score |
| --- | --- |
| Quality | {scores['quality']} |
| Delivery | {scores['delivery']} |
| Capacity | {scores['capacity']} |
| Financial | {scores['financial']} |
| Compliance | {scores['compliance']} |

## Certifications

{certs}

## Product categories

{', '.join(source['product_categories']) or 'Not recorded'}

## Data provenance

- Source: `{source['data_source']}` (catalogue supplier id {source['catalogue_supplier_id']})
- Product records: {source['product_count']}
- Derived fields: {', '.join(source['derived_fields'])}
- {source['note']}
"""


STANDARD_RFQ_TEMPLATE = """# Standard RFQ Template

## Buyer details

- **Buyer:** [Buyer organisation]
- **RFQ reference:** [RFQ-YYYY-NNN]
- **Issue date:** [Date]
- **Response deadline:** [Date]

## Requirement

- **Item / service:** [Description]
- **Quantity:** [Units]
- **Delivery destination:** [City, Country]
- **Required delivery date:** [Date]

## Commercial terms

- **Target unit price:** [Amount, currency]
- **Target payment terms:** [Days]
- **Required incoterms:** [DDP / FOB / EXW]
- **Currency:** [ISO code]
- **Price validity:** [Days]

## Mandatory supplier information

1. Unit price and price break table by volume.
2. Minimum order quantity (MOQ).
3. Committed lead time in days from purchase order.
4. Payment terms offered.
5. Applicable certifications with certificate references.
6. Warranty and defect remedy terms.

## Evaluation criteria

| Criterion | Weight |
| --- | --- |
| Commercial competitiveness | 35% |
| Technical compliance | 25% |
| Delivery performance | 20% |
| Quality and certifications | 15% |
| Risk profile | 5% |

## Submission instructions

Submit one response per line item. Late or incomplete responses that omit a
mandatory field are recorded as non-compliant rather than disqualified.
"""


def main() -> None:
    SUPPLIER_PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    RFQ_TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)

    written = 0
    for supplier_id in _all_supplier_ids():
        model = get_supplier_procurement_inputs(supplier_id)
        if not model:
            continue
        path = SUPPLIER_PROFILES_DIR / f"{supplier_id}.md"
        path.write_text(_profile_markdown(model), encoding="utf-8")
        written += 1

    template_path = RFQ_TEMPLATES_DIR / "standard_rfq.md"
    template_path.write_text(STANDARD_RFQ_TEMPLATE, encoding="utf-8")

    print(f"Wrote {written} supplier profiles to {SUPPLIER_PROFILES_DIR}")
    print(f"Wrote RFQ template to {template_path}")


if __name__ == "__main__":
    main()
