"""Minimal local Streamlit demo. Run: uv run --extra ui streamlit run streamlit_app.py

Type a natural-language requisition; the agent extracts it, the deterministic engine recommends (or
escalates), and the LLM explains. Numbers come from the engine, never the model. The approve / reject
controls are the Phase-2 hook (their effect, a Purchase Order write in Odoo, is wired in Phase 2).
This is an AI-generated recommendation, not an automated purchase.
"""

from __future__ import annotations

import streamlit as st

from procurement_order_planner.app import plan_requisition

st.set_page_config(page_title="Procurement order planner", page_icon=None)
st.title("Procurement order planner")
st.caption("AI-generated recommendation grounded in the catalogue. Not an automated purchase.")

example = "I need 100 units of SKU-100 by 2027-01-15, budget 2000 EUR."
text = st.text_area("Requisition (natural language)", value=example, height=90)

if st.button("Plan the order"):
    with st.spinner("Extracting, deciding, explaining..."):
        rec = plan_requisition(text)

    if rec.status == "recommended":
        st.success("RECOMMENDED (pending human approval)")
        cols = st.columns(3)
        cols[0].metric("Supplier", rec.supplier or "")
        cols[1].metric("Quantity", rec.order_quantity or 0)
        cols[2].metric(f"Landed cost ({rec.currency})", rec.landed_cost or 0.0)
        st.write(f"Expected delivery: **{rec.expected_delivery}**")
        if rec.flags:
            st.warning("Flags: " + " · ".join(rec.flags))
        if rec.explanation:
            st.write(rec.explanation)
        a, r = st.columns(2)
        a.button("Approve (Phase 2: writes a draft PO in Odoo)", disabled=True)
        r.button("Reject", disabled=True)
        st.caption("Approval writes a draft Purchase Order in Odoo for a human to confirm (Phase 2).")
    else:
        st.info("ESCALATED TO A HUMAN")
        if rec.reason:
            st.write(rec.reason)

    with st.expander("Recommendation (raw, grounded)"):
        st.json(rec.model_dump(exclude_none=True))
