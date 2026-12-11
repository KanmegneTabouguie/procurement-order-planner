"""The LangGraph agent must produce the SAME recommendation (numbers + choice) as the deterministic
engine for the same extracted requisition; the LLM only changes the explanation text."""

from __future__ import annotations

from procurement_order_planner.domain.models import Recommendation, Requisition
from procurement_order_planner.infrastructure.graph import LangGraphProcurementAgent
from tests.fakes import NullTrace, ScriptedLlm, planner

EXCLUDE = {"explanation"}


def _agent(req: Requisition | None) -> LangGraphProcurementAgent:
    return LangGraphProcurementAgent(llm=ScriptedLlm(req), planner=planner(), trace=NullTrace())


def test_graph_equivalent_to_deterministic_engine() -> None:
    req = Requisition(sku="SKU-100", intent="one_off_buy", quantity=100, budget=2000, needed_by="2027-01-15")
    graphed: Recommendation = _agent(req).run("any natural-language text")
    direct = planner().plan(req)
    assert graphed.model_dump(exclude=EXCLUDE) == direct.model_dump(exclude=EXCLUDE)
    assert graphed.explanation == "Scripted explanation."  # the LLM supplied the prose


def test_graph_escalates_when_extraction_fails() -> None:
    rec = _agent(None).run("gibberish that cannot be parsed")
    assert rec.status == "escalate"
    assert rec.reason is not None


def test_graph_passes_through_engine_escalation() -> None:
    req = Requisition(sku="SKU-100", intent="one_off_buy", quantity=100, budget=500)  # over budget
    rec = _agent(req).run("buy 100 of SKU-100 on a tiny budget")
    assert rec.status == "escalate"  # no solve/explain on an escalation
