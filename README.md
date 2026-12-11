# procurement-order-planner

**Project #4** · a **Plan-and-Execute (ReWOO)** agent that turns a natural-language purchase
requisition into a **grounded purchase order recommendation**, then (Phase 2) writes a real
**Purchase Order in ERPNext** on a human's approval. Builds on #2 (grounding, FinOps) and #3
(deterministic rails, abstain/escalate, graph == plain-loop equivalence).

Status: **MVP-core** (the deterministic engine + offline eval gate). The live LLM planner + LangGraph
graph, the real **ERPNext** data-port, and Phase-2 (PO write + human submit-approval) are the next
slices.

## The safety design (why you can trust the recommendation)
- **No invented number, no infeasible order.** Every number is a **data-port value or a pure domain
  function** of them (`landed_cost`, `order_quantity`, `expected_delivery`); the LLM never computes.
  A **feasibility guard** rejects any order breaking MOQ / lead-time / budget and **escalates**.
- **The deterministic pipeline is the source of truth.** A no-LLM `DeterministicPlanner` produces the
  recommendation; the LLM (later) only extracts the requisition + plans which tools to call, and must
  produce the **same** recommendation (an equivalence gate, as in #2/#3).
- **Phase 2 writes safely.** The agent can only **create a draft PO**; a **human submits** it in
  ERPNext (its native approval = separation of duties). Identity is governed by **Authentik** (the
  agent is a least-privilege service account; the approver is an SSO user); the agent **cannot submit**.

## Quick start (clone, verify, offline, no keys)
```bash
git clone <this-repo> procurement-order-planner
cd procurement-order-planner
uv sync
uv run pytest -q          # deterministic offline tests incl. the eval gate
uv run ruff check . && uv run mypy
```

## Layout (hexagonal)
```
data/                       suppliers.json / inventory.json / fx.json  (ERP + FX stand-in = offline gate)
src/procurement_order_planner/
  domain/        models · compute (pure) · grounding
  application/   ports + DeterministicPlanner (the MVP-core engine)
  infrastructure/ fixture data-ports + clock  (ErpNext data-port + LangGraph/LiteLLM added next)
evals/           declarative benchmark (scenarios.yaml, fixed FX) + protocol + scorers
```

## Docs (BMAD) · bilingual
- [project-brief](docs/project-brief.md) · [prd](docs/prd.md) ([fr](docs/prd.fr.md)) ·
  [architecture](docs/architecture.md) ([fr](docs/architecture.fr.md)) ·
  [stories](docs/stories.md) ([fr](docs/stories.fr.md))

The offline suite is **deterministic** (fixtures + fixed FX + a scripted model), so CI stays stable.
The **real ERPNext** integration and the LLM planner run in the live/online layer; a deterministic
`DeterministicPlanner` reference keeps the offline gate honest and the LLM path verifiable.
