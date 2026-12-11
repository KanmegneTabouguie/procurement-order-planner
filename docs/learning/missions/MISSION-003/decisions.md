# MISSION-003 decisions

Non-trivial choices made while wiring the live Odoo write and the agent identity. Each: problem ->
choice -> why here -> alternative -> trade-off -> when the alternative wins. The canonical ADRs live
inline in [../../architecture.md](../../architecture.md); this file is the mission-level reasoning.

## D1. The agent writes a draft PO only; a human confirms (AD7, AD8)

- **Problem:** the agent must create a real procurement side effect without being able to commit spend.
- **Choice:** `create_draft_po` writes `purchase.order` in the **draft** state; the draft -> purchase
  confirm transition is left to a human in Odoo's native approval workflow.
- **Why here:** that split *is* the separation of duties. It maps cleanly onto Odoo's built-in states,
  so we did not have to build an approval system, we used the ERP's.
- **Alternative:** let the agent confirm and rely on a downstream review/cancel.
- **Trade-off:** our choice means a human must act before anything is ordered (slower); the alternative
  is faster but makes an autonomous agent able to commit money.
- **Alternative wins when:** the order is tiny, reversible and below a hard auto-approve threshold that
  the business has explicitly accepted. Not the case for procurement.

## D2. Identity via an Authentik service account, not a shared admin login (AD8, AD14)

- **Problem:** the agent needs Odoo credentials; the easy path is to reuse admin.
- **Choice:** a dedicated Authentik service account in a least-privilege group (create draft, not
  confirm), its Odoo API key in the vault, read via `settings.py` from the environment.
- **Why here:** attribution (every write is traceable to the agent, not to "admin"), least privilege
  (a leaked agent key cannot confirm or delete), and one IdP for humans and machines.
- **Alternative:** a shared admin key, or a per-app local Odoo login.
- **Trade-off:** our choice costs an identity setup (create the account, group, key, seed) up front.
- **Alternative wins when:** throwaway local experiment with no real data. For anything on shared-infra,
  least privilege is non-negotiable.

## D3. Idempotency by PO `origin`, enforced in the application layer (AD7)

- **Problem:** a retried approval (network blip, double click) must not create two POs.
- **Choice:** `ExecuteApprovedPO` calls `OdooPurchaseOrderPort.find_po(origin)` first and returns the
  existing id if present; the origin is the idempotency key.
- **Why here:** idempotency belongs to the use case, not the transport; it stays true whether the port
  is Odoo or a fake.
- **Alternative:** a database unique constraint, or trusting the caller not to retry.
- **Trade-off:** a find-before-create costs one extra read per write.
- **Alternative wins when:** the backend offers a native idempotency key you can pass through; Odoo's
  `purchase.order` does not, so the application-layer check is the pragmatic choice.

## D4. Keep the fixtures as the offline gate even after Odoo is live (AD13)

- **Problem:** once a real Odoo exists, it is tempting to point CI at it.
- **Choice:** `OdooProcurementPort` and `FixtureProcurementPort` implement the same port; CI runs on
  fixtures + fixed FX; the Odoo path is exercised live/online and by `FakeOdoo` mapping tests.
- **Why here:** deterministic, offline, no-network CI; the live server is for end-to-end validation,
  not for gating every push.
- **Alternative:** integration tests against a live/container Odoo in CI.
- **Trade-off:** fixtures can drift from the real schema; mitigated by the FakeOdoo mapping test and
  the periodic live validation.
- **Alternative wins when:** the mapping is volatile and you can afford an ephemeral Odoo in CI.

## D5. XML-RPC via the standard library, not a third-party Odoo client

- **Problem:** talk to Odoo without adding a heavy dependency.
- **Choice:** stdlib `xmlrpc.client`; a thin `OdooClient` wrapper.
- **Why here:** zero new dependency, full control over the few calls we make, easy to fake in tests.
- **Alternative:** `odoorpc` or the JSON-RPC HTTP API.
- **Trade-off:** we hand-roll `search_read`/`create` and handle the `allow_none` marshalling quirk
  (see [tutorial.md](tutorial.md)).
- **Alternative wins when:** you need a large surface of Odoo methods and want the ergonomics of a
  maintained client.
