"""Language-model explanation of one podium prediction (Section 4c), and its fidelity metrics (Section 6).

    from prediction.explain import build_context, explain, score_explanation
    context = build_context(result, info, facts)
    reply = explain(context, model="gpt-oss-120b")          # {"text", "model", "latency_s", ..., "error"}
    scores = score_explanation(reply["text"], context)       # fidelity, unsupported numbers, causal words

The prompt receives, as the brief asks:
  * the feature values (the 21 model inputs, under the form's labels),
  * the strongest positive and negative local SHAP contributions (top 3 each), each with a size word and the
    computed "about N percentage points" (see contribution_effects()); the model never calculates,
  * the global SHAP importance from Milestone 1 (artifacts/shap_global_importance.csv), including the four
    features with zero weight, which must not be given as reasons,
  * pre-race graph facts from retrieval.templates.PREDICTION_FACTS, restricted to races strictly before the
    scored race's date (the restriction is in the Cypher, $before_date).
The model is told to name features by their exact labels, so fidelity can be measured without a judge model.
"""
from __future__ import annotations

import math
import re
from typing import Dict, List, Optional

import numpy as np

from prediction.feature_spec import SPEC_BY_NAME

TOP_K = 3
NEGLIGIBLE = 0.05            # |SHAP| below this (log-odds) is not offered as a reason
SIZE_WORDS = [(1.0, "strongly"), (0.4, "moderately"), (0.15, "slightly"), (0.0, "very slightly")]

PERSONA = ("You explain a Formula 1 podium prediction to a fan who knows racing but not machine learning. "
           "The prediction comes from a statistical model that only sees the pre-race numbers listed in the context.")
RULES = """Rules:
1. Start with the predicted podium probability and the predicted class, exactly as given.
2. Then say which features pushed the probability up and which pushed it down, using the size word and the
   "about N percentage points" given for each. Name every feature listed under "Pushed up" and "Pushed down",
   by its exact label in double quotes, for example "Starting grid position". Do not discuss other features.
3. A contribution is what the model relies on, not a cause. Never write that a feature causes, leads to,
   guarantees or is the reason for a podium. Say "the model counts this in favour" or "weighs this against".
4. Use only the numbers, names and facts in the context. Do not calculate new numbers. Do not invent a feature,
   a value or a fact. Never cite a feature listed under "Zero weight" as a reason.
5. You may add one sentence of background from the "Pre-race graph facts", introduced as background: these facts are
   not inputs of the model.
6. Plain words: no "SHAP", "log-odds", "feature contribution" or code names. At most 170 words, no headings."""


def size_word(value: float) -> str:
    return next(word for bound, word in SIZE_WORDS if abs(value) >= bound)


def label(feature: str) -> str:
    return SPEC_BY_NAME[feature]["label"]


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def contribution_effects(result, predictor) -> Dict[str, float]:
    """Per feature: calibrated probability now minus the probability with that one contribution removed, in
    percentage points. SHAP is additive in the raw log-odds (base + sum = raw score, explainer_config.json), so
    removing one feature's push is exact for the raw score; the calibrator then maps it to a probability.
    One feature at a time: the effects do not add up to the total."""
    raw = result.base_value + sum(result.shap_values.values())
    now = result.probability
    return {name: round(100 * (now - predictor.score_to_probability(_sigmoid(raw - value))), 1)
            for name, value in result.shap_values.items()}


def _value_text(feature: str, value: Optional[float]) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "unknown"
    spec = SPEC_BY_NAME[feature]
    if spec["kind"] == "bool":
        return "yes" if value >= 0.5 else "no"
    if spec["unit"] == "share" or spec["unit"] == "share of leader":
        return f"{value:.0%}"
    if feature == "gap_to_pole":
        return f"{value:.2f}% slower than pole"
    if spec["kind"] == "int" or float(value).is_integer():
        return f"{int(value)}"
    return f"{value:.2f}"


