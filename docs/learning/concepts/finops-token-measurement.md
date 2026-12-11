# FinOps: measuring tokens (ReWOO vs ReAct vs pipeline)

## The question

Does LLM planning earn its cost? A roadmap that keeps reaching for agents should be able to answer
in numbers, not vibes. #4 measures the three options on the same requisition.

## How it is measured

`bench/measure_tokens.py` counts tokens with `tiktoken` (`o200k_base` encoding) across the prompts
and completions of a full run, for each strategy:

- **ReWOO** (this project): plan once + explain = **222 tokens / 2 LLM calls**.
- **ReAct** (baseline): reason after every observation = **484 tokens / 3 LLM calls**.
- **no-LLM pipeline**: the `DeterministicPlanner` alone = **0 tokens**.

Results are written to `bench/TOKENS.md`. The offline test `tests/test_finops.py` pins the call
*counts* with a `CountingLlm` (ReWOO = 2 calls on a feasible run, 1 on an escalate), so a regression
that accidentally reintroduces per-step reasoning is caught by CI, not by a surprise bill.

## What the numbers mean

ReAct costs roughly 2x the tokens and an extra round-trip, and it hands the model more opportunities
to choose. Since the decision is deterministic anyway (the pipeline gives the same recommendation at
0 tokens), those extra tokens buy **nothing**. So ReWOO is the FinOps-rational *and* the safety-rational
choice: the cheapest LLM usage that still provides the one thing the model is actually good at
(natural-language extraction + explanation).

## The honest conclusion for the blog

"A no-LLM pipeline gives the same recommendation; ReWOO is cheaper and safer than ReAct." The metrics
card capture in the blog/README is this bench rendered.

## Where to look
`bench/measure_tokens.py`, `bench/TOKENS.md`, `tests/test_finops.py`. Decisions: AD2.
Related: #2 `docs/learning/concepts/litellm-gateway-and-finops.md` (the gateway + cost framing #4
reuses).
