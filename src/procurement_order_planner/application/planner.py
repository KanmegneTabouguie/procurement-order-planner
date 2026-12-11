"""DeterministicPlanner: the no-LLM reference engine and the MVP-core.

Given a structured Requisition it executes the data-ports, computes every number deterministically,
filters feasible suppliers and ranks them, and returns a grounded Recommendation or an escalation.
The LangGraph/ReWOO agent (MVP-live) must produce the SAME recommendation for the same Requisition
(the equivalence gate), so this module is the single source of procurement truth.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from procurement_order_planner.application.ports import ClockPort, FxPort, ProcurementPort
from procurement_order_planner.domain.compute import (
    estimate_delivery,
    landed_cost,
    max_affordable_quantity,
    order_quantity,
    required_quantity,
    unit_landed_cost,
)
from procurement_order_planner.domain.models import (
    Provenance,
    Recommendation,
    Requisition,
    SupplierOffer,
)


@dataclass
class _Candidate:
    offer: SupplierOffer
    base_quantity: int
    order_quantity: int
    fx_rate: float
    landed_cost: float
    eta: date
    feasible: bool
    fail_reasons: list[str] = field(default_factory=list)


def _escalate(reason: str) -> Recommendation:
    return Recommendation(status="escalate", feasible=False, reason=reason)


@dataclass
class DeterministicPlanner:
    procurement: ProcurementPort
    fx: FxPort
    clock: ClockPort

    def plan(self, req: Requisition) -> Recommendation:
        if req.intent == "one_off_buy" and not req.quantity:
            return _escalate("one_off_buy requires a quantity")
        if req.intent == "budget_constrained" and req.budget is None:
            return _escalate("budget_constrained requires a budget")

        suppliers = self.procurement.get_suppliers(req.sku)
        if not suppliers:
            return _escalate(f"no supplier for SKU {req.sku}")

        inventory = self.procurement.get_inventory(req.sku)
        today = self.clock.today()

        base = 0
        if req.intent in ("one_off_buy", "reorder_to_safety_stock"):
            base = required_quantity(req, inventory)
            if base <= 0:
                return _escalate("nothing to order (stock already at or above target)")

        candidates = [self._evaluate(req, offer, base, today) for offer in suppliers]
        feasible = [c for c in candidates if c.feasible]
        if not feasible:
            return _escalate(_infeasible_reason(candidates))

        best = self._rank(req, feasible)
        return self._recommend(req, best)

    def _evaluate(self, req: Requisition, offer: SupplierOffer, base: int, today: date) -> _Candidate:
        rate = self.fx.rate(offer.currency, req.buyer_currency)
        unit = unit_landed_cost(offer.unit_price, rate)
        if req.intent == "budget_constrained":
            assert req.budget is not None  # validated in plan()
            qty = max_affordable_quantity(req.budget, unit, offer.moq)
        else:
            qty = order_quantity(base, offer.moq)

        cost = landed_cost(offer.unit_price, qty, rate)
        eta = estimate_delivery(today, offer.lead_time_days)
        reasons: list[str] = []
        if qty <= 0:
            reasons.append(f"{offer.supplier}: below MOQ ({offer.moq}) within budget")
        if req.budget is not None and cost > req.budget:
            reasons.append(f"{offer.supplier}: landed cost {cost} over budget {req.budget}")
        if req.needed_by is not None and eta > date.fromisoformat(req.needed_by):
            reasons.append(f"{offer.supplier}: delivery {eta.isoformat()} after needed-by {req.needed_by}")
        return _Candidate(offer, base, qty, rate, cost, eta, feasible=not reasons, fail_reasons=reasons)

    def _rank(self, req: Requisition, feasible: list[_Candidate]) -> _Candidate:
        if req.intent == "budget_constrained":
            # Most units for the budget; tie-break by preferred tier, then lowest cost.
            return sorted(feasible, key=lambda c: (-c.order_quantity, c.offer.tier, c.landed_cost))[0]
        # Lowest landed cost; tie-break by preferred tier.
        return sorted(feasible, key=lambda c: (c.landed_cost, c.offer.tier))[0]

    def _recommend(self, req: Requisition, best: _Candidate) -> Recommendation:
        offer = best.offer
        flags: list[str] = []
        if offer.tier != 1:
            flags.append(f"non-preferred supplier (tier {offer.tier})")
        if req.intent != "budget_constrained" and best.order_quantity > best.base_quantity:
            flags.append(f"rounded up to MOQ ({offer.moq})")
        provenance = [
            Provenance(field="supplier", source="get_suppliers"),
            Provenance(field="unit_price", source="get_suppliers"),
            Provenance(field="fx_rate", source="fx.rate"),
            Provenance(field="order_quantity", source="compute.order_quantity"),
            Provenance(field="landed_cost", source="compute.landed_cost"),
            Provenance(field="expected_delivery", source="compute.estimate_delivery"),
        ]
        return Recommendation(
            status="recommended",
            po_id=f"PO-{req.sku}-{offer.supplier}-{best.order_quantity}",
            sku=req.sku,
            supplier=offer.supplier,
            order_quantity=best.order_quantity,
            unit_price=offer.unit_price,
            currency=req.buyer_currency,
            fx_rate=best.fx_rate,
            landed_cost=best.landed_cost,
            expected_delivery=best.eta.isoformat(),
            feasible=True,
            flags=flags,
            provenance=provenance,
            explanation=(
                f"Recommend {best.order_quantity} units of {req.sku} from {offer.supplier} "
                f"at a landed cost of {best.landed_cost} {req.buyer_currency}, "
                f"expected delivery {best.eta.isoformat()}."
            ),
        )


def _infeasible_reason(candidates: list[_Candidate]) -> str:
    reasons = [r for c in candidates for r in c.fail_reasons]
    return "no feasible supplier: " + "; ".join(reasons) if reasons else "no feasible supplier"
