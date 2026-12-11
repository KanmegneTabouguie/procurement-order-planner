"""LangGraph orchestrator for the Plan-and-Execute agent (MVP-live).

The graph is: **extract** (LLM -> structured Requisition) -> **decide** (the deterministic
`DeterministicPlanner` computes + ranks + guards) -> **solve** (LLM explains). The LLM only extracts
and explains; the numbers and the choice come from the engine, so the agent's recommendation EQUALS
the no-LLM `DeterministicPlanner` for the same extracted Requisition (the equivalence gate,
tests/test_graph.py). LangGraph earns its place at Phase 2 (the human-in-the-loop interrupt, AD1);
here it is the runtime + a learning objective, with the plain engine kept as the reference.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from procurement_order_planner.application.planner import DeterministicPlanner
from procurement_order_planner.application.ports import LlmPort, TracePort
from procurement_order_planner.domain.models import Recommendation, Requisition


class AgentState(TypedDict):
    text: str
    req: Requisition | None
    recommendation: Recommendation | None


@dataclass
class LangGraphProcurementAgent:
    llm: LlmPort
    planner: DeterministicPlanner
    trace: TracePort

    def _extract(self, state: AgentState) -> dict[str, Any]:
        req = self.llm.extract(state["text"])
        self.trace.event("extract", ok=req is not None)
        if req is None:
            return {
                "recommendation": Recommendation(
                    status="escalate", feasible=False, reason="could not understand the requisition"
                )
            }
        return {"req": req}

    def _route_extract(self, state: AgentState) -> str:
        return "end" if state["recommendation"] is not None else "decide"

    def _decide(self, state: AgentState) -> dict[str, Any]:
        req = state["req"]
        assert req is not None  # guaranteed by _route_extract
        rec = self.planner.plan(req)
        self.trace.event("decide", status=rec.status)
        return {"recommendation": rec}

    def _route_decide(self, state: AgentState) -> str:
        rec = state["recommendation"]
        return "solve" if rec is not None and rec.status == "recommended" else "end"

    def _solve(self, state: AgentState) -> dict[str, Any]:
        rec = state["recommendation"]
        req = state["req"]
        assert rec is not None and req is not None
        explanation = self.llm.explain(rec, req)
        self.trace.event("solve", chars=len(explanation))
        return {"recommendation": rec.model_copy(update={"explanation": explanation})}

    def _compile(self) -> Any:
        graph = StateGraph(AgentState)
        graph.add_node("extract", self._extract)
        graph.add_node("decide", self._decide)
        graph.add_node("solve", self._solve)
        graph.set_entry_point("extract")
        graph.add_conditional_edges("extract", self._route_extract, {"decide": "decide", "end": END})
        graph.add_conditional_edges("decide", self._route_decide, {"solve": "solve", "end": END})
        graph.add_edge("solve", END)
        return graph.compile()

    def run(self, text: str) -> Recommendation:
        identity = getattr(self.llm, "prompt_identity", None)
        if callable(identity):
            self.trace.event("prompt", **identity())
        state: AgentState = {"text": text, "req": None, "recommendation": None}
        final: AgentState = self._compile().invoke(state)
        rec = final["recommendation"]
        assert rec is not None
        return rec
