# MISSION-001: MVP core (DeterministicPlanner engine + grounding + guard + eval)

- **Mode:** Autonome (knowledge transfer after)
- **Objective:** a verifiable, offline, deterministic core that turns a requisition into a grounded
  purchase-order recommendation and **escalates** rather than recommend an infeasible order.

## Acceptance (all met)
- `uv run ruff check . && uv run mypy && uv run pytest -q` green.
- Offline golden eval: infeasible recommendations = 0, number-grounding = 100%
  (`tests/test_eval.py`, `evals/scorers.py`).
- Every recommended number is a data-port value or a pure domain function of them
  (`domain/grounding.py:numbers_grounded`).

## What was built
- `domain/`: `Requisition`/`RequisitionIntent`, `SupplierOffer`, `InventoryRecord`, `Provenance`,
  `Recommendation`, `Approval`, `PurchaseOrderResult`; `compute.py` (required/order quantity, unit +
  total landed cost with FX, max affordable quantity, delivery estimate); `grounding.py`.
- `application/`: `ports.py` (`ProcurementPort`, `FxPort`, `ClockPort`, `LlmPort`, `TracePort`,
  `PurchaseOrderPort`); `planner.py` (`DeterministicPlanner`: plan -> validate -> get_suppliers ->
  evaluate -> filter feasible -> rank -> recommend).
- `infrastructure/`: `fixtures.py` (`FixtureProcurementPort`, `FixtureFxPort`), `clock.py`
  (`FixedClock`/`SystemClock`).
- `data/`: `suppliers.json` (SKU-100 Acme/Globex/Initech, SKU-200 USCorp[USD]/EuroCorp,
  SKU-300 SlowCo), `inventory.json`, `fx.json` (USD->EUR 0.92).
- `evals/`: `scenarios.yaml` (12 golden cases, fixed FX), `thresholds.yaml`, `scorers.py`.

## What this teaches
Grounding + feasibility as **code invariants** (AD3, AD4, AD5): "covered feasibly" is
supplier x MOQ x lead time x budget, computed in `domain/compute.py`, never asserted by a model.
See [deterministic-grounding-and-feasibility](../../concepts/deterministic-grounding-and-feasibility.md).

## Deliverables
Decisions: AD3, AD4, AD5, AD6. Concepts:
[deterministic-grounding-and-feasibility](../../concepts/deterministic-grounding-and-feasibility.md),
[plan-and-execute-rewoo](../../concepts/plan-and-execute-rewoo.md).

## Practice next
Add a supplier to `data/suppliers.json` whose lead time just misses the need-by date and a matching
scenario; watch `is_infeasible_recommendation` keep the gate at 0 by escalating.
