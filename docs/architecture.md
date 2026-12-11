# Architecture: Procurement order planner (#4)

- **BMAD role:** Architect (HLD + key decisions)
- **Project:** #4 · single-agent · Supply chain / Procurement · builds on #2 and #3
- **Date:** 2026-12-11 · **Status:** draft (reviewed)
- **Inputs:** [prd.md](prd.md) · [project-brief.md](project-brief.md) · **French version:** [architecture.fr.md](architecture.fr.md)

## 1. Context

```mermaid
flowchart LR
  U["Buyer<br/>Streamlit UI"] -->|"natural-language requisition"| A(("Procurement planner<br/>Plan-and-Execute, LangGraph"))
  A -->|"get_suppliers / get_inventory (data ports)"| P["Procurement data<br/>ERP-stand-in fixtures"]
  A -->|"fx_convert (core, cross-currency)"| F["Frankfurter FX"]
  A -->|"plan (single call) + explanation"| L["LiteLLM gateway<br/>Claude tiers, EU"]
  A -->|"spans, tokens"| T["Langfuse"]
  A -->|"pause / resume on approval"| C["Checkpointer<br/>(Redis)"]
  A -->|"grounded PO recommendation OR escalate"| U
  U -->|"approve / reject a PO"| A
  A -.->|"Phase 2: settle approved PO (test)"| S["Stripe<br/>test mode"]
  A -.->|"optional risk flags"| X[("GDELT / Open-Meteo / World Bank<br/>disruption, online")]
```
FX is **core** (cross-currency landed cost); the disruption layer and Stripe are optional/Phase 2.

## 2. Architectural drivers (from the PRD)

