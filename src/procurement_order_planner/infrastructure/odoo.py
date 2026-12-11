"""Odoo (XML-RPC) live data-port: `OdooProcurementPort` over the native Purchasing data.

The agent reads procurement offers + inventory from Odoo via XML-RPC, authenticated as its **own
least-privilege Odoo user / API key** (an Authentik-governed identity; AD8/AD13/AD14). The mapping is
**native** (no custom doctypes):

- supplier offers  -> `product.supplierinfo` (partner_id, price, **min_qty = MOQ**, **delay = lead
  time**, currency_id, **sequence = tier**) for the product whose `default_code` is the SKU;
- on-hand          -> `product.product.qty_available`;
- reorder point    -> `stock.warehouse.orderpoint.product_min_qty`; safety stock -> `product_max_qty -
  product_min_qty` (so reorder target = product_max_qty).

Odoo picks the database from the `db` argument (not a Host header), so we pass `ODOO_DB` explicitly.
The mapping logic is unit-tested with a fake transport (no network); the real client + a live smoke
test need a running Odoo (see `tests/test_odoo.py`, marked `online`). Uses only the stdlib
`xmlrpc.client`, so no extra dependency.
"""

from __future__ import annotations

import xmlrpc.client
from typing import Any, Protocol

from procurement_order_planner.domain.models import InventoryRecord, SupplierOffer


class OdooTransport(Protocol):
    def search_read(self, model: str, domain: list[Any], fields: list[str]) -> list[dict[str, Any]]: ...


class OdooClient:
    """Thin Odoo XML-RPC client (authenticate once, then execute_kw search_read)."""

    def __init__(self, url: str, db: str, username: str, password: str) -> None:
        self._db = db
        self._password = password
        common = xmlrpc.client.ServerProxy(f"{url.rstrip('/')}/xmlrpc/2/common")
        self._uid = common.authenticate(db, username, password, {})
        if not self._uid:
            raise PermissionError("Odoo authentication failed (check ODOO_DB / user / password)")
        self._models = xmlrpc.client.ServerProxy(f"{url.rstrip('/')}/xmlrpc/2/object")

    def search_read(self, model: str, domain: list[Any], fields: list[str]) -> list[dict[str, Any]]:
        result: Any = self._models.execute_kw(
            self._db, self._uid, self._password, model, "search_read", [domain], {"fields": fields}
        )
        return list(result)


def _m2o_name(value: Any) -> str:
    """Odoo many2one reads as [id, display_name] (or False)."""
    return str(value[1]) if isinstance(value, list | tuple) and len(value) == 2 else ""


class OdooProcurementPort:
    """Live `ProcurementPort` backed by Odoo. Swap-in for FixtureProcurementPort (hexagonal)."""

    def __init__(self, transport: OdooTransport) -> None:
        self._t = transport

    def _product(self, sku: str, extra_fields: list[str]) -> dict[str, Any] | None:
        rows = self._t.search_read(
            "product.product", [["default_code", "=", sku]], ["id", "product_tmpl_id", *extra_fields]
        )
        return rows[0] if rows else None

    def get_suppliers(self, sku: str) -> list[SupplierOffer]:
        product = self._product(sku, [])
        if product is None:
            return []
        tmpl_id = product["product_tmpl_id"][0] if isinstance(product["product_tmpl_id"], list | tuple) else None
        if tmpl_id is None:
            return []
        infos = self._t.search_read(
            "product.supplierinfo",
            [["product_tmpl_id", "=", tmpl_id]],
            ["partner_id", "price", "min_qty", "delay", "currency_id", "sequence"],
        )
        return [
            SupplierOffer(
                supplier=_m2o_name(info["partner_id"]),
                unit_price=float(info["price"]),
                currency=_m2o_name(info["currency_id"]),
                moq=int(info["min_qty"]) or 1,
                lead_time_days=int(info["delay"]),
                tier=int(info.get("sequence") or 1) or 1,
            )
            for info in infos
        ]

    def get_inventory(self, sku: str) -> InventoryRecord | None:
        product = self._product(sku, ["qty_available"])
        if product is None:
            return None
        pid = product["id"]
        ops = self._t.search_read(
            "stock.warehouse.orderpoint",
            [["product_id", "=", pid]],
            ["product_min_qty", "product_max_qty"],
        )
        reorder_point = int(ops[0]["product_min_qty"]) if ops else 0
        safety = int(max(0.0, ops[0]["product_max_qty"] - ops[0]["product_min_qty"])) if ops else 0
        return InventoryRecord(
            sku=sku,
            on_hand=int(product.get("qty_available") or 0),
            reorder_point=reorder_point,
            safety_stock=safety,
        )
