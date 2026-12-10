# Formula 1 Graph-RAG Assistant

<div class="subtitle">CSEN 903 · Milestone 3 · Report</div>

<div class="meta">
<b>Team:</b> Kevin Sherif (58-0484), Zeyad Sameh (58-3364), Marina Medhat (58-5270), Abdelrahman Mahmoud (58-2414)<br>
<b>Repository:</b> https://github.com/Abdel-RahmanIII/Formula-1 (branch <code>Milestone3</code>)<br>
<b>Date:</b> 10 December 2026
</div>

## 1. Summary

**Task.** Build a Streamlit assistant that answers Formula 1 questions from the Milestone 2 Neo4j knowledge graph and runs the Milestone 1 podium model with a plain-language explanation. The knowledge graph and the podium model supply every fact. The language model only turns those facts into sentences.

**What was built**

- **Chat view (grounded question answering).** The assistant classifies the intent with rules or with sentence embeddings and extracts drivers, teams, circuits, races and years. It then runs one of 16 fixed, parameterised Cypher templates and sends only the returned rows to the language model. Two language models chosen by the user answer side by side. A retrieval trace shows the intent, the entities, the Cypher with its parameters, the raw rows, and a subgraph drawing with node and edge tables.
- **Prediction view (podium explainer).** A chat message such as "Predict Norris at the 2024 Miami GP from P3" opens a form pre-filled from the data. The user can also enter the 21 pre-race features by hand. The saved Milestone 1 model, which is not retrained, returns the probability and the class. A live SHAP plot sits beside a language-model explanation built from the SHAP values, the Milestone 1 global importance and three graph facts dated strictly before the race.

**Main results**

- **Intent classification.** On the 70-item development set, rules score 100% (70/70) and embeddings 87.1% (61/70, of which 7 are "please rephrase" and 2 are wrong labels). Because that set was used to patch v1 rule gaps, we also scored the frozen classifiers once on an untouched 60-item held-out set (`eval/intent_heldout.csv`): **rules score 96.7% (58/60)** and **embeddings 85.0% (51/60)**. Rules are deployed.
- **Retrieval.** The pipeline output matches the gold template, parameters and rows on all 93 question-answering items: 60 standard, 14 follow-ups, 6 ambiguous names, 4 empty results and 9 out of scope.
- **Language models.** Four models from three families, from 3B to 120B parameters, were run zero-shot and few-shot on the same 80 answerable items with the same rows. After the improvement, correctness is 0.94–1.00 and faithfulness is 0.96–1.00. The three hosted models are almost error-free, and the local 3B model causes most failures.
- **Before and after.** The weakest first-run metric was faithfulness, through copied few-shot text and computed numbers. A stricter prompt cut example leaks from 10 to 0 and hallucination-stage answers from 8 to 4. Mean faithfulness rose from 0.988 to 0.994, and correctness stayed at 0.980.
- **Explanations.** On 8 driver-and-race cases, the three hosted models name exactly the top local contributions: fidelity recall and precision are 1.00, with no invented numbers and no causal wording.

## 2. System Architecture

The two capabilities share one knowledge graph and one language-model client (Figure 1).

- **Chat path.** Preprocessing, then retrieval, then the language model, then the chat view.
- **Prediction path.** A message classified as `podium_prediction` leaves the chat path after preprocessing. It goes to the prediction view, which reads the Milestone 1 artifacts from `artifacts/` and asks the graph only for facts dated before the race.

![System architecture](architecture.png)
<div class="caption">Figure 1. Pipeline. Top: question answering. Bottom: podium prediction. Both read the unchanged Milestone 2 graph (purple). The language model never writes Cypher; it receives rows, or SHAP values and pre-race facts.</div>

| Module | Folder | Role |
| :--- | :--- | :--- |
| Preprocessing | `intent/` | `classify(message, cache, method)`: intent (rules or embeddings), entities, follow-up and clarification handling, template choice |
| Retrieval | `retrieval/` | `templates.py` (all Cypher), `graph.py` (`run_template`, subgraph extraction, `run_prediction_facts`) |
| LLM layer | `llm/` | `client.py` (4 models, 2 providers), `prompts.py` (persona, context, task; zero- and few-shot), `answer.py`, `turn_log.py` |
| Prediction | `prediction/` | `predictor.py` (saved model + calibrator + SHAP), `features.py` (pre-fill), `feature_spec.py` (form and ranges), `explain.py` (explanation context, prompt, fidelity) |
| Interface | `app/` | `streamlit_app.py`, `chat_view.py`, `prediction_view.py`, `subgraph.py` |
| Evaluation | `eval/` | test sets, metric scripts, results in `eval/results/` |

**Rules the code enforces**

- **No Cypher from the language model, and no user text in Cypher.** Every query is a string in `retrieval/templates.py`. Extracted values enter only as `$parameters`, so text such as `Hamilton'}) DETACH DELETE n //` can only fail a name lookup; it never becomes part of a query.
- **Small context.** Every template ends with `LIMIT` or an aggregation.
- **Empty results.** When a query returns no rows, the chat says that the knowledge graph has no data for that question, and no language model is called.
- **Failed calls.** A failed language-model call shows only "API connection error", followed by a direct reading of the rows, so the user still sees the facts.
- **Secrets.** Keys and the Neo4j password live in `.env`, which is git-ignored. `.env.example` lists the names only.
- **Logging.** Every turn is appended to `logs/turns.jsonl` with the message, intent, entities, template, Cypher, parameters, rows, prompt, answer, model id, latency and token counts. The log can be downloaded from the header.