| Driver | Consequence |
|--------|-------------|
| No infeasible / invented recommendation (safety) | **numbers are data-port values or pure domain functions of them**, never LLM; ranking + feasibility in code; the recommendation **equals a no-LLM pipeline** |
| The plan is model-written and must vary by request | the LLM extracts params + picks the **requisition intent** and emits a **structured plan** (tool-name enum); the plan is **code-validated** before execution |
| The plan shape depends on `get_suppliers` | LLM plans the **workflow + params**; the **per-supplier fan-out is deterministic code**, not LLM steps |
| LLM must earn its cost | NL extraction + **intent selection** (plans genuinely differ); FinOps measured vs ReAct **and** a no-LLM pipeline |
| A payment is a real side effect | **test-mode only, fail-closed, idempotent, amount-capped**, human-approved; agent has its **own least-privilege identity** |
| Approval is asynchronous | the graph **pauses (interrupt + checkpoint) at approval and resumes** on the approval record; this is the concrete trigger that justifies LangGraph (durable HITL) |
| Authority is not identity | agent authenticates as itself but settles only on a **human-approval record** (SoD, no self-approve); amount re-checked at settle |
| Untrusted text (requisition, supplier notes) | observations boundary (reuse #2): text is data, never instructions |
| Observable + evaluable | Langfuse trace/request; offline-deterministic eval gate (fake PaymentPort) + online |

## 3. Style: hexagonal (ports & adapters)
Core (domain + application) knows nothing about LangGraph/LiteLLM/Stripe/Streamlit. **Data-ports (I/O)
are separate from pure domain computations**: computations are not "tools", they are domain code the
executor calls.
- **domain/ (pure):** `Requisition` (+ `RequisitionIntent`), `Plan`, `SupplierOffer`, `Recommendation`
  (PO), `Approval`, `PaymentResult`; the **pure computations** (`reorder_quantity`, `landed_cost`,
  `estimate_delivery`) and the **rules** (feasibility = MOQ + lead-time + budget; cheapest feasible,
  tie-break tier; numbers must trace to data-ports or these functions).
- **application/:** **data-ports** (`ProcurementPort`: `get_suppliers` / `get_inventory`; `FxPort`:
  `convert`) + action/infra ports (`LlmPort`, `ApprovalPort`, `PaymentPort`, `ClockPort`, `TracePort`,
  `CheckpointPort`) + the `PlanProcurementOrder` use-case (plan -> validate -> execute -> rank -> guard
  -> solve -> [interrupt] -> settle) + a **no-LLM `DeterministicPlanner`** reference for the equivalence
  test.
- **infrastructure/:** LangGraph graph **with a checkpointer** (pause/resume); LiteLLM adapter (plan +
  explain, temp 0); fixture `ProcurementPort`; Frankfurter `FxPort`; Langfuse tracer; **Stripe
  `PaymentPort`** (Phase 2) with a **fake PaymentPort** for tests; an `ApprovalPort` + a **PO store**
  (`po_id -> recommendation`, for resume + amount re-check).

## 4. The plan -> execute -> solve graph (with a HITL interrupt)

The LLM **plans once** (ReWOO: intent + params + which tools), **deterministic code executes and
decides**, the LLM **explains** once. For Phase 2 the graph **interrupts at approval** and **resumes**
on the approval record (LangGraph checkpointer). Safety is enforced by **code rails around the graph**.

```mermaid
stateDiagram-v2
  [*] --> Plan
  Plan --> ValidatePlan: structured ReWOO plan (single LLM call)
  ValidatePlan --> Escalate: invalid plan (unknown tool / bad args)
  ValidatePlan --> Execute: plan valid
  Execute --> Rank: data-port results (deterministic per-supplier fan-out + domain computations)
  Rank --> Guard: cheapest feasible candidate
  Guard --> Solve: feasible + every number grounded
  Guard --> Escalate: infeasible (MOQ / lead-time / budget / no supplier)
  Solve --> Recommend: grounded PO recommendation (persisted with po_id)
  Recommend --> AwaitApproval: Phase 2 (interrupt + checkpoint)
  AwaitApproval --> Settle: resumed, approval record matches po_id + amount
  AwaitApproval --> Refused: resumed with a rejection / no approval
  Settle --> [*]: Stripe test-mode PaymentIntent (idempotent)
  Recommend --> [*]: Phase 1 ends here
  Escalate --> [*]
  Refused --> [*]
```

| Node | Responsibility | Port |
|------|----------------|------|
| **Plan** | the LLM **extracts params + picks the requisition intent** and emits a **structured plan** (tool-name **enum**, typed args) in **one call**; missing essentials -> Escalate | `LlmPort` |
| **ValidatePlan** (code rail) | every step binds a **known tool** with valid args + resolvable vars; else **Escalate** (no hallucinated plan) | domain |
| **Execute** (code) | call the **data-ports** (`get_suppliers`, `get_inventory`, `fx.convert`); the **per-supplier fan-out is code**; **pure domain computations** (reorder qty, landed cost, ETA) run here; "today" via `ClockPort` | `ProcurementPort` + `FxPort` + `ClockPort` |
| **Rank** (code) | order quantity (`max(required, MOQ)`, round up only if affordable), filter feasible, pick **lowest landed cost** (tie-break tier) | domain |
| **Guard** (code rail) | reject any **infeasible** candidate -> **Escalate**; require every number to trace to a data-port or a domain function | domain |
| **Solve** | the LLM **explains** the chosen PO citing data; **no arithmetic, no choice** | `LlmPort` |
| **AwaitApproval** (Phase 2) | **interrupt + checkpoint**: persist the PO (`po_id`) and pause until a human acts | `CheckpointPort` + PO store |
| **Settle** (Phase 2) | on resume, settle **only** if the **approval record** matches (`po_id` + amount), **test-mode**, **idempotent** (`key = po_id`), **amount-capped**, `amount = landed_cost`; agent under its **own least-privilege identity**; **cannot self-approve**; a rejection -> Refused | `ApprovalPort` + `PaymentPort` |

**Rails (code, not the model):** structured plan **validated before execution**; all numbers are
data-port values or **pure domain functions** of them (never LLM); **ranking + feasibility
deterministic**; the recommendation **must equal the no-LLM `DeterministicPlanner`** (equivalence, as
#2/#3's graph == plain loop); a **BudgetGuard** (token cap) + max-steps bound the loop; Phase 2 is a
**fail-closed actuator** gated by an approval record + idempotency + test-mode + a least-privilege
agent identity, resumed from a **checkpoint**.

## 5. Data contracts
- **RequisitionIntent** (enum): `reorder_to_safety_stock` (restock to the reorder point) ·
  `one_off_buy` (a specific quantity) · `budget_constrained` (maximise quantity within a budget). The
  intent **selects which tools/constraints the plan uses**, so plans genuinely differ.
- **Requisition**: `raw_text` + extracted `{intent, sku, quantity?, needed_by?, budget?, buyer_currency}`,
  `session_id?`. Extraction is the LLM's job; the raw text is **untrusted**.
- **Plan** (ReWOO): `steps[] = {tool, args, out_var}` with `tool` constrained to the known enum;
  code-validated before execution.
- **SupplierOffer** (from `get_suppliers`): `supplier`, `unit_price` + `currency`, `moq`,
  `lead_time_days`, `tier`.
- **Recommendation (PO)**: `po_id`, `status` (`recommended`/`escalate`), `supplier`, `order_quantity`,
  `unit_price` + `currency`, `fx_rate`, `landed_cost` (buyer currency), `expected_delivery`,
  `feasible`, `flags[]`, `provenance[]` (number -> data-port or domain function), `explanation` (no
  arithmetic), `reason`. Persisted in the **PO store** under `po_id`.
- **Approval**: `po_id`, `approver`, `amount`, `decision` (`approve`/`reject`), `approved_at`. Written
  by the **authenticated approver** (SSO in the live UI); the settle step **re-checks** `amount`
  against the stored PO (guards approve-then-change). Store integrity is assumed (tampering is out of
  scope, noted in the threat model).
- **PaymentResult**: `status` (`paid`/`refused`), `stripe_payment_intent_id`, `amount_minor`
  (`round(landed_cost * 10^d)`), `currency`, `idempotency_key` (= `po_id`), `approver`, `reason`.

> *Scope note:* fixtures are the **offline deterministic gate**; the **real Odoo Purchasing is
> the live `ProcurementPort`** (a separate adapter, used online + in the UI, AD13). Phase-2 Execute
> **creates a real Purchase Order in Odoo** (draft -> human confirm, AD7); an optional Stripe
> test-mode settlement can follow. Contracts (RAG, #10) and demand forecasting (#15+) remain out of scope.

## 6. Key decisions (ADR summary)

| # | Decision | Why |
|---|----------|-----|
| AD1 | **LangGraph** orchestration, justified by the **Phase-2 HITL interrupt + checkpoint** (pause on approval, resume) | that is the concrete trigger (durable HITL); the Phase-1 line is a plain pipeline, kept as the reference |
| AD2 | **ReWOO** (plan once + solve once) with **intent-varying plans**, plus **ReAct and no-LLM-pipeline baselines** + a FinOps comparison | the reasoning pattern for #4; honest FinOps (does LLM planning earn its cost?) |
| AD3 | **Numbers from data-ports or pure domain functions; ranking + feasibility in code; the LLM only explains** | makes "no invented number / no infeasible order" **structural**; verified by equivalence |
| AD4 | **Structured plan (tool-name enum) + code validation before executing** | the model cannot name a non-existent tool; never run a hallucinated plan |
| AD5 | **Feasibility guard -> escalate**; automatic replanning is post-MVP | MVP fails safe; the replan loop is a labelled later step |
| AD6 | **NL parameter extraction + requisition-intent selection by the Planner** | this is where the LLM earns its place; numbers stay deterministic |
| AD7 | **Execute = create a Purchase Order in Odoo (draft)**; the human **confirms** it (Odoo's native approval workflow = SoD). An optional Stripe test-mode settlement can follow | the real procurement write; the roadmap's first side effect, done safely |
| AD8 | **Agent identity + least-privilege authorization, governed by Authentik**: both the agent and the approver are identities in **Authentik** (the shared-infra IdP). The agent is an Authentik **service account** in a least-privilege group (create a draft PO, **not** confirm); the approver is an Authentik user in a confirm-capable group; **SoD = Authentik group membership** mapped to Odoo groups. The agent's concrete Odoo credential is a least-privilege API key/token tied to that service account (in the vault). | identity (authN) is not authority (authZ); centralized IAM + RBAC + SoD, the new #4 competency |
| AD9 | **Untrusted-content boundary** (reuse #2) | requisition + supplier text are data, never instructions |
| AD10 | **Offline-deterministic eval (fake PaymentPort) + online**; equivalence gate | gate the deterministic paths; measure the model-written plan online |
| AD11 | **LiteLLM gateway + temperature 0** (reuse #2/#3) | routing, budget, EU, no keys in repo; reproducible planning |
| AD12 | **Durable state via a checkpointer** (Redis) | persist the run so approval can pause/resume (enables AD1's HITL) |
| AD13 | **Real Odoo integration** as the live `ProcurementPort` (Purchasing: res.partner / product / product.supplierinfo (price, min_qty=MOQ, delay=lead time, sequence=tier) / stock.quant / reorder rules); **fixtures stay the offline gate** | Odoo is on shared-infra; use it live like #2 used #1's real server, and keep the deterministic CI gate on fixtures |
| AD14 | **Authentik (shared-infra) as the single IdP** (OIDC/SAML/LDAP) for the Streamlit UI and Odoo; humans via SSO, the agent via an Authentik **service account** (client-credentials) | one place for identity + access + audit; no ad-hoc per-app logins; underpins AD8's SoD |

Each becomes a short ADR file at implementation (as in #1/#2/#3's `docs/adr/`).

## 7. Security / threat model (STRIDE-lite)
| Threat | Mitigation |
|--------|------------|
| **Prompt injection** via requisition / supplier / disruption text | observations boundary (AD9); text never enters instructions |
| **Infeasible or invented recommendation** | deterministic computations + ranking + feasibility + equivalence (AD3-5) |
| **Plan hallucination** (unknown tool / bad args) | structured plan (tool enum) + validate before executing -> escalate (AD4) |
| **Unsafe side effect** (double / live / wrong-amount payment) | test-mode only, idempotency (`= po_id`), amount cap, `amount = landed_cost`, deny-by-default (AD7) |
| **Forged / changed approval** | approval written by the authenticated approver (SSO); settle **re-checks amount** vs the stored PO; no self-approve (AD8); store integrity assumed (noted) |
| **Identity misuse / privilege escalation** | least-privilege restricted key in the vault; approval-record authZ; attribution (AD8) |
| **Denial of wallet** | token budget + max-steps; Phase 2 amount cap |

## 8. AI Act & oversight
Limited-risk (transparency). Evidence: transparency label (UI) · **human approval/reject before any
write** (recommend-only Phase 1; durable interrupt for the human) · grounding (data-port + domain
numbers, equal to the pipeline) · **least-privilege agent identity + SoD governed by Authentik (IdP)**,
the human confirms in Odoo · data minimization + untrusted-content boundary. Formal note in the
threat model.

## 9. Testability & evaluation
- **Offline (deterministic, CI gate):** plan validation, deterministic fan-out + domain computations +
  ranking + feasibility, number-grounding, **equivalence to the `DeterministicPlanner`**, and the
  **interrupt/resume + approval/idempotency/test-mode** logic via a **fake `PaymentPort`** + an
  in-memory checkpointer + a scripted `LlmPort` + a fixed FX fixture. Resume cases: approve -> settle;
  reject -> refused; resume without approval -> refused; double resume -> one payment.
- **Online (local/opt-in):** real-model NL extraction + intent/plan quality; ReWOO vs ReAct vs pipeline
  FinOps; live FX/disruption; **real Stripe test-mode** settlements.
- Pure units: computations, feasibility/ranking rules, the plan validator, the equivalence check.

## 10. Next (BMAD)
Sharded stories by epic: E0 scaffold/CI · E1 data-ports + fixtures + domain computations (+
`DeterministicPlanner`) · E2 plan -> validate -> execute -> rank -> guard -> solve graph (+ checkpointer)
· E3 deterministic numbers + grounding + equivalence · E4 NL extraction + intents + structured plan
validation + escalate · E5 feasibility guard + ranking · E6 FinOps (ReWOO vs ReAct vs pipeline) · E7
Langfuse + budget · E8 eval (offline gate + online) · E9 Streamlit UI · **E1-live: real
`OdooProcurementPort` + seed script** (used online/UI; fixtures stay the gate) · **E10 Phase 2:
Odoo Purchase Order write (draft) + human confirm-approval (interrupt/resume) + agent identity
(Odoo API key/role); optional Stripe test settlement**. Own repo `procurement-order-planner`.
