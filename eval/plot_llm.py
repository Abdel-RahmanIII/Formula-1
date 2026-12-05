"""Figures and a side-by-side answer page for an LLM evaluation run (eval/eval_llm.py).

Run from the repository root:  python eval/plot_llm.py --tag baseline
Writes to eval/results/:
    llm_quality_<tag>.png   failures per model and prompt style: incorrect, unfaithful, few-shot leaks (of N answers)
    llm_cost_<tag>.png      mean latency, mean input tokens, mean output tokens
    llm_compare_<tag>.html  both figures, the summary table, and every question with all answers side by side
                            (scorer flags highlighted); open it in a browser
"""
import argparse
import base64
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

OUT = ROOT / "eval" / "results"
STYLE_COLORS = {"zero": "#257de0", "few": "#f47230"}           # validated pair (dataviz reference palette, slots 1-2)
STYLE_LABELS = {"zero": "Zero-shot", "few": "Few-shot"}
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e6e6e6"


def load(tag: str) -> tuple:
    answers = pd.read_csv(OUT / f"llm_answers_{tag}.csv", keep_default_na=False)
    summary = pd.read_csv(OUT / f"llm_summary_{tag}.csv")
    return answers, summary


def _style_axes(ax, title: str) -> None:
    ax.set_title(title, loc="left", fontsize=11, color=TEXT, pad=10)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=TEXT_2, length=0, labelsize=9)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def grouped_panels(summary: pd.DataFrame, panels: list, title: str, path: Path, note: str,
                   counts: bool = False) -> None:
    """One horizontal grouped bar chart per metric (small multiples, shared model order), zero vs few per model.

    counts=True: the panels are counts of the same answers, so they share one integer x-scale.
    """
    models = list(dict.fromkeys(summary["model"]))
    fig, axes = plt.subplots(1, len(panels), figsize=(4.2 * len(panels), 0.62 * len(models) + 1.5), sharey=True)
    y = np.arange(len(models))
    height = 0.36
    shared_top = max(max(summary[c].max() for c, _, _ in panels), 1)
    for ax, (column, label, fmt) in zip(axes, panels):
        top = shared_top if counts else max(summary[column].max(), 1e-9)
        if counts:
            ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        for k, style in enumerate(["zero", "few"]):
            values = [summary[(summary.model == m) & (summary["style"] == style)][column].iloc[0] for m in models]
            pos = y + (k - 0.5) * (height + 0.04)
            ax.barh(pos, values, height=height, color=STYLE_COLORS[style], label=STYLE_LABELS[style])
            for p, v in zip(pos, values):
                ax.text(v + top * 0.02, p, fmt.format(v), va="center", ha="left", fontsize=8.5, color=TEXT)
        ax.set_xlim(0, top * 1.25 if top > 0 else 1)
        ax.set_yticks(y, models)
        ax.invert_yaxis()
        _style_axes(ax, label)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper right", ncol=2, frameon=False, fontsize=9)
    fig.suptitle(title, x=0.01, ha="left", fontsize=13, color=TEXT)
    fig.text(0.01, 0.01, note, fontsize=8, color=TEXT_2)
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def figures(tag: str, answers: pd.DataFrame, summary: pd.DataFrame) -> list:
    answered = answers[answers["outcome"] == "answer"]
    counts = answered.groupby(["model", "style"]).agg(
        incorrect=("correct", lambda s: int((s == "False").sum())),
        unfaithful=("faithful", lambda s: int((s == "False").sum())),
        leaks=("leak", lambda s: int((s != "").sum())),
        answers=("id", "size")).reset_index()
    quality = summary[["model", "style"]].merge(counts, on=["model", "style"])
    n = int(quality["answers"].iloc[0])
    quality_path = OUT / f"llm_quality_{tag}.png"
    grouped_panels(quality, [("incorrect", "Incorrect answers", "{:.0f}"),
                             ("unfaithful", "Unfaithful answers (extra numbers or names)", "{:.0f}"),
                             ("leaks", "Few-shot example leaks", "{:.0f}")],
                   f"Answer failures per model and prompt style (of {n} answers each, lower is better)",
                   quality_path, f"Run '{tag}', same {n} questions and retrieved rows for every model. "
                                 "Scored automatically by eval/llm_metrics.py; every flag checked by hand.", counts=True)
    cost_path = OUT / f"llm_cost_{tag}.png"
    grouped_panels(summary, [("mean_latency_s", "Mean latency (s)", "{:.2f}"),
                             ("mean_input_tokens", "Mean input tokens", "{:.0f}"),
                             ("mean_output_tokens", "Mean output tokens", "{:.0f}")],
                   "Speed and size per model and prompt style", cost_path,
                   "Groq-hosted: gpt-oss-120b, gpt-oss-20b, qwen3.8-27b. Local (Ollama, this laptop): qwen2.5-3b. "
                   "Latency excludes rate-limit waits.")
    return [quality_path, cost_path]