## 3. Question Types

### 3.1 Intents, entities and examples

There are 11 intents: 9 that query the graph, plus `out_of_scope` and `podium_prediction`. An intent can have several templates, and the classifier picks one by the entities present and by cue words. For example, "career podiums" goes to the career variant, and "Which drivers raced in 2021?" goes to the season-drivers variant. The examples in Table 1 come from the question-answering test set. The results are the gold rows returned by the template at evaluation time.

| Intent | Templates (variants) | Entities | Example question | Template result |
| :--- | :--- | :--- | :--- | :--- |
| `driver_season_stats` | `driver_season_stats`, `driver_career_stats` | driver + season (or none for career) | How many podiums did Leclerc get in 2022? | 11 podiums, 3 wins, 291 points in 22 races |
| `driver_circuit_record` | `driver_circuit_record` | driver + circuit (+ years) | How many wins did Lewis Hamilton have at Silverstone before 2020? | 13 starts, 6 wins, 9 podiums |
| `constructor_performance` | `constructor_performance` | team + start year + end year | How reliable was Williams between 2014 and 2021? | finish rate 83.1% |
| `head_to_head` | `head_to_head` | driver A + driver B (+ team, years) | Who finished ahead more often, Norris or Ricciardo at McLaren? | Norris ahead 32, Ricciardo 12 |
| `race_circuit_facts` | `race_podium`, `circuit_facts` | race (GP + year) or circuit | Who won the 2019 German Grand Prix? | Max Verstappen (podium rows) |
| `qualifying_grid` | `grid_gains_in_race`, `driver_qualifying_record` | race, or driver (+ years) | Which driver gained the most places from the grid at Monza in 2021? | Bottas, +16 |
| `pit_stops` | `fastest_pit_stops`, `stops_per_driver` | race, or driver + season | What was the fastest pit stop at the 2023 Qatar Grand Prix? | Piastri, 27.489 s in the pit lane |
| `season_history` | `season_points_leaders`, `team_changes`, `season_drivers` | season, or year pair | Which drivers changed teams between 2020 and 2021? | 6 drivers |
| `retirements` (extra) | `race_retirements`, `driver_finish_record` | race, or driver (+ years) | Who retired from the 2021 British Grand Prix? | Vettel, Verstappen |
| `out_of_scope` | none | none | Who won the 2018 FIFA World Cup? | refusal, no retrieval trace |
| `podium_prediction` | none (prediction view) | driver + race (+ grid) | Predict Norris at the 2024 Miami Grand Prix from P3 | form pre-filled, probability on Predict |

<div class="caption">Table 1. The 11 intents. The 16 templates (column 2) hold all the Cypher the chat can run; three more, used only by the explainer, are described in section 8.</div>

Each intent covers different questions, not paraphrases of one question. For example, `qualifying_grid` covers pole counts, Q3 appearances, average qualifying position and places gained in a race; `retirements` covers who retired from a race, a driver's non-finishes in a season and a driver's most common retirement reasons.

### 3.2 Hops and multiple entities

| Requirement | Templates that satisfy it |
| :--- | :--- |
| Two or more hops | `driver_season_stats` (Result→Race→Season); `driver_circuit_record`, `race_podium`, `grid_gains_in_race`, `fastest_pit_stops`, `race_retirements` (Result or PitStop→Race→Circuit); `head_to_head` (Driver←Result→Race←Result→Driver, plus both teams) |
| More than one entity | `head_to_head` (two drivers, optional team and years); `driver_circuit_record` (driver + circuit); `constructor_performance` (team + year range); `stops_per_driver` (driver + season); `team_changes` (two seasons) |
| Graph result (nodes and edges) | `race_podium`, `driver_circuit_record`, `head_to_head`, `grid_gains_in_race`, `fastest_pit_stops`, `race_retirements` |

### 3.3 Novelty relative to the Milestone 2 verification queries

The five Milestone 2 queries are fixed-value queries:

1. Season 2021 points and wins for every driver.
2. Constructor reliability over 2014–2021, for teams with at least 100 entries.
3. Hamilton vs Bottas as teammates.
4. Driver records at Monaco before 2020, for drivers with at least 5 starts.
5. Drivers who changed their main team between 2020 and 2021.

Five intents overlap with them in topic. Six are new.

| Intent | Closest Milestone 2 query | New? | Difference |
| :--- | :--- | :--- | :--- |
| `driver_season_stats` | Q1 | no | one driver and any season, adds podiums and average finish; career variant |
| `constructor_performance` | Q2 | no | one team, any range; adds points, wins, podiums |
| `head_to_head` | Q3 | no | any two drivers; counts shared races also when they were not teammates |
| `driver_circuit_record` | Q4 | no | one driver at any circuit, optional years; returns the paths |
| `season_history` | Q5 | no | `team_changes` generalises Q5; `season_points_leaders` and `season_drivers` are new variants |
| `race_circuit_facts` | none | **yes** | race podium (graph result), circuit location and races held |
| `qualifying_grid` | none | **yes** | uses `Qualifying` nodes (poles, Q3) and grid vs finish |
| `pit_stops` | none | **yes** | uses `PitStop` nodes, which no Milestone 2 query touches |
| `retirements` | none (Q2 and Q4 use Status only as a filter) | **yes** | returns the `Status` of each non-finisher |
| `out_of_scope` | none | **yes** | refusal |
| `podium_prediction` | none | **yes** | routes to the prediction path |

