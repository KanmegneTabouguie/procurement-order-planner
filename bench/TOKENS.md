# FinOps: ReWOO vs ReAct vs no-LLM pipeline

Prompt tokens measured with `tiktoken` o200k_base (input side; Claude differs by a few percent).
Reproduce: `uv run python bench/measure_tokens.py`. One representative requisition:
`I need 100 units of SKU-100 by 2027-01-15, budget 2000 EUR.`

| Variant | LLM calls | Prompt tokens | Decides the order? |
|---------|----------:|--------------:|--------------------|
| No-LLM pipeline (`DeterministicPlanner`) | 0 | 0 | **the engine** (free) |
| ReWOO (extract + explain) | 2 | 222 | engine; LLM only extracts + explains |
| ReAct baseline (step-by-step) | 3 | 484 | the **model** would decide (unsafe) |

## Findings (honest)
- The **no-LLM pipeline is the floor**: 0 tokens, and it produces the **same recommendation** as ReWOO (the equivalence gate). So the LLM's value here is **NL understanding + explanation**, not the decision.
- **ReWOO costs ~222 prompt tokens in 2 calls**; **ReAct ~484 in 3 calls** for the same result, because it re-sends the growing trajectory every step. ReWOO is the cheaper LLM option.
- Crucially, ReAct would let the **model** choose the supplier / numbers; ReWOO keeps that in the deterministic engine. So ReWOO is both **cheaper and safer** than ReAct for this bounded workflow.
- Output tokens + end-to-end latency are measured online (opt-in), against the real gateway.
