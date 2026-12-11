# Progress: procurement-order-planner (#4)

Competency tracker. A level moves only on evidence (a passed exercise or assessment), not assertion.

| Skill | Level | Evidence |
|-------|-------|----------|
| Plan-and-Execute / ReWOO (plan once, execute, solve) | Working | `infrastructure/graph.py`, `bench/measure_tokens.py`, `tests/test_finops.py` (ReWOO 2 LLM calls, escalate 1) |
| Deterministic grounding (numbers from data-port / pure domain) | Working | `domain/compute.py`, `domain/grounding.py` (`numbers_grounded`), `evals/scorers.py` (`grounding_ok`) |
| Feasibility guard + escalate (MOQ / lead time / budget) | Working | `application/planner.py` (`DeterministicPlanner`), `tests/test_planner.py`, `evals/scorers.py` (`is_infeasible_recommendation`) |
| Agent == no-LLM pipeline (equivalence gate) | Working | `tests/test_graph.py` (graph reco == `DeterministicPlanner`) |
| LangGraph orchestration adapter | Working | `infrastructure/graph.py` (`StateGraph`: extract -> decide -> solve), equivalence test |
| LiteLLM forced tool-call extraction (untrusted-text boundary) | Working | `infrastructure/litellm_llm.py` (`LiteLLMPlanner`), `tests/test_litellm.py` |
| Real Odoo integration (XML-RPC data-port) | Working | `infrastructure/odoo.py` (`OdooClient`, `OdooProcurementPort`), `tests/test_odoo.py`, live validated |
| Phase-2 safe write (draft PO, approval, SoD, idempotency, amount) | Working | `application/confirm.py` (`ExecuteApprovedPO`), `infrastructure/odoo.py` (`OdooPurchaseOrderPort`), `tests/test_phase2.py`, live validated |
| Agent identity + least-privilege authZ (Authentik, authN != authZ) | Working | AD8 + AD14; least-privilege service account validated live (create draft, cannot confirm) |
| FinOps token measurement (ReWOO vs ReAct vs pipeline) | Working | `bench/measure_tokens.py`, `bench/TOKENS.md` (222/2 vs 484/3 vs 0) |
| Evaluation (offline golden gate + online suite) | Working | `evals/scenarios.yaml`, `tests/test_eval.py` (0 infeasible, grounding = 100%), online eval validated |
| Observability (Langfuse tracing) | Partial | `infrastructure/langfuse_trace.py` (no-op default); not yet exercised against a live Langfuse |
| Durable HITL (Redis checkpointer interrupt/resume) | Not started | AD1 + AD12 designed; the Streamlit approve/reject hook is disabled pending the checkpointer |

## Next to practice
- Wire the LangGraph Redis checkpointer and turn the Streamlit approve/reject hook into a real
  interrupt/resume (AD1 + AD12); then re-validate the equivalence and Phase-2 gates.
- Exercise `LangfuseTrace` against a live Langfuse and record a trace of a ReWOO run.
- Add the optional Stripe test-mode settlement after confirm (AD7) and an ADR if it changes a risk.