Six of the eleven intents are new, which meets the requirement of six of ten.

## 4. Intent Classification

### 4.1 Two approaches

- **Rules** (`intent/rules.py`). Each intent has weighted regular expressions for keywords and paraphrase patterns, for example "beat|finished ahead of|vs" for head-to-head, and "will/could/can … win" or "starting from P5" for prediction. Entity evidence adds to the scores: two drivers favour head-to-head, and a team with no driver favours constructor performance. The highest total wins.
- **Embeddings** (`intent/embedding.py`, `all-MiniLM-L6-v2`). The example phrasings in `intent/examples.py` are embedded once, and a message takes the intent of its nearest example by cosine similarity. If the best score is below 0.55, or less than 0.03 above the best score of another intent, the assistant asks the user to rephrase instead of guessing. MiniLM was chosen because it is small (about 80 MB), runs on a CPU without a delay noticeable in the chat, and was trained for sentence similarity.
- **Shared steps.**
  - **Out of scope is never decided by similarity.** A message is refused when it has no Formula 1 word or entity, names another sport, or asks what the graph does not hold, such as weather or salaries.
  - **Follow-ups keep the cached intent.** Examples are "And in 2020?" and "What about Norris?".

### 4.2 Results

The labelled set `eval/intent_set.csv` has 70 questions: 6 per intent and 10 out of scope, each phrased differently from the classifier examples.

| Approach | Accuracy | Correct | Asked to rephrase | Wrong label |
| :--- | ---: | ---: | ---: | ---: |
| Rules, first version (64 questions) | 81.2% | 52 | 2 | 10 |
| Embeddings, first version (64 questions) | 85.9% | 55 | 8 | 1 |
| Rules, after v2 fixes (70 dev questions) | 100.0% | 70 | 0 | 0 |
| Embeddings (70 dev questions) | 87.1% | 61 | 7 | 2 |
| **Rules, deployed (60 held-out questions)** | **96.7%** | **58** | **1** | **1** |
| Embeddings (60 held-out questions) | 85.0% | 51 | 7 | 2 |

![Embedding confusion matrix](intent_confusion_embedding.png)
<div class="caption">Figure 2. Confusion matrix of the embedding classifier on the 70 labelled questions. The last column is "please rephrase" (score below the minimum or margin too small). The rules matrix is the identity and is in <code>eval/results/intent_confusion_rules.png</code>.</div>

**Most embedding errors are refusals to guess, not wrong labels.**

- Driver season stats lose 3 of 6: "What was Alonso's points total for the 2005 season?" is too close to the season leaders' examples.
- Season history loses 2. A question about who swapped teams is close to driver stats.

The threshold sweep below covers the 60 in-domain questions; out of scope is decided by rule.

| Minimum score / margin | Right | Wrong | Rephrase |
| :--- | ---: | ---: | ---: |
| 0.55 / 0.00 | 55 | 4 | 1 |
| **0.55 / 0.03 (deployed)** | 51 | 2 | 7 |
| 0.55 / 0.05 | 46 | 1 | 13 |
| 0.55 / 0.10 | 32 | 0 | 28 |

The minimum score barely matters between 0.40 and 0.60, and the margin sets the trade-off. A margin of 0.03 halves the wrong labels for 6 extra clarification turns. We consider a wrong template worse than a question back, because a wrong template returns a fluent answer to a different question.

### 4.3 Which one is deployed

**Rules are deployed** (`intent/classifier.py: DEPLOYED_METHOD`), for three reasons:

- They are more accurate on this set.
- Every decision can be explained by naming the pattern that fired, which the trace shows.
- A missed phrasing is fixed with one pattern and a test, while the embedding model needs new examples and a new threshold check.

The embedding classifier remains selectable in the settings, so the two can be compared live.

### 4.4 Held-out verification

Because the deployed rules were patched after inspecting their first-run misses on `eval/intent_set.csv` (81.2% → 100.0%), that 100% is an optimistic development-set figure. To measure true unseen generalisation, we built a separate 60-question held-out set (`eval/intent_heldout.csv`: 5 questions per in-scope intent plus 10 out-of-scope questions) and ran `python eval/eval_intent.py --set eval/intent_heldout.csv --tag heldout` once without modifying any rule or example afterwards (`eval/results/*_heldout.*`):

- **Rules scored 96.7% (58/60)**, missing only two items: *"Count Daniel Ricciardo's non-finishes across 2018"* (declined to guess because hyphenated `"non-finishes"` is not in the `retirements` pattern) and *"Who won the 24 Hours of Le Mans in 2023?"* (routed to `race_circuit_facts` because Le Mans hosted the 1967 French Grand Prix and is a valid circuit alias).
- **Embeddings scored 85.0% (51/60)**, asking to rephrase on 7 items and mislabelling 2 (the same Le Mans question and *"Who gained the highest number of positions from the start at Spa in 2022?"*).

The 11.7-point advantage on untouched questions confirms the decision to deploy rules.

