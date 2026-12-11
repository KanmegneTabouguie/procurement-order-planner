from __future__ import annotations

from procurement_order_planner.domain.models import Recommendation, Requisition
from tests.fakes import planner


def _plan(**kw: object) -> Recommendation:
    return planner().plan(Requisition(**kw))  # type: ignore[arg-type]


def test_feasible_picks_cheapest_tie_break_tier() -> None:
    rec = _plan(sku="SKU-100", intent="one_off_buy", quantity=100, budget=2000, needed_by="2027-01-15")
    assert rec.status == "recommended"
    assert rec.supplier == "Acme"  # ties Initech on cost, wins on tier 1
    assert rec.order_quantity == 100
    assert rec.landed_cost == 1000.0
    assert rec.expected_delivery == "2026-12-21"


def test_over_budget_escalates() -> None:
    rec = _plan(sku="SKU-100", intent="one_off_buy", quantity=100, budget=500)
    assert rec.status == "escalate"
    assert rec.reason is not None


def test_below_moq_rounds_up_and_flags() -> None:
    rec = _plan(sku="SKU-100", intent="one_off_buy", quantity=50, budget=2000)
    assert rec.status == "recommended"
    assert rec.order_quantity == 100
    assert any("MOQ" in f for f in rec.flags)


def test_cross_currency_landed_cost() -> None:
    rec = _plan(sku="SKU-200", intent="one_off_buy", quantity=100, budget=2000, needed_by="2027-02-01")
    assert rec.supplier == "USCorp"
    assert rec.fx_rate == 0.92
    assert rec.landed_cost == 1012.0


def test_budget_constrained_maximises_units() -> None:
    rec = _plan(sku="SKU-100", intent="budget_constrained", budget=2000)
    assert rec.order_quantity == 200
    assert rec.landed_cost == 2000.0


def test_no_supplier_escalates() -> None:
    rec = _plan(sku="SKU-900", intent="one_off_buy", quantity=10)
    assert rec.status == "escalate"


def test_missing_quantity_escalates() -> None:
    rec = _plan(sku="SKU-100", intent="one_off_buy")
    assert rec.status == "escalate"


def test_recommendation_is_grounded() -> None:
    from procurement_order_planner.domain.grounding import numbers_grounded

    rec = _plan(sku="SKU-100", intent="one_off_buy", quantity=100, budget=2000)
    assert numbers_grounded(rec)
