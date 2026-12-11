"""Composition root: wire the live adapters (LiteLLM planner + deterministic engine) and run one
natural-language requisition. The data-port is the fixtures by default; swap to OdooProcurementPort
once Odoo is up (hexagonal)."""

from __future__ import annotations

from procurement_order_planner.application.planner import DeterministicPlanner
from procurement_order_planner.application.ports import ProcurementPort
from procurement_order_planner.domain.models import Recommendation
from procurement_order_planner.infrastructure.clock import SystemClock
from procurement_order_planner.infrastructure.fixtures import FixtureFxPort, FixtureProcurementPort
from procurement_order_planner.infrastructure.graph import LangGraphProcurementAgent
from procurement_order_planner.infrastructure.langfuse_trace import build_tracer
from procurement_order_planner.infrastructure.litellm_llm import LiteLLMPlanner
from procurement_order_planner.infrastructure.settings import Settings, load_settings


def _procurement_port(settings: Settings) -> ProcurementPort:
    """Live Odoo data-port when configured; otherwise the offline fixtures (the gate's source)."""
    if settings.odoo_url and settings.odoo_db and settings.odoo_username and settings.odoo_password:
        from procurement_order_planner.infrastructure.odoo import OdooClient, OdooProcurementPort

        client = OdooClient(settings.odoo_url, settings.odoo_db, settings.odoo_username, settings.odoo_password)
        return OdooProcurementPort(client)
    return FixtureProcurementPort(settings.catalog_dir)


def build_agent(settings: Settings) -> LangGraphProcurementAgent:
    planner = DeterministicPlanner(
        procurement=_procurement_port(settings),
        fx=FixtureFxPort(settings.catalog_dir),
        clock=SystemClock(),
    )
    llm = LiteLLMPlanner(
        model_tier=settings.litellm_model_tier,
        base_url=settings.litellm_base_url,
        api_key=settings.litellm_api_key,
    )
    return LangGraphProcurementAgent(llm=llm, planner=planner, trace=build_tracer(settings.langfuse_enabled))


def plan_requisition(text: str, settings: Settings | None = None) -> Recommendation:
    return build_agent(settings or load_settings()).run(text)