## 5. Entity Extraction and the Session Cache

**Entity matching** (`intent/entities.py`). The names come from the graph itself (`state/lookups.json`, regenerated from Neo4j), plus aliases.

| Entity | Accepted forms |
| :--- | :--- |
| Drivers | full name, surname, code |
| Teams | constructor name and compact aliases ("redbull", "mercedes amg", "rb") |
| Circuits | circuit name, city or country ("Monza", "Silverstone", "Interlagos") |
| Races | GP name + year, with renames resolved ("Brazil GP 2022" is the São Paulo GP) |
| Years | seasons and ranges ("between 2014 and 2021", "before 2020", "since 2015") |

**Missing and ambiguous entities.**

- **Missing slot.** If a required slot is missing, the assistant asks for it, for example "Which season?".
- **Ambiguous surname.** If a surname matches several drivers, the candidates are first filtered by the years asked, then by the cached driver. If more than one is left, the assistant asks with one button per candidate and their career years (Figure 6). Examples are "Schumacher" (Michael, Ralf, Mick), "Verstappen" (Max, Jos) and "Hamilton" (Lewis, Duncan).
- **Team names that changed over time.** A team name also follows the years asked: "Lotus 1963–1968" is Team Lotus, not the 2010s Lotus.

**Session cache.** The cache holds the last driver, second driver, team, circuit, race and season, and a follow-up replaces only the slot it names:

- "And in 2020?" replaces the season.
- "What about Norris?" replaces the driver.
- "How many points did he score in 2019?" reuses the driver.

An out-of-scope message leaves the cache untouched. The cache is shown as a strip above the chat, together with the intent and a "waiting for clarification" tag (Figure 6).

## 6. Retrieval

**Templates.** The 16 question-answering templates are deterministic. They return named columns and follow the stored Milestone 2 directions, for example `(Result)-[:BY_DRIVER]->(Driver)`. Each template carries a scope note that is shown to the language model and to the user, for example "points are Grand Prix points; sprint races are not in the graph" or "qualifying data starts in 1994, Q3 in 2006". The schema is unchanged: no label, relationship or property was added, renamed or removed.

**Graph results.** Six templates also return the Neo4j paths, capped at 6 to 8 paths. The chat draws them as a subgraph, with a node table, an edge table and statements such as `(Result)-[:BY_DRIVER]->(Driver)` (Figure 5). Aggregate answers such as a count or an average show only the value.

**Empty results.** These are answered without a model call: "The knowledge graph has no data for that question." The test set has four empty-result items, for example "What was the fastest pit stop at the 2005 Monaco Grand Prix?", since pit stop data start in 2011, and all four are handled this way.

**Question-answering test set** (`eval/qa_set.csv`, 93 items).

- The gold answers are not written by hand. `eval/make_qa_snapshot.py` runs each item's gold template with its gold parameters, and stores the rows and the pipeline's own output in `eval/qa_snapshot.json`.
- The item column `ask` names which columns the answer must contain.
- Pipeline result: all 93 items match. That is 80 answerable items with the gold intent, template, parameters and rows, 9 out of 9 refused, 4 out of 4 empty, and 6 out of 6 ambiguous names resolved through the clarification turn.

## 7. LLM Layer

### 7.1 Prompt

The prompt (`llm/prompts.py`) has the three parts the brief asks for:

- **Persona.** "You are the results desk of a Formula 1 statistics service. You report what a database query returned, to a fan, in clear and friendly English. You are careful: you never add facts from memory."
- **Context.** The question, the detected intent, the entities, the scope note and the rows as a small table.
- **Task.** Six numbered rules:
  1. Quote numbers and names exactly; never calculate, round or describe spans the rows do not state.
  2. Add no fact that is not in the context.
  3. Answer the question asked in the first sentence, without praise or causes.
  4. Say when the data is insufficient, and only for the missing part.
  5. End with one sentence on the scope.
  6. At most 120 words, with no headings.

Few-shot prompting adds four worked examples with invented drivers and numbers, labelled "never reuse them".

### 7.2 Models

All four models get the same prompts and the same rows (Table 2). The chat lets the user choose any two of them and shows both answers side by side, each labelled with the provider model id.

| Model | Family | Size | Provider |
| :--- | :--- | :--- | :--- |
| `openai/gpt-oss-120b` | GPT-OSS | 120B (MoE) | Groq, free tier |
| `openai/gpt-oss-20b` | GPT-OSS | 20B (MoE) | Groq, free tier |
| `qwen/qwen3.8-27b` | Qwen 3 | 27B | Groq, free tier |
| `qwen2.5:3b` | Qwen 2.5 | 3B | Ollama, local |

<div class="caption">Table 2. Compared models: three families, 3B to 120B parameters, hosted and local.</div>

### 7.3 Metrics

`eval/llm_metrics.py` scores every answer deterministically against the gold rows.

- **Correctness and fact recall.** Every value in the item's `ask` columns must appear in the answer. Numbers are matched after normalising "291.0" to "291", "once" to 1, and so on. Names are matched by surname. Correctness is the share of answers with all asked facts.
- **Faithfulness.** The answer must contain no number and no driver or team name that is absent from the context. Years in the question and small counting words count as present.
- **Example leak.** Text copied from a few-shot example.
- **Out-of-scope refusal and empty results.** These are measured on the pipeline, since no model is called (section 6).
- **Explanation fidelity.** Section 8.4.
- **Cost.** Latency, input tokens and output tokens, as returned by the provider.

