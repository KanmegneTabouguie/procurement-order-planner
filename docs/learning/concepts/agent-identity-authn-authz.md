# Agent identity: authN is not authZ (Authentik + SoD)

## Why #4 is the first project that needs this

#1 to #3 only read data and produced recommendations. #4 is the first with a **real write action**:
creating a Purchase Order in Odoo. The moment an agent can change the world, two questions become
unavoidable: *who is acting* (authentication, authN) and *what are they allowed to do* (authorization,
authZ). Conflating them is the classic failure: a service that can read is quietly handed a key that
can also write and approve.

## The design (AD8, AD14)

- **One IdP for everyone.** Authentik (on shared-infra) is the single identity provider (OIDC / SAML
  / LDAP). Humans sign in via SSO; the agent is an Authentik **service account**.
- **The agent has its own identity, not a shared admin login.** Its Odoo credential is a
  least-privilege API key tied to that service account, stored in the vault, never in the repo.
- **Least privilege = can create a draft PO, cannot confirm.** The agent's Odoo group grants
  `create` on `purchase.order` (draft) but not the confirm transition.
- **Separation of duties (SoD).** The approver is a *different* Authentik identity in a confirm-capable
  group. SoD is enforced as Authentik group membership mapped to Odoo groups: the agent physically
  cannot confirm its own draft.

## How the code expresses "identity is not authority"

`application/confirm.py:ExecuteApprovedPO` is approval-gated: it only writes on a valid `Approval`,
checks the approval was not issued by the agent itself (no self-approve), verifies the amount matches
the stored recommendation (`amount == landed_cost`), and is idempotent via `find_po` (re-running does
not create a second PO). `infrastructure/odoo.py:OdooPurchaseOrderPort.create_draft_po` only ever
writes a **draft**; the draft -> purchase transition is left to a human in Odoo.

So even with a correct identity (authN) and a valid-looking request, the write still fails closed
unless the authority checks (authZ: approval present, not self-issued, amount matches) pass.

## Threats this closes (from architecture.md)

Forged/changed approval (amount re-checked vs the stored PO), identity misuse / privilege escalation
(least-privilege key + attribution), unsafe side effect (idempotency + amount cap + deny-by-default).

## Where to look
`application/confirm.py`, `infrastructure/odoo.py` (`OdooClient.authenticate`,
`OdooPurchaseOrderPort`), `infrastructure/settings.py` (`odoo_*`, read from env/vault, never hard-coded),
`tests/test_phase2.py`. Decisions: AD7, AD8, AD14.
