# Plan-and-Execute and ReWOO

## The idea

**Plan-and-Execute** separates *deciding what to do* from *doing it*: the model writes a plan once,
then code executes the steps. **ReWOO** (Reasoning WithOut Observation) is the frugal variant: the
model produces the whole plan in a single pass, without seeing intermediate tool results, then a
**solver** turns the executed steps into the final answer. Compare with **ReAct**, which reasons
again after *every* observation (one model call per step).

In #4 the shape is:

```
extract  -> plan the requisition (NL -> RequisitionIntent, parameters)   [LLM, once]
decide   -> DeterministicPlanner runs the plan: get_suppliers, evaluate,  [pure code]
            filter feasible, rank, recommend
solve    -> explain the recommendation in natural language                [LLM, once]
```

Two LLM calls for a feasible run (extract + explain), one for an escalate (extract only, nothing to
explain). That is exactly what `tests/test_finops.py` asserts with its `CountingLlm`.

## Why ReWOO here, not ReAct

The decision in this domain (which supplier is feasible, what quantity, what landed cost) is a
**pure function of the catalog + FX + the requisition**. There is no branch that genuinely needs the
model to look at a tool result and change its mind. So the extra ReAct round-trips buy nothing but
tokens and a chance for the model to inject a bad choice. Measured in `bench/measure_tokens.py`:
ReWOO 222 tokens / 2 calls vs ReAct 484 / 3 vs the no-LLM pipeline 0. ReWOO is **cheaper and safer**.

See [finops-token-measurement](finops-token-measurement.md).

## Where the LLM actually earns its place

Only in `extract` (natural-language parameter extraction + intent selection, `AD6`) and `solve`
(explanation). The numbers and the decision never come from the model, which is the point of
[deterministic-grounding-and-feasibility](deterministic-grounding-and-feasibility.md).

## This is a workflow, on purpose

Plan-and-Execute here is a **workflow**, not an agent: the model does not decide the path, code does
(`DeterministicPlanner`). An agent would let the model loop and choose tools (ReAct-style); we proved
that buys only tokens. The canonical workflow-vs-agent lesson (and why LangGraph, not LangChain) lives
in #2: [workflow-vs-agent](https://github.com/KanmegneTabouguie/quote-assistant/blob/main/docs/learning/concepts/workflow-vs-agent.md).

## Where to look
`infrastructure/graph.py` (the extract -> decide -> solve orchestration), `application/planner.py`
(`DeterministicPlanner`, the decide step), `bench/measure_tokens.py` + `bench/TOKENS.md`.
Decisions: AD2, AD3, AD6.
