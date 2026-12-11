"""Test helpers: the real deterministic ports over the repo fixtures, with a fixed clock."""

from __future__ import annotations

import pathlib
from datetime import date

from procurement_order_planner.application.planner import DeterministicPlanner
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
