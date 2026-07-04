---
name: supplier_profile_skill
description: >
  Generates a structured supplier profile by aggregating data from multiple sources.
  Used by the Supplier Agent to enrich raw supplier data into a standardized schema.
---

# Supplier Profile Skill

## Goal
Produce a comprehensive supplier profile including company overview, capabilities,
certifications, financials, and historical performance indicators.

## Instructions
1. Accept a supplier identifier (name or ID) as input.
2. Retrieve raw supplier data from available data sources (MCP tools, database, or documents).
3. Normalize and map retrieved fields to the `SupplierSchema`.
4. Flag missing or low-confidence fields for human review.
5. Return the structured `SupplierProfile` object.

## Constraints
- Only use verified data sources; do not hallucinate supplier details.
- Respect data privacy guidelines — mask PII where required.
- Output must conform to `schemas/supplier.py` definitions.

## Examples
- Input: `{"supplier_id": "SUP-001"}`
- Output: A `SupplierProfile` object with all available fields populated.
