"""Phase-2 safety gates (offline, deterministic) for the approval-gated Odoo PO write.

Verified with a fake write transport (no Odoo): a write only on a matching human approval; the agent
cannot self-approve (SoD); amount must match; a retry creates no duplicate (idempotency).
"""

from __future__ import annotations

from typing import Any

from procurement_order_planner.application.confirm import ExecuteApprovedPO
from procurement_order_planner.domain.models import Approval, Recommendation
from procurement_order_planner.infrastructure.odoo import OdooPurchaseOrderPort

AGENT = "svc-procurement-agent"
HUMAN = "buyer-alice"
REC = Recommendation(
    status="recommended", po_id="PO-SKU-100-Acme-100", sku="SKU-100", supplier="Acme",
    order_quantity=100, unit_price=10.0, currency="EUR", fx_rate=1.0, landed_cost=1000.0,
    expected_delivery="2026-12-21", feasible=True,
)


class FakeWrite:
    """Fake OdooWriteTransport: records created POs, honours origin-based idempotency."""

    def __init__(self) -> None:
        self.created: list[dict[str, Any]] = []
        self._next = 500

    def search_ids(self, model: str, domain: list[Any]) -> list[int]:
        if model == "purchase.order":
            origin = domain[0][2]
            return [p["id"] for p in self.created if p["origin"] == origin]
        if model == "res.partner":
            return [1]
        if model == "product.product":
            return [42]
        return []

    def create(self, model: str, values: dict[str, Any]) -> int:
        self._next += 1
        self.created.append({"id": self._next, "origin": values["origin"], "values": values})
        return self._next


def _execute(approval: Approval | None, write: FakeWrite | None = None) -> tuple[Any, FakeWrite]:
    w = write or FakeWrite()
    result = ExecuteApprovedPO(OdooPurchaseOrderPort(w), agent_identity=AGENT).run(REC, approval)
    return result, w


def _approval(**kw: Any) -> Approval:
    base: dict[str, Any] = {"po_id": REC.po_id, "approver": HUMAN, "amount": 1000.0,
                            "decision": "approve", "approved_at": "2026-12-11"}
    base.update(kw)
    return Approval(**base)


def test_creates_draft_po_on_valid_approval() -> None:
    result, w = _execute(_approval())
    assert result.status == "created"
    assert result.created_by == AGENT
    assert len(w.created) == 1


def test_no_approval_is_refused() -> None:
    result, w = _execute(None)
    assert result.status == "refused" and not w.created


def test_rejection_is_refused() -> None:
    result, _ = _execute(_approval(decision="reject"))
    assert result.status == "refused"


def test_agent_cannot_self_approve() -> None:
    result, w = _execute(_approval(approver=AGENT))
    assert result.status == "refused" and not w.created
    assert "separation of duties" in (result.reason or "")


def test_amount_mismatch_is_refused() -> None:
    result, _ = _execute(_approval(amount=1.0))
    assert result.status == "refused"


def test_idempotent_double_execute_creates_one_po() -> None:
    w = FakeWrite()
    first, _ = _execute(_approval(), w)
    second, _ = _execute(_approval(), w)
    assert first.status == "created" and second.status == "created"
    assert len(w.created) == 1  # no duplicate
    assert first.po_ref == second.po_ref
