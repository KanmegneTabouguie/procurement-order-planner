"""Ports (Protocols). Adapters implement them at the edge; the core depends only on these."""

from __future__ import annotations

from datetime import date
from typing import Protocol

from procurement_order_planner.domain.models import InventoryRecord, SupplierOffer


class ProcurementPort(Protocol):
    def get_suppliers(self, sku: str) -> list[SupplierOffer]: ...

    def get_inventory(self, sku: str) -> InventoryRecord | None: ...


class FxPort(Protocol):
    def rate(self, from_ccy: str, to_ccy: str) -> float: ...


class ClockPort(Protocol):
    def today(self) -> date: ...
