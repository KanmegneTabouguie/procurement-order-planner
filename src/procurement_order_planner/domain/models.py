"""Pure domain models. No I/O, no LLM, no framework."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

# The requisition intent selects which tools/constraints the plan uses, so plans genuinely differ.
RequisitionIntent = Literal["reorder_to_safety_stock", "one_off_buy", "budget_constrained"]
RecommendationStatus = Literal["recommended", "escalate"]


class Requisition(BaseModel):
    sku: str
    intent: RequisitionIntent
    buyer_currency: str = "EUR"
    quantity: int | None = None  # required for one_off_buy
    needed_by: str | None = None  # ISO date (YYYY-MM-DD)
    budget: float | None = None  # in buyer_currency; required for budget_constrained
    raw_text: str = ""
    session_id: str | None = None


class SupplierOffer(BaseModel):
    supplier: str
    unit_price: float
    currency: str
    moq: int
    lead_time_days: int
    tier: int = 1  # 1 = preferred


class InventoryRecord(BaseModel):
    sku: str
    on_hand: int
    reorder_point: int
    safety_stock: int


class Provenance(BaseModel):
    """Where a number in the recommendation came from (a data-port or a domain computation)."""

    field: str
    source: str


class Recommendation(BaseModel):
    status: RecommendationStatus
    po_id: str | None = None
    sku: str | None = None
    supplier: str | None = None
    order_quantity: int | None = None
    unit_price: float | None = None
    currency: str | None = None
    fx_rate: float | None = None
    landed_cost: float | None = None
    expected_delivery: str | None = None
    feasible: bool = False
    flags: list[str] = Field(default_factory=list)
    provenance: list[Provenance] = Field(default_factory=list)
    explanation: str = ""
    reason: str | None = None


# --- Phase 2 / live contracts (defined now, used by E10) ---
class Approval(BaseModel):
    po_id: str
    approver: str
    amount: float
    decision: Literal["approve", "reject"]
    approved_at: str


class PaymentResult(BaseModel):
    status: Literal["paid", "refused"]
    po_id: str
    amount_minor: int | None = None
    currency: str | None = None
    idempotency_key: str | None = None
    stripe_payment_intent_id: str | None = None
    approver: str | None = None
    reason: str | None = None


class PurchaseOrderResult(BaseModel):
    """Phase-2 outcome: the agent created a DRAFT Purchase Order in Odoo (a human confirms it there)."""

    status: Literal["created", "refused"]
    po_id: str
    po_ref: str | None = None  # the Odoo purchase.order reference
    supplier: str | None = None
    amount: float | None = None
    currency: str | None = None
    created_by: str | None = None  # the agent's own (least-privilege) identity
    reason: str | None = None