# ---- HTML page ----------------------------------------------------------------------------------------
CSS = """
body{font:14px/1.45 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#191919;background:#fff;margin:0}
main{max-width:1500px;margin:0 auto;padding:24px}
h1{font-size:22px;margin:0 0 4px} h2{font-size:17px;margin:32px 0 8px} .muted{color:#666}
img{max-width:100%;border:1px solid #eee;border-radius:6px;margin:8px 0}
table.sum{border-collapse:collapse;font-size:13px} .sum td,.sum th{padding:4px 10px;border-bottom:1px solid #eee;text-align:right}
.sum th:first-child,.sum td:first-child,.sum td:nth-child(2),.sum th:nth-child(2){text-align:left}
.filters{position:sticky;top:0;background:#fff;padding:10px 0;border-bottom:1px solid #eee;z-index:2;display:flex;gap:16px;flex-wrap:wrap}
.item{border:1px solid #e6e6e6;border-radius:8px;margin:16px 0;padding:12px 14px}
.q{font-weight:600} .meta{font-size:12px;color:#666;margin:2px 0 8px}
.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.cell{border:1px solid #eee;border-radius:6px;padding:8px;font-size:13px;white-space:pre-wrap}
.cell h4{margin:0 0 4px;font-size:12px;display:flex;justify-content:space-between;gap:6px}
.chip{font-size:11px;border-radius:10px;padding:0 7px;border:1px solid}
.ok{color:#0a6b1c;border-color:#0a6b1c} .bad{color:#b3261e;border-color:#b3261e} .warn{color:#8a5a00;border-color:#8a5a00}
.cell.bad-cell{background:#fdf1f0;border-color:#f3c3bf} .cell.warn-cell{background:#fff8e8;border-color:#f1dca6}
.flags{font-size:11.5px;color:#b3261e;margin-top:6px} .fixed{font-size:13px;color:#444;white-space:pre-wrap}
details summary{cursor:pointer;color:#666;font-size:12px} pre{font-size:12px;white-space:pre-wrap;background:#fafafa;padding:8px}
"""

JS = """
function applyFilters(){
  const style=document.getElementById('style').value, only=document.getElementById('flagged').checked;
  document.querySelectorAll('.style-block').forEach(b=>b.style.display=(style==='both'||b.dataset.style===style)?'':'none');
  document.querySelectorAll('.item').forEach(i=>i.style.display=(!only||i.dataset.flagged==='1')?'':'none');
}
"""


def _chip(row) -> str:
    if row["stage"] == "ok" and not row["leak"]:
        return '<span class="chip ok">ok</span>'
    if row["stage"] == "ok":
        return '<span class="chip warn">leak</span>'
    return f'<span class="chip bad">{html.escape(row["stage"])}</span>'


def _flags(row) -> str:
    parts = []
    if row["missing_facts"]:
        parts.append(f"missing: {row['missing_facts']}")
    if row["extra_numbers"]:
        parts.append(f"extra numbers: {row['extra_numbers']}")
    if row["extra_names"]:
        parts.append(f"extra names: {row['extra_names']}")
    if row["leak"]:
        parts.append(f"example leak: {row['leak']}")
    if row["error"]:
        parts.append(f"{row['error']}")
    return f'<div class="flags">{html.escape(" · ".join(parts))}</div>' if parts else ""