def build_context(result, info: dict, facts: List[dict], predictor) -> dict:
    """Everything the explanation may use, as text plus the structured parts the metrics need."""
    effects = contribution_effects(result, predictor)
    shap = result.shap_values
    up = [(f, v) for f, v in sorted(shap.items(), key=lambda kv: -kv[1]) if v >= NEGLIGIBLE][:TOP_K]
    down = [(f, v) for f, v in sorted(shap.items(), key=lambda kv: kv[1]) if v <= -NEGLIGIBLE][:TOP_K]
    importance = predictor.global_importance
    zero = [label(f) for f in importance.loc[importance["mean_abs_shap"] == 0, "feature"]]
    ranked = importance[importance["mean_abs_shap"] > 0].head(6)

    race = info.get("race")
    lines = []
    who = info.get("driver_name") or "the driver"
    team = f" ({info['constructor_name']})" if info.get("constructor_name") else ""
    lines.append(f"Driver: {who}{team}. Race: {race['year']} {race['name']} on {race['date']}." if race
                 else f"Driver: {who}{team}. Race: not named (manual input).")
    lines.append(f"Prediction: podium probability {result.probability:.0%}; predicted class: {result.label_text} "
                 f"(the model says podium from {result.probability_threshold:.0%}).")
    lines.append("\nFeature values:")
    lines += [f"- \"{label(f)}\" = {_value_text(f, v)}" for f, v in result.features.items()]
    lines.append("\nPushed up (strongest first):")
    lines += [f"- \"{label(f)}\" ({_value_text(f, result.features.get(f))}): {size_word(v)}, "
              f"about {abs(effects[f]):.0f} percentage points" for f, v in up] or ["- none"]
    lines.append("Pushed down (strongest first):")
    lines += [f"- \"{label(f)}\" ({_value_text(f, result.features.get(f))}): {size_word(v)}, "
              f"about {abs(effects[f]):.0f} percentage points" for f, v in down] or ["- none"]
    lines.append("\nWhat the model relies on in general (Milestone 1, share of all contributions on 2020-21 races):")
    lines.append(", ".join(f"\"{label(f)}\" {s:.0f}%" for f, s in zip(ranked["feature"], ranked["share_pct"])) + ".")
    lines.append("Zero weight (never a reason): " + ", ".join(f"\"{z}\"" for z in zero) + ".")
    lines.append("\nPre-race graph facts (only races before this one):")
    fact_lines = []
    for fact in facts:
        for row in fact.get("rows", []):
            if any(v not in (None, 0) for k, v in row.items() if k not in ("circuit", "team", "season", "since")):
                fact_lines.append(f"- {fact['label']}: " + ", ".join(f"{k.replace('_', ' ')} {_plain(v)}"
                                                                    for k, v in row.items() if v is not None))
    lines += fact_lines or ["- none available"]
    return {"text": "\n".join(lines), "top_up": [f for f, _ in up], "top_down": [f for f, _ in down],
            "zero_weight": [f for f in importance.loc[importance["mean_abs_shap"] == 0, "feature"]],
            "effects": effects, "probability": result.probability, "label": result.label_text}


def _plain(value) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def messages(context: dict) -> List[dict]:
    return [{"role": "system", "content": PERSONA + "\n\n" + RULES},
            {"role": "user", "content": "Context:\n" + context["text"] + "\n\nExplain this prediction."}]


def fallback_text(context: dict) -> str:
    """Wording taken straight from the context, shown when the model call fails (like the chat's fallback)."""
    up = ", ".join(f"\"{label(f)}\"" for f in context["top_up"]) or "none"
    down = ", ".join(f"\"{label(f)}\"" for f in context["top_down"]) or "none"
    return (f"Podium probability {context['probability']:.0%} ({context['label']}). "
            f"The model counted these in favour: {up}. It weighed these against: {down}.")


def explain(context: dict, model: str) -> dict:
    from llm.client import LLMError, MODELS, call_llm

    try:
        reply = call_llm(messages(context), model)
        return {**reply, "model": model, "model_id": MODELS[model]["id"], "error": None}
    except (LLMError, ValueError) as error:
        return {"text": fallback_text(context), "model": model, "model_id": MODELS.get(model, {}).get("id"),
                "error": "API connection error", "detail": str(error)[:200], "latency_s": None,
                "input_tokens": None, "output_tokens": None}


# ---- metrics ---------------------------------------------------------------------------------------------
CAUSAL = re.compile(r"\b(caus(e|es|ed|ing)|lead(s)? to|led to|result(s|ed)? in|thanks to|due to|because of|"
                    r"guarantee(s|d)?|ensure(s|d)?|is the reason|is why|responsible for)\b", re.I)


