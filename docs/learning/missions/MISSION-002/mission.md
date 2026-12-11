# MISSION-002: live adapters (LangGraph + LiteLLM + Streamlit + online eval)

- **Mode:** Autonome (knowledge transfer after)
- **Objective:** wire the deterministic core to a real runtime (LangGraph orchestration, a LiteLLM
  extract/explain, a Streamlit UI) and an online evaluation, without weakening any safety property.

## Acceptance (all met)
- `ruff` + `mypy` (strict) + `pytest` green; offline tests pass, online suite deselected
  (`-m 'not online'`).
- `tests/test_graph.py`: the LangGraph agent's recommendation **equals** the plain
  `DeterministicPlanner` for every scenario (graph == no-LLM pipeline).
- `tests/test_litellm.py`: extraction is a **forced `submit_requisition` tool-call**; the requisition
  text is framed as untrusted data; unparseable/invalid model output fails closed to escalate.
- `tests/test_finops.py`: a feasible ReWOO run makes exactly 2 LLM calls, an escalate makes 1.

## What was built
- `infrastructure/graph.py`: `LangGraphProcurementAgent` (`StateGraph`: extract -> decide -> solve),
  same `DeterministicPlanner` and guard as the plain core.
- `infrastructure/litellm_llm.py`: `LiteLLMPlanner` (`LlmPort`): forced tool-call extraction +
  explanation, temperature 0, the requisition handled as an untrusted-text boundary (AD9).
- `infrastructure/langfuse_trace.py` (`NoopTrace`/`LangfuseTrace`/`build_tracer`),
  `infrastructure/settings.py`, `app.py` (composition root: `_procurement_port`, `build_agent`,
  `plan_requisition`), `streamlit_app.py` (NL requisition -> recommendation/escalate; Phase-2
  approve/reject hook present but disabled).
- `bench/measure_tokens.py` + `bench/TOKENS.md` (ReWOO 222/2 vs ReAct 484/3 vs pipeline 0).
- `evals/`: scorers + the online eval path; `pytest` marker `online` kept out of the default run.

## What this teaches
A framework (LangGraph) added as an **adapter** for a concrete later need (Phase-2 HITL), proven
equivalent to the plain core; forced-schema tool calling as a structural safety control; an online
eval that keeps the same zero-infeasible, 100%-grounding gate as offline. See
[langgraph-and-hitl](../../concepts/langgraph-and-hitl.md) and
[plan-and-execute-rewoo](../../concepts/plan-and-execute-rewoo.md).

## Deliverables
Decisions: AD1, AD2, AD6, AD9, AD10, AD11. Concepts:
[langgraph-and-hitl](../../concepts/langgraph-and-hitl.md),
[finops-token-measurement](../../concepts/finops-token-measurement.md).

## Practice next
Run the online eval against a live LiteLLM gateway and confirm the gate still holds; then try to make
the extraction step accept an instruction hidden in the requisition text (it must stay data).
