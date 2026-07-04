---
name: procurement_report_skill
description: >
  Generates a comprehensive procurement recommendation report by consolidating outputs
  from all specialist agents. Used by the Recommendation Agent to produce the final deliverable.
---

# Procurement Report Skill

## Goal
Compile a structured, human-readable procurement report that summarizes supplier
evaluations, RFQ analysis, negotiation strategy, and risk assessment into an
actionable recommendation.

## Instructions
1. Accept consolidated outputs: `SupplierProfile`, `Scorecard`, `RFQAnalysis`,
   `NegotiationStrategy`, and `RiskReport` as input.
2. Generate the report using `scripts/export_report.py`.
3. Include an executive summary, ranked supplier shortlist, and recommended award.
4. Return a `ReportSchema` object with both structured data and a formatted narrative.

## Constraints
- Report must include a clear recommendation with supporting rationale.
- All scores and assessments must be traceable to source data.
- Output must conform to `schemas/report.py`.

## Examples
- Input: All agent outputs for a procurement event.
- Output: `ProcurementReport` in both JSON and Markdown/PDF format.
