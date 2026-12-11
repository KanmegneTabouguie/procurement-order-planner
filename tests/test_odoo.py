from __future__ import annotations

import os
from typing import Any

import pytest

from procurement_order_planner.infrastructure.odoo import OdooProcurementPort

# A fake Odoo XML-RPC transport: honours just enough of the domain to map our two queries.
PRODUCT = {"id": 42, "product_tmpl_id": [7, "Widget"], "qty_available": 120.0}


class FakeOdoo:
    def search_read(self, model: str, domain: list[Any], fields: list[str]) -> list[dict[str, Any]]:
        if model == "product.product":
            return [PRODUCT] if domain[0][2] == "SKU-1" else []
        if model == "product.supplierinfo":
            if domain[0][2] != 7:
                return []
            return [
                {
                    "partner_id": [1, "Acme"], "price": 10.0, "min_qty": 100.0,
                    "delay": 10, "currency_id": [3, "EUR"], "sequence": 1,
                }
            ]
        if model == "stock.warehouse.orderpoint":
            return [{"product_min_qty": 200.0, "product_max_qty": 300.0}] if domain[0][2] == 42 else []
        return []


def test_get_suppliers_maps_supplierinfo() -> None:
    port = OdooProcurementPort(FakeOdoo())
    offers = port.get_suppliers("SKU-1")
    assert len(offers) == 1
    offer = offers[0]
    assert offer.supplier == "Acme"
    assert offer.unit_price == 10.0
    assert offer.currency == "EUR"
    assert offer.moq == 100  # min_qty
    assert offer.lead_time_days == 10  # delay
    assert offer.tier == 1  # sequence


def test_get_inventory_maps_qty_and_orderpoint() -> None:
    inv = OdooProcurementPort(FakeOdoo()).get_inventory("SKU-1")
    assert inv is not None
    assert inv.on_hand == 120
    assert inv.reorder_point == 200  # product_min_qty
    assert inv.safety_stock == 100  # product_max_qty - product_min_qty


def test_unknown_sku_returns_empty() -> None:
    port = OdooProcurementPort(FakeOdoo())
    assert port.get_suppliers("NOPE") == []
    assert port.get_inventory("NOPE") is None


@pytest.mark.online
@pytest.mark.skipif(
    not (os.getenv("ODOO_URL") and os.getenv("ODOO_DB") and os.getenv("ODOO_USERNAME") and os.getenv("ODOO_PASSWORD")),
    reason="needs a live Odoo (ODOO_URL / ODOO_DB / ODOO_USERNAME / ODOO_PASSWORD)",
)
def test_live_odoo_reads_a_seeded_sku() -> None:
    from procurement_order_planner.infrastructure.odoo import OdooClient
    from procurement_order_planner.infrastructure.settings import load_settings

    cfg = load_settings()
    assert cfg.odoo_url and cfg.odoo_db and cfg.odoo_username and cfg.odoo_password
    client = OdooClient(cfg.odoo_url, cfg.odoo_db, cfg.odoo_username, cfg.odoo_password)
    offers = OdooProcurementPort(client).get_suppliers("SKU-100")
    assert offers, "seed Odoo first: uv run python scripts/seed_odoo.py"
