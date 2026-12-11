# MISSION-003: real Odoo + Phase-2 draft-PO write + agent identity + FinOps + comms

- **Mode:** Guide (a real write action against a live ERP + a new least-privilege identity = a
  risky/irreversible-adjacent operation; the human authorized sourcing admin creds and creating the
  least-privilege agent identity).
- **Objective:** connect the agent to a live Odoo 17 as a data-port, let it create a **draft**
  Purchase Order under **its own least-privilege identity**, validate the Phase-2 safety gates
  end-to-end, measure the FinOps trade-off, and ship the bilingual comms with real captures.

## Acceptance (all met)
- `ruff` + `mypy` (strict) + `pytest` green offline; `tests/test_odoo.py` (FakeOdoo mapping) and
  `tests/test_phase2.py` (FakeWrite: approval, SoD/no-self-approve, amount match, idempotency) pass.
- **Live**: against a seeded Odoo 17, a NL requisition produces a grounded recommendation, and the
  Phase-2 path creates an **idempotent draft PO** under the `procurement-agent` service account
  (which **cannot** confirm it). Re-running does not create a second PO.
- `bench/TOKENS.md` recorded (ReWOO 222/2 vs ReAct 484/3 vs pipeline 0).
- Comms shipped: bilingual Astro blog on GitHub Pages + 3 real captures embedded in blog and README;
  `linkedin-post.md` written and gitignored.

## What was built
- `infrastructure/odoo.py`: `OdooClient` (`authenticate`, `search_read`, `search_ids`, `create`),
  `OdooProcurementPort` (suppliers via `product.supplierinfo`, inventory via `stock.quant` +
  `orderpoint`), `OdooPurchaseOrderPort` (`find_po` by origin, `create_draft_po` on `purchase.order`).
- `application/confirm.py`: `ExecuteApprovedPO` (approval-gated, no self-approve, amount match,
  idempotent via `find_po`).
- `infrastructure/settings.py`: `odoo_url`/`db`/`username`/`password` from env/vault; `app.py`
  `_procurement_port` selects Odoo when `ODOO_*` is set, else fixtures.
- `scripts/seed_odoo.py`: idempotent XML-RPC seed (products, partners, supplierinfo, orderpoints, stock).
- `docs/architecture_diagram.py` + `docs/architecture.png` + `docs/assets/*` (system-design diagram).
- `blog/` (Astro, FR + EN, RSS) + `.github/workflows/pages.yml`; README "Proof (real runs)" section.

## What this teaches
That **identity (authN) is not authority (authZ)**: a correct identity plus a valid-looking request
still fails closed unless the approval exists, is not self-issued, and the amount matches. And that a
real ERP integration keeps the deterministic fixtures as the offline gate (AD13). See
[agent-identity-authn-authz](../../concepts/agent-identity-authn-authz.md) and
[odoo-integration-and-safe-write](../../concepts/odoo-integration-and-safe-write.md).

## Deliverables
Decisions: AD7, AD8, AD13, AD14 (inline in architecture.md); this mission's
[decisions.md](decisions.md), [tutorial.md](tutorial.md), [exercises.md](exercises.md).

## Practice next
Do [exercises.md](exercises.md) on a throwaway Odoo. Then wire the Redis checkpointer so the Streamlit
approve/reject hook becomes a real durable interrupt/resume (AD1 + AD12).
