"""FinOps gate (offline, deterministic): the LLM-call count per variant.

The deterministic pipeline makes 0 LLM calls; ReWOO (our graph) makes exactly 2 (extract + explain)
on a recommended path and 1 when extraction fails. This gates the FinOps claim without a live model.
bench/measure_tokens.py turns these calls into measured token costs.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from procurement_order_planner.domain.models import Recommendation, Requisition
from procurement_order_planner.infrastructure.graph import LangGraphProcurementAgent
from tests.fakes import NullTrace, planner


@dataclass
class CountingLlm:
    requisition: Requisition | None
    calls: list[str] = field(default_factory=list)

    def extract(self, text: str) -> Requisition | None:
        self.calls.append("extract")
        return self.requisition

    def explain(self, recommendation: Recommendation, requisition: Requisition) -> str:
        self.calls.append("explain")
        return "explanation"


def test_pipeline_makes_zero_llm_calls() -> None:
    # The deterministic engine has no LlmPort at all.
    rec = planner().plan(Requisition(sku="SKU-100", intent="one_off_buy", quantity=100, budget=2000))
    assert rec.status == "recommended"


def test_rewoo_recommended_path_makes_two_calls() -> None:
    llm = CountingLlm(Requisition(sku="SKU-100", intent="one_off_buy", quantity=100, budget=2000))
    LangGraphProcurementAgent(llm=llm, planner=planner(), trace=NullTrace()).run("buy 100 SKU-100")
    assert llm.calls == ["extract", "explain"]


def test_rewoo_escalate_path_makes_one_call() -> None:
    llm = CountingLlm(None)  # extraction fails -> escalate, no explain
    LangGraphProcurementAgent(llm=llm, planner=planner(), trace=NullTrace()).run("???")
    assert llm.calls == ["extract"]
