# Milestone 3: full context and progress (handoff)

Last updated: 8 Dec 2026 (all steps done; report drafted, README and submission left). Read this first, then the files it points to.

## 1. The task in one paragraph

CSEN 903 (GUC), team of 4. Build a **Streamlit Graph-RAG Formula 1 assistant** on top of our Milestone 2
Neo4j knowledge graph and our Milestone 1 podium model. Two capabilities:
(1) **grounded Q&A**: classify intent → extract entities → run a fixed, parameterised Cypher template →
the LLM only turns the returned rows into a sentence (no facts from its own knowledge);
(2) **podium prediction explainer**: run the saved Milestone 1 model on one feature row (pre-filled from chat
or entered manually), show probability + class + SHAP plot, and an LLM explanation that never calls a feature a cause.
Full brief: `docs/milestone_3.md`. Deadline **10 Dec 2026 23:59**; team target is to submit on **9 Dec**.

## 2. Hard rules (from the brief and the team)

- Do **not** rename or remove any Milestone 2 label or relationship; do **not** add data to the graph.
  Features the graph lacks (e.g. standings) come from the Milestone 1 CSVs in `archive/` with the same leakage rules.
- Do **not** retrain the podium model in the app. Load `artifacts/` from file.
- The LLM never writes Cypher. User text only ever enters Cypher as `$parameters`.
- Empty query result → "the knowledge graph has no data for that question"; never let the LLM fill the gap.
- API failure → UI shows only "API connection error", then a direct reading of the rows.
- API keys and Neo4j credentials live only in `.env` (git-ignored). Never print, commit or copy them.
- **Never `git push` without Marina's explicit consent.** Commit only when asked.
- Submission branch must be named **`Milestone3`** (current local branch is `MS3`: rename with `git branch -m MS3 Milestone3` before submitting). Repo stays private.
- Use Python 3.11 with the versions in `requirements.txt` (model was saved with scikit-learn 1.4.2, LightGBM 4.7.0, shap 0.49.1).

## 3. Team split (from the brief)

| Member | Owns |
| --- | --- |
| 1 | Intent classification (rule-based + one neural approach), labelled set of 50+ questions, confusion matrices; entity extraction incl. missing/ambiguous entities |
| 2 | Section 2 question types + Cypher templates + empty results; Section 4 podium prediction + explanation; Q&A test set; error analysis |
| 3 | Section 3 LLM layer: grounded prompt, 3+ model comparison, zero-shot vs few-shot, metrics, before/after improvement |
| 4 | Session cache + follow-ups, clarification turns, logging, retrieval trace, Streamlit app, manual-input validation |

