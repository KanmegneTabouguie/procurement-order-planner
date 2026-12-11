"""Generate the system-design diagram (docs/architecture.png) with icons.

Reproduce: uv run --with diagrams python docs/architecture_diagram.py
Needs the graphviz 'dot' binary (brew install graphviz).
"""

import os

from diagrams import Cluster, Diagram, Edge
from diagrams.custom import Custom
from diagrams.generic.storage import Storage
from diagrams.onprem.client import Users
from diagrams.onprem.compute import Server
from diagrams.programming.language import Python

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

graph_attr = {
    "bgcolor": "white",
    "fontname": "Helvetica",
    "fontsize": "11",
    "pad": "0.5",
    "nodesep": "0.7",
    "ranksep": "1.1",
}
node_attr = {"fontname": "Helvetica", "fontsize": "11", "fontcolor": "#202124"}
edge_attr = {"fontname": "Helvetica", "fontsize": "10", "color": "#5f6368", "fontcolor": "#5f6368"}


def icon(name: str) -> str:
    return os.path.join(ASSETS, name)


with Diagram(
    "procurement-order-planner: system design",
    filename="docs/architecture",
    outformat="png",
    show=False,
    direction="LR",
    graph_attr=graph_attr,
    node_attr=node_attr,
    edge_attr=edge_attr,
):
    buyer = Users("Buyer\nStreamlit UI")
    gateway = Custom("LiteLLM gateway\nextract + explain (temp 0)", icon("litellm.png"))
    trace = Custom("Langfuse\ntracing", icon("langfuse.png"))
    authentik = Custom("Authentik\nidentity + SoD", icon("authentik.png"))
    odoo = Custom("Odoo\nsuppliers/inventory + draft PO", icon("odoo.png"))
    fixtures = Storage("Fixtures\n(offline gate)")

    with Cluster("procurement-order-planner (LangGraph)"):
        agent = Python("Plan + Solve\n(LLM: extract + explain)")
        engine = Server("Deterministic engine\nexecute . rank . guard")
        agent >> Edge(label="structured requisition") >> engine

    buyer >> Edge(label="natural-language requisition") >> agent
    agent >> Edge(label="extract + explain") >> gateway
    engine >> Edge(label="live data") >> odoo
    engine >> Edge(style="dashed", label="offline gate") >> fixtures
    agent >> Edge(style="dashed", label="spans / tokens") >> trace
    agent >> Edge(label="grounded recommendation OR escalate") >> buyer
    buyer >> Edge(label="approve (Phase 2)") >> agent
    agent >> Edge(label="Phase 2: create draft PO") >> odoo
    authentik >> Edge(style="dashed", label="governs agent + human (SoD)") >> agent
