"""Clock adapters. A fixed clock makes ETA vs needed-by reproducible in tests and the eval."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class FixedClock:
    value: date

    def today(self) -> date:
        return self.value


class SystemClock:
    def today(self) -> date:
        return date.today()
