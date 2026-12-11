"""Data-port adapters over JSON fixtures: a medium-realism stand-in for an ERP + an FX feed.

Deterministic and offline (fixed FX), so the planner and the eval need no network.
"""

from __future__ import annotations

import json
import pathlib
from typing import Any

from procurement_order_planner.domain.models import InventoryRecord, SupplierOffer


class FixtureProcurementPort:
    def __init__(self, directory: str | pathlib.Path = "data") -> None:
        self._dir = pathlib.Path(directory)

    def get_suppliers(self, sku: str) -> list[SupplierOffer]:
        data: Any = json.loads((self._dir / "suppliers.json").read_text(encoding="utf-8"))
        return [SupplierOffer(**offer) for offer in data.get(sku, [])]

    def get_inventory(self, sku: str) -> InventoryRecord | None:
        data: Any = json.loads((self._dir / "inventory.json").read_text(encoding="utf-8"))
        raw = data.get(sku)
        return InventoryRecord(sku=sku, **raw) if raw is not None else None


class FixtureFxPort:
    """Fixed FX rates from a fixture, so offline landed costs are exact."""

    def __init__(self, directory: str | pathlib.Path = "data") -> None:
        self._rates: dict[str, dict[str, float]] = json.loads(
            (pathlib.Path(directory) / "fx.json").read_text(encoding="utf-8")
        )

    def rate(self, from_ccy: str, to_ccy: str) -> float:
        if from_ccy == to_ccy:
            return 1.0
        try:
            return self._rates[from_ccy][to_ccy]
        except KeyError as exc:
            raise KeyError(f"no FX rate for {from_ccy}->{to_ccy}") from exc
