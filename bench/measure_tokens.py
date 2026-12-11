"""FinOps: measured prompt-token cost of the three variants on one representative requisition.

Measured with tiktoken o200k_base (a GPT-4o/4.1 proxy; Claude differs by a few percent). This is the
INPUT side (prompt tokens) and the LLM-call count, both offline/deterministic (no model call). The
honest question: does LLM planning earn its cost, given a no-LLM pipeline produces the SAME
recommendation (the equivalence gate)?

Run from the project root:  uv run python bench/measure_tokens.py   (writes bench/TOKENS.md)
"""

from __future__ import annotations

import json
import pathlib
from datetime import date

import tiktoken

from procurement_order_planner.application.planner import DeterministicPlanner
from procurement_order_planner.domain.models import Requisition
from procurement_order_planner.infrastructure.clock import FixedClock
from procurement_order_planner.infrastructure.fixtures import FixtureFxPort, FixtureProcurementPort
from procurement_order_planner.infrastructure.litellm_llm import extract_messages

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ENC = tiktoken.get_encoding("o200k_base")
TEXT = "I need 100 units of SKU-100 by 2027-01-15, budget 2000 EUR."
REQ = Requisition(sku="SKU-100", intent="one_off_buy", quantity=100, budget=2000, needed_by="2027-01-15")


def toks(messages: list[dict[str, str]]) -> int:
    return sum(len(ENC.encode(m["content"])) for m in messages)


def main() -> None:
    procurement = FixtureProcurementPort(DATA)
    rec = DeterministicPlanner(procurement, FixtureFxPort(DATA), FixedClock(date(2026, 12, 11))).plan(REQ)

    # ReWOO = our agent: one extract call + one explain call.
    extract = extract_messages(TEXT)
    facts = {
        "supplier": rec.supplier, "order_quantity": rec.order_quantity, "landed_cost": rec.landed_cost,
        "currency": rec.currency, "expected_delivery": rec.expected_delivery, "flags": rec.flags,
    }
    explain = [
        {"role": "system", "content": "Explain a purchase-order recommendation in two or three plain sentences. "
                                      "Use ONLY the facts given; do not add or change any number."},
        {"role": "user", "content": f"Requisition: {TEXT!r}\nFacts: {json.dumps(facts)}"},
    ]
    rewoo_calls, rewoo_tokens = 2, toks(extract) + toks(explain)

    # ReAct baseline: reason step by step, re-sending the growing trajectory each call.
    suppliers = json.dumps([o.model_dump() for o in procurement.get_suppliers("SKU-100")])
    inv = procurement.get_inventory("SKU-100")
    inventory = json.dumps(inv.model_dump() if inv else {})
    react_system = ("You are a procurement agent. Reason step by step. At each step either call a tool "
                    "(get_suppliers, get_inventory) or output the final recommendation.")
    react_steps = [
        [{"role": "system", "content": react_system},
         {"role": "user", "content": f"Task: {TEXT}\nObservations: none."}],
        [{"role": "system", "content": react_system},
         {"role": "user", "content": f"Task: {TEXT}\nObservations: suppliers={suppliers}"}],
        [{"role": "system", "content": react_system},
         {"role": "user", "content": f"Task: {TEXT}\nObservations: suppliers={suppliers}, inventory={inventory}. "
                                     "Now produce the recommendation."}],
    ]
    react_calls, react_tokens = len(react_steps), sum(toks(s) for s in react_steps)

    lines = [
        "# FinOps: ReWOO vs ReAct vs no-LLM pipeline",
        "",
        "Prompt tokens measured with `tiktoken` o200k_base (input side; Claude differs by a few percent).",
        "Reproduce: `uv run python bench/measure_tokens.py`. One representative requisition:",
        f"`{TEXT}`",
        "",
        "| Variant | LLM calls | Prompt tokens | Decides the order? |",
        "|---------|----------:|--------------:|--------------------|",
        "| No-LLM pipeline (`DeterministicPlanner`) | 0 | 0 | **the engine** (free) |",
        f"| ReWOO (extract + explain) | {rewoo_calls} | {rewoo_tokens} | engine; LLM only extracts + explains |",
        f"| ReAct baseline (step-by-step) | {react_calls} | {react_tokens} | the **model** would decide (unsafe) |",
        "",
        "## Findings (honest)",
        "- The **no-LLM pipeline is the floor**: 0 tokens, and it produces the **same recommendation** as "
        "ReWOO (the equivalence gate). So the LLM's value here is **NL understanding + explanation**, not the "
        "decision.",
        f"- **ReWOO costs ~{rewoo_tokens} prompt tokens in 2 calls**; **ReAct ~{react_tokens} in {react_calls} "
        "calls** for the same result, because it re-sends the growing trajectory every step. ReWOO is the "
        "cheaper LLM option.",
        "- Crucially, ReAct would let the **model** choose the supplier / numbers; ReWOO keeps that in the "
        "deterministic engine. So ReWOO is both **cheaper and safer** than ReAct for this bounded workflow.",
        "- Output tokens + end-to-end latency are measured online (opt-in), against the real gateway.",
    ]
    (ROOT / "bench" / "TOKENS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
