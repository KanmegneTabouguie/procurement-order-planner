# Odoo integration and the safe draft-PO write

## The transport: XML-RPC with the standard library

Odoo exposes an XML-RPC API; the client uses Python's stdlib `xmlrpc.client` (no extra dependency).
Two endpoints matter: `/xmlrpc/2/common` (`authenticate(db, user, password) -> uid`) and
`/xmlrpc/2/object` (`execute_kw(db, uid, password, model, method, args, kwargs)`). Multi-tenant Odoo
routes HTTP by Host header, but XML-RPC selects the tenant with the **`db` parameter**, which is why
`OdooClient` carries `url`, `db`, `username`, `password` explicitly.

`infrastructure/odoo.py:OdooClient` wraps this: `authenticate`, `search_read`, `search_ids`,
`create`. One mypy note worth remembering: `create` returns an XML-RPC `_Marshallable`, not an `int`,
so the code assigns `result: Any = ...` then `int(result)`.

## The read side: mapping Odoo models to domain ports

`OdooProcurementPort` implements the same `ProcurementPort` the fixtures implement, so the domain
never knows it is talking to Odoo:

- suppliers <- `product.supplierinfo`: `price`, `min_qty` = MOQ, `delay` = lead time,
  `sequence` = preference tier; partner from `res.partner`.
- inventory <- `stock.quant` `qty_available`, plus `stock.warehouse.orderpoint` reorder rules.

Fixtures stay the offline deterministic gate (AD13): the exact same port, backed by
`data/*.json`, keeps CI stable and the Odoo path verifiable against it.

## The write side: draft only, idempotent, attributed

`OdooPurchaseOrderPort` has exactly two methods:

- `find_po(origin)`: look up an existing `purchase.order` by its `origin` field (the idempotency key).
- `create_draft_po(...)`: create a `purchase.order` in the **draft** state only.

Idempotency is structural: the caller (`ExecuteApprovedPO`) calls `find_po` first and returns the
existing PO id if one already exists, so a retried approval never creates a duplicate order. The
draft -> purchase (confirm) transition is deliberately **not** callable by the agent (see
[agent-identity-authn-authz](agent-identity-authn-authz.md)).

## Seeding a real Odoo for validation

`scripts/seed_odoo.py` idempotently creates `product.template`, `res.partner`,
`product.supplierinfo`, reorder points and stock (via `inventory_quantity` +
`action_apply_inventory`). Known quirk: `action_apply_inventory` returns `None`, which XML-RPC cannot
marshal without `allow_none`; the call still executes server-side (stock is applied), so it is wrapped
in try/except and treated as harmless.

## Where to look
`infrastructure/odoo.py`, `infrastructure/fixtures.py` (the offline twin), `scripts/seed_odoo.py`,
`tests/test_odoo.py` (FakeOdoo mapping + an online smoke test), `app.py` (`_procurement_port` picks
Odoo when `ODOO_*` is set, else fixtures). Decisions: AD7, AD13.
