# LangGraph orchestration and human-in-the-loop

## What LangGraph is doing here

`infrastructure/graph.py:LangGraphProcurementAgent` is a `StateGraph` with three nodes that mirror
the ReWOO shape: `extract` (LLM) -> `decide` (the pure `DeterministicPlanner`) -> `solve` (LLM
explanation). The orchestration is the adapter; the decision stays in the domain. Crucially,
`tests/test_graph.py` asserts the graph's recommendation **equals** the plain `DeterministicPlanner`,
so adding the framework changed nothing about the answer. See
[deterministic-grounding-and-feasibility](deterministic-grounding-and-feasibility.md).

## Why LangGraph at all (the honest justification)

Per the framework-selection rubric (reuse #2's concept), you pick the lowest layer that works. A
plain pipeline already runs Phase 1. LangGraph earns its place for **one** concrete Phase-2 need
(AD1): the approval pause must be **durable** - the run stops at the recommendation, a human
approves possibly much later, and the run resumes without recomputing. That is a LangGraph
`interrupt` + a checkpointer (AD12, Redis), not something a plain function gives you for free.

## The state of HITL in this repo

Designed, not yet wired. `streamlit_app.py` has the approve/reject hook **disabled** pending the
checkpointer. The current graph runs straight through to a recommendation; the interrupt/resume loop
and the Redis checkpointer are the next build step (see `progress.md`). This is deliberate: the
repo does not pretend to have durable HITL until the checkpointer is real.

## Why not make the LLM a free agent in the loop

A LangGraph agent *could* be given tools and left to loop (ReAct-style). #4 does not: the model
plans once and explains, the graph routes, and code decides. That keeps the equivalence gate valid
and the token cost low ([finops-token-measurement](finops-token-measurement.md)).

## Workflow, not agent

This graph is a **workflow**: the model plans once and explains, the graph routes, and
`DeterministicPlanner` decides. The model never owns the path, which is why the equivalence gate
holds. For the full workflow-vs-agent distinction and why LangGraph (not LangChain), see the
canonical cross-project lesson in #2:
[workflow-vs-agent](https://github.com/KanmegneTabouguie/quote-assistant/blob/main/docs/learning/concepts/workflow-vs-agent.md).

## Where to look
`infrastructure/graph.py`, `tests/test_graph.py` (equivalence), `streamlit_app.py` (the disabled
Phase-2 hook), `infrastructure/settings.py`. Decisions: AD1, AD12. Rubric: #2
`docs/learning/concepts/framework-selection.md`.
