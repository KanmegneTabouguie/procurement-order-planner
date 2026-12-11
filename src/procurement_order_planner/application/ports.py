"""Ports (Protocols). Adapters implement them at the edge; the core depends only on these."""

from __future__ import annotations

from datetime import date
from typing import Protocol

from procurement_order_planner.domain.models import (
    InventoryRecord,
    Recommendation,
    Requisition,
    SupplierOffer,
)


class ProcurementPort(Protocol):
    def get_suppliers(self, sku: str) -> list[SupplierOffer]: ...

    def get_inventory(self, sku: str) -> InventoryRecord | None: ...


class FxPort(Protocol):
    def rate(self, from_ccy: str, to_ccy: str) -> float: ...


class ClockPort(Protocol):
    def today(self) -> date: ...


class LlmPort(Protocol):
    """The LLM extracts a structured requisition from NL and explains a recommendation.
    It never computes a number or chooses a supplier (that is the deterministic engine)."""

    def extract(self, text: str) -> Requisition | None: ...

    def explain(self, recommendation: Recommendation, requisition: Requisition) -> str: ...


class TracePort(Protocol):
    def event(self, name: str, **attrs: object) -> None: ...


class PurchaseOrderPort(Protocol):
    """Phase-2 write port (Odoo). The agent creates a DRAFT PO only; a human confirms it in Odoo."""

    def find_po(self, po_id: str) -> str | None: ...  # existing PO ref for this po_id (idempotency)

    def create_draft_po(self, recommendation: Recommendation, created_by: str) -> str: ...
