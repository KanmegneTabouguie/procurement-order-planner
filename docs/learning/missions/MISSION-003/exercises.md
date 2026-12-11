# MISSION-003 exercises

Three exercises with measurable acceptance criteria. Solutions are at the end; try first. Do the
live parts against a **throwaway** Odoo only.

## Exercise 1 (Beginner): prove idempotency yourself

Drive `ExecuteApprovedPO` twice with the same `Approval` (same `origin`) against `FakeWrite` (or a
dev Odoo). 

**Acceptance:** the second call returns the **same** PO id as the first, and only **one**
`purchase.order` exists. Add a test asserting it if one is missing.

## Exercise 2 (Intermediate): tighten the amount check

Change the test so the stored recommendation's landed cost and the `Approval` amount differ by 0.01.

**Acceptance:** `ExecuteApprovedPO` **refuses** to write (no PO created) because `amount == landed_cost`
must hold exactly. Confirm the refusal is an escalate/raise, not a silent pass. Then explain in one
sentence why the amount is re-checked at execute time rather than trusted from the approval.

## Exercise 3 (Advanced): diagnose an injected privilege failure

Point the agent at an Odoo user that has been (wrongly) granted the confirm right. Observe that the
code still only calls `create_draft_po`, so it never confirms - but the identity *could*.

**Acceptance:** (a) state where the real defect is (the identity/group, not the code); (b) describe
how you would detect it (check the agent account's Odoo groups vs the least-privilege baseline / its
Authentik group); (c) fix it by changing the group, and show the agent can no longer confirm. Explain
why "the code never calls confirm" is **not** a sufficient control on its own.

---

## Solutions

**1.** `find_po(origin)` runs before `create_draft_po`; on the second call it finds the existing PO
and returns its id. Assertion: `po1.po_id == po2.po_id` and a single search result for that origin.
See `application/confirm.py` and `tests/test_phase2.py`.

**2.** The guard compares `approval.amount` to the recommendation's `landed_cost`; a 0.01 mismatch
fails the equality and the write is refused. It is re-checked at execute time because the approval
could have been recorded against a different (stale or tampered) amount; the authoritative figure is
the stored recommendation, not whatever the approval carries. This is the "forged/changed approval"
threat in architecture.md.

**3.** (a) The defect is in **authZ/identity**: the agent's group grants confirm. (b) Detect by
comparing the agent account's Odoo groups to the least-privilege baseline (create draft only), ideally
driven from its Authentik group membership, and by alerting on any confirm-capable grant to a service
account. (c) Remove the confirm right from the group; the draft -> purchase action is then unavailable
to the agent. "The code never calls confirm" is defence-in-depth, not a control: a future code change,
a different caller, or a direct XML-RPC call with that key could confirm. The real control is that the
**identity cannot**, which is why authZ lives in the identity, not the application
(see [agent-identity-authn-authz](../../concepts/agent-identity-authn-authz.md)).