Every flagged answer was checked by hand. Five of the flags were wrong, and the fixes are listed in section 12.

### 7.4 Results: four models, zero-shot and few-shot

| Model | Style | Correctness | Faithfulness | Latency (s) | Input tokens | Output tokens |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| gpt-oss-120b | zero | 1.000 | 1.000 | 0.95 | 579 | 115 |
| gpt-oss-120b | few | 0.988 | 0.988 | 0.94 | 812 | 115 |
| gpt-oss-20b | zero | 1.000 | 1.000 | 0.73 | 572 | 92 |
| gpt-oss-20b | few | 0.988 | 1.000 | 0.73 | 802 | 122 |
| qwen3.8-27b | zero | 0.988 | 1.000 | 0.88 | 547 | 77 |
| qwen3.8-27b | few | 1.000 | 1.000 | 1.06 | 803 | 75 |
| qwen2.5-3b (local) | zero | 0.938 | 0.962 | 2.73 | 534 | 58 |
| qwen2.5-3b (local) | few | 0.938 | 1.000 | 3.00 | 782 | 68 |

<div class="caption">Table 3. Final prompt, 80 answerable items per row, the same rows for every model, 0 API errors. Groq latency includes network time; the 3B model ran on a laptop CPU/GPU.</div>

![Answer failures per model](llm_quality_after.png)
<div class="caption">Figure 3. Incorrect answers, unfaithful answers and few-shot leaks per model and prompting style (of 80 answers each).</div>

**Zero-shot vs few-shot**

- **Cost.** Few-shot adds about 230–260 input tokens per call (+40–45%).
- **Hosted models.** The examples change almost nothing: both styles are within one answer of each other.
- **The 3B model.** Few-shot fixes faithfulness (0.962 → 1.000), because the examples show it how to say "the data does not give this" instead of rounding 2.24 stops to "2 stops". Its correctness stays at 0.938, because its remaining errors are omissions.
- **Before the improvement**, few-shot hurt the 3B model: it copied a sentence about tyres from an example into an unrelated answer (section 11).
- **Deployed default.** The chat uses few-shot with gpt-oss-120b and qwen3.8-27b. Both prompting styles can be selected in the settings.

![Latency and tokens](llm_cost_after.png)
<div class="caption">Figure 4. Mean latency and mean input and output tokens per model and style.</div>

## 8. Prediction Explainer

### 8.1 Input

The model expects the 21 pre-race features of Milestone 1. They are computed by the notebook's own code: `prediction/export_features.py` runs the notebook's cleaning and feature cells on the Milestone 1 CSVs and exports the table, 24,482 rows from 1950 to 2024.

- **Export check.** The saved model scores PR-AUC 0.7088 and ROC-AUC 0.9393 on the exported test rows, identical to the values saved in Milestone 1.
- **Features the graph lacks.** Driver standings and team points come from these CSVs, with the Milestone 1 leakage rules, and not from new graph data.

**From the chat.** `podium_prediction` messages switch to the prediction view and fill the form (Figure 7).

| Case | What the form is filled with |
| :--- | :--- |
| The driver entered that race | the stored feature row, tagged *from data*; a grid given in the chat replaces the stored one (*from chat*), and front row, pit-lane start and teammate gap follow (*from grid*) |
| The driver did not enter the race | driver and team form recomputed from earlier races with the notebook's definitions (checked on 300 stored rows: 1,672 values, 0 mismatches) |
| Anything else | the training median, shown in gray as a default |

- **Not a win model.** The model scores a podium. "Can Leclerc win…?" therefore gets the note "The model predicts a podium (top three), not a win".
- **Outside a career.** A race outside the driver's career, such as Senna in 2023, is refused with the career years.

**Manual input.** The form has six groups: race, starting position, qualifying, driver form, team form and context.

- **Labels and help.** Each field has a label, a unit, help text and a typical range.
- **Valid range.** The minimum to maximum over all seasons, rounded outward. Training data alone would refuse real 2023–24 races, for example round 24.
- **Typical range.** The training 1st to 99th percentile.
- **Default.** The training median.
- **Q3.** "Reached Q3" defaults to *unknown*, since it is missing in 74% of training rows. The model takes it as missing, as in Milestone 1.
- **Refusals.** A missing or out-of-range value is refused with a message naming the field and its range, and no probability is shown.

### 8.2 Prediction

`prediction/predictor.py` loads `podium_model.joblib` (LightGBM), the Platt calibrator and the explainer setup from `artifacts/`. Nothing is fitted in the app.

- **Class.** Decided on the raw score with the Milestone 1 threshold (score ≥ 0.7473).
- **Probability.** The calibrated probability is the one shown to the user. Its equivalent cut-off is 0.407.
- **Local explanation.** SHAP is computed live with `TreeExplainer` (tree_path_dependent, raw output), the same setup as in Milestone 1.
- **Actual finish.** Shown when the race is in the data (Figure 8).

### 8.3 Explanation

The explanation prompt (`prediction/explain.py`) receives the items in Table 4.

