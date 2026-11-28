---
name: negotiation_strategy_skill
description: >
  Formulates negotiation strategies and computes target price benchmarks for procurement.
  Used by the Negotiation Agent to guide buyer-supplier negotiations.
---

# Negotiation Strategy Skill

## Goal
Generate a data-driven negotiation strategy including target price, walk-away price,
key leverage points, and recommended concession sequencing.

## Instructions
1. Accept supplier scorecard, RFQ analysis, and market benchmark data as input.
2. Compute target price and walk-away threshold via `scripts/target_price.py`.
3. Identify top leverage points (e.g., volume, payment terms, multi-year contracts).
4. Return a `NegotiationSchema` object with the recommended strategy.

## Constraints
- Target price must be justified by market data or historical benchmarks.
- Do not recommend strategies that violate regulatory or ethical guidelines.
- Output must conform to `schemas/negotiation.py`.

## Examples
- Input: `Scorecard` + `RFQAnalysis` + market index data.
- Output: `NegotiationStrategy` with target price and recommended tactics.