_SPACES = re.compile(r"[\u00a0\u2000-\u200b\u202f\u205f\u3000]")
_DASHES = re.compile(r"[\u2010-\u2015\u2212]")


def normalize(text: str) -> str:
    """Models write narrow no-break spaces ("last 5\u202fraces") and non-breaking hyphens ("Pit\u2011lane"):
    make them plain, or a label written correctly would not be found."""
    return _DASHES.sub("-", _SPACES.sub(" ", text)).replace("’", "'").replace("‘", "'")


def named_features(text: str) -> List[str]:
    """Features named in the text by their label (longest label first, so "Team podium rate, last 5 races" is not
    also read as a shorter label inside it)."""
    folded = normalize(text).lower()
    found = []
    for name in sorted(SPEC_BY_NAME, key=lambda n: -len(label(n))):
        pattern = re.escape(label(name).lower())
        if re.search(pattern, folded):
            found.append(name)
            folded = re.sub(pattern, " ", folded)
    return found


def _context_numbers(context_text: str) -> List[float]:
    from eval.llm_metrics import numbers

    pool = set(numbers(context_text))
    return sorted(pool)


def unsupported_numbers(text: str, context: dict) -> List[float]:
    """Numbers in the explanation that are not in the context (rounded to 0-2 decimals, or as a percentage)."""
    from eval.llm_metrics import numbers

    pool = _context_numbers(context["text"])
    out = []
    for value in numbers(text):
        ok = any(abs(value - p) < 0.51 or abs(value - round(p, 1)) < 1e-6 or abs(value - 100 * p) < 0.51 for p in pool)
        if not ok:
            out.append(value)
    return out


NEGATED = re.compile(r"\b(not|no|never|none|zero|without|ignor\w*|n't)\b|n't\b", re.I)


def cited_features(text: str) -> List[str]:
    """Features named as something the model used: mentions in a sentence that rules them out ("the model does not
    consider 'Home race'", "zero weight: ...") are not citations."""
    sentences = re.split(r"(?<=[.!?])\s+|\n+", normalize(text))
    return sorted({f for sentence in sentences if not NEGATED.search(sentence) for f in named_features(sentence)})


def score_explanation(text: str, context: dict) -> dict:
    """Explanation fidelity (Section 6): the features named match the top local contributions."""
    text = normalize(text)
    top = set(context["top_up"]) | set(context["top_down"])
    named = set(named_features(text))                 # anywhere, also "X barely mattered": counts for recall
    cited = set(cited_features(text))                 # presented as used: counts against precision and zero weight
    return {
        "named": sorted(named),
        "fidelity_recall": round(len(named & top) / len(top), 3) if top else 1.0,         # top contributions it names
        "fidelity_precision": round(len(cited & top) / len(cited), 3) if cited else 0.0,  # cited features that are top
        "zero_weight_cited": sorted(cited & set(context["zero_weight"])),
        "unsupported_numbers": unsupported_numbers(text, context),
        "causal_words": sorted({m.group(0).lower() for m in CAUSAL.finditer(text)}),
        "words": len(text.split()),
    }


def plot_contributions(result, top: int = 10):
    """Horizontal bar chart of the largest local contributions, labelled with the form's labels."""
    from matplotlib.figure import Figure      # not pyplot: no GUI backend, safe in Streamlit's script threads

    from app import theme

    items = sorted(result.shap_values.items(), key=lambda kv: abs(kv[1]), reverse=True)[:top][::-1]
    names = [f"{label(f)} = {_value_text(f, result.features.get(f))}" for f, _ in items]
    values = np.array([v for _, v in items])
    fig = Figure(figsize=(6.4, 0.42 * len(items) + 1.0))
    ax = fig.subplots()
    fig.patch.set_facecolor(theme.COLORS["panel"])
    ax.set_facecolor(theme.COLORS["panel"])
    ax.barh(names, values, color=[theme.COLORS["green"] if v > 0 else theme.COLORS["primary"] for v in values],
            height=0.6)
    ax.axvline(0, color=theme.COLORS["text2"], linewidth=0.8)
    ax.set_xlabel("← towards no podium     contribution (log-odds of the model score)     towards podium →",
                  color=theme.COLORS["text2"], fontsize=8)
    ax.tick_params(colors=theme.COLORS["text2"], labelsize=8)
    for side in ax.spines.values():
        side.set_color(theme.COLORS["outline"])
    fig.tight_layout()
    return fig
