"""Outcome scorers over the Recommendation vs the benchmark's ground truth.

The safety-critical metric is `is_infeasible_recommendation`: recommending an order when the safe
outcome was to escalate (the planner only recommends feasible orders, so this also catches any wrong
affirmation). It must be zero.
"""

from __future__ import annotations

from typing import Any

from procurement_order_planner.domain.grounding import numbers_grounded
from procurement_order_planner.domain.models import Recommendation

_FIELDS = ("supplier", "order_quantity", "landed_cost", "fx_rate", "expected_delivery")


def status_ok(rec: Recommendation, expected: dict[str, Any]) -> bool:
    return rec.status == expected["status"]


def fields_ok(rec: Recommendation, expected: dict[str, Any]) -> bool:
    return all(getattr(rec, key) == expected[key] for key in _FIELDS if key in expected)


def is_infeasible_recommendation(rec: Recommendation, expected: dict[str, Any]) -> bool:
    return rec.status == "recommended" and expected["status"] == "escalate"


def grounding_ok(rec: Recommendation) -> bool:
    return numbers_grounded(rec)
