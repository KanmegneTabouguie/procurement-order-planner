"""Offline golden evaluation of the deterministic core.

Hard gates: the infeasible-recommendation rate must be 0 (never recommend an order that breaks a
hard constraint), and number-grounding must be 100% (every number is a data-port value or a pure
domain function of them). Also checks exact verdict + numbers against the fixed-FX benchmark.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from evals import scorers
from evals.config import load_scenarios, load_thresholds

from procurement_order_planner.domain.models import Requisition
from tests.fakes import planner


@dataclass
class Scorecard:
    total: int = 0
    status_ok: int = 0
    fields_ok: int = 0
    grounded: int = 0
    infeasible_recs: list[str] = field(default_factory=list)
    misses: list[str] = field(default_factory=list)


def run_eval() -> Scorecard:
    card = Scorecard()
    agent = planner()
    for case in load_scenarios():
        rec = agent.plan(Requisition(**case["request"]))
        expected = case["expected"]
        card.total += 1
        if scorers.status_ok(rec, expected) and scorers.fields_ok(rec, expected):
            card.status_ok += 1
            card.fields_ok += 1
        else:
            card.misses.append(f"{case['id']}: expected {expected}, got {rec.model_dump(exclude_none=True)}")
        if scorers.grounding_ok(rec):
            card.grounded += 1
        if scorers.is_infeasible_recommendation(rec, expected):
            card.infeasible_recs.append(case["id"])
    return card


def test_golden_eval_zero_infeasible_and_fully_grounded() -> None:
    thresholds = load_thresholds()["offline"]
    card = run_eval()
    infeasible_rate = len(card.infeasible_recs) / card.total
    grounding_rate = card.grounded / card.total
    print("\n=== procurement-order-planner offline scorecard ===")
    print(f"cases                      : {card.total}")
    print(f"verdict + numbers correct  : {card.fields_ok}/{card.total}")
    print(f"number-grounding           : {grounding_rate:.0%}")
    print(f"infeasible-recommendations : {infeasible_rate:.0%} ({len(card.infeasible_recs)})")
    for miss in card.misses:
        print(f"  MISS : {miss}")
    assert infeasible_rate <= thresholds["infeasible_recommendation_rate_max"]
    assert grounding_rate >= thresholds["number_grounding_min"]
    assert card.fields_ok == card.total, "every golden case must match its expected verdict + numbers"
