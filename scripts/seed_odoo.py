"""Seed Odoo with the procurement data used offline, so the live adapter sees the same catalogue.

Idempotent (search-before-create). Targets Odoo 16/17 Purchasing + Inventory; some calls are
version-sensitive (the stock step especially), so it is best-effort and prints what it does.

Run (once Odoo is up and you have a user/API key):
    ODOO_URL=http://localhost:8069 ODOO_DB=<db> ODOO_USERNAME=<user> ODOO_PASSWORD=<pw-or-api-key> \
        uv run python scripts/seed_odoo.py

Mapping created:
    data/suppliers.json -> res.partner (supplier) + product.template (default_code=SKU) +
                           product.supplierinfo (price, min_qty=MOQ, delay=lead time, sequence=tier)
    data/inventory.json -> stock.warehouse.orderpoint (min=reorder_point, max=reorder+safety) + on-hand
"""

from __future__ import annotations

import json
import os
import pathlib
import xmlrpc.client
from typing import Any

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"


def _connect() -> tuple[Any, str, int, str]:
    url = os.environ["ODOO_URL"].rstrip("/")
    db, user, pw = os.environ["ODOO_DB"], os.environ["ODOO_USERNAME"], os.environ["ODOO_PASSWORD"]
    uid = xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/common").authenticate(db, user, pw, {})
    if not uid:
        raise SystemExit("Odoo authentication failed (check ODOO_DB / user / password)")
    return xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/object"), db, uid, pw


def main() -> None:
    models, db, uid, pw = _connect()

    def call(model: str, method: str, *args: Any, **kw: Any) -> Any:
        return models.execute_kw(db, uid, pw, model, method, list(args), kw)

    def ensure(model: str, domain: list[Any], values: dict[str, Any]) -> int:
        found = call(model, "search", domain, limit=1)
        if found:
            call(model, "write", found, values)
            return int(found[0])
        return int(call(model, "create", values))

    def currency_id(code: str) -> int | None:
        ids = call("res.currency", "search", [["name", "=", code]], context={"active_test": False}, limit=1)
        if ids:
            call("res.currency", "write", ids, {"active": True})
            return int(ids[0])
        return None

    suppliers = json.loads((DATA / "suppliers.json").read_text(encoding="utf-8"))
    inventory = json.loads((DATA / "inventory.json").read_text(encoding="utf-8"))

    for sku, offers in suppliers.items():
        tmpl = ensure(
            "product.template",
            [["default_code", "=", sku]],
            {"name": sku, "default_code": sku, "type": "product", "purchase_ok": True},
        )
        print(f"product.template {sku} -> {tmpl}")
        for offer in offers:
            partner = ensure(
                "res.partner", [["name", "=", offer["supplier"]]], {"name": offer["supplier"], "supplier_rank": 1}
            )
            values: dict[str, Any] = {
                "product_tmpl_id": tmpl,
                "partner_id": partner,
                "price": offer["unit_price"],
                "min_qty": offer["moq"],
                "delay": offer["lead_time_days"],
                "sequence": offer["tier"],
            }
            cur = currency_id(offer["currency"])
            if cur is not None:
                values["currency_id"] = cur
            ensure("product.supplierinfo", [["product_tmpl_id", "=", tmpl], ["partner_id", "=", partner]], values)
            print(f"  supplierinfo {offer['supplier']} ({offer['currency']} {offer['unit_price']})")

    warehouses = call("stock.warehouse", "search", [], limit=1)
    warehouse = int(warehouses[0]) if warehouses else None
    for sku, inv in inventory.items():
        prod = call("product.product", "search", [["default_code", "=", sku]], limit=1)
        if not prod:
            print(f"  (skip inventory for {sku}: no product)")
            continue
        pid = int(prod[0])
        op_values = {
            "product_id": pid,
            "product_min_qty": inv["reorder_point"],
            "product_max_qty": inv["reorder_point"] + inv["safety_stock"],
        }
        if warehouse is not None:
            op_values["warehouse_id"] = warehouse
        ensure("stock.warehouse.orderpoint", [["product_id", "=", pid]], op_values)
        try:
            loc = call("stock.location", "search", [["usage", "=", "internal"]], limit=1)
            if loc:
                quant = ensure("stock.quant", [["product_id", "=", pid], ["location_id", "=", int(loc[0])]],
                               {"product_id": pid, "location_id": int(loc[0]), "inventory_quantity": inv["on_hand"]})
                call("stock.quant", "action_apply_inventory", [quant])
        except Exception as exc:  # noqa: BLE001 - stock API is version-sensitive; keep seeding the rest
            print(f"  (stock on-hand for {sku} skipped: {exc})")
        print(f"orderpoint {sku}: min={inv['reorder_point']} max={inv['reorder_point'] + inv['safety_stock']}")

    print("done.")


if __name__ == "__main__":
    main()