Step-by-step plan with dates and "done when" checks: the team doc "Milestone 3 step-by-step plan"
(https://claude.ai/artifact/EGrNV6RPPqMFyLRpv4CF2x). Summary:
Step 1 foundations (Nov 26-28) · 2 retrieval (Nov 28-Dec 1) · 3 intent/entities (Nov 28-Dec 2) · 4 LLM (Nov 29-Dec 2) ·
5 prediction (Nov 30-Dec 3) · 6 app + integration (Nov 29-Dec 5) · 7 evaluation (Dec 5-7) · 8 improvement + error analysis (Dec 7-8) ·
9 report, README, rehearsal, submit (Dec 8-9).

## 4. Repository map (what exists now)

| Path | Status | Notes |
| --- | --- | --- |
| `formula-1.ipynb`, `archive/`, `figures/`, `report/` | Milestone 1, done | Do not modify unless needed |
| `artifacts/` | Milestone 1 model, done | See section 5 |
| `report/ms3/` | **report drafted** | `report.md` (source), `report.pdf`, `figures/`, `architecture.py`; built with `report/build_report.py --md ...` (section 8, step 7) |
| `docs/milestone_3.md` | brief | Full requirements text |
| `docs/ms3_interfaces.md` | agreed | Dict formats each part returns. Keep in sync if you change one |
| `docs/graph_schema.md` | generated | Live Milestone 2 schema (section 6) |
| `prediction/predictor.py` | **working, tested** | `PodiumPredictor().predict(row)` |
| `prediction/export_features.py` | working | Runs the notebook's own cleaning + Task 12 feature cells on `archive/` and writes `artifacts/feature_table.csv.gz` (24,482 rows, 1950-2024, 21 features + actual finish) and `artifacts/feature_ranges.json`. Self-check: the saved model on the exported test rows gives PR-AUC 0.7088 / ROC-AUC 0.9393, identical to `model_meta.json` |
| `prediction/features.py` | **working** | `prefill(driver_id, race_id, grid, constructor_id)`: stored row of that driver in that race (grid from chat replaces the stored one; front_row, pit_start, teammate gap follow), or form computed from earlier races (driver not entered), or latest form (no race); actual finish |
| `prediction/feature_spec.py` | **working, ranges from data** | Valid range = min-max over all seasons; default = training median; help text shows the 1st-99th percentile (`feature_ranges.json`) |
| `prediction/explain.py` | **working** | Explanation context (feature values, top 3 up/down SHAP with size word and computed percentage-point effect, global importance, zero-weight features, pre-race graph facts), prompt, fallback text, fidelity metrics, SHAP plot |
| `app/prediction_view.py` | **working** | Form (6 groups, gray defaults, source tags), start-from-data picker, refusal of missing/out-of-range values, probability / class / actual finish, SHAP plot beside the LLM explanation, context + graph facts with Cypher |
| `eval/eval_explain.py`, `eval/explain_cases.csv` | working | 8 driver-and-race cases (3 predicted podiums, 2 non-podiums, misses, a pit-lane start, a what-if grid) x all models; fidelity, unsupported numbers, causal words, latency, tokens |
| `retrieval/templates.py` | **working, tested on the live graph** | 9 graph intents (17 variants, incl. `retirements`), scope notes, lookups (incl. `races`, `graph_status`), `PREDICTION_FACTS` (3 pre-race fact queries, all restricted to `ra.date < $before_date`) |
| `retrieval/graph.py` | written | `run_template(intent, params)`, `run_lookup(name)`, subgraph extraction. Graph results (nodes + edges) from 5 variants: `race_podium`, `driver_circuit_record`, `head_to_head`, `grid_gains_in_race`, `fastest_pit_stops` |
| `retrieval/try_templates.py` | check script | 21 cases: every variant, empty results, a missing slot. All pass (6 Dec) |
| `retrieval/inspect_schema.py` | working | Regenerates `docs/graph_schema.md` |
| `app/` | **chat view working** | `streamlit_app.py` (header, routing, prediction view), `chat_view.py`, `subgraph.py`, `theme.py`; check script `app/try_app.py` |
| `eval/check_predictor.py` | working | Smoke test of the model artifacts |
| `intent/` | **working** | `classifier.classify(message, cache, method)` + `update_cache`; `entities.py` (names, aliases, years, ambiguity), `rules.py`, `embedding.py` (all-MiniLM-L6-v2), `examples.py`, `lookups.py` (cache in `state/lookups.json`), check script `intent/try_intent.py` |
| `eval/intent_set.csv`, `eval/intent_heldout.csv`, `eval/eval_intent.py` | working | 70 dev questions + 60 untouched held-out questions (`--set` / `--tag heldout`); rules 100% dev / 96.7% held-out, embedding 87.1% dev / 85.0% held-out |
| `llm/` | **working** | `client.py` (4 models: gpt-oss-120b, gpt-oss-20b, qwen3.8-27b on Groq; qwen2.5:3b on Ollama), `prompts.py` (zero-/few-shot), `answer.py`, `turn_log.py`, check script `llm/try_llm.py` |
| `eval/qa_set.csv`, `eval/make_qa_snapshot.py` | working | 48 Q&A items (8 intents, 5 follow-ups, 4 ambiguous, 4 empty, 5 out of scope); gold params by name; snapshot of pipeline + gold rows frozen in `eval/qa_snapshot.json` |
| `eval/eval_llm.py`, `eval/llm_metrics.py` | working | All models x zero/few-shot on the snapshot (Groq paced at 7k tokens/min/model); deterministic correctness, faithfulness, example-leak, stage labels; `--resume`, `--rescore` |
| `eval/ask_bot.py` | working | Any question CSV (`question` or `turns` column) through the full chat pipeline and chosen models → `eval/results/bot_answers_<name>.csv/.md`; `--no-llm` for intent + graph only. `eval/questions_1960_2022.csv`: 40 extra questions by the team; all-model answers to it and the rating-sheet questions in `eval/results/chatbot_answers_all.csv` |
| `eval/rating_sheet.py` | working | Blind 4-per-intent sheet (models as letters A-D, key file); `--score` summarises the filled sheet |
| `logs/` | empty | `turns.jsonl` goes here (git-ignored) |
| `README.md` | **Milestone 3, done 10 Dec** | How to run, features, schema, refusals (brief's submission list) |
| `.env.example` | template | Real values in `.env` (NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD, NEO4J_DATABASE, LLM keys) |

## 5. Milestone 1 model facts (artifacts/)

- `podium_model.joblib`: LightGBM classifier, 21 features (order in `model_meta.json["features"]`). Pass NaN for missing values; do not impute.
- **Two thresholds**: the class is decided on the raw score, `score >= 0.7473` (`model_meta["threshold"]`).
  The probability shown to users is the Platt-calibrated one (`calibrator.joblib`), whose equivalent cut-off is 0.4069.
  Never compare the calibrated probability with 0.7473.
- SHAP: `TreeExplainer`, `tree_path_dependent`, raw output; values are **log-odds of the raw score**, base value -1.0920
  (verified: matches `explainer_config.json`). Say "pushed up/down", not percentage points.
- Global importance (`shap_global_importance.csv`): grid ≈ 40%, then constructor_rolling_points_5, driver_career_podium_rate,
  driver_rolling_podium_rate_5. Four features have zero importance: is_home_race, circuit_historical_podium_rate, pit_start,
  missing_quali_flag. The explanation must not cite them as reasons.
- LIME cannot take NaN; SHAP is the primary explainer.
- Metrics (test 2022+): PR-AUC 0.709, ROC-AUC 0.939, F1 0.684. Splits: train ≤2019, validation 2020-21, test ≥2022.
- Feature building lives in the notebook (`add_*` functions, Task 12). It is NOT re-implemented: `prediction/export_features.py`
  executes those cells and exports the table, verified by reproducing the saved test metrics exactly. For a driver who did
  not enter the race, `features.py` recomputes driver and team form with the notebook's definitions; checked against the
  stored values on 300 random rows (1,672 values, 0 mismatches).
- Form ranges (`feature_ranges.json`): valid = min-max over all seasons (24,482 rows; training alone would refuse
  2023-24 rounds 22-24), default = training median (22,355 rows), "typical" = training 1st-99th percentile.
  `q3_reached` defaults to "unknown" (missing in 74% of training rows).

## 6. Milestone 2 graph (Neo4j Aura, instance "ms2")

Labels: Circuit(77), Constructor(212), Driver(861), PitStop(11,371), Qualifying(10,494), Race(1,125), Result(26,759), Season(75), Status(139).
Relationships (stored direction):
`(Race)-[:AT_CIRCUIT]->(Circuit)`, `(Race)-[:IN_SEASON]->(Season)`,
`(Result|Qualifying|PitStop)-[:BY_DRIVER]->(Driver)`, `(Result|Qualifying)-[:FOR_CONSTRUCTOR]->(Constructor)`,
`(Result|Qualifying|PitStop)-[:FOR_RACE]->(Race)`, `(Result)-[:HAS_STATUS]->(Status)`.
Key properties: Driver.driverId/forename/surname/code; Constructor.constructorId/constructor_name; Circuit.circuitId/circuit_name/circuit_loc/circuit_country;
Race.raceId/name/year/round/date; Result.grid/positionOrder/positionText/points/...; Qualifying.position/q1/q2/q3; PitStop.lap/stop/milliseconds/duration.
No sprint results in the graph (season points differ from official standings from 2021).
The Aura database is reachable from this Mac with `/Applications/anaconda3/bin/python` (Python 3.11.8, has neo4j); `python3` (Homebrew) lacks the packages.

## 7. The 11 intents (retrieval/templates.py)

| Intent | Variants (picked by which params are present) | Hops / entities |
| --- | --- | --- |
| driver_season_stats | driver_id + season | Result→Race→Season |
| driver_circuit_record (extra intent) | driver_id + circuit_id (+ years) | Result→Race→Circuit, 2+ entities |
| constructor_performance | constructor_id + start_year + end_year | 2+ entities |
| head_to_head | driver_a + driver_b (+ constructor_id, years); any shared race, teammates only when a team is given | 2+ entities |
| race_circuit_facts | race_podium (year + race_name/circuit_id, **graph result**) · circuit_facts (circuit_id) | Result→Race→Circuit |
| qualifying_grid | grid_gains_in_race (race) · driver_qualifying_record (driver) | |
| pit_stops | fastest_pit_stops (race) · stops_per_driver (driver + year) | |
| season_history | season_points_leaders (season) · team_changes (start_year + end_year) | |
| retirements (new) | race_retirements (race, **graph result**) · driver_finish_record (driver, + season) | Result→Status, Race, Driver |
| out_of_scope | refusal, no trace | |
| podium_prediction | route to prediction view | |

Still to confirm: at least 6 of the 11 must be new relative to the five Milestone 2 verification queries (ask the team for those queries). `retirements` is clearly new (uses the Status node, which no M2 query touches).
Known limitation: "How many times did Hamilton retire at Silverstone?" (no year) routes to `driver_finish_record` and ignores the circuit.
Known finding: surnames are ambiguous (Lewis/Duncan Hamilton, Max/Jos Verstappen, Schumacher): the entity extractor must ask.

## 8. Next steps, in order

Done (26 Nov):
- ~~Step 1~~ `retrieval/try_templates.py`: no template returned NO ROWS. Fixed `head_to_head` (it silently required the two
  drivers to share a team, so non-teammates gave no rows; now counts any shared race and adds `races_as_teammates`).
  Added scope notes for `team_changes` (rebrands such as Racing Point → Aston Martin count as a change) and
  `driver_qualifying_record` (qualifying from 1994, Q3 from 2006). The `MaxVerstappen` in a pasted run was a copy artifact.
- ~~Step 2~~ `intent/`: entity extraction with graph names + aliases ("redbull", "mercedes amg", cities, "Brazil GP 2022" →
  São Paulo GP), year ranges, surname ambiguity (filtered by the years asked, then the cached driver, else ask),
  answer to the clarification ("Ralf"), follow-ups per the brief's four examples, out of scope by rule only, missing-slot
  questions, template variant choice. Rule-based and embedding classifiers; `eval/intent_set.csv` (64 questions).
  Intent accuracy, first run (`eval/results/*_v1`): rules 81.2%, embedding 85.9% (7 of its 9 errors are "please rephrase",
  only 1 wrong label). After fixing the rule gaps found (`*_v2`): rules 100%, embedding 87.5%. **v2 is tuned on the
  test set**: have a team member who did not write the rules write a fresh held-out set before quoting final numbers.
  Deployed: rules (`intent/classifier.py: DEPLOYED_METHOD`), to be confirmed on the held-out set.
- Interface change: entity values are now `{"id", "name"}` dicts, plus `driver_b` and `grid` slots and extra result keys
  (`docs/ms3_interfaces.md` section 1). Tell the team.

Open decisions:
- "Hamilton" is ambiguous whenever the years include 1951-53 (Duncan Hamilton), so the brief's own example
  "How many wins did Hamilton have at Silverstone before 2020?" gets a clarifying question. That follows the brief's
  "ask instead of guessing"; the alternative is to prefer the driver with the most starts.
- Embedding thresholds MIN_SCORE 0.55 / MARGIN 0.03 were set by hand, not tuned.

Remaining:
3. ~~`llm/`~~ done 5 Dec: all four models answer on live rows; empty-result and failed-call paths checked. Needs `GROQ_API_KEY`
   (exact spelling) in `.env`; the local model needs `ollama pull qwen2.5:3b`. First-run problems, **left unfixed on purpose**
   as "before" material for the evaluation: the 3B model copied a sentence from few-shot Example 2 (tyres) into an unrelated
   answer and denied the team-change rows were there; gpt-oss-20b called 320 car entries "320 races"; gpt-oss-120b misread the
   finish-rate scope note as excluding retirements.
4. ~~Prediction view~~ done 6 Dec. Chat → `prefill_request` {driver_id, race_id, grid, constructor_id} → `features.prefill`
   → form with every field filled from the race data (tag "from data"), the chat's grid ("from chat"), grid-derived fields
   ("from grid"), the rest gray defaults. Predict → validate (missing/out-of-range refused, no probability) → saved model +
   live SHAP (TreeExplainer, Milestone 1 setup) → probability, class, actual finish → SHAP plot beside the explanation of the
   chosen model. Explanation context: values, top 3 up/down contributions with size words and "about N percentage points"
   (one feature removed from the raw log-odds, then calibrated: computed, the model never calculates), global importance,
   the 4 zero-weight features (never a reason), 3 graph fact queries before the race date. The model must name features by
   their exact labels, so fidelity is measured without a judge. Found on the first test: the model read "last 20 car
   starts" as "at Spa"; the fact labels now say "at any circuit". Checks: `eval/check_ui.py` group 8 (19 checks) and
   `eval/check_prediction.py` (67 checks: data, validation, facts incl. the date restriction on real data, metrics, UI walk;
   66/66 with real gpt-oss-120b explanations on 8 Dec). It found 3 bugs, fixed: the form rounded the team-points max
   down (a real 2020s value would be refused; limits now round outwards), the fidelity metric missed labels typed with
   narrow no-break spaces / non-breaking hyphens (text normalised), and pyplot crashed AppTest on macOS (plot uses
   matplotlib.figure.Figure).
   Explanation evaluation, 8 Dec (`eval/eval_explain.py`, 8 cases x 4 models, `eval/results/explain_*`):
   gpt-oss-120b, gpt-oss-20b, qwen3.8-27b: fidelity recall 1.00, precision 1.00, 0 invented numbers, 0 causal words,
   0 zero-weight features cited, ~100-110 words, 1.0-1.3 s. qwen2.5-3b (local): recall 0.975 (missed one of five in the
   pit-lane case), precision 0.705 (it recites the global importance list as if it were this race's reasons), 0 invented
   numbers, 0 causal words, 150 words, 6.1 s. First scoring counted "the model does not consider 'Home race'" as citing a
   zero-weight feature (3 false flags for the 3B model); the metric now ignores mentions in sentences that rule a
   feature out (`cited_features`), rescored with `--rescore` (no new calls). Gap to pole now carries its unit in the context.
5. ~~`app/` chat view~~ done 5 Dec, design `docs/chatview.html` ("PIT WALL"). `app/chat_view.py` (turn pipeline, thread,
   entity-cache strip, quick questions, retrieval trace), `app/subgraph.py` (pyvis drawing + node/edge tables + relationship
   statements), `app/theme.py`, `.streamlit/config.toml`. Settings popover: two models, few/zero-shot, rules/embedding.
   Header: Neo4j status pill (`LOOKUPS["graph_status"]`), log download, new session. Check script `app/try_app.py`
   (AppTest, 24 checks on the live graph and models, all pass). Needs `pip install streamlit pyvis` (installed in anaconda:
   streamlit 1.68, pyvis 0.3.2). Prediction routing switches view and pre-fills only `grid` + shows driver/race; the other
   features stay defaults until `prediction/features.py` (step 4) exists.
6. `eval/`: ~~30+ Q&A items, LLM metrics, rating sheet, error-analysis labels~~ done 5 Dec, baseline run in
   `eval/results/*_baseline.*` (prompt b9cc8821, 264 calls, 0 API errors). Pipeline: 5/5 out-of-scope refused, 4/4 empty →
   no-data, 3/3 ambiguous resolved, 42/43 retrievals match gold; 1 false refusal (#37 "Who scored the most points in
   2010?", no F1 word, kept as an error-analysis example). Models: correctness 0.94-1.00, faithfulness 0.94-1.00; failures
   are recomputed numbers ("five-year span", "8 second places"), the 3B model ignoring rows (#7, #36) and 4 few-shot leaks
   (tyres/sprint) in the 3B model. Scorer flags were all checked by hand. Item 17's `ask` was corrected to `a_ahead` only
   (the question asks one direction). Still to do: before/after improvement run (`--tag after`), rating by two raters
   (`rating_sheet_baseline.csv`), 4 podium_prediction rating items, 5+ prediction cases, held-out intent set.
   6 Dec fixes (brief's own example question types that failed): "career podiums" asked for a season, and "Which drivers
   raced in 2021?" asked for a driver. Added the `driver_career_stats` and `season_drivers` variants (cue words only, so
   "How many podiums did Leclerc get?" still asks "Which season?"), `run_template(..., template)` (the classifier's
   choice is now honoured; before, the parameters alone picked the variant), and an ambiguous name in a follow-up
   ("What about Verstappen?") now asks Max or Jos instead of "please rephrase". QA items 44-48 cover them; the baseline was
   extended with `--resume` (same prompt, 40 new calls) and items 1-43 are unchanged. Intent accuracy unchanged.
   6 Dec, second round (from the 40 team questions in `eval/questions_1960_2022.csv`, run with `eval/ask_bot.py`):
   - "Who scored the most points in 2010/1976?" was refused (no F1 word): "most points", "points leader/tally/total" and
     "scored the most" now count as F1 words. Other sports (NBA, FIFA, MotoGP, ...) are now refused by name
     (`OTHER_SPORTS`), since "season" alone made "most points in the 2023 NBA season" look like F1.
   - "Hill 1996 → Damon" was refused: a bare forename after an answer now swaps to the driver with the cached surname
     (`EntityExtractor.same_surname`).
   - "Lotus 1963-1968" gave no data (it matched the 2010-11 "Lotus"): constructors now carry first/last year
     (`LOOKUPS["constructors"]`, refreshed `state/lookups.json`) and a team name follows the years asked
     (`constructor_for_years`: Team Lotus in the 1960s, Lotus F1 in 2013).
   - With a driver cached, "How many wins did Lotus get…" was read as the driver's stats: a team named without a driver or
     "he/his" now scores as a team question.
   - Subgraph shown for 4 more variants (`driver_circuit_record`: 8 best finishes; `head_to_head`: 6 latest shared races;
     `grid_gains_in_race`; `fastest_pit_stops`); rows are unchanged (all gold rows of the snapshot re-checked identical).
     `grid_gains_in_race` got a tie-break (`finish ASC`): tied drivers could swap order between runs.
   - Answer cards and the log show the provider model id (`openai/gpt-oss-120b (groq)`), as the brief asks.
   Checks: try_templates (expected 3 only), try_intent (no errors), eval_intent unchanged (rules 100%, embedding 87.5%),
   try_llm OK, app/try_app 24/24; the 40 team questions now 40/40 right intent. `eval/qa_snapshot.json` is NOT regenerated
   (it still shows #37 as refused): regenerate it at the start of the before/after run, and report the pipeline fixes
   there as an improvement.
   Before/after run, done 8 Dec (`eval/results/llm_*_baseline.*` vs `llm_*_after.*`, `llm_compare_*.html`): same 93-item
   snapshot (80 answerable), 4 models x zero/few-shot, 744 answers each, 0 API errors in both. Baseline = frozen prompt
   `llm/prompts_baseline.py` (b9cc8821, `--prompts baseline`); after = improved prompt (1cfe9579: 6 TASK rules incl. "never
   calculate", two new few-shot examples, whole-number floats tidied). Weakest first-run metric: faithfulness / example leaks.
   Results (after the 8 Dec gold fixes below): few-shot example leaks 10 -> 0 (all the 3B model copying sprint/tyre
   text), hallucination-stage answers 8 -> 4 (qwen3.8-27b 5 -> 0), misreads 13 -> 11, mean faithfulness 0.988 -> 0.994,
   mean correctness 0.980 -> 0.980 (flat), input tokens +100-120 per call. Flagged answers in llm_errors_after.csv: 15/640.
   Scorer and gold fixes, 8 Dec (found by checking every flagged "after" answer by hand; both runs rescored):
   - #89 "How many races did Hamilton not finish in 2021?" had ask `did_not_finish;starts`; the question does not ask
     for starts, so every correct "1 race" was marked wrong. Now `did_not_finish`.
   - #46 "Which drivers raced in 2021?" asked for the count (`drivers_in_season`); it asks which drivers: now `driver`.
   - #90 "Who retired from the 2021 British GP?": every model named only Vettel. The rows had Verstappen too, but the
     column `reason` ("Retired" vs "Collision") and the scope note ("retirements and other non-finishes") told the models
     a collision is not a retirement. The template column is now `retirement_status` and the scope note says every listed
     driver retired, whatever the status. #90 and #93 (same template) re-run for both prompts (32 calls): 7/8 correct.
   - "retired once" did not match gold 1: "once"/"twice" now count in fact matching only. "two-year period" stays flagged
     (a number the model computed, as in the baseline's "five-year span").
   The first "after" run lost 421 calls to a DNS outage and Groq
   429s; finished with `--resume` (keeps only rows whose outcome matches the snapshot). Scope notes are not part of the prompt
   version hash: after a template or scope change, drop that item's rows before `--resume`.
   Prediction bug fixes, 8 Dec (found while writing the manual test list):
   - "Can Leclerc win the 2024 Monaco GP starting from P5?" went to race facts: rules now read "will/would/could/can ...
     win" and "starting from P5/pole/the pit lane" as prediction cues ("won", "did ... win" stay race facts); the chat
     says the model scores a podium (top three), not a win. Two "win" phrasings added to the embedding examples.
   - "Senna at the 2023 Monaco GP" was predicted (41%, from 1994 form): `prediction.features.career_problem` now refuses
     a race outside the driver's first-last season in the graph, with the career years; the view does not open.
   Checks: check_prediction 71/71 (4 new), check_ui 75/75, try_app OK, intent accuracy unchanged (rules 100%, embedding
   87.1%), QA snapshot 93/93 with no pipeline change. Known: "Who won the 2021 Monaco GP starting from pole?" is read as
   qualifying (pole outweighs won), and the embedding method still misses short "could X win" questions.
   Clarification hijack, 8 Dec (found in the report screenshots): a pending "Which Schumacher?" took the next, unrelated
   message ("Predict Hamilton ...") as its answer. `classifier.answered_pending` now requires a listed candidate, or a
   message with no intent of its own / the same intent. All checks rerun and passing.
7. ~~Report~~ drafted 8 Dec: `report/ms3/report.md` -> `report/ms3/report.pdf` (19 pages) with
   `python report/build_report.py --md report/ms3/report.md --figures report/ms3/figures --out report/ms3/report.pdf --title "Formula 1 Graph-RAG Assistant"`
   (no arguments still builds the Milestone 1 report). Diagram: `report/ms3/architecture.py`. All report sections and tables
   filled (10 Dec: Table 6 rater scores across 44 items / 176 answers; Table 9 team allocation). M2 novelty: 6 of 11 intents new (race_circuit_facts,
   qualifying_grid, pit_stops, retirements, out_of_scope, podium_prediction); the other five generalise M2 Q1-Q5.
   README rewritten 10 Dec for Milestone 3: quick start, .env, preflight, using the app, check/eval scripts, how pre-race
   features are computed, schema unchanged, refused question types, layout, troubleshooting; Milestone 1 kept as a section.
   Held-out intent set (`eval/intent_heldout.csv`, 60 untouched questions) evaluated 10 Dec: rules 96.7% (58/60), embedding 85.0% (51/60), added to `report/ms3/report.md` and `report.pdf`.
   Still to do: commit, rename branch to `Milestone3`, push, and submit form.