def page(tag: str, answers: pd.DataFrame, summary: pd.DataFrame, images: list) -> Path:
    items = {i["id"]: i for i in json.loads((ROOT / "eval" / "qa_snapshot.json").read_text())}
    models = list(dict.fromkeys(summary["model"]))
    parts = [f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>LLM comparison: {tag}</title>"
             f"<style>{CSS}</style><script>{JS}</script></head><body><main>",
             f"<h1>LLM comparison: run “{html.escape(tag)}”</h1>",
             f"<div class='muted'>{len(models)} models × zero/few-shot on the same frozen rows (eval/qa_snapshot.json). "
             "Prompt version " + html.escape(str(answers['prompt_version'].iloc[0])) + ".</div>"]
    for image in images:
        data = base64.b64encode(image.read_bytes()).decode()
        parts.append(f"<img alt='{image.stem}' src='data:image/png;base64,{data}'>")

    shown = summary.copy()
    parts.append("<h2>Summary table</h2>" + shown.to_html(index=False, classes="sum", border=0))

    parts.append("<h2>Answers side by side</h2><div class='filters'>"
                 "<label>Prompt style <select id='style' onchange='applyFilters()'>"
                 "<option value='both'>both</option><option value='zero'>zero-shot</option>"
                 "<option value='few'>few-shot</option></select></label>"
                 "<label><input type='checkbox' id='flagged' onchange='applyFilters()'> only questions with a flag</label></div>")
    for item_id in sorted(items):
        item = items[item_id]
        rows = answers[answers["id"] == item_id]
        flagged = int(((rows["stage"] != "ok") | (rows["leak"] != "")).any())
        parts.append(f"<div class='item' data-flagged='{flagged}'>"
                     f"<div class='q'>#{item_id} {html.escape(' → '.join(item['turns']))}</div>"
                     f"<div class='meta'>{html.escape(item['category'])} · {html.escape(item['intent'])}"
                     f"{' / ' + html.escape(item['template']) if item['template'] else ''} · pipeline: "
                     f"{html.escape(item['pipeline']['outcome'])} ({html.escape(item['pipeline_stage'])})</div>")
        if item["pipeline"]["outcome"] != "answer":
            parts.append(f"<div class='fixed'>Same for every model, no model call: "
                         f"{html.escape(item['pipeline']['fixed_answer'] or '')}</div></div>")
            continue
        for style in ("zero", "few"):
            parts.append(f"<div class='style-block' data-style='{style}'><div class='meta'><b>{STYLE_LABELS[style]}</b></div><div class='grid'>")
            for model in models:
                row = rows[(rows["model"] == model) & (rows["style"] == style)].iloc[0]
                css = "" if row["stage"] == "ok" and not row["leak"] else (" warn-cell" if row["stage"] == "ok" else " bad-cell")
                parts.append(f"<div class='cell{css}'><h4><span>{html.escape(model)}</span>{_chip(row)}</h4>"
                             f"{html.escape(row['answer'])}{_flags(row)}"
                             f"<div class='meta'>{float(row['latency_s']):.2f}s · {row['input_tokens']} in / {row['output_tokens']} out</div></div>")
            parts.append("</div></div>")
        gold = item["gold"]["rows"] if item["gold"] else []
        parts.append(f"<details><summary>retrieved rows ({len(gold)})</summary><pre>"
                     f"{html.escape(json.dumps(item['pipeline']['retrieval']['rows'], indent=1, ensure_ascii=False))}</pre></details></div>")
    parts.append("</main></body></html>")
    path = OUT / f"llm_compare_{tag}.html"
    path.write_text("".join(parts), encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    answers, summary = load(args.tag)
    images = figures(args.tag, answers, summary)
    path = page(args.tag, answers, summary, images)
    for p in images + [path]:
        print("Wrote", p.relative_to(ROOT))


if __name__ == "__main__":
    main()
