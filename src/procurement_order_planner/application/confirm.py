"""Phase-2 Execute: on a human approval, the agent creates a DRAFT Purchase Order in Odoo.

This is the safety core of the actuator (AD7/AD8):
- the write happens **only** on a matching human-**approval** record (po_id + amount + decision);
- **separation of duties**: the agent **cannot self-approve**, and it creates a **draft** only (a human
  confirms the PO in Odoo, draft -> purchase);
- **idempotent**: if a PO already exists for this po_id, no duplicate is created;
- every write is **attributed** to the agent's own least-privilege identity.

Fail-closed: anything unmatched -> `refused`. Live writing is the OdooPurchaseOrderPort; tests use a
fake, so the gates are verified offline.
"""

from __future__ import annotations

from dataclasses import dataclass

from procurement_order_planner.application.ports import PurchaseOrderPort
from procurement_order_planner.domain.models import Approval, PurchaseOrderResult, Recommendation


def _refused(rec: Recommendation, reason: str) -> PurchaseOrderResult:
    return PurchaseOrderResult(status="refused", po_id=rec.po_id or "", reason=reason)


@dataclass
class ExecuteApprovedPO:
    po_writer: PurchaseOrderPort
    agent_identity: str  # the agent's own Odoo/Authentik service-account identity

    def run(self, recommendation: Recommendation, approval: Approval | None) -> PurchaseOrderResult:
        rec = recommendation
        if rec.status != "recommended" or rec.po_id is None:
            return _refused(rec, "not a recommended purchase order")
        if approval is None or approval.decision != "approve":
            return _refused(rec, "no human approval")
        if approval.po_id != rec.po_id:
            return _refused(rec, "approval does not match this purchase order")
        if approval.amount != rec.landed_cost:
            return _refused(rec, "approved amount does not match the purchase order amount")
        if approval.approver == self.agent_identity:
            return _refused(rec, "agent cannot self-approve (separation of duties)")

        existing = self.po_writer.find_po(rec.po_id)
        ref = existing if existing is not None else self.po_writer.create_draft_po(rec, self.agent_identity)
        return PurchaseOrderResult(
            status="created",
            po_id=rec.po_id,
            po_ref=ref,
            supplier=rec.supplier,
            amount=rec.landed_cost,
            currency=rec.currency,
            created_by=self.agent_identity,
        )
