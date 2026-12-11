# Stories — Procurement order planner (#4)

- **BMAD role:** Scrum Master (sharded backlog)
- **Project:** #4 · single-agent · Supply chain / Procurement
- **Date:** 2026-12-11 · **Status:** draft
- **Inputs:** [prd.md](prd.md) · [architecture.md](architecture.md) · **French version:** [stories.fr.md](stories.fr.md)

Grouped by epic (E0-E10). Each story has acceptance criteria (implied by the AC wording) and a
**Traces** link to a PRD requirement or architecture decision. `★` = **MVP** (PRD §4: NL requisition
-> grounded PO recommendation, or escalate). **Phase 2 (E10) is post-MVP.**

## Epic overview
| Epic | Theme |
|------|-------|
| E0 | Foundations & CI |
| E1 | Data-ports + fixtures + domain computations (+ DeterministicPlanner) |
| E2 | plan -> execute -> solve graph (+ checkpointer) |
| E3 | Deterministic numbers + grounding + equivalence |
| E4 | NL extraction + intents + structured plan validation |
| E5 | Solve + feasibility escalation |
| E6 | FinOps (ReWOO vs ReAct vs pipeline) |
| E7 | Tracing + budget |
| E8 | Evaluation (offline gate + online) |
| E9 | Streamlit UI |
| E10 | Phase 2: Odoo PO write + confirm-approval + agent identity (Authentik) |

