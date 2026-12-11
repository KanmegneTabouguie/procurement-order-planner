# Deterministic grounding and the feasibility guard

## Grounding: every number is a data-port value or a pure function of them

The rule (AD3): the LLM **never computes a number**. Each figure in a `Recommendation` is either a
value read from a data-port (supplier price, MOQ, lead time, inventory on hand, FX rate) or a **pure
domain function** of those values. Those functions live in `domain/compute.py`:

- `required_quantity` / `order_quantity` (respecting MOQ),
- `unit_landed_cost` / `landed_cost` (price x quantity, converted via FX),
- `max_affordable_quantity` (budget / unit landed cost),
- `estimate_delivery` (clock + lead time).

`domain/grounding.py:numbers_grounded` then re-checks a produced recommendation against the source
offers, so "no invented number" is a **code invariant**, not a hope. The eval scorer
`evals/scorers.py:grounding_ok` turns it into a hard gate (grounding = 100%).

## The feasibility guard: escalate rather than recommend the impossible

`application/planner.py:DeterministicPlanner` runs: plan -> validate essentials -> `get_suppliers`
-> `_evaluate` each supplier -> **filter to feasible only** -> `_rank` -> `_recommend`. A supplier is
feasible only if it can meet MOQ, lead time (delivery on or before the need-by date) and budget. If
none is feasible, the planner **escalates** instead of returning a best-effort bad order. The scorer
`evals/scorers.py:is_infeasible_recommendation` asserts the count of infeasible recommendations is
**0**, and `tests/test_planner.py` exercises the escalate paths (out-of-budget, too-slow supplier).

## Why this is the safety story

Because the decision is a deterministic function, a **no-LLM pipeline** can reproduce it exactly, and
`tests/test_graph.py` asserts the LangGraph agent's recommendation **equals** that pipeline. The LLM
cannot smuggle in a different choice: if it did, equivalence would fail. See
[plan-and-execute-rewoo](plan-and-execute-rewoo.md) for why that also makes ReWOO the right pattern.

## Where to look
`domain/compute.py`, `domain/grounding.py`, `domain/models.py` (`Recommendation`, `Provenance`),
`application/planner.py`, `evals/scorers.py`, `tests/test_compute.py`, `tests/test_planner.py`,
`tests/test_eval.py`. Decisions: AD3, AD4, AD5.
