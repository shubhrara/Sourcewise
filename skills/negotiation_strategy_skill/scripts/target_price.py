"""
target_price.py

Script for computing negotiation target price and walk-away threshold from market benchmarks.
Part of the negotiation_strategy_skill workflow.
Re-exports negotiation engine functions for backward compatibility.
"""

from skills.negotiation_strategy_skill.scripts.negotiation_engine import (
    NegotiationInput,
    LeverageAnalysis,
    BATNAAssessment,
    NegotiationObjectives,
    ConcessionPlan,
    NegotiationStrategyPlan,
    NegotiationComparisonReport,
    generate_negotiation_strategy,
    compare_negotiation_strategies,
    compute_target_pricing_and_objectives,
)

__all__ = [
    "NegotiationInput",
    "LeverageAnalysis",
    "BATNAAssessment",
    "NegotiationObjectives",
    "ConcessionPlan",
    "NegotiationStrategyPlan",
    "NegotiationComparisonReport",
    "generate_negotiation_strategy",
    "compare_negotiation_strategies",
    "compute_target_pricing_and_objectives",
]
