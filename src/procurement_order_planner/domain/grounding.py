"""Grounding rule: every number in a recommendation must be reproducible from data-port values
via the deterministic computations. An `escalate` carries no numbers. This is the check that makes
"no invented number" verifiable (it is also what the equivalence test leans on)."""

from __future__ import annotations

from procurement_order_planner.domain.compute import landed_cost
from procurement_order_planner.domain.models import Recommendation


def numbers_grounded(rec: Recommendation) -> bool:
    if rec.status == "escalate":
        # An escalation asserts no numbers.
        return rec.landed_cost is None and rec.order_quantity is None and rec.supplier is None
    if rec.unit_price is None or rec.order_quantity is None or rec.fx_rate is None or rec.landed_cost is None:
        return False
    # landed_cost must be exactly the deterministic function of the data-port values.
    return rec.landed_cost == landed_cost(rec.unit_price, rec.order_quantity, rec.fx_rate)