| Context item | Content |
| :--- | :--- |
| Feature values | each feature with its label and unit |
| Strongest contributions | the 3 strongest upward and 3 strongest downward SHAP contributions above 0.05 log-odds, each with a size word (very slightly … strongly) and an approximate effect in percentage points |
| Global importance | the Milestone 1 global importance ranking |
| Zero-weight features | the four features with zero global weight, marked "never a reason" |
| Graph facts | three graph-fact queries restricted to `ra.date < $before_date`: the driver's record at this circuit in earlier races, the team's reliability over its last 20 car starts, and the driver's points so far in the season |

<div class="caption">Table 4. What the explanation prompt receives.</div>

- **Percentage points are computed by the code.** The probability is recomputed with that one contribution removed from the raw log-odds.
- **No causal wording.** The rules tell the model to name features by their exact labels in quotes, to say "the model counts … in favour" rather than "because", and to state no number that is not in the context.
- **Fallback.** If the call fails, a template text built from the same context is shown.

### 8.4 Evaluation on eight cases

`eval/explain_cases.csv` holds 8 cases. Each was explained by all four models.

| # | Driver and race | Probability | Class | Actual |
| ---: | :--- | ---: | :--- | :--- |
| 1 | Leclerc, Monaco 2024 (pole) | 78% | Podium | P1 |
| 2 | Verstappen, Spa 2023 (6th, gearbox penalty) | 52% | Podium | P1 |
| 3 | Hamilton, Spa 2023, grid given as P3 in chat | 58% | Podium | P4 (miss) |
| 4 | Sainz, Suzuka 2022 (crashed on lap 1) | 67% | Podium | not classified (miss) |
| 5 | Hamilton, Monaco 2022 (8th) | 8% | Not podium | P8 |
| 6 | Verstappen, São Paulo 2024 (17th) | 10% | Not podium | P1 (miss) |
| 7 | Pérez, Australia 2023 (pit lane) | 19% | Not podium | P5 |
| 8 | Norris, Jeddah 2024, what-if grid P1 (real P6) | 50% | Podium | P8 (from P6) |

**Fidelity.** Since the prompt asks for exact labels, fidelity is measured without a judge model:

- **Recall** is the share of the top contributions (3 up and 3 down, above 0.05) that the explanation names.
- **Precision** is the share of named features that are top contributions. A feature named only to rule it out ("the model does not consider home race") does not count.

| Model | Fidelity recall | Fidelity precision | Invented numbers | Causal phrases | Zero-weight cited | Words | Latency (s) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| gpt-oss-120b | 1.00 | 1.00 | 0 | 0 | 0 | 98 | 1.35 |
| gpt-oss-20b | 1.00 | 1.00 | 0 | 0 | 0 | 98 | 1.03 |
| qwen3.8-27b | 1.00 | 1.00 | 0 | 0 | 0 | 110 | 1.12 |
| qwen2.5-3b (local) | 0.975 | 0.705 | 0 | 0 | 0 | 151 | 6.10 |

<div class="caption">Table 5. Explanation evaluation, 8 cases per model, 0 failed calls. Full answers in <code>eval/results/explain_answers.md</code>.</div>

**What the models did**

- **The 3B model** recites the global importance list as if it were this race's reasons, so its precision drops to 0.705.
- **The hosted models** keep to the top contributions.

Example from case 5, gpt-oss-120b: *"The model counts 'Team points share, last 5 races' (slightly, about 3 percentage points) and 'Starting grid position' (slightly, about 2 percentage points) … in favour of a podium. It weighs 'Driver podium rate, last 5 races' (very slightly, about 2 percentage points) … against a podium."*

## 9. User Interface

The app (`app/streamlit_app.py`) has two views behind tabs and shares one session.

- **Header.** A Neo4j status pill, a log download and a "new session" button.
- **Settings popover.** Two models, zero- or few-shot, and rules or embeddings.

![Chat answer](ui_chat_answer.png)
<div class="caption">Figure 5a. Chat view: one question answered by two models side by side, each labelled with its model id, latency and tokens; entity cache and intent above the thread.</div>

![Retrieval trace with subgraph](ui_trace_subgraph.png)
<div class="caption">Figure 5b. Retrieval trace for "Compare Sebastian Vettel and Mark Webber at Red Bull": intent, entities, Cypher with parameters, raw rows, and the subgraph (20 nodes, 24 edges) with node and edge tables and relationship statements.</div>

![Clarification](ui_clarification.png)
<div class="caption">Figure 6. An ambiguous surname: the assistant asks which Schumacher, with one button per candidate, and the trace states that no query has run yet. The cache strip still holds the previous drivers and the new season (2004).</div>

![Prediction form](ui_prediction_form.png)
<div class="caption">Figure 7. Prediction view arrived at from the chat: the form is pre-filled from the race data, the chat's grid is tagged, defaults are gray.</div>

![Prediction result](ui_prediction_result.png)
<div class="caption">Figure 8. Probability, class and actual finish; the live SHAP plot beside the language-model explanation, with its fidelity shown under it; the context and the pre-race graph facts (with their Cypher) are in expanders.</div>

**Check scripts.** These run the app headless:

| Script | Checks | Result |
| :--- | ---: | :--- |
| `app/try_app.py` | 24 | all pass |
| `eval/check_ui.py` | 75 | all pass |
| `eval/check_prediction.py` | 72 | all pass |

They cover clarification turns, follow-ups, refusals, the failed-call path, the chat-to-prediction handoff, range refusals and the date restriction of the graph facts.

