# procurement-order-planner

**Project #4** · a **Plan-and-Execute (ReWOO)** agent that turns a natural-language purchase
requisition into a **grounded purchase order recommendation**, then (Phase 2) writes a real
**Purchase Order in Odoo** on a human's approval. Builds on #2 (grounding, FinOps) and #3
(deterministic rails, abstain/escalate, graph == plain-loop equivalence).

Status: **MVP-core + live (LiteLLM + LangGraph) + Odoo integration + Phase-2 (draft PO write)**,
validated **end-to-end against a live Odoo 17 + LiteLLM gateway** under the agent's own least-privilege
identity. The offline gates stay deterministic (fixtures + fixed FX).

## System design

![procurement-order-planner system design](docs/architecture.png)

**Hexagonal**: the domain (compute + grounding) and the `DeterministicPlanner` engine are pure; the
LLM (LiteLLM), LangGraph, the Odoo data-port + PO write, Langfuse and the fixtures are **adapters**.
Full view: [docs/architecture.md](docs/architecture.md). Regenerate the diagram:
`uv run --with diagrams python docs/architecture_diagram.py` (needs graphviz `dot`).

## The safety design (why you can trust the recommendation)
- **No invented number, no infeasible order.** Every number is a **data-port value or a pure domain
  function** of them (`landed_cost`, `order_quantity`, `expected_delivery`); the LLM never computes.
  A **feasibility guard** rejects any order breaking MOQ / lead-time / budget and **escalates**.
- **The deterministic pipeline is the source of truth.** A no-LLM `DeterministicPlanner` produces the
  recommendation; the LLM (later) only extracts the requisition + plans which tools to call, and must
  produce the **same** recommendation (an equivalence gate, as in #2/#3).
- **Phase 2 writes safely.** The agent can only **create a draft PO**; a **human confirms** it in
  Odoo (its native approval = separation of duties). Identity is governed by **Authentik** (the
  agent is a least-privilege service account; the approver is an SSO user); the agent **cannot confirm**.

## Proof (real runs)

The live app against a real Odoo: a natural-language requisition becomes a grounded recommendation
(numbers from the engine, not the model):

![Streamlit: NL requisition -> grounded recommendation](blog/public/proof/streamlit.png)

Validated end-to-end, with the honest FinOps finding (a no-LLM pipeline gives the same recommendation;
ReWOO is cheaper and safer than ReAct) and the Phase-2 write (the agent creates an idempotent draft PO
under its own least-privilege identity):

![Real output: tests, live end-to-end, Phase-2 draft PO, FinOps](blog/public/proof/terminal.png)

![Metrics: 0 infeasible, 100% number-grounding, agent == no-LLM pipeline, ReWOO 222 vs ReAct 484 tokens](blog/public/proof/metrics-card.png)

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
  infrastructure/ fixture data-ports + clock  (Odoo data-port + LangGraph/LiteLLM added next)
evals/           declarative benchmark (scenarios.yaml, fixed FX) + protocol + scorers
```

## Docs (BMAD) · bilingual
- [project-brief](docs/project-brief.md) · [prd](docs/prd.md) ([fr](docs/prd.fr.md)) ·
  [architecture](docs/architecture.md) ([fr](docs/architecture.fr.md)) ·
  [stories](docs/stories.md) ([fr](docs/stories.fr.md))

The offline suite is **deterministic** (fixtures + fixed FX + a scripted model), so CI stays stable.
The **real Odoo** integration and the LLM planner run in the live/online layer; a deterministic
`DeterministicPlanner` reference keeps the offline gate honest and the LLM path verifiable.
