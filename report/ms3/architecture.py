"""Draw the Milestone 3 architecture diagram: python report/ms3/architecture.py -> report/ms3/figures/architecture.png"""
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parent / "figures" / "architecture.png"
INK, MUTED, RED, BLUE, GREEN, AMBER, PURPLE = "#15151E", "#555B66", "#E10600", "#2F6FB5", "#1E8E5A", "#B7791F", "#6B46C1"

fig = Figure(figsize=(13, 6.2), dpi=170)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 130)
ax.set_ylim(4, 72)
ax.axis("off")


def box(x, y, w, h, title, lines, color, fill="#FFFFFF"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", fc=fill, ec=color, lw=1.6))
    ax.text(x + w / 2, y + h - 2.2, title, ha="center", va="top", fontsize=9.6, fontweight="bold", color=color)
    ax.text(x + w / 2, y + h - 5.6, "\n".join(lines), ha="center", va="top", fontsize=7.4, color=INK, linespacing=1.35)


def arrow(x1, y1, x2, y2, label="", color=MUTED, rad=0.0, dy=1.2):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=12, lw=1.3, color=color,
                                 connectionstyle=f"arc3,rad={rad}"))
    if label:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + dy, label, ha="center", va="bottom", fontsize=6.8, color=color, style="italic")


# lanes
ax.text(2, 69.5, "Question answering (chat view)", fontsize=10.5, fontweight="bold", color=BLUE)
ax.text(2, 32.0, "Podium prediction (prediction view)", fontsize=10.5, fontweight="bold", color=GREEN)
ax.plot([1, 129], [35.8, 35.8], color="#D5D5DC", lw=0.8, ls="--")

# chat path
box(2, 47, 17, 19, "User message", ["Streamlit chat input", "quick-question chips", "clarification buttons"], INK)
box(23, 47, 22, 19, "1 · Preprocessing", ["intent: rules (deployed)", "or embeddings (MiniLM)", "entities: names, aliases,", "GP + year, year ranges",
                                          "entity cache + follow-ups", "ask if missing / ambiguous", "out of scope -> refusal"], BLUE)
box(49, 47, 21, 19, "2 · Retrieval", ["17 Cypher templates", "(9 graph intents)", "user values only as", "$parameters, LIMIT or",
                                       "aggregation; rows +", "subgraph (nodes, edges)", "no rows -> 'no data'"], BLUE)
box(74, 47, 22, 19, "3 · LLM layer", ["persona + context + task", "zero- or few-shot", "2 of 4 models side by side",
                                       "gpt-oss-120b/20b, qwen3.8-27b", "(Groq), qwen2.5:3b (Ollama)", "failure -> 'API connection",
                                       "error' + rows as text"], BLUE)
box(100, 47, 28, 19, "Chat view", ["two answers, labelled with model id", "retrieval trace: intent, entities,", "Cypher + params, raw rows,",
                                   "subgraph drawing + node / edge", "tables + relationship statements", "entity cache strip; every turn",
                                   "logged to logs/turns.jsonl"], INK)
arrow(19.4, 57, 22.6, 57)
arrow(45.4, 57, 48.6, 57, "intent,\nentities")
arrow(70.4, 57, 73.6, 57, "rows")
arrow(96.4, 57, 99.6, 57)

# shared graph
box(49, 38.2, 47, 5.2, "", [], PURPLE, fill="#F4F0FB")
ax.text(72.5, 40.8, "Neo4j Aura · Milestone 2 knowledge graph (schema unchanged)", ha="center", va="center", fontsize=9, fontweight="bold", color=PURPLE)
arrow(56, 46.6, 56, 43.9, "Cypher", color=PURPLE, dy=0)
arrow(63, 43.9, 63, 46.6, "rows", color=PURPLE, dy=0)

# prediction path
box(2, 9, 17, 19, "Input", ["chat: 'Predict Norris at", "the 2024 Miami GP from P3'", "(podium_prediction intent)", "or the manual form, or", "a race picked from the data"], INK)
box(23, 9, 22, 19, "4a · Features", ["21 pre-race features from", "the Milestone 1 notebook", "(exported table, verified)", "pre-fill: race row + chat grid",
                                       "ranges from the data:", "missing / out of range", "-> refused, no probability"], GREEN)
box(49, 9, 21, 19, "4b · Saved model", ["LightGBM + Platt calibrator", "(not retrained)", "class on raw score >= 0.747", "live SHAP: TreeExplainer,",
                                         "Milestone 1 setup", "top 3 up / down + global", "importance"], GREEN)
box(74, 9, 22, 19, "4c · Explanation", ["values, contributions with", "size + computed % points,", "zero-weight features,", "graph facts BEFORE the race",
                                         "date (3 templates)", "-> same LLM client", "no causal language"], GREEN)
box(100, 9, 28, 19, "Prediction view", ["probability, class,", "actual finish (if known)", "SHAP bar chart beside the", "language-model explanation",
                                         "context + Cypher shown", "fidelity shown per answer"], INK)
arrow(19.4, 18, 22.6, 18)
arrow(45.4, 18, 48.6, 18, "feature row")
arrow(70.4, 18, 73.6, 18, "SHAP")
arrow(96.4, 18, 99.6, 18)
arrow(85, 38.0, 85, 28.6, "pre-race facts\n(before the race date)", color=PURPLE, dy=0)
arrow(30, 46.6, 14, 28.6, "prediction intent", color=GREEN, rad=0.15, dy=0)

ax.text(65, 5.2, "Milestone 1 artifacts (artifacts/): podium_model.joblib, calibrator.joblib, model_meta.json, explainer_config.json, "
        "shap_global_importance.csv, feature_table.csv.gz", ha="center", fontsize=7, color=MUTED)
OUT.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT, facecolor="white")
print(f"wrote {OUT}")
