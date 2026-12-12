# Learning docs: procurement-order-planner (#4)

Knowledge transfer tied to the real code of this repo: how the Plan-and-Execute (ReWOO) agent, the
deterministic grounding and feasibility guard, the real Odoo integration, the Phase-2 draft-PO write
and the agent's own least-privilege identity actually work, so the engineer can reproduce and extend
them without an AI agent.

The through-line of #4: the LLM understands natural language and explains, but **code decides**; and
the moment the agent **acts** (writes a PO), it needs **its own identity** (authN) that is distinct
from its **authority** (authZ).

## Concepts (write-once, reused across missions)
- [Plan-and-Execute and ReWOO](concepts/plan-and-execute-rewoo.md)
- [Deterministic grounding and the feasibility guard](concepts/deterministic-grounding-and-feasibility.md)
- [Agent identity: authN is not authZ (Authentik + SoD)](concepts/agent-identity-authn-authz.md)
- [Odoo integration and the safe draft-PO write](concepts/odoo-integration-and-safe-write.md)
- [LangGraph orchestration and human-in-the-loop](concepts/langgraph-and-hitl.md)
- [FinOps: measuring tokens (ReWOO vs ReAct vs pipeline)](concepts/finops-token-measurement.md)

## Missions
- [MISSION-001: MVP core (DeterministicPlanner engine + grounding + guard + eval)](missions/MISSION-001/mission.md)
- [MISSION-002: live adapters (LangGraph + LiteLLM + Streamlit + online eval)](missions/MISSION-002/mission.md)
- [MISSION-003: real Odoo + Phase-2 draft-PO write + agent identity + FinOps + comms](missions/MISSION-003/mission.md)

## See also
- Decisions (ADRs AD1-AD14): inline in [../architecture.md](../architecture.md) ([fr](../architecture.fr.md)).
- BMAD docs: [project-brief](../project-brief.md) · [prd](../prd.md) ([fr](../prd.fr.md)) ·
  [stories](../stories.md) ([fr](../stories.fr.md)).
- Framework choice rationale: #2 `docs/learning/concepts/framework-selection.md` (the rubric this
  project follows; #4 adds LangGraph only because Phase-2 HITL needs a durable interrupt/checkpoint).
- Workflow vs Agent (and why LangGraph, not LangChain): the canonical cross-project lesson lives in #2,
  [docs/learning/concepts/workflow-vs-agent.md](https://github.com/KanmegneTabouguie/quote-assistant/blob/main/docs/learning/concepts/workflow-vs-agent.md)
  (#4's ReWOO is a workflow: code decides, the model plans once + explains).
