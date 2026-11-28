---
name: rfq_analysis_skill
description: >
  Parses and evaluates supplier responses to a Request for Quotation (RFQ).
  Used by the RFQ Agent to assess compliance, pricing, and delivery terms.
---

# RFQ Analysis Skill

## Goal
Analyze supplier RFQ responses against defined evaluation criteria and produce a
structured comparison matrix with compliance flags and scoring.

## Instructions
1. Accept an RFQ document and one or more supplier quote responses as input.
2. Parse key fields: unit price, lead time, MOQ, payment terms, certifications.
3. Evaluate each response against RFQ requirements using `scripts/analyze_rfq.py`.
4. Produce an `RFQSchema` comparison object with per-supplier evaluations.

## Constraints
- Flag any mandatory fields missing from a supplier response.
- Do not infer or substitute missing pricing data.
- Output must conform to `schemas/rfq.py`.

## Examples
- Input: RFQ PDF + list of supplier quote documents.
- Output: `RFQAnalysis` with per-supplier compliance matrix and delta scores.
