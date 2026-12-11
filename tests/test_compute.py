from __future__ import annotations

from datetime import date

from procurement_order_planner.domain.compute import (
    estimate_delivery,
    landed_cost,
    max_affordable_quantity,
    order_quantity,
    required_quantity,
)
from procurement_order_planner.domain.models import InventoryRecord, Requisition


def _req(**kw: object) -> Requisition:
    base: dict[str, object] = {"sku": "SKU-1", "intent": "one_off_buy"}
    base.update(kw)
    return Requisition(**base)  # type: ignore[arg-type]


def test_required_quantity_one_off() -> None:
    assert required_quantity(_req(intent="one_off_buy", quantity=50), None) == 50


def test_required_quantity_reorder_to_target() -> None:
    inv = InventoryRecord(sku="SKU-1", on_hand=10, reorder_point=50, safety_stock=50)
    assert required_quantity(_req(intent="reorder_to_safety_stock"), inv) == 90  # 100 target - 10


def test_required_quantity_reorder_already_stocked() -> None:
    inv = InventoryRecord(sku="SKU-1", on_hand=200, reorder_point=50, safety_stock=50)
    assert required_quantity(_req(intent="reorder_to_safety_stock"), inv) == 0


def test_order_quantity_rounds_up_to_moq() -> None:
    assert order_quantity(50, 100) == 100
    assert order_quantity(150, 100) == 150


def test_max_affordable_quantity_respects_moq() -> None:
    assert max_affordable_quantity(2000, 10.0, 100) == 200
    assert max_affordable_quantity(2000, 9.5, 500) == 0  # 210 units < MOQ 500


def test_landed_cost_rounds() -> None:
    assert landed_cost(11.0, 100, 0.92) == 1012.0


def test_estimate_delivery() -> None:
    assert estimate_delivery(date(2026, 12, 11), 10) == date(2026, 12, 21)
