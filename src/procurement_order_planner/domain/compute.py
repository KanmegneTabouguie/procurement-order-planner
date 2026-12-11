"""Pure deterministic computations. Every number in a Recommendation comes from here or a data-port.

The LLM never computes any of these; that is what makes "no invented number" structural.
"""

from __future__ import annotations

from datetime import date, timedelta

from procurement_order_planner.domain.models import InventoryRecord, Requisition


def required_quantity(req: Requisition, inventory: InventoryRecord | None) -> int:
    """Base quantity before applying a supplier's MOQ, by intent.

    budget_constrained returns 0 here: its quantity is maximised per supplier (see
    ``max_affordable_quantity``), because it depends on the supplier's price.
    """
    if req.intent == "one_off_buy":
        return max(0, req.quantity or 0)
    if req.intent == "reorder_to_safety_stock" and inventory is not None:
        target = inventory.reorder_point + inventory.safety_stock
        return max(0, target - inventory.on_hand)
    return 0


def order_quantity(base: int, moq: int) -> int:
    """Round the base quantity up to the supplier's MOQ."""
    return max(base, moq)


def max_affordable_quantity(budget: float, unit_landed: float, moq: int) -> int:
    """Most whole units within budget at a supplier's unit landed cost; 0 if below MOQ."""
    if unit_landed <= 0:
        return 0
    units = int(budget // unit_landed)
    return units if units >= moq else 0


def unit_landed_cost(unit_price: float, fx_rate: float) -> float:
    return round(unit_price * fx_rate, 2)


def landed_cost(unit_price: float, quantity: int, fx_rate: float) -> float:
    return round(unit_price * quantity * fx_rate, 2)


def estimate_delivery(today: date, lead_time_days: int) -> date:
    return today + timedelta(days=lead_time_days)
