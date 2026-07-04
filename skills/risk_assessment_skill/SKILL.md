---
name: risk_assessment_skill
description: >
  Evaluates procurement and supplier risks across financial, operational, geopolitical,
  and compliance dimensions. Used by the Risk Agent to produce a structured risk report.
---

# Risk Assessment Skill

## Goal
Produce a structured risk evaluation for a supplier or procurement scenario, including
risk scores, severity ratings, and mitigation recommendations.

## Instructions
1. Accept a `SupplierProfile`, `RFQAnalysis`, and optional external risk signals as input.
2. Evaluate risks across defined dimensions using `scripts/risk_evaluator.py`.
3. Assign severity levels (Low / Medium / High / Critical) to each risk factor.
4. Return a `RiskSchema` object with itemized risks and an overall risk rating.

## Constraints
- Do not dismiss risks without documented rationale.
- Always include at least one mitigation recommendation per identified risk.
- Output must conform to `schemas/risk.py`.

## Examples
- Input: `SupplierProfile` + geopolitical risk signals for the supplier's country.
- Output: `RiskReport` with dimension scores and overall risk classification.