## 10. Qualitative Sheet

`eval/rating_sheet.py` prints a blind sheet. It covers 4 questions per intent across all 11 intents (44 items, 176 model answers) and the answers of every compared model, shown as letters A–D with the key in a separate file (`eval/results/rating_key_baseline.csv`). Two raters score fluency from 1 to 5 and flag causal language. The script's `--score` option summarises the filled sheet (`eval/results/rating_results_baseline.csv`, `eval/results/rating_agreement_baseline.json`).

| Model | Rater 1 fluency (mean) | Rater 2 fluency (mean) | Combined mean | Agreement (±1) | Causal flags |
| :--- | ---: | ---: | ---: | ---: | ---: |
| gpt-oss-120b | 3.89 | 4.34 | 4.11 | 90.9% | 0 |
| gpt-oss-20b | 3.86 | 4.34 | 4.10 | 86.4% | 0 |
| qwen3.8-27b | 3.82 | 4.27 | 4.05 | 86.4% | 5 |
| qwen2.5-3b (local) | 3.91 | 4.16 | 4.03 | 90.9% | 3 |

<div class="caption">Table 6. Blind qualitative evaluation across 44 items (4 per intent, 176 model answers). Rubric: 5 = natural and precise; 4 = minor awkwardness; 3 = understandable but stiff or repetitive; 2 = hard to follow; 1 = broken. Overall rater agreement across all 176 items: 48.3% exact, 88.6% within ±1 point, and 95.5% on causal-language flags.</div>

## 11. Error Analysis

Failures are grouped by the stage where they arise. The stage of every flagged model answer was assigned automatically and then checked by hand (`stage_manual` in `eval/results/llm_errors_*.csv`). Pipeline errors were found by the test sets and by 40 extra questions written by the team (`eval/questions_1960_2022.csv`).

| Stage | Example | Cause | Status |
| :--- | :--- | :--- | :--- |
| Intent | "Who scored the most points in 2010?" was refused as out of scope | no F1 word; "most points" was not a cue | fixed |
| Intent | "Can Leclerc win the 2024 Monaco GP starting from P5?" went to race facts | "win" matched race results | fixed: "will/could/can … win" and "starting from P5" are prediction cues |
| Intent | "Who won the 2021 Monaco GP starting from pole?" is read as qualifying | "pole" outweighs "won" | open |
| Entity | "Lotus 1963–1968" returned no data | matched the 2010s Lotus | fixed: team names follow the years asked |
| Entity | "Hill" → clarification → "1996" → "Damon" was refused | a bare forename was not matched against the cached surname | fixed |
| Entity | A pending "Which Schumacher?" swallowed the next, unrelated question ("Predict Hamilton…") | any driver in the next message counted as the answer | fixed: only a listed candidate, or a message with no intent of its own, answers it |
| Entity | Senna at the 2023 Monaco GP was predicted (41% from his 1994 form) | no career check | fixed: refused with the career years |
| Query | `head_to_head` returned no rows for drivers who were never teammates | the template required a shared team | fixed: any shared race counts; teammates only when a team is named |
| Query | "career podiums" asked "Which season?" | no career variant | fixed: `driver_career_stats` |
| Query | #90 "Who retired from the 2021 British GP?": every model named only Vettel | the column `reason` ("Retired" vs "Collision") and the scope note implied a collision is not a retirement | fixed: column `retirement_status`; scope note says every listed driver retired |
| Misread | #51 "How many podiums did Senna get in 1988?" → "And in 1991?": gpt-oss-120b answered "7 wins" | answered a figure that was not asked | open (1 of 160 answers for this model) |
| Misread | #48 qwen3.8-27b gave Verstappen's 2022 points when asked for podiums | same | open |
| Misread | #90, 3B model: "No other driver retired from this race" (Verstappen was in the rows) | ignored rows | open (3B only) |
| Hallucination | #59 "Renault scored 397 points … over that two-year period" | computed a span not in the rows | reduced; still 1 answer |
| Hallucination | #31, 3B model: "Hamilton made 2 stops per race" (rows: 2.24) | rounded | fixed by few-shot; remains zero-shot |
| Hallucination | #1, 3B model (first run): "11 podiums … 3 wins and 8 second-place finishes" | subtracted | fixed by rule 1 ("never calculate") |
| Hallucination | 3B model, few-shot (first run): an answer about Hamilton's stops ended with an example's sentence about tyre compounds | copied the worked example | fixed (10 → 0 leaks) |

<div class="caption">Table 7. Failures by stage. Item numbers refer to <code>eval/qa_set.csv</code>.</div>

**Counts in the final run** (640 answers):

- **Pipeline (intent, entity, query): 0.** All 93 items match the gold.
- **Misread rows: 11.** 8 of them are the 3B model.
- **Hallucination: 4.** 3 of them are the 3B model zero-shot. The fourth is gpt-oss-120b's "two-year period".

## 12. Before and After

**Zero-shot vs few-shot.** Both styles were run on the same models and rows in both runs (Table 3 and the baseline files). The weakest metric of the first run was faithfulness. All 10 example leaks and 8 hallucination-stage answers came from the language model and not from retrieval, so the improvement targeted the prompt.

**The change** (prompt version b9cc8821 → 1cfe9579; the baseline prompt is frozen in `llm/prompts_baseline.py`):

