---
layout: ../../layouts/Post.astro
title: "I gave an AI agent its own identity, and the safest design keeps the LLM from deciding"
description: "A Plan-and-Execute procurement agent: it understands a natural-language request, but a deterministic engine decides, and a no-LLM pipeline gives the exact same answer. Then it writes a real Purchase Order in Odoo, under its own least-privilege identity."
---

<p class="tag">AI Engineering</p> <p class="tag">Supply chain</p> <p class="tag">Identity & security</p>

# I gave an AI agent its own identity, and the safest design keeps the LLM from deciding

<p class="lead">I built a procurement agent that turns a natural-language request into a purchase order
and then actually writes it into an ERP (Odoo). Two honest surprises: the LLM's most useful moment is
not the decision, and the moment an agent can act, it needs its own identity.</p>

## The problem, in one sentence

"Order 100 units of SKU-100 by January 15th, budget 2000 EUR." The agent must pick a **feasible**
supplier (MOQ, lead time, budget), compute the landed cost (with FX), and propose a purchase order,
**without ever inventing a number** or recommending an impossible order.

## The app, for real (against a live Odoo)

![The app: natural-language request, grounded recommendation (Acme, 100, 1000 EUR), explanation, and the Phase-2 approval hook](/procurement-order-planner/proof/streamlit.png)

## The pattern: Plan-and-Execute, but the LLM does not decide

This project's concept is **Plan-and-Execute (ReWOO)**: the model writes a plan **once**, deterministic
code executes it, then the model explains. But the real decision (which supplier, which quantity,
feasible or not) is **code**, not the model.

<div class="card">

**Code decides; the model understands and explains.** Every number (landed cost, quantity, delivery)
comes from a **deterministic tool**; a **guard** rejects any order breaking MOQ, lead time or budget
-> escalate. So "no invented number, no infeasible order" is **structural**.

</div>

## The proof that surprised me: a no-LLM pipeline gives the same answer

I kept a **fully deterministic pipeline (no LLM)** as the reference, and a test asserts the agent's
recommendation **equals** it. In other words: the LLM does **not** supply the decision. I also measured
it in tokens (ReWOO = plan once, ReAct = reason every step):

![Metrics: 0 infeasible recommendations, 100% number-grounding, agent reco == no-LLM pipeline, ReWOO 222 tokens vs ReAct 484 vs pipeline 0](/procurement-order-planner/proof/metrics-card.png)

So the LLM is there to **understand natural language** and to **explain**, not to decide. And **ReWOO**
(222 tokens, 2 calls) is both **cheaper and safer** than **ReAct** (484 tokens, 3 calls), which would
let the model choose.

## "Agent" or workflow?

<div class="card">

A vocabulary detail that matters: I say "agent", but technically this is a **workflow**, not an
autonomous agent. The test: who decides the next step, the code or the model? Here, the **code** (the
deterministic engine). ReWOO is an *agent pattern*, but the model does not drive the flow: it plans
once and explains. The equivalence gate (agent reco == no-LLM pipeline) is the proof. A truly
autonomous agent would only earn its place if the path were unpredictable (for example automatic
replanning), which I keep for later. The distinction, written up
[here](https://github.com/KanmegneTabouguie/quote-assistant/blob/main/docs/learning/concepts/workflow-vs-agent.md).

</div>

## The moment an agent acts, it needs its own identity

This is the roadmap's first project with a **real write action**: creating a purchase order in Odoo.
That forces an identity story read-only projects could skip.

<div class="card">

**Identity (authN) is not authority (authZ).** The agent authenticates with its **own least-privilege
identity** (a service account governed by **Authentik**, an Odoo key that can create a **draft** but
**not confirm**). It writes **only** on a human **approval**, **cannot self-approve** (separation of
duties), and a **human confirms** the draft in Odoo (draft -> purchase). The write is **idempotent**
(no double order) and attributed.

</div>

![Real output: 38 tests, live end-to-end (NL -> Odoo -> reco), Phase 2 creates an idempotent draft PO, measured FinOps](/procurement-order-planner/proof/terminal.png)

## How it is built

- a **hexagonal** architecture: the core (compute + grounding + deterministic engine) knows nothing of
  LangGraph / LiteLLM / Odoo; you plug one or the other via **ports**;
- **LangGraph** orchestrates (and truly earns its place at Phase 2: the human-in-the-loop pause);
- **deterministic offline gates** (infeasible recommendations = 0, number-grounding = 100%, equivalence);
- the **real Odoo** integration (XML-RPC, Buying module) validated end-to-end, with fixtures remaining
  the deterministic gate.

## What I take from it

A good agent is knowing **what the model must not do**. Here it does not decide, does not compute, and
acts only under a least-privilege identity behind a human approval. That is where AI, software
engineering and **identity management** meet.
