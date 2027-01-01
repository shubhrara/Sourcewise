"""Rules the risk engine must follow for every valid input, not just for examples."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from skills.risk_assessment_skill.scripts.risk_engine import (
    DEFAULT_RISK_WEIGHTS,
    SUPPLIED_DIMENSION_FIELDS,
    RiskInput,
    assess_supplier_risk,
)

FIELDS = list(SUPPLIED_DIMENSION_FIELDS.values())
SCORES = st.lists(
    st.floats(min_value=0, max_value=10, allow_nan=False), min_size=10, max_size=10
)


def _assess(scores):
    return assess_supplier_risk(
        RiskInput(supplier_id="S", supplier_name="S", **dict(zip(FIELDS, scores, strict=True)))
    )


def test_the_ten_weights_sum_to_one():
    assert len(DEFAULT_RISK_WEIGHTS) == 10
    assert sum(DEFAULT_RISK_WEIGHTS.values()) == pytest.approx(1.0, abs=1e-12)


@pytest.mark.parametrize(
    "score,rating",
    [(29.9, "Low"), (30, "Medium"), (49.9, "Medium"), (50, "High"), (69.9, "High"), (70, "Critical")],
)
def test_rating_changes_exactly_at_each_limit(score, rating):
    result = _assess([score / 10] * 10)
    assert result.overall_risk_score == pytest.approx(score)
    assert result.overall_risk_rating == rating


@given(SCORES)
def test_the_total_is_always_between_0_and_100(scores):
    assert 0 <= _assess(scores).overall_risk_score <= 100


@given(SCORES, st.integers(0, 9), st.floats(min_value=0, max_value=10))
def test_making_one_risk_worse_never_lowers_the_total(scores, index, other):
    lower, higher = list(scores), list(scores)
    lower[index], higher[index] = sorted((scores[index], other))
    assert _assess(higher).overall_risk_score >= _assess(lower).overall_risk_score