- **Rule 1** became "never calculate: do not add, subtract, count, average, round or convert, and do not describe spans or totals the results do not state".
- **Rule 3** now forbids praise and causes.
- **The few-shot examples** are labelled invented and "never reuse them". Two new examples show an insufficient-data answer and an answer with a non-integer average.
- **Number format.** Whole-number floats are tidied in the context ("291.0" → "291"), so the model has no reason to reformat them.

| Metric (640 answers, same 80 items × 4 models × 2 styles) | Before | After |
| :--- | ---: | ---: |
| Few-shot example leaks | 10 | **0** |
| Hallucination-stage answers | 8 | **4** |
| Misread-stage answers | 13 | 11 |
| Mean faithfulness | 0.988 | **0.994** |
| Mean correctness | 0.980 | 0.980 |
| Mean input tokens per call | 574 | 679 |

<div class="caption">Table 8. Before and after. Both runs were rescored with the same, corrected scorer and gold (below).</div>

**Per model**

- qwen3.8-27b went from 5 hallucinations to 0.
- The 3B model went from 9 leaks to 0.
- Correctness did not move, because most remaining errors are omissions by the 3B model, and the prompt does not change what a 3B model reads.

**Evaluation fixes found while checking every flagged answer.** They were applied to both runs before comparing.

- **#89** asked for `did_not_finish;starts`, but the question does not ask for starts.
- **#46**, "Which drivers raced in 2021?", asked for the count instead of the names.
- **The scorer** did not read "retired once" as 1.
- **#90** is the template fix in Table 7. Its two items were re-run for both prompts.

## 13. Improvements

The fixes in Table 7 came from running the system against questions it had not seen. Three examples show the pattern from problem to fix:

1. **Misleading column names change answers.** In #90, four models out of four named only Vettel, although Verstappen was in the rows. The rows were right. The column name `reason`, with "Collision" next to "Retired", made a collision look like something other than a retirement. Renaming the column and rewriting the scope note fixed 7 of the 8 answers, a fix to the template output rather than to the model.
2. **Few-shot examples leak into small models.** The 3B model copied example text about tyres and sprint races into 9 answers. The stricter prompt and invented-only examples removed all of them (section 12).
3. **A clarification turn must not capture the next question.** While "Which Schumacher?" was pending, "Predict Hamilton at Spa 2023" was taken as the answer, because it contained a driver. The rule is now that a message answers a clarification only if it names one of the offered candidates, or carries no intent of its own. A regression test covers it.

Smaller improvements:

- Form limits now round outward, so a real 2020s team-points value is no longer refused.
- The fidelity metric normalises narrow no-break spaces and non-breaking hyphens, which had hidden correct labels.
- The graph-fact labels say "at any circuit", after a model read "last 20 car starts" as "at Spa".
- `grid_gains_in_race` has a tie-break, so its rows are stable between runs.

## 14. Remaining Limitations

- **Phrasing the rules still miss.** On unseen questions (`eval/intent_heldout.csv`, 96.7%), hyphenated `"non-finishes"` declined to guess and `"24 Hours of Le Mans"` matched the 1967 F1 circuit alias. In addition, "Who won … starting from pole" is read as qualifying, the embedding method misses short "could X win" questions, and "How many times did Hamilton retire at Silverstone?" without a year ignores the circuit.
- **Scope of the data.** The graph has no sprint results, so season points differ from the official standings from 2021. Pit stop data starts in 2011 and qualifying in 1994. Duncan Hamilton (1951–53) makes "Hamilton" ambiguous whenever those years are included, including the brief's own Silverstone example, which gets a clarifying question.
- **The local 3B model** is the weakest on every metric. It omits asked figures (correctness 0.938) and recites global importance in explanations (precision 0.705). It is kept in the comparison as the small-model data point, not as a default.
- **Lexical metrics.** Correctness and faithfulness match numbers and names. A wrong statement built only from numbers in the context would pass, which is one reason each flag was also read by hand. Each model was run once, so differences of one answer are within noise.
- **The explanation can only describe the model.** Pre-race features cannot see crashes, penalties or rain (cases 4 and 6). The explanation says what the model relied on, not why the race ended as it did.
- **Free-tier limits.** Groq allows about 7,000 tokens per minute per model, so the evaluation scripts pace their calls and a full four-model run is slow.

## 15. Task Allocation

| Member | Part owned | Main files |
| :--- | :--- | :--- |
| Abdelrahman Mahmoud (58-2414) | Intent classification and entity extraction | `intent/`, `eval/intent_set.csv`, `eval/intent_heldout.csv`, `eval/eval_intent.py` |
| Zeyad Sameh (58-3364) | Graph retrieval, podium prediction and explanation, Q&A test set, error analysis | `retrieval/`, `prediction/`, `eval/qa_set.csv`, `eval/eval_explain.py` |
| Marina Medhat (58-5270) | LLM layer, model comparison, zero- vs few-shot, metrics, before and after | `llm/`, `eval/eval_llm.py`, `eval/llm_metrics.py` |
| Kevin Sherif (58-0484) | Session state and integration, Streamlit application, input validation | `app/`, `intent/classifier.py` (cache), `llm/turn_log.py` |

<div class="caption">Table 9. Team task allocation across the four pipeline parts.</div>
