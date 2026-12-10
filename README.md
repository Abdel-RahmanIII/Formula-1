# PIT WALL: Formula 1 Graph-RAG Assistant

CSEN 903, Milestone 3. A Streamlit app with two parts:

1. **Grounded Q&A over the knowledge graph.** The app classifies your question, extracts the drivers, teams, circuits and years in it, and runs one fixed, parameterised Cypher template on our Milestone 2 Neo4j graph. The language model then turns the returned rows into a sentence. It never writes Cypher and never adds facts of its own.
2. **Podium prediction explainer.** The app runs the saved Milestone 1 model (LightGBM, 21 pre-race features) on one driver in one race. It shows the probability, the class and a SHAP plot, plus a model-written explanation that never calls a feature a cause.

The report is in [report/ms3/report.pdf](report/ms3/report.pdf).

---

## Contents

1. [Quick start](#1-quick-start)
2. [Setup in detail](#2-setup-in-detail)
3. [Using the app](#3-using-the-app)
4. [Checks and evaluation scripts](#4-checks-and-evaluation-scripts)
5. [How the pre-race features are computed](#5-how-the-pre-race-features-are-computed)
6. [The graph schema is unchanged](#6-the-graph-schema-is-unchanged)
7. [Questions the app refuses](#7-questions-the-app-refuses)
8. [Repository layout](#8-repository-layout)
9. [Rebuilding the report](#9-rebuilding-the-report)
10. [Troubleshooting](#10-troubleshooting)
11. [Milestone 1: the podium model notebook](#11-milestone-1-the-podium-model-notebook)

---

## 1. Quick start

```bash
# 1. Python 3.11 environment
python3.11 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Credentials
cp .env.example .env                 # then fill in the values (section 2.2)

# 3. Check that everything is reachable (about 20 seconds)
python eval/preflight.py

# 4. Run the app
streamlit run app/streamlit_app.py --server.port 8599
```

Streamlit opens the app in your browser at http://localhost:8599 (the port the check scripts expect). Run every command from the repository root.

---

## 2. Setup in detail

### 2.1 Requirements

| What | Why |
| :--- | :--- |
| **Python 3.11** | The model in `artifacts/` was saved with scikit-learn 1.4.2, LightGBM 4.7.0 and shap 0.49.1 (pinned in `requirements.txt`). Other versions may fail to load it. |
| **Neo4j Aura instance** with the Milestone 2 graph | All Q&A answers and the graph facts in the prediction view come from it. |
| **Groq API key** (free tier is enough) | Runs the three hosted models: `gpt-oss-120b`, `gpt-oss-20b` and `qwen3.8-27b`. |
| **Ollama** (optional) | Runs the fourth, local model `qwen2.5:3b`. The app works without it; only that model is then unavailable. |

The first run downloads the sentence-embedding model `all-MiniLM-L6-v2` (about 90 MB) for the embedding intent classifier. Its example embeddings are then cached in `state/`.

### 2.2 The `.env` file

Copy `.env.example` to `.env` and fill it in. `.env` is git-ignored: **never commit it**.

| Variable | Required | Value |
| :--- | :--- | :--- |
| `NEO4J_URI` | yes | `neo4j+s://<instance-id>.databases.neo4j.io` |
| `NEO4J_USERNAME` | yes | Aura user name |
| `NEO4J_PASSWORD` | yes | Aura password |
| `NEO4J_DATABASE` | no | Leave empty for the default database |
| `GROQ_API_KEY` | yes | Spelled exactly like this |
| `OPENROUTER_API_KEY` | no | Only if you switch a model to OpenRouter |
| `HF_TOKEN` | no | Only to avoid Hugging Face download limits |
| `OLLAMA_URL` | no | Defaults to `http://localhost:11434/v1` |

### 2.3 Local model (optional)

```bash
ollama pull qwen2.5:3b
ollama serve                         # if the Ollama app is not already running
```

### 2.4 Preflight check

`eval/preflight.py` checks everything the app depends on and prints PASS, WARN or FAIL for each item, with what to do. It never prints a secret, only whether it is set.

```bash
python eval/preflight.py              # all checks, including one tiny call per model
python eval/preflight.py --no-models  # skip the model calls (saves Groq quota)
```

It checks the Python version, the packages, the `.env` values, the Milestone 1 artifacts, whether Neo4j is reachable and awake, each of the four models, and whether the app server answers. A paused Aura instance shows up here: resume it from the Aura console.

---

## 3. Using the app

```bash
streamlit run app/streamlit_app.py --server.port 8599
```

**Header**
- A Neo4j status pill shows whether the graph is connected.
- **Settings** picks the two models shown side by side, few-shot or zero-shot prompting, and the rules or embedding intent classifier.
- You can download the turn log (`logs/turns.jsonl`) and start a new session.

**Chat view.** Some example questions:

| Question type | Example |
| :--- | :--- |
| Driver season stats | *How many wins did Verstappen have in 2023?* |
| Driver at a circuit | *How many wins did Lewis Hamilton have at Silverstone before 2020?* |
| Team performance | *How did Ferrari do between 2015 and 2020?* |
| Head to head | *Compare Hamilton and Rosberg in 2016.* |
| Race and circuit facts | *Who was on the podium at the 2021 Abu Dhabi GP?* |
| Qualifying and grid | *Who gained the most places in the 2022 Brazil GP?* |
| Pit stops | *Fastest pit stops in the 2023 Monaco GP?* |
| Season history | *Who scored the most points in 2010?* |
| Retirements | *Who retired from the 2021 British GP?* |
| Podium prediction | *Can Leclerc finish on the podium at the 2024 Monaco GP starting from P5?* |

- **Follow-ups** reuse the session context: *"And in 2020?"* or *"What about Verstappen?"*.
- If a name is ambiguous (Hamilton, Verstappen, Schumacher), the app asks which driver you mean instead of guessing.
- Each answer card shows the model's answer, the provider model id, and an expandable retrieval trace: the intent, the entities, the Cypher template with its parameters, and the rows. For some questions it also shows the subgraph as a drawing.

**Podium Predictor.** You reach it from a prediction question in the chat, or from the **Podium Predictor** tab in the header.
- The form is filled from the race data where possible. Each field is tagged *from data*, *from chat*, *from grid* or *default*.
- Every field can be edited. A missing or out-of-range value is refused with a message, and no probability is shown.
- The result shows the calibrated probability, the class (podium or not), the actual finish if the race happened, the SHAP plot, the model's explanation, and the pre-race graph facts with their Cypher.

If a model call fails, the UI shows "API connection error" followed by a direct reading of the rows. If a query returns nothing, the app says the knowledge graph has no data for that question. The model is never asked to fill the gap.

---

## 4. Checks and evaluation scripts

All of these run from the repository root.

### 4.1 Module checks

Run the check for a module after changing it.

| Module | Command | Needs |
| :--- | :--- | :--- |
| Model artifacts | `python eval/check_predictor.py` | nothing |
| Cypher templates | `python retrieval/try_templates.py` | Neo4j |
| Intent and entities | `python intent/try_intent.py [rules\|embedding] [--graph]` | Neo4j only with `--graph` |
| LLM layer | `python llm/try_llm.py [--zero-shot]` | Groq (and Ollama) |
| Chat app (AppTest) | `python app/try_app.py` | Neo4j, Groq |
| Prediction view | `python eval/check_prediction.py [--no-llm]` | Neo4j (Groq without `--no-llm`) |
| Whole UI walk | `python eval/check_ui.py [--no-llm]` | Neo4j (Groq without `--no-llm`) |

### 4.2 Evaluation (results go to `eval/results/`)

| What | Command |
| :--- | :--- |
| Intent accuracy and confusion matrices, rules vs embedding (70 dev questions; `--set eval/intent_heldout.csv --tag heldout` for the 60 held-out questions) | `python eval/eval_intent.py` |
| Freeze the Q&A pipeline output (`eval/qa_snapshot.json`) | `python eval/make_qa_snapshot.py` |
| LLM comparison: 4 models × zero/few-shot on the Q&A snapshot | `python eval/eval_llm.py --tag after` (`--resume` to redo failed calls, `--rescore` to score again without calls) |
| Before/after prompt improvement | `python eval/eval_llm.py --tag baseline --prompts baseline` vs `--tag after` |
| Prediction explanations: fidelity, invented numbers, causal words | `python eval/eval_explain.py` |
| Any question list through the full chatbot | `python eval/ask_bot.py eval/questions_1960_2022.csv [--no-llm]` |
| Blind human rating sheet, and its score | `python eval/rating_sheet.py --tag baseline [--score]` |
| Charts and side-by-side answer page of an LLM run | `python eval/plot_llm.py --tag after` |

The Groq free tier is rate-limited. The evaluation scripts pace their calls, but a full `eval_llm.py` run takes a while.

---

## 5. How the pre-race features are computed

The model uses 21 features, all known **after qualifying and before the race starts**. The definitions are the Milestone 1 notebook's own (Task 12) and are **not re-implemented**:

1. `prediction/export_features.py` runs the notebook's cleaning and feature cells on the raw Ergast CSVs in `archive/`. It writes `artifacts/feature_table.csv.gz`, which holds 24,482 driver-race rows from 1950 to 2024 with the 21 features and the actual finish.
   As a check, the saved model on the exported test rows reproduces the Milestone 1 test metrics exactly (PR-AUC 0.7088, ROC-AUC 0.9393).
2. `prediction/features.py` (`prefill`) builds the row for the form:
   - **Driver entered that race:** the stored row is used. A grid position given in the chat replaces the stored one, and `front_row`, `pit_start` and the teammate grid gap are recomputed from it.
   - **Driver did not enter that race:** driver and team form are recomputed from earlier races with the notebook's definitions. This was checked against stored values on 300 random rows: 1,672 values, 0 mismatches.
   - **No race given:** the driver's latest form is used.
   - A race outside the driver's career years is refused.
3. **No leakage.** Every history feature uses only races before this one (`shift(1)` by date), and championship standings are taken from before the race. The three graph facts shown next to a prediction are restricted to `race.date < $before_date`.
4. **Ranges and defaults** (`prediction/feature_spec.py`, `artifacts/feature_ranges.json`):
   - The valid range of each feature is its min to max over all seasons.
   - The gray default is the training-set median.
   - The help text shows the training 1st–99th percentile.
   - Missing values go to the model as NaN, never imputed. LightGBM handles them natively.

| Group | Features |
| :--- | :--- |
| Grid and qualifying | `grid`, `pit_start`, `front_row`, `teammate_grid_diff`, `quali_position`, `gap_to_pole`, `q3_reached`, `missing_quali_flag` |
| Driver form | `driver_rolling_podium_rate_5`, `driver_rolling_avg_finish_5`, `driver_career_podium_rate` |
| Team form | `constructor_rolling_podium_rate_5`, `constructor_rolling_points_5` |
| Championship before the race | `driver_pre_race_points`, `driver_pre_race_rank`, `constructor_pre_race_points`, `constructor_pre_race_rank` |
| Race context | `field_size`, `round`, `is_home_race`, `circuit_historical_podium_rate` |

The model is loaded from `artifacts/` and is **never retrained** by the app. The class is decided on the raw score (`>= 0.7473`, from `model_meta.json`), and the probability shown is the Platt-calibrated one (`calibrator.joblib`). The SHAP values come from `TreeExplainer` on the raw log-odds, with the same setup as Milestone 1.

---

## 6. The graph schema is unchanged

The app reads the Milestone 2 Neo4j graph as it is. No label, relationship or property was renamed, removed or added, and no data was written to the graph. The live schema is documented in [docs/graph_schema.md](docs/graph_schema.md); regenerate it with `python retrieval/inspect_schema.py`.

- **Nodes:** Circuit, Constructor, Driver, PitStop, Qualifying, Race, Result, Season, Status
- **Relationships:**
  - `(Race)-[:AT_CIRCUIT]->(Circuit)`
  - `(Race)-[:IN_SEASON]->(Season)`
  - `(Result|Qualifying|PitStop)-[:BY_DRIVER]->(Driver)`
  - `(Result|Qualifying)-[:FOR_CONSTRUCTOR]->(Constructor)`
  - `(Result|Qualifying|PitStop)-[:FOR_RACE]->(Race)`
  - `(Result)-[:HAS_STATUS]->(Status)`

Features the graph does not hold, such as championship standings before a race, come from the Milestone 1 CSVs in `archive/` under the same leakage rules.

All Cypher lives in [retrieval/templates.py](retrieval/templates.py): 11 intents, 17 template variants. User text only ever enters a query as a `$parameter`.

---

## 7. Questions the app refuses

Refusals are decided by rule (`intent/rules.py`), before any query or model call. The session context is kept, so you can carry on afterwards.

| Refused | Examples | Reply |
| :--- | :--- | :--- |
| **Not about Formula 1** | other sports and series (NBA, FIFA, World Cup, MotoGP, NASCAR, IndyCar, Formula E, WRC, ...), or messages with no F1 word and no driver, team or circuit | "not about Formula 1" |
| **F1 topics the graph does not hold** | tyres and compounds, weather, lap times, fastest laps and lap records, sprints, penalties, safety cars and red flags, overtakes, crashes, DRS, top speed, engines and power units, car setup, telemetry, team radio, salaries, contracts, sponsors, budgets, team principals, liveries, drivers' age, birthdays, nationality and private life, tickets, TV and streaming, games | "topic not in the knowledge graph" |
| **Prediction for a race outside the driver's career** | *Senna at the 2023 Monaco GP* | refused with the driver's career years |
| **Out-of-range prediction inputs** | a grid slot of 40, a podium rate above 1 | the field's valid range; no probability shown |

The app does not refuse, but asks back, in two cases:
- **Ambiguous names** such as "Schumacher" (Michael, Ralf or Mick): the app asks which driver you mean.
- **Missing details**, for example a season-stats question with no season: *Which season?*

A question that is understood but matches no rows gets "the knowledge graph has no data for that question".

**Known limits.**
- Sprint results are not in the graph, so season points from 2021 on differ from the official standings.
- Qualifying data starts in 1994, and Q3 in 2006.

---

## 8. Repository layout

| Path | Contents |
| :--- | :--- |
| [app/](app/) | Streamlit app: `streamlit_app.py` (entry point, header, routing), `chat_view.py`, `prediction_view.py`, `subgraph.py`, `theme.py` |
| [intent/](intent/) | Intent classification (`rules.py`, `embedding.py`), entity extraction (`entities.py`), session cache and follow-ups (`classifier.py`) |
| [retrieval/](retrieval/) | Cypher templates (`templates.py`), Neo4j access and subgraph extraction (`graph.py`), schema dump |
| [llm/](llm/) | Model clients (`client.py`), prompts (`prompts.py`, frozen baseline in `prompts_baseline.py`), answer generation, turn log |
| [prediction/](prediction/) | Model wrapper (`predictor.py`), feature export and prefill, feature ranges and validation, SHAP explanation |
| [artifacts/](artifacts/) | Saved Milestone 1 model, calibrator, metadata, feature table and ranges |
| [eval/](eval/) | Check scripts, test sets (`intent_set.csv`, `qa_set.csv`, `questions_1960_2022.csv`, `explain_cases.csv`), evaluation scripts and `results/` |
| [report/ms3/](report/ms3/) | Milestone 3 report (`report.md` source, `report.pdf`) and the architecture diagram script |
| [docs/](docs/) | Brief, interfaces between modules, graph schema, system guide, context notes |
| `state/` | Cached lookups and embeddings (rebuilt when missing) |
| `logs/` | `turns.jsonl` turn log (git-ignored) |
| `.streamlit/config.toml` | App theme |

---

## 9. Rebuilding the report

```bash
python report/build_report.py --md report/ms3/report.md --figures report/ms3/figures \
    --out report/ms3/report.pdf --title "Formula 1 Graph-RAG Assistant"
```

Running `build_report.py` with no arguments builds the Milestone 1 report instead.

---

## 10. Troubleshooting

| Symptom | Fix |
| :--- | :--- |
| Neo4j pill is red / `ServiceUnavailable` | The Aura free instance pauses after inactivity: resume it in the Aura console and wait about a minute. Check `NEO4J_URI` uses `neo4j+s://`. |
| "API connection error" on every answer | `GROQ_API_KEY` is missing or misspelled in `.env`, or the free-tier rate limit was hit: wait a minute. |
| Only the local model fails | Ollama is not running, or `qwen2.5:3b` was not pulled. |
| Error loading `podium_model.joblib` | Wrong package versions: use Python 3.11 and `pip install -r requirements.txt`. |
| `ModuleNotFoundError: app` / `intent` | Run commands from the repository root. |
| First question is slow | The embedding model is downloading or loading. Later questions are fast. |

Run `python eval/preflight.py` first: it names the failing part.

---

## 11. Milestone 1: the podium model notebook

The model used in the prediction view comes from [formula-1.ipynb](formula-1.ipynb): data audit, cleaning, feature engineering, five models, ablation and explainability, on the Ergast data in `archive/` (1950–2024).

```bash
jupyter notebook formula-1.ipynb     # then Run All; finds the data in archive/
```

| Model | Validation PR-AUC (2020–21) | Test PR-AUC (2022–24) |
| :--- | ---: | ---: |
| Grid ≤ 3 rule (baseline) | 0.648 | 0.647 |
| Logistic regression | 0.728 | 0.711 |
| Random forest | 0.739 | 0.710 |
| **LightGBM (selected)** | 0.743 | 0.709 |
| Neural network | 0.738 | 0.701 |

The Milestone 1 report is [report/report.pdf](report/report.pdf). Every modelling decision is in [docs/decision_log.md](docs/decision_log.md).