**MVP-core** (deterministic, offline, no LLM / no LangGraph / no keys, CI-green; proves "no infeasible
/ no invented number" on its own): S0.1, S0.2, S2.1 (contracts), S1.1, S1.2, S1.3, S1.4, S3.1, S5.2,
S8.1, S8.2.
**MVP-live** (LLM Planner + LangGraph graph + equivalence + UI): S2.2, S3.2, S4.1, S4.2, S4.3, S4.4,
S5.1, S7.1, S7.2, S9.1.
**Phase 2 (post-MVP):** S2.3 (checkpointer, only needed for the interrupt), E10.
Build order mirrors #3: MVP-core green first, then MVP-live, then Phase 2.

## E0 — Foundations & CI
- ★ **S0.1** Scaffold (uv, hexagonal `domain/application/infrastructure`, ruff + mypy --strict + pytest green). *Traces:* NFR10.
- ★ **S0.2** CI gate (ruff + mypy + pytest, + security like #1/#2). *Traces:* NFR10.
- **S0.3** Env settings (LiteLLM, Langfuse, checkpointer/Redis, token cap, model tier `tier-premium`; Stripe test key via the vault is Phase 2); no secrets; `.env.example`. *Traces:* AD11, AD12, AD7.

## E1 — Data-ports + fixtures + domain computations
- ★ **S1.1** **Procurement KB = structured fixtures standing in for an ERP** (in real life read via an ERP API, not parsed from docs; contracts RAG = #10). `suppliers.json` (per SKU: `supplier`, `unit_price`, `currency`, `moq`, `lead_time_days`, `tier`), `inventory.json` (per SKU: `on_hand`, `reorder_point`, `safety_stock`). 3-5 SKUs, varied; **synthetic**. *Traces:* §5, AD3.
- ★ **S1.2** **Data-ports** + adapters: `ProcurementPort` (`get_suppliers`, `get_inventory`) and `FxPort` (`convert`, a **fixed fixture offline**); unit-tested. *Traces:* AD3.
- ★ **S1.3** **Pure domain computations**: `reorder_quantity`, `landed_cost` (uses FX), `estimate_delivery` (uses `ClockPort`) + the **feasibility + ranking** rules. Pure, unit-tested. *Traces:* AD3.
- ★ **S1.4** **`DeterministicPlanner`** (no-LLM reference): structured `Requisition` -> `Recommendation`, the equivalence baseline **and** the real MVP-core engine. *Depends on* the domain contracts (S2.1). *Traces:* §9, AD1, AD3.
- **S1.5** (live, post-MVP) **`OdooProcurementPort`** over the real Odoo Purchasing (res.partner / product / product.supplierinfo (price, min_qty=MOQ, delay=lead time, sequence=tier) / stock.quant / reorder rules) + a **seed script** (synthetic suppliers/items/prices/stock). Used online + in the UI; **fixtures stay the offline gate**. Humans + the agent authenticate via **Authentik**. *Traces:* AD13, AD14.

## E2 — plan -> execute -> solve graph
- ★ **S2.1** Domain contracts: `Requisition` (+ `RequisitionIntent`), `Plan`, `SupplierOffer`, `Recommendation`, `Approval`, `PaymentResult` + the grounding rule (every number has provenance). Pure, unit-tested. *Traces:* §5.
- ★ **S2.2** LangGraph graph **Plan -> ValidatePlan -> Execute -> Rank -> Guard -> Solve**, bounded; a scripted `LlmPort` run terminates via each exit (recommend / escalate). *Traces:* FR2, AD1.
- **S2.3** (Phase 2) **Checkpointer** wired (in-memory for tests; a Redis adapter): run state persists. **Only needed for the Phase-2 interrupt**; Phase 1 runs start -> recommend with no pause, so this moves to E10. *Traces:* AD12.

## E3 — Deterministic numbers + grounding + equivalence
- ★ **S3.1** **Guard rail**: reject any **infeasible** candidate (MOQ / lead-time vs needed-by / budget / no supplier) -> `escalate`; require **provenance** on every number (data-port or domain function). *Traces:* FR6, FR8, AD3, AD5.
- ★ **S3.2** **Equivalence gate**: for the **same extracted `Requisition`**, the graph's recommendation **equals** the `DeterministicPlanner`'s (tests the deterministic core, independent of the LLM extraction; as #2/#3's graph == plain loop). *Traces:* FR15, NFR2.

## E4 — NL extraction + intents + structured plan validation
- ★ **S4.1** **Planner** (LiteLLM, temp 0): NL requisition -> extract `{intent, sku, quantity?, needed_by?, budget?, buyer_currency}` + emit a **structured plan** (tool-name **enum**, typed args) in one call. *Traces:* FR1, FR2, AD6.
- ★ **S4.2** **Plan validation** (code): known tools, valid args, resolvable vars; invalid -> `escalate`. *Traces:* FR3, AD4.
- ★ **S4.3** **Requisition intents** (`reorder_to_safety_stock` / `one_off_buy` / `budget_constrained`) make the plan genuinely vary; a per-intent test. *Traces:* AD2, AD6.
- ★ **S4.4** **Untrusted-content boundary**: requisition + supplier text are data, never instructions (injection test). *Traces:* FR9, AD9.

## E5 — Solve + feasibility escalation
- ★ **S5.1** **Solve node** (temp 0): explain the chosen PO citing data; **no arithmetic, no choice** (a test asserts the explanation adds no number). *Traces:* FR7.
- ★ **S5.2** **Escalation paths**: over-budget / lead-time miss / no supplier / below-MOQ unaffordable / ambiguous requisition -> `escalate` with a reason; emit `ProcurementPlanningEscalated`. *Traces:* FR6, PRD §9.

## E6 — FinOps (ReWOO vs ReAct vs pipeline)
- **S6.1** **ReAct baseline** variant (per-step reasoning) over the same tools, for comparison. *Traces:* AD2.
- **S6.2** **FinOps measurement**: LLM calls + tokens across the three variants (ReWOO / ReAct / no-LLM pipeline) on the same tasks; `bench/` doc. *Traces:* NFR5.
- **S6.3** (post-MVP, online) **`disruption_signal(country)`** risk layer (GDELT / Open-Meteo / World Bank) -> `flags[]` only (never changes the deterministic ranking). *Traces:* PRD §4 risk layer.

## E7 — Tracing + budget
- ★ **S7.1** **BudgetGuard** (token cap) + max-steps -> `escalate`. *Traces:* FR14.
- ★ **S7.2** **Langfuse trace** per run (plan, tool calls, tokens; variant tag); no-op default. *Traces:* FR10, NFR9.

## E8 — Evaluation (offline gate + online)
- ★ **S8.1** **Golden dataset** (~12-15 cases: feasible / tie-break tier / over-budget / lead-miss / below-MOQ / no-supplier / cross-currency FX / ambiguous / injection) + a **fixed FX fixture**; exact numbers. *Traces:* PRD §9.
- ★ **S8.2** **Offline eval + hard gates** (infeasible-recommendation = 0, number-grounding = 100%, plan validity, equivalence); CI. *Traces:* NFR1-3, FR15.
- **S8.3** **Online suite** (real model + real Stripe test mode) nightly/opt-in. *Traces:* PRD §9.

## E9 — Streamlit UI
- ★ **S9.1** **Streamlit**: NL requisition -> PO recommendation (or escalate), labelled AI-generated. The **approve / reject** controls are shown but their **effect is wired in Phase 2 (E10)**. *Traces:* FR11.

## E10 — Phase 2: Odoo PO write + confirm-approval + agent identity (post-MVP)
- **S10.1** **Authentik identities**: an **agent service account** (least-privilege group: create a draft PO, **not** confirm) + approver users (confirm group); map Authentik groups to Odoo groups. *Traces:* AD8, AD14.
- **S10.2** **PO store** (`po_id -> recommendation`) + **interrupt / resume**: the graph pauses at `AwaitApproval` (checkpoint) and resumes on the human's confirm / reject. *Traces:* AD1, AD12.
- **S10.3** **Execute = create a Purchase Order in Odoo (draft)** via the agent's least-privilege API key/token; the human **confirms** it (Odoo approval = SoD); `amount = landed_cost`; attribution logged (agent + submitter + po_id). *Traces:* FR12, FR13, AD7, AD8.
- **S10.4** (optional) **Stripe test-mode settlement** after confirm: a **fake** PaymentPort + a Stripe test adapter; **idempotency = po_id**; **amount cap**; **test-mode enforced**. *Traces:* AD7.
- **S10.5** **Phase-2 eval gates**: the agent **cannot confirm** a PO (SoD); no write without the agent identity; reject -> no PO; double resume -> **a single PO** (idempotency). *Traces:* NFR4.

## Reuse from #2/#3 (copy-now, extract-at-third-consumer)
LiteLLM adapter pattern, Langfuse no-op tracer, `ClockPort`, the untrusted-content boundary, the
offline-eval + fake-port harness, and the graph == plain-loop equivalence pattern are reused from
#2/#3 by copying now; a shared library is extracted only at the third consumer (rule of three).

## Next
Create the repo `procurement-order-planner`, build the MVP (Phase 1) to a green offline gate, then
Phase 2 (E10). Same per-project deliverables as #1-#3: bilingual blog + proof captures + README
system-design diagram + a gitignored LinkedIn post.
