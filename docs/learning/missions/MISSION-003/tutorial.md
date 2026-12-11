# MISSION-003 tutorial: validate the live Odoo write end-to-end

Reproduce the live validation from a clean environment: seed a real Odoo 17, run the agent against
it, and confirm the Phase-2 safety gates. Detailed enough to do without an AI agent.

> Safety: do this against a **throwaway/dev** Odoo, never production data. The agent identity must be
> least-privilege (create draft, not confirm). Never commit or print secrets.

## Prerequisites

- An Odoo 17 instance you may write to (local container or a dev tenant), with the Purchase and
  Inventory apps installed, and admin access to create a user + API key.
- Python with `uv`; this repo cloned; `uv sync`.
- The agent identity: an Odoo user (ideally backed by an Authentik service account) in a group that
  can **create** `purchase.order` (draft) but **cannot confirm**.

## Step 1: configure the environment (never hard-code)

Create a local `.env` (gitignored) with the agent identity, not admin:

```
ODOO_URL=http://localhost:8069
ODOO_DB=odoo
ODOO_USERNAME=procurement-agent
ODOO_PASSWORD=<the agent api key from the vault>
LITELLM_BASE_URL=http://localhost:4000
LITELLM_API_KEY=<sourced, not printed>
LITELLM_MODEL_TIER=tier-premium
```

Verify it loads: `uv run python -c "from procurement_order_planner.infrastructure.settings import Settings; print(Settings().odoo_url)"`.
Expected: the URL prints; the password never does.

## Step 2: seed the Odoo (idempotent)

```
uv run python scripts/seed_odoo.py
```

This creates product templates, partners, `product.supplierinfo` (price / `min_qty` = MOQ /
`delay` = lead time / `sequence` = tier), reorder points and stock. It is idempotent: re-running does
not duplicate records.

Known harmless quirk: `action_apply_inventory` returns `None`, and XML-RPC reports
`cannot marshal None unless allow_none is enabled`. The stock **is** applied server-side; the call is
wrapped in try/except. Verify stock landed: check `on_hand` for the seeded SKUs in Odoo (e.g. 120
for SKU-100, 10 for the low one).

## Step 3: run the agent against the live Odoo

```
uv run streamlit run streamlit_app.py
```

Enter: `order 100 units of SKU-100 by 2026-01-15, budget 2000 EUR`. Expected: a grounded
recommendation (a feasible supplier, quantity respecting MOQ, landed cost in EUR with FX, delivery
date) with an explanation. Because `ODOO_*` is set, `app.py:_procurement_port` returns the
`OdooProcurementPort`, so the suppliers and inventory are **live** from Odoo.

## Step 4: exercise the Phase-2 write and its gates

The offline proof of the gates is the fastest check:

```
uv run pytest -q tests/test_phase2.py
```

Expected: approval-gated write, no-self-approve (SoD), amount-match, and idempotency all pass against
`FakeWrite`. For the live write, drive `ExecuteApprovedPO` with a valid `Approval` and confirm in
Odoo that:

- a `purchase.order` is created in the **draft** state, with `origin` set;
- running the same approval again returns the **same** PO id (no duplicate) via `find_po`;
- the agent account **cannot** confirm it (the draft -> purchase button is unavailable for that
  identity) - a human in a confirm-capable group confirms it.

## Step 5: record the FinOps numbers

```
uv run python bench/measure_tokens.py
```

Expected: `bench/TOKENS.md` shows ReWOO 222 tokens / 2 calls, ReAct 484 / 3, pipeline 0.

## Verification checklist

- `uv run ruff check . && uv run mypy && uv run pytest -q` green.
- A draft PO exists in Odoo, attributed to `procurement-agent`, idempotent, not confirmable by it.
- The recommendation's numbers match a hand computation from the seeded supplierinfo + FX.

## Common mistakes and recovery

- **403 on login:** you used the wrong endpoint/host. XML-RPC authenticates via
  `/xmlrpc/2/common` with the `db` parameter; the HTTP Host-routing is separate.
- **A second PO appeared on retry:** `find_po`/`origin` not wired; the origin is the idempotency key.
- **The agent could confirm the PO:** the identity is over-privileged. Fix the group, do not fix the
  code; authZ belongs to the identity (see
  [agent-identity-authn-authz](../../concepts/agent-identity-authn-authz.md)).
- **mypy complains `create` is not int:** assign `result: Any = ...` then `int(result)` (XML-RPC
  returns `_Marshallable`).
- **Recovery:** delete the draft PO in Odoo (it is draft, nothing was committed); re-seeding is
  idempotent and safe.
