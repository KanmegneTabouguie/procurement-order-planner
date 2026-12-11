"""Test helpers: the real deterministic ports over the repo fixtures, with a fixed clock."""

from __future__ import annotations

import pathlib
from dataclasses import dataclass
from datetime import date

from procurement_order_planner.application.planner import DeterministicPlanner
from procurement_order_planner.domain.models import Recommendation, Requisition
from procurement_order_planner.infrastructure.clock import FixedClock
from procurement_order_planner.infrastructure.fixtures import FixtureFxPort, FixtureProcurementPort

DATA_DIR = pathlib.Path(__file__).resolve().parent.parent / "data"
TODAY = date(2026, 12, 11)


def planner() -> DeterministicPlanner:
    return DeterministicPlanner(
        procurement=FixtureProcurementPort(DATA_DIR),
        fx=FixtureFxPort(DATA_DIR),
        clock=FixedClock(TODAY),
    )


class NullTrace:
    def event(self, name: str, **attrs: object) -> None:
        return None


@dataclass
class ScriptedLlm:
    """A fake LlmPort: extract returns a preset Requisition (or None), explain returns fixed text."""

    requisition: Requisition | None
    explanation: str = "Scripted explanation."

    def extract(self, text: str) -> Requisition | None:
        return self.requisition

    def explain(self, recommendation: Recommendation, requisition: Requisition) -> str:
        return self.explanation
