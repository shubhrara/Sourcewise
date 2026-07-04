---
name: supplier_scoring_skill
description: >
  Computes a weighted composite score for a supplier based on multiple evaluation dimensions.
  Used by the Supplier Agent to rank and compare suppliers objectively.
---

# Supplier Scoring Skill

## Goal
Produce a normalized weighted score for a supplier across dimensions such as quality,
delivery, pricing, compliance, and sustainability.

## Instructions
1. Accept a `SupplierProfile` and a `ScorecardSchema` weight configuration as input.
2. Evaluate each scoring dimension using available data and heuristics.
3. Apply configured weights via `scripts/weighted_score.py`.
4. Return a `ScorecardSchema` object with individual and composite scores.

## Constraints
- Weights must sum to 1.0; validate before scoring.
- Scores must fall in the range [0, 100].
- Missing dimensions should be scored as 0 with a flag, not skipped.

## Examples
- Input: `SupplierProfile` + `{"quality": 0.3, "delivery": 0.25, "price": 0.25, "compliance": 0.2}`
- Output: `Scorecard` with per-dimension scores and a `composite_score`.
