# Project Brief: Procurement order planner (Plan-and-Execute + ReWOO)

- **BMAD role:** Analyst
- **Project:** #4 (Level 1 Reasoning patterns) · **Type:** single-agent
- **Domain:** Supply chain · **Bounded context:** Procurement
- **Date:** 2026-12-11 · **Status:** draft (for review)
- **Builds on:** #2 (grounding, tool-calling, eval, FinOps) and #3 (deterministic rails, abstain/escalate, graph == plain-loop equivalence). New skill here: **Plan-and-Execute** and **ReWOO**.

## Problem / why this exists
A buyer needs to restock. Given a requisition ("source 500 units of SKU-123, needed by a date,
within a budget"), the assistant must **plan a multi-step purchase** and then **execute it**: find
eligible suppliers, check minimum order quantity (MOQ) and lead time, convert prices to the buyer's
currency, compute the landed cost and an expected delivery date, flag disruption risk, and recommend
a **purchase order** for a human to approve. Cardinal rule: **never recommend an infeasible or
ungrounded order** (a plan that breaks the budget, misses the needed-by date, or cites a number no
tool produced). A wrong procurement recommendation has direct financial consequences.

This is where the **reasoning-control** skills are learned on top of #2/#3:
- **Plan-and-Execute:** the agent produces an explicit, inspectable **plan** up front, then executes
  it, instead of reasoning one step at a time (ReAct, which #3 taught).
- **ReWOO (Reasoning WithOut Observation):** the plan is written **once** with variable placeholders
  (`#E1 = get_suppliers(sku)`, `#E2 = fx_convert(...)`, ...), the tools run **deterministically**,
  then a **Solver** composes the recommendation. Fewer LLM calls than ReAct, cheaper and more
  reproducible (a measurable FinOps win that ties back to the #1/#2 token theme).
- **Deterministic workflow control flow:** the order of steps is fixed by the plan; execution is
  code; the LLM plans and explains, it does not compute the numbers.

## Bounded context
**Procurement.** It *plans and recommends* a purchase order; it does **not** confirm the PO, pay, or
negotiate with suppliers (that is multi-agent, later). Recommend-only, read-only.

## Ubiquitous language
| Term | Meaning |
|------|---------|
| **Requisition** | the need to buy (SKU, quantity, needed-by date, budget, buyer currency) |
| **SKU** | a stock-keeping unit (the item to procure) |
| **Supplier / tier** | a vendor offering a SKU, with a reliability tier |
| **MOQ** | minimum order quantity a supplier will accept |
| **Lead time** | days from order to delivery for a supplier |
| **Reorder point / safety stock** | inventory level that triggers a reorder, and the buffer kept |
| **Landed cost** | total cost in the buyer's currency (unit price x qty, converted via FX, plus fees) |
| **Purchase Order (PO)** | the recommended order: supplier, quantity, cost, expected delivery |
| **Disruption** | an external risk signal on a supplier/country (weather, events) |
| **Escalation** | the agent declines to recommend (no feasible supplier, over budget) and hands off |

## The data & tools (proposed, to confirm in review)
- **Procurement source = structured fixtures** (a stand-in for an ERP / procurement system, as #3's
  fixtures stand in for a Policy Admin System; the roadmap's ERP is Odoo): `suppliers.json`
  (per SKU: supplier, unit price, currency, MOQ, lead-time days, tier), `inventory.json` (per SKU:
  on-hand, reorder point, safety stock).
- The agent executes **deterministic procurement tools**: `get_suppliers(sku)`,
  `get_inventory(sku)`, `compute_reorder_quantity(...)`, `compute_landed_cost(...)` (uses FX),
  `estimate_delivery(lead_time, needed_by)`. Every number comes from a tool, never from the model.
- **Deterministic clock:** "today" (for the ETA vs needed-by check) is **injected** via a `ClockPort`
  (as in #2), so runs are reproducible. Offline the FX rate is a **fixed fixture** (not live), so the
  golden numbers are **exact**, not "within tolerance".
- **Risk/context layer (optional, online):** `fx_convert` (Frankfurter, real, reused from #1's
  pattern), plus a `disruption_signal(country)` built on **GDELT** / **Open-Meteo** / **World Bank**.
  Offline the eval uses recorded fixtures so it stays deterministic.
- **Phase 2 (Execute) actuator:** `pay_supplier(po)` via **Stripe test mode** (a test PaymentIntent,
  later Connect payout) for an **approved** PO. Test-mode only, deny-by-default, idempotency key =
  PO id, amount cap, paid amount = the **computed landed cost** (never model-chosen).

> **Decision update (Odoo + Authentik).** Phase-2 Execute is now the **real procurement write: create a
> Purchase Order in Odoo (draft), which a human confirms** (Odoo's draft -> purchase = approval = SoD);
> the agent is an **Authentik-governed Odoo service account** (create-only, cannot confirm). The Stripe
> test-mode references in this brief are an **optional** later settlement, not the primary Phase-2. The
> authoritative design is architecture AD7/AD8/AD13/AD14.

## Capability -> event
`plan_procurement_order` -> `ProcurementOrderPlanned` (a grounded PO recommendation for human
approval) **or** `ProcurementPlanningEscalated` (no feasible supplier / over budget / ungroundable).

## How grounding works here (the #2/#3 lesson applied)
- The **plan** is produced by the LLM but is **validated by code** before execution: every step binds
  to a known tool with valid arguments; an invalid plan is rejected, not executed.
- The **numbers** (reorder quantity, landed cost, delivery date, feasibility) come from
  **deterministic tools/code**, not the model. "No invented cost/quantity/date" is structural.
- A **feasibility guard** (code) rejects any recommendation that violates a **hard constraint**
  (below MOQ, lead time misses the needed-by date, landed cost over budget). Violations -> escalate.
  (**Automatic replanning** on infeasibility, the full Plan-and-Execute replan loop, is a labelled
  **post-MVP**; MVP escalates instead.)
- **Ranking is deterministic:** among feasible suppliers, code ranks by **lowest landed cost**
  (tie-break by supplier tier); other factors (disruption, lead-time margin) are **flags for the
  human**, never a silent trade-off.
- The LLM's role: write the plan, and **explain** the recommendation in plain language, citing the
  tool outputs it rests on. It never computes a number or chooses the winner.

## Scope
**In:** one **Plan-and-Execute (ReWOO)** agent (LangGraph) over the procurement tools; explicit
plan + code validation + deterministic execution + a Solver step; deterministic ranking; feasibility
guard; `ClockPort` for reproducible ETA; **abstention/escalation** on infeasible/over-budget; budget
+ max-steps bounds; **human-in-the-loop approval** (recommend-only in Phase 1); untrusted-content
boundary (from #2, on any free-text supplier/disruption data); Langfuse tracing; **FinOps measurement
(ReWOO vs a ReAct baseline)**; a minimal **Streamlit** UI; an **offline-deterministic eval** with
hard gates. **Phase 2 (Execute):** pay the supplier for an **approved** PO via **Stripe test mode**,
behind deny-by-default + mandatory human-approval gate + idempotency (key = PO id) + amount cap; the
first side-effecting action in the roadmap, used to teach a **fail-closed actuator pipeline**.

**Out:** **live (non-test) payments** and any ERP/supplier-system write; **automatic replanning** on
infeasibility (post-MVP); multi-agent supplier negotiation (**#7+**); RAG over supplier
contracts/catalogs (**#10**); demand-forecasting ML (**#15+**); real-time logistics tracking;
long-term memory.

### MVP cut
**MVP (Phase 1, recommend-only):** a requisition (SKU, quantity, needed-by date, budget, buyer
currency) -> a **grounded PO recommendation** (cheapest feasible supplier, order quantity, landed
cost, expected delivery, risk flags), every number traced to a tool, **or escalate** if no feasible
supplier. **Phase 2 (Execute):** human approves the PO -> **pay the supplier in Stripe test mode**
(idempotent, capped, test-only). **After MVP:** the live disruption/FX risk layer, the ReWOO-vs-ReAct
FinOps comparison, automatic replanning, the fuller eval set.

## Consumes (platform)
LiteLLM gateway (Claude tiers, EU; `tier-premium` default) · Langfuse · shared-infra · **Odoo**
(Purchasing) as the **live procurement source** and the **Phase-2 PO write** (fixtures stay the
offline gate) · **Authentik** (IdP) governing **human + agent identity** (SSO + an agent service
account, SoD) · Stripe (test mode) as an **optional** later settlement actuator. Frankfurter / GDELT /
Open-Meteo / World Bank for the optional risk layer. No #1 MCP dependency (its tools are
insurance-specific).

## Framework pre-selection (grid)
**LangGraph.** Per the rubric (`02-quote-assistant/docs/learning/concepts/framework-selection.md`),
#4's trigger is *multi-step plan/execute with deterministic control flow*. Lowest layer that fits:
LangGraph (explicit plan -> execute -> solve graph, with a code-validated plan and bounded loop).
Alternatives weighed: a plain Python workflow (viable, kept as the reference/equivalence proof, as in
#2/#3), and Deep Agents (rejected: overkill, this is a bounded plan, not open-ended long-horizon
delegation). Formalized as an ADR at the Architecture stage.

## Governance: AI Act
**Limited-risk (transparency):** a procurement recommendation to a human buyer, **not** an automated
decision on a person, so not Annex-III high-risk. Because the output drives spend, three controls are
**hard requirements regardless of tier**: **grounding** (no invented numbers), **human-in-the-loop
approval**, **transparency** (disclose it is AI). RGPD: minimal (supplier/commercial data, not
personal); prompt-injection containment on any free-text (supplier notes, disruption headlines) via
the #2 untrusted-content boundary.

**Phase 2 raises the stakes:** the agent gains an **actuating** capability (a test-mode payment), so
human approval becomes a **hard gate before the side effect**, not advisory. The actuator is
**fail-closed** (deny-by-default), **test-mode only** (a live key is a config/deploy error that must
abort), **idempotent** (key = PO id, so a retry never double-pays), **amount-capped**, and the paid
amount equals the **computed landed cost** (never a model-chosen figure). This is the #1 secure
tool-execution baseline applied to the roadmap's first write action.

### Agent identity & authorization (new competency in #4)
The first side-effecting action forces an identity story that read-only #1 to #3 could skip:
- **The agent has its own identity** (a non-human / service identity), distinct from any human: a
  dedicated **Stripe restricted key, test mode, least privilege** (create a test PaymentIntent and
  nothing else), held in shared-infra secrets (Vaultwarden / SOPS). Never a human's key, never live.
- **Identity (authN) is not authority (authZ).** The agent authenticates as itself, but is
  **authorized to pay only because a human approved this specific PO** (separation of duties): the
  executor checks an approval record (approver, PO id, amount) and refuses otherwise; the agent
  **cannot self-approve**. The approver is an authenticated user (Authentik SSO).
- **Attribution / non-repudiation:** every payment is logged with the agent identity + the approving
  human + the PO id + the idempotency key (Langfuse trace + an audit record).
This is what #4 adds on top of the reasoning pattern: **identity and least-privilege authorization for
an actuating agent.** It is also why Phase 2 is gated and separate from the recommend-only MVP.

## Success criteria & eval
Given a requisition: a **grounded, feasible** PO recommendation **or** an **escalation**; the agent
**never recommends an infeasible plan and never invents a number**. Eval on a **golden dataset**
(requisition -> expected feasible supplier / escalation, **exact** expected numbers offline from a
**fixed FX fixture**; tolerance only for the online risk layer), with the dangerous errors named and
gated:
- **Infeasible-recommendation rate** (recommends a plan that breaks MOQ / lead-time / budget, the
  **dangerous** error): **hard gate = 0**.
- **Number-grounding**: every number in the recommendation traces to a tool output (no invented
  values): **hard gate = 100%**.
- **Plan validity**: the plan is code-validated (known tools, resolvable ReWOO variables) before
  execution.
- **Optimality** (deterministic): among feasible suppliers it picks the **lowest landed cost**
  (tie-break by tier); checked exactly against the golden expectation.
- **Over-escalation rate** (a feasible order existed but it escalated): minimize, not a hard gate.
- **Phase 2 (Execute) gates:** **no payment without a matching human-approval record** (hard gate);
  **no double payment** (idempotency key = PO id); **test-mode enforced** (abort on a live key);
  **paid amount == computed landed cost**.
- Plus: **FinOps** (ReWOO vs ReAct token cost, measured), latency.

## Risks & assumptions
- **Infeasible/ungrounded recommendation** (critical) -> code-validated plan + deterministic numbers
  + feasibility guard + hard eval gate.
- **Plan hallucination** (a step calling a non-existent tool or bad args) -> validate the plan before
  executing; reject -> escalate.
- **Prompt injection** via supplier notes / disruption headlines -> untrusted-content boundary (#2).
- **FX / disruption drift** (live upstreams) -> offline eval on fixtures; live layer is opt-in/online.
- **Over-optimization** (cheapest but unreliable supplier) -> factor supplier tier + disruption flag;
  surface trade-offs for the human, do not silently pick.
- **Unsafe side effect (Phase 2)**: wrong / double / live payment -> **test-mode only** (abort on a
  live key), **human-approval gate**, **idempotency key = PO id**, **amount cap**, deny-by-default,
  paid amount = computed landed cost.
- **Agent identity misuse**: over-privileged or leaked credential -> **least-privilege Stripe
  restricted key** in the secret vault, scoped to test PaymentIntents only; agent **cannot
  self-approve** (SoD); full attribution (agent + approver + PO id) for non-repudiation.

## Next (BMAD)
PRD (FRs/NFRs, AI-Act tier, eval criteria incl. infeasible-recommendation + number-grounding + ReWOO
FinOps + Phase-2 execute gates, budget) -> Architecture (LangGraph plan->execute->solve graph;
code-validated plan; procurement tools over fixtures; feasibility guard; HITL approval; **Stripe
test-mode actuator + agent identity/authorization**; ADRs incl. framework + Plan-and-Execute/ReWOO +
deterministic grounding + **agent identity & least-privilege authorization for actions**; threat
model) -> sharded stories. Own repo `procurement-order-planner`.
