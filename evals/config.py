"""Load the declarative benchmark + protocol."""

from __future__ import annotations

import pathlib
from typing import Any

import yaml

ROOT = pathlib.Path(__file__).parent


def load_scenarios() -> list[dict[str, Any]]:
    return list(yaml.safe_load((ROOT / "scenarios.yaml").read_text(encoding="utf-8")))


def load_thresholds() -> dict[str, Any]:
    return dict(yaml.safe_load((ROOT / "thresholds.yaml").read_text(encoding="utf-8")))
