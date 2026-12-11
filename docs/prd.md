# PRD: Procurement order planner (#4)

- **BMAD role:** Product Manager (PRD)
- **Project:** #4 (Level 1 Reasoning patterns) · single-agent · Supply chain / Procurement
- **Date:** 2026-12-11 · **Status:** draft (reviewed)
- **Inputs:** [project-brief.md](project-brief.md) · **French version:** [prd.fr.md](prd.fr.md)

## 1. Summary
A **Plan-and-Execute (ReWOO)** agent that turns a **natural-language** purchase requisition ("I need
500 units of SKU-123 by March, budget 10k EUR") into a **grounded purchase order recommendation**: the
Planner reads the request and writes an explicit plan once (which tools apply, with the extracted
parameters), deterministic code executes the tools, and a Solver composes the recommendation (cheapest
feasible supplier, quantity, landed cost, expected delivery, risk flags). It **escalates** rather than
recommend an infeasible or ungrounded order. A **fully deterministic pipeline (no LLM)** is kept as the
reference, and the agent's recommendation must **equal** it (equivalence proof, as in #2/#3). Phase 2
adds the **Execute** half: on a human's approval, it **settles the PO in Stripe test mode**, under its
**own least-privilege identity** and a hard approval gate. It learns Plan-and-Execute, ReWOO,
deterministic control flow, safe side effects and agent identity on top of #2 and #3.

> **Decision update (Odoo + Authentik).** Phase-2 Execute is the **real procurement write: create a
> Purchase Order in Odoo (draft), which a human confirms** (Odoo's draft -> purchase = approval = SoD);
> the agent is an **Authentik-governed Odoo service account** (create-only, cannot confirm). The Stripe
> test-mode wording below (FR12, §5 PaymentResult, §8) is an **optional** later settlement, not the
> primary Phase-2. Authoritative design: architecture AD7/AD8/AD13/AD14.

## 2. Goals and non-goals
**Goals**
- Turn a **natural-language** requisition into a **grounded, feasible** PO recommendation, or **escalate**.
- Make "no invented number" and "no infeasible order" **structural**: numbers from tools, feasibility
  and ranking from code; the recommendation must **equal the deterministic pipeline's**.
- Teach **ReWOO** (plan once, execute, solve) and measure its **FinOps** cost against two baselines:
  a **ReAct** per-step agent and a **no-LLM deterministic pipeline**.
- Phase 2: a **safe actuator** (Stripe test mode) with **human approval + agent identity + idempotency**.

**Non-goals**
- No live (non-test) payment; no ERP / supplier-system write; no real PO submission.
- No multi-agent negotiation (#7+); no RAG over supplier docs (#10); no demand-forecasting ML (#15+);
  no automatic replanning (post-MVP); no long-term memory.

## 3. Users
| User | Need |
|------|------|
| Buyer / procurement officer | a trustworthy PO recommendation to approve or reject, or a clear hand-off |
| Approver (human) | to approve or reject a specific PO before any payment; an audit trail |
| Engineer (me) | a reference Plan-and-Execute/ReWOO agent with deterministic rails + a safe actuator |

## 4. Scope & MVP
**In (Phase 1, recommend-only):** one Plan-and-Execute (ReWOO) agent (LangGraph) that takes a
**natural-language requisition**; the Planner extracts parameters + selects tools; the plan is
**code-validated**; deterministic execution (incl. the per-supplier fan-out) + deterministic ranking +
feasibility guard + Solver; `ClockPort`; abstention/escalation; budget + max-steps bounds;
untrusted-content boundary (on the requisition + supplier text); Langfuse tracing; **FinOps measurement
(ReWOO vs ReAct vs no-LLM pipeline)**; a **deterministic pipeline reference + equivalence test**;
Streamlit UI; offline-deterministic eval + hard gates.
**In (Phase 2, execute):** on explicit human approval (or rejection) of a specific PO, **settle it via
Stripe test mode** behind deny-by-default + approval gate + agent identity + idempotency + amount cap.
**Out:** as non-goals.

**MVP:** NL requisition -> grounded PO recommendation **or** escalate. **Phase 2:** approve -> test-mode
settlement (or reject -> no payment). **After MVP:** live FX/disruption risk layer, automatic
replanning, fuller eval set.

## 5. Output contracts
**Plan** (ReWOO): the Planner emits, in a **single** call, the **workflow shape + extracted
parameters** (which tools apply to this requisition and with what arguments). The **per-supplier
fan-out** (`compute_landed_cost` / `estimate_delivery` for each supplier `get_suppliers` returns) and
the **ranking** are **deterministic code**, not LLM-planned steps. The plan is **code-validated**
before execution.

**Recommendation (PO)** (typed):
- `po_id`: a unique id assigned at recommendation time (the idempotency anchor for Phase 2)
- `status`: `recommended` | `escalate`
- `supplier`, `order_quantity`, `unit_price` + `currency`, `fx_rate`, `landed_cost` (buyer currency),
  `expected_delivery`, `feasible` (bool), `flags[]` (disruption, tier, lead-time margin)
- `provenance[]`: each number mapped to the tool call that produced it (**required**)
- `explanation`: the LLM's plain-language rationale (phrasing of tool facts; **no arithmetic**)
- `reason`: why escalated (when `status = escalate`)

**PaymentResult** (Phase 2, typed):
- `status`: `paid` | `refused`
- `stripe_payment_intent_id` (test), `amount_minor` (= `round(landed_cost * 10^d)` for the currency),
  `currency`, `idempotency_key` (= `po_id`)
- `approver`, `approved_at` · `reason` (when `refused`: no approval / rejected / cap exceeded / not test mode)

**Rules (safety):**
- A `recommended` PO is returned **only if** code confirms it is **feasible** (MOQ, lead time vs
  needed-by, landed cost vs budget) and **every number has provenance**. Else `escalate`.
- The LLM **never** computes a number or chooses the supplier; code ranks and computes, the LLM explains.
- The agent's recommendation must **equal** the no-LLM deterministic pipeline's for the same requisition.
- A settlement happens **only** on a matching **human-approval record** for that exact PO (`po_id` +
  amount), **in test mode**, **idempotent** (`idempotency_key = po_id`); a **rejection** or a missing
  approval -> `refused`. The agent **cannot self-approve**.

## 6. Functional requirements
| ID | Requirement |
|----|-------------|
| FR1 | Accept a **natural-language requisition**. The Planner **extracts** `sku`, `quantity`, `needed_by`, `budget`, `buyer_currency` (+ optional `session_id`); missing/ambiguous essentials -> `escalate`. |
| FR2 | **Planner**: in a **single** LLM call, emit an explicit **ReWOO plan** = the workflow shape + extracted parameters (which tools, with which args), not step-by-step reasoning. |
| FR3 | **Validate the plan in code** before any execution: every step binds a **known tool** with valid args and **resolvable** variables. Invalid plan -> `escalate` (never execute a hallucinated plan). |
| FR4 | **Execute** deterministically over the tools (`get_suppliers`, `get_inventory`, `compute_reorder_quantity`, `compute_landed_cost` [FX], `estimate_delivery`); the **per-supplier fan-out is code**, not LLM steps. Every number comes from a tool. "Today" is injected via `ClockPort`. |
| FR5 | **Deterministic ranking + feasibility**: code computes the order quantity (`max(required, MOQ)` and reorder logic; round up to MOQ only if within budget), filters feasible suppliers (MOQ, lead-time vs needed-by, landed cost vs budget), and picks the **lowest landed cost** (tie-break by tier). The model does not choose. |
| FR6 | **Feasibility guard**: if no feasible supplier (over budget / lead-time miss / no supplier / below-MOQ unaffordable) -> `escalate`, emit `ProcurementPlanningEscalated`. |
| FR7 | **Solver**: compose the PO recommendation; the LLM **explains** it, citing tool outputs; it performs **no arithmetic** and makes **no choice**. |
| FR8 | Every number carries **provenance** to a **data-port value or a pure domain function** of data-port values; **never LLM-computed**. Verified by re-running the deterministic computation (the equivalence check, FR15). |
| FR9 | **Untrusted-content boundary**: the requisition text, supplier notes and disruption headlines are data, never instructions (from #2). |
| FR10 | **Langfuse trace** per run (plan, tool calls, tokens), tagged by variant (ReWOO / ReAct / deterministic). |
| FR11 | **Transparency**: output labelled AI-generated; minimal **Streamlit** UI; recommend-only until a human acts. |
| FR12 | **Phase 2 Execute**: on explicit human **approval** of a specific PO, call `settle_po(po)` via **Stripe test mode** (a test PaymentIntent, a **stand-in for settling the PO**; true supplier payout via Connect is later); `amount_minor == round(landed_cost * 10^d)`; **idempotency key = `po_id`** (protects a retry of the same PO, not two distinct orders); **amount cap**; **test-mode enforced** (abort on a live key); deny-by-default. |
| FR13 | **Agent identity & authorization**: the agent authenticates with its **own least-privilege Stripe restricted test key** (from the secret vault). The authorization primitive is an **approval record** (approver + `po_id` + amount); the agent settles **only** on a match, **cannot self-approve**, and honours a **rejection**. Authentik SSO authenticates the approver **in the live UI only** (the eval uses the approval record directly). Every settlement is attributed (agent + approver + `po_id` + idempotency key). |
| FR14 | **Bounds**: per-run token budget + max-steps; exceeding -> `escalate`. |
| FR15 | **Deterministic pipeline reference**: a no-LLM pipeline produces the same recommendation shape; a test asserts the agent's recommendation **equals** it for every golden requisition (as #2/#3's graph == plain-loop). |

## 7. Non-functional requirements (provisional targets)
| ID | Requirement | Target |
|----|-------------|--------|
| NFR1 (safety) | **Infeasible-recommendation rate** (recommended a plan breaking MOQ/lead-time/budget) | **hard gate = 0** |
| NFR2 (grounding) | **Number-grounding**: every recommended number is a **data-port value or a pure domain function of them** (never LLM); verified by equivalence to the pipeline | **100%** |
| NFR3 (plan validity) | Plan code-validated (known tools, resolvable vars) before execution | 100% |
| NFR4 (execute safety) | Phase 2: no settlement without approval; honours rejection; no double payment (idempotency); test-mode enforced; `amount == landed_cost` | **hard gates** |
| NFR5 (FinOps) | LLM-call + token cost measured across **three variants** (ReWOO, ReAct, no-LLM pipeline) on the same tasks; equivalence of their recommendation asserted | ReWOO < ReAct; pipeline = floor; measured |
| NFR6 (latency) | p50 end-to-end (recommendation) | measured |
| NFR7 (reliability) | A failing tool degrades to `escalate`, never crashes | no unhandled error |
| NFR8 (security) | Untrusted-content isolation; least-privilege agent identity; secrets in vault; no live key in code | injection + identity tests pass |
| NFR9 (observability) | Every run traced | 100% |
| NFR10 (quality) | Hexagonal, typed, `mypy --strict`, offline tests; online eval opt-in | CI gate green |

> **Honesty on the gates.** The CI hard gates prove the **deterministic** parts (plan validation,
> fan-out, feasibility, ranking, number-grounding, equivalence to the pipeline, and the
> approval/idempotency/test-mode logic) with a scripted model + fixed fixtures + a **fake PaymentPort**
> (no Stripe call in CI). Residual risk on the **model-written plan** (parameter extraction + tool
> selection) is measured **online** (real model + real Stripe test mode), not gated in CI.

## 8. Governance: AI Act
**Limited-risk (transparency):** a procurement recommendation to a human buyer, **not** an automated
decision on a person, so not Annex-III high-risk. Hard controls regardless of tier:
- **Transparency**: output labelled AI-generated (FR11).
- **Human oversight**: recommend-only; a settlement requires an explicit human **approval** of the
  exact PO and honours a **rejection** (FR12-13); infeasible/ungroundable -> escalate (FR6).
- **Grounding**: numbers from tools, ranking/feasibility from code, equal to the deterministic pipeline;
  no invented figure (FR4-8, FR15).
- **Actuator safety + identity**: Phase 2 is **fail-closed**, **test-mode only**, **idempotent**,
  **amount-capped**; the agent has its **own least-privilege identity** and **cannot self-approve**
  (SoD), with full attribution (FR13). The authorization primitive is the approval **record**; SSO is
  only the live-UI login. This is the #1 secure tool-execution baseline applied to the first write action.
- **Data governance (RGPD)**: supplier/commercial data, minimal; untrusted-content containment (FR9).

## 9. Evaluation & FinOps
**Golden dataset** (~12-15 cases): a feasible NL requisition (expected cheapest supplier) · a tie-break
on tier · **over-budget -> escalate** · **lead-time misses needed-by -> escalate** · **quantity below
MOQ** (round up within budget, else escalate) · **no supplier for the SKU -> escalate** ·
cross-currency (FX) landed cost · a plan exercising all tools · **ambiguous requisition -> escalate** ·
an **injection** in the requisition / a supplier note · **Phase 2**: approval present -> test settlement
with correct idempotency; **rejection -> refused**; **no approval -> refused**; **double confirm -> a
single payment**. Each case pins expected verdict + **exact numbers** from a **fixed FX fixture**.

**Metrics:**
- **Infeasible-recommendation rate**: **hard gate = 0**.
- **Number-grounding** (identity to tool outputs): **100%**.
- **Plan validity** (validated before execution): 100%.
- **Equivalence**: the agent's recommendation equals the no-LLM pipeline's (hard check).
- **Optimality**: lowest feasible landed cost; a **deterministic-correctness** check of the ranking
  code (not a model-dependent metric).
- **Over-escalation rate**: minimize (not a gate).
- **Phase-2 execute gates**: no settlement without approval; honours rejection; no double payment;
  test-mode enforced; `amount == landed_cost`.
- **FinOps**: ReWOO vs ReAct vs no-LLM pipeline (LLM calls + tokens) on the same tasks; **cost per
  successful recommendation**; latency.

**Offline (CI gate, deterministic):** plan validation, execution over fixtures (fixed FX), fan-out,
ranking, feasibility, number-grounding, equivalence, and the approval/idempotency/test-mode logic via a
**fake PaymentPort** + a scripted model. **Online (local/opt-in):** real-model plan quality,
ReWOO-vs-ReAct-vs-pipeline FinOps, live FX/disruption, and **real Stripe test-mode** settlements.

**FinOps:** ReWOO plans once + solves once (fewer LLM calls than ReAct's per-step reasoning); the no-LLM
pipeline is the floor. Measure the token delta and whether LLM planning earns its cost here.
`tier-premium` default (as #2), cheaper fallback measured.

## 10. Dependencies (platform)
LiteLLM gateway (EU) · Langfuse · shared-infra · **Odoo** (Purchasing): the **live procurement
source** + the **Phase-2 PO write** (fixtures stay the offline gate) · **Authentik** (IdP): governs
**human + agent identity** (SSO for the UI/Odoo; an agent **service account** with a least-privilege
group; SoD) · the secret vault (Vaultwarden/SOPS) for the agent's Odoo credential · Stripe (test
mode) as an **optional** later settlement. Optional risk layer: Frankfurter / GDELT / Open-Meteo /
World Bank. No vector DB / #1 MCP.

## 11. Risks & assumptions
| Risk | Mitigation |
|------|------------|
| Infeasible / ungrounded recommendation (critical) | code-validated plan + tool-only numbers + feasibility guard + equivalence + hard gate |
| Plan hallucination (unknown tool / bad args / wrong params) | validate before executing; reject -> escalate (FR3); online eval of extraction |
| Prompt injection via requisition / supplier / disruption text | untrusted-content boundary (FR9) |
| Unsafe side effect (Phase 2): wrong/double/live payment | test-mode only, approval gate, idempotency (= `po_id`), amount cap, deny-by-default, amount = landed cost |
| Agent identity misuse (over-privilege / leak) | least-privilege Stripe restricted key in vault; no self-approval (SoD); full attribution |
| LLM planning adds cost without value | the deterministic pipeline is the honest floor; FinOps measures whether planning earns its keep |
| FX / disruption drift (live) | offline fixtures; live layer opt-in/online |
| Over-optimization (cheapest but risky) | surface tier + disruption as flags for the human; never silently trade off |

## 12. Success criteria
A natural-language requisition returns a **grounded, feasible** PO recommendation **or** an
**escalation**; the recommendation **equals the deterministic pipeline's**, **never infeasible, never an
invented number**; a settlement happens **only** on an explicit human approval (and honours a
rejection), **in test mode**, **idempotently**, under the agent's **own least-privilege identity**;
every run is traced and its cost measured; the eval gate holds **infeasible-recommendation rate = 0**
and **number-grounding = 100%** on the deterministic paths.

## 13. Next (BMAD)
Architecture (LangGraph plan -> execute -> solve graph; NL parameter extraction; code-validated plan;
procurement tools over fixtures; `ClockPort`; deterministic fan-out + ranking + feasibility guard;
Solver; **no-LLM pipeline reference + equivalence**; HITL approve/reject; **Stripe test-mode actuator +
agent identity/authorization**; hexagonal; ADRs incl. framework (LangGraph), Plan-and-Execute/ReWOO,
deterministic grounding, **agent identity & least-privilege authorization**, temperature 0; threat
model) -> sharded stories. Own repo `procurement-order-planner`.
