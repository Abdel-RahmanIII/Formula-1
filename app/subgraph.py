"""Subgraph of a graph result (Section 5, chat view item 3): drawing, node table, edge table, relationship statements."""
from __future__ import annotations

from collections import Counter
from typing import List

import pandas as pd
import streamlit as st
from pyvis.network import Network

from app.theme import COLORS, NODE_COLORS, esc

SKIP_PROPS = {"url", "_id"}   # long or internal properties left out of the node table


def _short(element_id: str) -> str:
    return element_id.split(":")[-1]


def drawing_html(nodes: List[dict], edges: List[dict]) -> str:
    net = Network(height="318px", width="100%", bgcolor=COLORS["header"], font_color="#FFFFFF", directed=True,
                  cdn_resources="in_line")
    for node in nodes:
        color = NODE_COLORS.get(node["label"], COLORS["text2"])
        net.add_node(node["id"], label=node["caption"], title=f"{node['label']} {node['caption']}", shape="dot",
                     size=18 if node["label"] == "Result" else 14,
                     color={"background": COLORS["panel"], "border": color,
                            "highlight": {"background": COLORS["card"], "border": color}},
                     borderWidth=2, font={"color": "#FFFFFF", "face": "JetBrains Mono", "size": 12})
    for edge in edges:
        net.add_edge(edge["source"], edge["target"], label=edge["type"], color=COLORS["cyan"], width=1.2,
                     arrows="to", font={"color": COLORS["text2"], "size": 9, "strokeWidth": 0, "face": "JetBrains Mono"})
    net.set_options("""{"physics":{"solver":"forceAtlas2Based","forceAtlas2Based":{"springLength":90},
                        "stabilization":{"iterations":200}},"interaction":{"hover":true,"tooltipDelay":120}}""")
    page = net.generate_html(notebook=False)
    page = page.replace("border: 1px solid lightgray", "border: none")
    style = (f"<style>html,body{{margin:0;padding:0;background:{COLORS['header']};overflow:hidden}}"
             f".card{{border:none!important;background:{COLORS['header']}!important}}"
             f"#mynetwork{{border:1px solid {COLORS['outline']}!important;border-radius:8px}}</style>")
    return page.replace("</head>", style + "</head>")


def node_table(nodes: List[dict]) -> pd.DataFrame:
    rows = []
    for node in nodes:
        props = {k: v for k, v in node["props"].items() if k not in SKIP_PROPS}
        rows.append({"node": _short(node["id"]), "label": node["label"], "caption": node["caption"],
                     "properties": ", ".join(f"{k}={v}" for k, v in props.items())})
    return pd.DataFrame(rows)


def edge_table(nodes: List[dict], edges: List[dict]) -> pd.DataFrame:
    caption = {n["id"]: f"{n['label']} {n['caption']}" for n in nodes}
    return pd.DataFrame([{"source": caption.get(e["source"], _short(e["source"])), "relationship": e["type"],
                          "target": caption.get(e["target"], _short(e["target"]))} for e in edges])


def statements_html(edges: List[dict]) -> str:
    counts = Counter(e["statement"] for e in edges)
    lines = []
    for statement, n in counts.items():
        source, rest = statement.split("-[", 1)
        rel, target = rest.split("]->", 1)
        lines.append(f"<span><span style='color:{NODE_COLORS.get(source.strip('()'), '#fff')}'>{esc(source)}</span>-"
                     f"<span class='pw-cyan'>[{esc(rel)}]</span>-&gt;"
                     f"<span style='color:{NODE_COLORS.get(target.strip('()'), '#fff')}'>{esc(target)}</span>"
                     f"<span style='color:{COLORS['muted']}'> × {n}</span></span>")
    return "<div class='pw-rel'>" + "".join(lines) + "</div>"


def show(nodes: List[dict], edges: List[dict]) -> None:
    st.iframe(drawing_html(nodes, edges), height=335)
    st.html(statements_html(edges))
    st.markdown("<div class='pw-label'>Nodes</div>", unsafe_allow_html=True)
    st.dataframe(node_table(nodes), hide_index=True, width="stretch")
    st.markdown("<div class='pw-label'>Edges</div>", unsafe_allow_html=True)
    st.dataframe(edge_table(nodes, edges), hide_index=True, width="stretch")
