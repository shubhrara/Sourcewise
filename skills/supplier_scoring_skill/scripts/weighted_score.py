"""
weighted_score.py

Deterministic helper functions and classes for the supplier_scoring_skill.
Handles weighted score calculations, normalisation, category-specific weights,
benchmark comparison, ranking with tie-breaking, score explanation generation,
recommendation tiering, and multi-supplier comparisons.

Design principles:
  - Pure Python only. No LLM calls. No API calls. No file I/O.
  - Every function is modular, documented, and independently testable.
  - Uses dataclasses for clean, type-safe structured inputs and outputs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


# ---------------------------------------------------------------------------
# Section 1 — Predefined Categories and Default Weights
# ---------------------------------------------------------------------------
# Standard dimensions used: quality, delivery, capacity, financial, compliance.
# Category-specific weighting maps allow custom prioritization based on the item.

DEFAULT_CATEGORY_WEIGHTS: dict[str, dict[str, float]] = {
    "direct_materials": {
        "quality": 0.35,
        "delivery": 0.25,
        "capacity": 0.20,
        "compliance": 0.10,
        "financial": 0.10,
    },
    "logistics_services": {
        "delivery": 0.40,
        "quality": 0.20,
        "capacity": 0.20,
        "compliance": 0.10,
        "financial": 0.10,
    },
    "software_it": {
        "compliance": 0.35,
        "quality": 0.25,
        "financial": 0.15,
        "delivery": 0.15,
        "capacity": 0.10,
    },
    "critical_components": {
        "quality": 0.40,
        "capacity": 0.20,
        "compliance": 0.15,
        "financial": 0.15,
        "delivery": 0.10,
    },
    "general_commodities": {
        "delivery": 0.25,
        "quality": 0.25,
        "capacity": 0.20,
        "financial": 0.15,
        "compliance": 0.15,
    },
}

# Industry Benchmarks for comparison (Target scores out of 100)
DEFAULT_BENCHMARKS: dict[str, float] = {
    "quality": 85.0,
    "delivery": 80.0,
    "capacity": 75.0,
    "financial": 70.0,
    "compliance": 85.0,
}


# ---------------------------------------------------------------------------
# Section 2 — Input and Output Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class ScorecardInput:
    """
    Structured input representation of a single supplier's dimensional scores.
    """
    supplier_id: str
    supplier_name: str
    scores: dict[str, float]  # e.g., {"quality": 90.0, "delivery": 85.0, ...}
    confidence_pct: float = 100.0  # Optional confidence indicator (0.0 to 100.0)
    raw_metrics: dict[str, Any] = field(default_factory=dict)  # Contextual values


@dataclass
class ScoreDetail:
    """
    Scoring details for a single dimension.
    """
    dimension: str
    raw_score: float
    normalized_score: float
    weight: float
    weighted_score: float
    benchmark: float
    variance: float
    explanation: str


@dataclass
class SupplierScorecard:
    """
    Complete scoring analysis for a single supplier.
    """
    supplier_id: str
    supplier_name: str
    category: str
    dimension_scores: dict[str, ScoreDetail]
    composite_score: float
    overall_label: str
    recommendation_tier: str
    recommendation_reason: str
    confidence_score: float
    strengths: list[str]
    weaknesses: list[str]

    def to_dict(self) -> dict[str, Any]:
        """
        Convert scorecard to a dictionary for backward compatibility.
        """
        return {
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier_name,
            "category": self.category,
            "dimension_scores": {
                k: {
                    "raw_score": v.raw_score,
                    "normalized_score": v.normalized_score,
                    "weight": v.weight,
                    "weighted_score": v.weighted_score,
                    "benchmark": v.benchmark,
                    "variance": v.variance,
                    "explanation": v.explanation,
                }
                for k, v in self.dimension_scores.items()
            },
            "composite_score": self.composite_score,
            "overall_label": self.overall_label,
            "recommendation_tier": self.recommendation_tier,
            "recommendation_reason": self.recommendation_reason,
            "confidence_score": self.confidence_score,
            "strengths": self.strengths,
            "weaknesses": self.weaknesses,
        }


@dataclass
class SupplierComparisonReport:
    """
    Comparison and ranking report for multiple suppliers.
    """
    category: str
    scorecards: list[SupplierScorecard]  # Sorted from highest to lowest rank
    rankings: list[dict[str, Any]]       # Flat ranking representation
    comparison_matrix: dict[str, dict[str, float]]  # Dimension -> SupplierID -> Score
    tie_breaker_applied: bool
    tie_breaker_details: str

    def to_dict(self) -> dict[str, Any]:
        """
        Convert report to a dictionary for backward compatibility.
        """
        return {
            "category": self.category,
            "scorecards": [s.to_dict() for s in self.scorecards],
            "rankings": self.rankings,
            "comparison_matrix": self.comparison_matrix,
            "tie_breaker_applied": self.tie_breaker_applied,
            "tie_breaker_details": self.tie_breaker_details,
        }


# ---------------------------------------------------------------------------
# Section 3 — Validation Helpers
# ---------------------------------------------------------------------------

def validate_input_data(
    supplier_data: ScorecardInput,
    weights: dict[str, float],
) -> list[str]:
    """
    Validate supplier scores and weight configurations.
    Returns a list of error strings. If list is empty, validation passed.
    """
    errors: list[str] = []

    # Check supplier identifier fields
    if not supplier_data.supplier_id.strip():
        errors.append("Supplier ID cannot be empty.")
    if not supplier_data.supplier_name.strip():
        errors.append("Supplier Name cannot be empty.")

    # Validate scores range
    for dim, score in supplier_data.scores.items():
        if score < 0.0 or score > 100.0:
            errors.append(f"Score for dimension '{dim}' must be between 0.0 and 100.0. Got: {score}")

    # Validate weights are positive
    for dim, weight in weights.items():
        if weight < 0.0:
            errors.append(f"Weight for dimension '{dim}' cannot be negative. Got: {weight}")

    # Check weight alignment with supplier dimensions
    for dim in weights:
        if dim not in supplier_data.scores:
            errors.append(f"Weight configured for '{dim}', but no corresponding score exists.")

    # Validate weight sum (within float tolerances)
    weight_sum = sum(weights.values())
    if abs(weight_sum - 1.0) > 1e-4:
        errors.append(f"Scoring weights must sum to 1.0 (or 100%). Current sum: {weight_sum}")

    # Validate confidence range
    if supplier_data.confidence_pct < 0.0 or supplier_data.confidence_pct > 100.0:
        errors.append(f"Confidence percentage must be between 0.0 and 100.0. Got: {supplier_data.confidence_pct}")

    return errors


# ---------------------------------------------------------------------------
# Section 4 — Normalisation Helpers
# ---------------------------------------------------------------------------

def absolute_normalisation(score: float) -> float:
    """
    Normalize score to absolute bounds [0, 100].
    """
    return max(0.0, min(100.0, float(score)))


def benchmark_normalisation(score: float, benchmark: float) -> float:
    """
    Normalize score relative to a benchmark target.
    Score exactly equal to benchmark returns 100.0.
    """
    if benchmark <= 0.0:
        return absolute_normalisation(score)
    normalized = (score / benchmark) * 100.0
    return max(0.0, min(120.0, normalized))  # Cap relative score at 120.0


def min_max_normalisation(score: float, min_val: float, max_val: float) -> float:
    """
    Perform Min-Max scaling to map a raw score to the [0, 100] range.
    """
    if abs(max_val - min_val) < 1e-6:
        return 50.0  # Equal values get middle score
    normalized = ((score - min_val) / (max_val - min_val)) * 100.0
    return max(0.0, min(100.0, normalized))


# ---------------------------------------------------------------------------
# Section 5 — Scoring Core Calculations
# ---------------------------------------------------------------------------

def generate_score_explanation(
    dimension: str,
    score: float,
    benchmark: float,
    variance: float,
) -> str:
    """
    Generate a deterministic natural language explanation of a score vs its benchmark.
    """
    if abs(variance) < 1e-2:
        return f"Supplier meets the benchmark target of {benchmark:.1f} exactly."
    elif variance > 0.0:
        return f"Supplier exceeds the benchmark target of {benchmark:.1f} by {variance:+.1f} points, reflecting strong performance."
    else:
        return f"Supplier fails to meet the benchmark target of {benchmark:.1f} by {variance:+.1f} points, indicating room for improvement."


def get_recommendation_tier(composite_score: float, critical_risk: bool = False) -> tuple[str, str]:
    """
    Determine the procurement recommendation tier based on score thresholds
    and critical risk flags.
    """
    if critical_risk:
        return "Do Not Approve", f"Critical risk flags detected despite a composite score of {composite_score:.1f}."

    if composite_score >= 85.0:
        return "Preferred Supplier", "Exceptional performance across all evaluation dimensions. highly recommended for strategic contracts."
    elif composite_score >= 70.0:
        return "Approved Supplier", "Consistent performance meeting procurement requirements. Approved for standard procurement activities."
    elif composite_score >= 50.0:
        return "Approved with Monitoring", "Marginal performance. Approved with continuous monitoring and regular reviews."
    elif composite_score >= 35.0:
        return "Conditional Approval", "Underperforming supplier. Approved conditionally on implementing an improvement plan."
    else:
        return "Do Not Approve", "Supplier fails to meet minimum procurement standards. Sourcing alternatives should be identified."


def score_to_label(score: float) -> str:
    """
    Convert score to standard performance band.
    """
    if score >= 85.0:
        return "Excellent"
    elif score >= 70.0:
        return "Good"
    elif score >= 50.0:
        return "Acceptable"
    elif score >= 30.0:
        return "Poor"
    return "Critical"


def evaluate_strengths_and_weaknesses(
    dimension_scores: dict[str, ScoreDetail],
) -> tuple[list[str], list[str]]:
    """
    Identify strengths (variance > 5.0 and score >= 80) and weaknesses (variance < -5.0 or score < 50).
    """
    strengths: list[str] = []
    weaknesses: list[str] = []

    for dim, detail in dimension_scores.items():
        if detail.variance >= 5.0 and detail.normalized_score >= 80.0:
            strengths.append(f"{dim.title()} (Score: {detail.normalized_score:.1f}, Benchmark: {detail.benchmark:.1f})")
        elif detail.variance <= -5.0 or detail.normalized_score < 50.0:
            weaknesses.append(f"{dim.title()} (Score: {detail.normalized_score:.1f}, Benchmark: {detail.benchmark:.1f})")

    return strengths, weaknesses


def compute_weighted_scorecard(
    supplier_data: ScorecardInput,
    category: str = "general_commodities",
    custom_weights: dict[str, float] | None = None,
    custom_benchmarks: dict[str, float] | None = None,
    critical_risk: bool = False,
) -> SupplierScorecard:
    """
    Compute scores, variance, explanations, and generate the SupplierScorecard.
    """
    # 1. Resolve weights and benchmarks
    weights = custom_weights or DEFAULT_CATEGORY_WEIGHTS.get(category, DEFAULT_CATEGORY_WEIGHTS["general_commodities"])
    benchmarks = custom_benchmarks or DEFAULT_BENCHMARKS

    # Align dimensions and fill missing weights with 0
    weights_aligned = {dim: weights.get(dim, 0.0) for dim in supplier_data.scores}
    weight_sum = sum(weights_aligned.values())
    if weight_sum > 0:
        # Scale to ensure they sum to 1.0 if not validated or slightly off
        weights_aligned = {k: v / weight_sum for k, v in weights_aligned.items()}
    else:
        # Equal distribution if weight sum is 0
        weights_aligned = {k: 1.0 / len(supplier_data.scores) for k in supplier_data.scores}

    # 2. Perform dimensional evaluations
    dimension_scores: dict[str, ScoreDetail] = {}
    composite_score = 0.0

    for dim, score in supplier_data.scores.items():
        norm_score = absolute_normalisation(score)
        weight = weights_aligned.get(dim, 0.0)
        weighted_val = norm_score * weight
        composite_score += weighted_val

        benchmark = benchmarks.get(dim, 80.0)
        variance = norm_score - benchmark
        explanation = generate_score_explanation(dim, norm_score, benchmark, variance)

        dimension_scores[dim] = ScoreDetail(
            dimension=dim,
            raw_score=score,
            normalized_score=norm_score,
            weight=weight,
            weighted_score=weighted_val,
            benchmark=benchmark,
            variance=variance,
            explanation=explanation,
        )

    composite_score = round(composite_score, 2)
    overall_label = score_to_label(composite_score)
    tier, reason = get_recommendation_tier(composite_score, critical_risk)
    strengths, weaknesses = evaluate_strengths_and_weaknesses(dimension_scores)

    return SupplierScorecard(
        supplier_id=supplier_data.supplier_id,
        supplier_name=supplier_data.supplier_name,
        category=category,
        dimension_scores=dimension_scores,
        composite_score=composite_score,
        overall_label=overall_label,
        recommendation_tier=tier,
        recommendation_reason=reason,
        confidence_score=supplier_data.confidence_pct,
        strengths=strengths,
        weaknesses=weaknesses,
    )


# ---------------------------------------------------------------------------
# Section 6 — Multi-Supplier Comparison and Ranking
# ---------------------------------------------------------------------------

def compare_and_rank_suppliers(
    supplier_list: list[ScorecardInput],
    category: str = "general_commodities",
    custom_weights: dict[str, float] | None = None,
    custom_benchmarks: dict[str, float] | None = None,
    tie_breaker_dimensions: list[str] | None = None,
) -> SupplierComparisonReport:
    """
    Compare multiple suppliers, apply tie-breaking rules, rank them, and return a report.
    
    Tie-breaking rules logic:
      If composite scores are identical:
        1. Compare scores of tie-breaker dimensions in order.
        2. Compare confidence scores.
        3. Sort alphabetically by supplier name as a final fall-back.
    """
    # 1. Calculate scorecard for each supplier
    scorecards = [
        compute_weighted_scorecard(sup, category, custom_weights, custom_benchmarks)
        for sup in supplier_list
    ]

    # Resolve tie-breaker dimensions hierarchy
    tb_dims = tie_breaker_dimensions or ["quality", "delivery", "compliance"]

    # 2. Sorting custom key for ranking (descending order)
    # Higher scores/confidence are better, so we negate them to sort in normal order
    # or use sorting parameters appropriately. We'll use a sort helper function.
    tie_breaker_applied = False
    tie_breaker_details_list: list[str] = []

    def sorting_key(sc: SupplierScorecard) -> tuple[float, list[float], float, str]:
        # Priority 1: Composite score (higher is better)
        p1 = sc.composite_score
        # Priority 2: Tie-breaker dimension scores (higher is better)
        p2 = [sc.dimension_scores.get(dim).normalized_score if dim in sc.dimension_scores else 0.0 for dim in tb_dims]
        # Priority 3: Confidence score (higher is better)
        p3 = sc.confidence_score
        # Priority 4: Supplier Name (alphabetical sorting as final tie-breaker, ascending order)
        p4 = sc.supplier_name.lower()
        return (p1, p2, p3, p4)

    # Manual detection of ties for reporting purposes
    # Before sorting, let's group by composite score
    by_score: dict[float, list[SupplierScorecard]] = {}
    for sc in scorecards:
        by_score.setdefault(sc.composite_score, []).append(sc)

    for score_val, tied_group in by_score.items():
        if len(tied_group) > 1:
            tie_breaker_applied = True
            names = ", ".join([sc.supplier_name for sc in tied_group])
            tie_breaker_details_list.append(
                f"Tie detected at composite score {score_val:.2f} between suppliers: {names}."
            )

    # Sort using custom key (descending composite score, descending tie breakers, descending confidence, ascending name)
    # To achieve descending for numbers and ascending for strings, we can implement custom comparator or sort with multiple passes.
    # Python's Timsort is stable. So we can do:
    # 1. Sort by name descending
    scorecards.sort(key=lambda x: x.supplier_name.lower(), reverse=True)
    # 2. Sort by confidence ascending
    scorecards.sort(key=lambda x: x.confidence_score)
    # 3. Sort by tie-breaker dimensions ascending (from last to first priority)
    for i in reversed(range(len(tb_dims))):
        dim = tb_dims[i]
        scorecards.sort(key=lambda x: x.dimension_scores.get(dim).normalized_score if dim in x.dimension_scores else 0.0)
    # 4. Sort by composite score ascending
    scorecards.sort(key=lambda x: x.composite_score)
    # 5. Reverse the whole list to get descending order
    scorecards.reverse()

    # 3. Build Flat rankings
    rankings: list[dict[str, Any]] = []
    for rank, sc in enumerate(scorecards, start=1):
        rankings.append({
            "rank": rank,
            "supplier_id": sc.supplier_id,
            "supplier_name": sc.supplier_name,
            "composite_score": sc.composite_score,
            "recommendation_tier": sc.recommendation_tier,
        })

    # 4. Build comparison matrix (Dimension -> SupplierID -> Score)
    comparison_matrix: dict[str, dict[str, float]] = {}
    if scorecards:
        all_dims = set()
        for sc in scorecards:
            all_dims.update(sc.dimension_scores.keys())

        for dim in all_dims:
            comparison_matrix[dim] = {}
            for sc in scorecards:
                val = sc.dimension_scores.get(dim).normalized_score if dim in sc.dimension_scores else 0.0
                comparison_matrix[dim][sc.supplier_id] = val

    tie_details_summary = (
        " / ".join(tie_breaker_details_list)
        if tie_breaker_applied
        else "No ties detected. Suppliers ranked uniquely by composite score."
    )

    return SupplierComparisonReport(
        category=category,
        scorecards=scorecards,
        rankings=rankings,
        comparison_matrix=comparison_matrix,
        tie_breaker_applied=tie_breaker_applied,
        tie_breaker_details=tie_details_summary,
    )
