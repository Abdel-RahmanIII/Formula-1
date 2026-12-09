# How the MS3 System Works (PIT WALL)

> [!NOTE]
> This guide covers the entire **Milestone 3 (MS3)** system on branch `origin/MS3`.
> **Part 1** walks through the whole system in simple, plain order from start to finish (including behind-the-scenes setup and testing). **Part 2** gives the deep technical breakdown of every single stage in that same pipeline order.

---

## Part 1: The Simple Version (Start to Finish)

Imagine the app is a friendly **F1 Pit-Wall Helper** with a giant F1 library, a sticky-note pad, a 21-box race scorecard, and two robot storytellers. Here is what happens from the moment you ask a question—plus how the team built and tests it behind the scenes:

### 1. The Rule Checker, Name Finder & Shape Matcher (`intent/`)
First, your message goes to a careful helper who reads it before doing anything else:
- **Is this even F1?** If you ask about basketball or weather, the helper stops right away and says: *"Sorry, I only know F1 race facts!"* No library search, no robots.
- **Who, where, and when?** It circles the important pieces in your sentence—like the driver (*Hamilton*), the track (*Silverstone*), the team (*Red Bull*), or the years (*before 2020*).
- **No guessing!** If you say *"Schumacher"* or *"Hamilton"*, more than one driver has that last name. Instead of guessing, it asks you: *"Did you mean Michael or Ralf?"*
- **Backup Shape Matcher (Embedding Classifier):** If you flip a switch in Settings, instead of checking keyword rules, the helper hides all names (`"Leclerc in 2022"` → `"Driver in the season"`) and checks which example question has the closest sentence shape. If it isn't sure enough, it asks you to rephrase rather than guessing!

### 2. The Sticky Note (Session Cache & Follow-ups) (`intent/classifier.py`)
The helper keeps a **sticky note** on the side of its desk with the last driver, team, track, year, and question type:
- If your next message is just *"And in 2020?"*, it peeks at the sticky note, keeps *Hamilton* and *Silverstone*, and just swaps the year!
- If you ask an off-topic question (like *"Who won the NBA?"*), it refuses politely **without erasing the sticky note**.

### 3. The Giant F1 Library & 17 Search Cards (`docs/graph_schema.md`, `retrieval/`)
Both doors share one **Giant F1 Library (Neo4j)** that holds 75 seasons of F1 results, drivers, teams, tracks, qualifying, pit stops, and retirement statuses—kept strictly unchanged from Milestone 2 (and without sprint races).
- Instead of letting a robot write messy searches, the helper keeps **17 pre-written search cards** covering **11 question types** so every lookup is fast, safe, and exact.

### 4. Two Doors Depending on What You Asked

#### Door A: You asked a fact question (Chat View)
1. **The Pre-Written Library Card (`retrieval/`):**
   The helper picks a safe, pre-written search card, plugs your driver/track/year into the blanks, and checks the **Giant F1 Library (Neo4j)**.
   - If the shelf is **empty**, it stops and says: *"The library has no data for that."* It never lets a robot make up an answer!
2. **Two Robot Storytellers (`llm/`):**
   If the library gives back real numbers (like *"6 wins, 9 podiums"*), the helper hands **only those exact facts** to **two different robots** at the same time and tells them:
   *"Turn these numbers into a friendly sentence, and do NOT add anything from your imagination!"*
   - If a robot loses Wi-Fi or fails, the screen simply says `"API connection error"` and shows you the raw facts anyway.
3. **Showing It on Screen:**
   You see both robots' answers side-by-side so you can compare them, plus a **"Show trace"** button if you want to peek at the exact library card, numbers, and (for some questions) a connected dot-and-line drawing of the F1 facts.

#### Behind Door B: Preparing the Scorecard Offline (`prediction/export_features.py`, `prediction/feature_spec.py`)
Because the F1 library doesn't store pre-race championship standings or rolling averages, an offline helper ran the old **Milestone 1 notebook** once ahead of time to build a **clean, cheat-free 21-box cheat sheet** (`feature_table.csv.gz`) and a **rulebook of allowed min/max numbers** (`feature_ranges.json`). That way, the app never cheats by peeking at race-day results and never retrains the model.

#### Door B: You asked to predict a podium (Podium Predictor View)
1. **Filling the Scorecard (`prediction/features.py`):**
   If you say *"Predict Norris at the 2024 Miami Grand Prix"*, the helper switches screens and fills out a **21-box pre-race scorecard** using old race info (any box you didn't mention gets a gray default value you can edit).
2. **Pressing "Predict" (`prediction/predictor.py`):**
   The saved **Milestone 1 Prediction Brain** checks the scorecard and says:
   - How likely a podium is (e.g., `62%` → **Podium**).
   - **Which boxes helped** (green bars pushing the score up) and **which boxes hurt** (red bars pushing it down).
3. **Plain-English Explanation (`prediction/explain.py`):**
   It grabs a few extra facts from the F1 library from **before** race day, and asks a robot to explain in simple words what pushed the prediction up or down—making sure it never says *"this caused him to win,"* only *"the model liked this number."*

### 5. Writing It in the Diary (`logs/turns.jsonl`)
Finally, the helper quietly writes down everything that happened—your question, what was on the sticky note, what the library found, and what the robots said—into a diary file so the team can review it later.

### 6. The Test Lab & Final Checklist (`eval/`)
Before demo day, a set of automated test scripts acts like a strict teacher: it grades all 4 robots on exact numbers, checks that nobody made up facts or used `"because"`/`"caused"` language, tests the Streamlit screens automatically, and prints out a blind grading sheet for two human teammates to score.

---

## Part 2: Deep Breakdown — Every Stage in Order

### Stage 1: The Rule Checker & Name Finder (`intent/entities.py`, `intent/rules.py`)

Under the hood (in `origin/MS3`), both the **Name Finder** (`intent/entities.py`) and **Rule Checker** (`intent/rules.py`) work deterministically using **text normalization + compiled regular expressions + priority/weight scoring** (no LLM is used for either step).

#### 1. How the Name Finder Matches (`intent/entities.py`)

##### Step A: Normalize text (`_fold_with_offsets`)
- Lowercases the prompt and strips accents (`"Pérez"` → `"perez"`, `"Räikkönen"` → `"raikkonen"`).
- Keeps an index map back to the original characters so it can still check capitalization later.

##### Step B: Extract years & ranges (`_years`)
Regexes scan for 4-digit years (`1950–20xx`) and range phrasing:
- `"between 2014 and 2021"` / `"2014–2021"` → `[2014, 2021]`
- `"before 2020"` → `[1950, 2019]`
- `"since 2014"` → `[2014, 2024]`
- Two standalone years (`"in 2019 and 2021"`) → `[2019, 2021]`
- Otherwise, a single year becomes `season`.

##### Step C: Longest-first dictionary regex (`EntityExtractor`)
All known names from `state/lookups.json` (pulled from Neo4j) plus hand-written aliases (`CONSTRUCTOR_ALIASES`, `CIRCUIT_ALIASES`, `GP_COUNTRY_ALIASES`) are compiled into **one big regex sorted from longest phrase to shortest**, wrapped in non-alphanumeric boundaries (`(?<![a-z0-9])...(?![a-z0-9])`):
- Because **longest matches first**, `"Red Bull Ring"` matches as a **circuit** before `"Red Bull"` can match as a **constructor**.
- **Driver codes** (`VER`, `HAM`, `LEC`) are matched separately with `\b[A-Z]{3}\b` against `Driver.code` on any unmatched span.
- **Grid positions** (for predictions) are matched with regexes for `"from pole"`, `"from p1"`, `"5th on the grid"`, `"qualified 3rd"`, etc.

##### Step D: Conflict & ambiguity rules
When a matched phrase could mean more than one thing:
1. **Entity type priority:** `0: race` > `1: circuit` > `2: constructor` > `3: full driver name` > `4: surname` > `5: country` (a country like `"Brazil"` only becomes a race if a year was also mentioned and no circuit was named).
2. **Team vs. Surname (`_prefer_driver`):** Names like `"McLaren"`, `"Williams"`, or `"Prost"` default to the **team**, unless the asked years only fit the driver or comparison words (`"Senna vs Prost"`) pair it with another driver.
3. **Common-word surnames (`COMMON_WORD_SURNAMES`):** Surnames like `"driver"`, `"speed"`, `"force"`, `"hill"`, `"power"` are ignored if lowercase in the original prompt.
4. **Year-aware teams (`constructor_for_years`):** `"Lotus"` in 1963–1968 resolves to `Team Lotus`, whereas in 2010–2011 it resolves to `Lotus`.
5. **Ambiguous driver surnames:** If a surname matches multiple drivers (`"Schumacher"`, `"Hamilton"`), it filters by drivers active in the asked years, then by the cached driver in `cache`. If more than one still remains, it triggers a `"Did you mean ...?"` clarification instead of guessing.

#### 2. How the Rule Checker Matches (`intent/rules.py`)

##### Step A: Out-of-Scope Gate (`out_of_scope_reason`)
Before scoring any intent, three rules run in order (shared by both the rule-based and embedding classifiers):
1. **`OTHER_SPORTS` regex:** Rejects non-F1 sports (`nba`, `nfl`, `fifa`, `motogp`, `nascar`, etc.) even if words like `"season"` or `"champion"` appear.
2. **`OUT_OF_SCOPE_TOPICS` regex:** Rejects F1 topics not stored in Neo4j (`tyres`, `weather`, `salaries`, `drs`, `penalties`, `safety cars`, `sprints`, `lap times`, `telemetry`, etc.).
3. **No F1 signal:** If not answering a clarification question, and there are no extracted F1 entities, no `F1_WORDS` (`f1`, `grand prix`, `podium`, `grid`, `most points`, etc.), and (mid-conversation) no `SPORT_WORDS` (`win`, `points`, `dnf`), it rejects it as `"not about Formula 1"`.

##### Step B: Weighted Intent Pattern Scoring (`score_intents` & `classify_rules`)
1. **Regex weights:** Each of the 10 active intents has a list of `(regex, weight)` rules in `INTENT_PATTERNS`. The checker sums the weights of every matching pattern per intent:
   - Strong cues carry high weight: `predict\w*` / `chances` (`+5.0` for `podium_prediction`), `retire[ds]?` / `dnf` (`+3.5` for `retirements`), `reliab\w*` (`+3.0` for `constructor_performance`), `pit[- ]?stops?` (`+3.0` for `pit_stops`), `pole` / `places gained` (`+3.0` for `qualifying_grid`).
   - General words carry smaller weights: `points` / `wins` / `podiums` (`+1.0`), `how many` (`+0.5`).
2. **Entity bonuses & penalties:** Raw text scores are adjusted using the Name Finder's output:
   - **2 drivers** → `+2.0` to `head_to_head` (otherwise `head_to_head` is zeroed out unless strong words like `"vs"` or `"teammate"` matched).
   - **Driver + circuit (no GP)** → `+2.5` to `driver_circuit_record` (otherwise zeroed out).
   - **Team + retirement words (no driver/race)** → transfers the `retirements` score into `constructor_performance` (reliability).
   - **Missing expected entities** → multiplies `driver_season_stats`, `race_circuit_facts`, or `retirements` by `0.3`–`0.5`.
3. **Decision:** The highest-scoring intent with score `> 0` wins. If all intents score `0`, `classify_rules()` returns `None` (so `intent/classifier.py` checks if it's a follow-up to the cached intent, or asks the user to rephrase).
4. **Template Variant Hints (`variant_hint`):** Secondary regexes pick specific Cypher sub-templates when two variants share the same parameters (e.g., `"career"` → `driver_career_stats`, `"which drivers"` → `season_drivers`, `"changed team"` → `team_changes`).

---

### Stage 1B: The Embedding Classifier Alternative (`intent/embedding.py`)

In MS3 (`origin/MS3`), **there is no LLM intent classifier implemented**—the project implements **Rule-based** + **Embedding similarity** (`intent/embedding.py`), because the Milestone 3 brief (Section 1.a) requires rule-based classification plus **one** neural approach (either embedding similarity *or* an LLM intent classifier).

#### 1. How the Embedding Classifier Works (`intent/embedding.py`)
1. **Entity Masking (`mask()`):** Before embedding, extracted entities are replaced with placeholders (`driver`/`surname` → `"Driver"`, `constructor` → `"the team"`, `circuit` → `"the circuit"`, `race` → `"the Grand Prix"`, `year` → `"the season"`).
   - Example: `"How many podiums did Leclerc get in 2022?"` → `"How many podiums did Driver get in the season?"`
   - This makes the model compare **question structure** rather than specific driver or track names.
2. **Sentence Embedding:** Uses `sentence-transformers/all-MiniLM-L6-v2` (384-dim, ~90 MB, CPU-friendly). Example phrasings from `intent/examples.py` are embedded once and cached in `state/intent_examples_<hash>.npy`.
3. **Cosine Similarity + Abstention Guards (`classify_embedding()`):**
   - Scores each intent by its highest cosine similarity to any example of that intent.
   - If `best_score < MIN_SCORE` (`0.55`) **or** `(best_score - second_score) < MARGIN` (`0.03`), it refuses to guess and returns `None` (triggering follow-up inheritance or `"Could you rephrase?"`).
   - **Out-of-scope** is never decided by embedding similarity—it is always handled first by `intent/rules.py: out_of_scope_reason()`.

#### 2. Rules vs. Embedding Results (`eval/results/intent_summary.json`)
On the 70-question evaluation set across all 11 intents:
- **Rule-based (`DEPLOYED_METHOD = "rules"`):** **100.0%** (`70/70`, 0 declined) — *note: tuned on `eval/intent_set.csv`, so a fresh held-out set is still needed for an unbiased score.*
- **Embedding (`all-MiniLM-L6-v2`):** **87.14%** (`61/70`, **7** declined to rephrase, only **2** wrong labels).
  - Weakest on `driver_season_stats` (`0.50`) and `season_history` (`0.667`), where short questions about points/wins sit closer than the `0.03` margin.
  - `eval/sweep_embedding.py` (`eval/results/embedding_sweep.csv`, on the 54 graph/prediction items) shows `(0.55, 0.03)` gives `46` right / `1` wrong / `7` declined (`85.2%`), while `(0.50, 0.02)` reaches `49` right / `1` wrong / `4` declined (`90.7%`).
- You can toggle between `rules` and `embedding` live in the Streamlit **Settings** popover (`app/chat_view.py`).

#### 3. Why Embedding Was Chosen Over an LLM Intent Classifier
| Dimension | Embedding (`all-MiniLM-L6-v2`) — **Used** | LLM Intent Classifier — **Not Used** |
| :--- | :--- | :--- |
| **API & Quota** | Runs locally on CPU, offline, zero tokens | Extra LLM call per turn; hits Groq's 8k tok/min free-tier limit on top of the 2 side-by-side answer LLMs |
| **Latency** | Milliseconds (cached `.npy` matrix) | Adds ~0.5–2.5s network/inference latency before Neo4j retrieval even starts |
| **Abstention Control** | Explicit numeric `MIN_SCORE` & `MARGIN` thresholds | Must prompt for exact label + handle invalid/verbose outputs |
| **Zero-shot Generalization** | Limited by similarity to `intent/examples.py` (7 declined in eval) | Better on unusual/long paraphrases without adding examples |

---

### Stage 2: Follow-up Handling & Session Entity Cache (`intent/classifier.py`)

`classify()` and `update_cache()` maintain conversational state across turns using a session dictionary `cache` holding the 8 entity slots (`driver`, `driver_b`, `constructor`, `circuit`, `race`, `season`, `year_range`, `grid`) plus `intent`, `template`, `_pending`, and `_asked`:

1. **Resolving clarification replies & bare forenames:**
   - If `_pending` has candidates from the previous turn's ambiguity question, `resolve_pending()` checks whether the reply matches a candidate's forename, full name, active years, or ordinal (`"first"`, `"second"`).
   - If the user replies with a bare forename right after an answer (e.g., `"Damon"` after `"Hill"`), `extractor.same_surname()` swaps to that matching driver.
2. **When a turn counts as a follow-up (`is_follow_up`):**
   - If `cached_intent` exists, `classify()` keeps it when:
     - the user just answered a pending clarification, **or**
     - at least one extracted slot fits a parameter of `cached_intent` (`_fits_intent()`) **and** either the classifier returned `None` (without naming any slot foreign to that intent via `_foreign_slots()`), a short `FOLLOW_UP_CUE` (`"and"`, `"what about"`, `"same for"`) was used with ≤2 content words, or there are no content words left (e.g., `"2021?"`).
   - Special edge case: if `cached_template == "driver_career_stats"` and the follow-up gives a `season` (`"And in 2020?"`), `cached_template` resets so the query switches to `driver_season_stats` for that season.
3. **Merging slots (`merge_entities`) & cache rules (`update_cache`):**
   - Any slot present in the new message replaces the cached slot; unmentioned slots are kept.
   - **Shared time slot:** `season`, `year_range`, and `race.year` overwrite each other so old time filters never linger. Giving a bare year after a race question updates `race["year"]`.
   - **Circuit vs. Race:** Naming a new `circuit` clears a cached `race`, and naming a new `race` clears a cached `circuit`, preventing contradictions.
   - **New driver pair:** Naming both `driver` and `driver_b` without a constructor clears any cached `constructor` filter.
   - **Out-of-scope preservation:** `update_cache()` returns `dict(cache)` unchanged on `out_of_scope` turns so off-topic questions never wipe the user's F1 context.

---

### Stage 3: The Knowledge Graph Schema & Intent Catalog (`docs/graph_schema.md`, `retrieval/templates.py`)

#### 1. Milestone 2 Neo4j Schema (Read-Only, Unchanged)
All graph queries run against the live Neo4j Aura instance (`ms2`) without renaming, adding, or removing any Milestone 2 labels or relationships:
- **9 Node Labels:** `Circuit` (77), `Constructor` (212), `Driver` (861), `PitStop` (11,371), `Qualifying` (10,494), `Race` (1,125), `Result` (26,759), `Season` (75), `Status` (139).
- **11 Stored Relationship Patterns:**
  - `(Race)-[:AT_CIRCUIT]->(Circuit)`, `(Race)-[:IN_SEASON]->(Season)`
  - `(Result|Qualifying|PitStop)-[:BY_DRIVER]->(Driver)`
  - `(Result|Qualifying)-[:FOR_CONSTRUCTOR]->(Constructor)`
  - `(Result|Qualifying|PitStop)-[:FOR_RACE]->(Race)`
  - `(Result)-[:HAS_STATUS]->(Status)`
- **Data scope:** Covers Grand Prix races from **1950 to 2024**. Sprint results are **not** in the graph (explicitly stated in scope notes, since official season points from 2021 onward include sprints).

#### 2. Complete Catalog: 11 Intents & 17 Cypher Variants
| Intent | Required / Optional Entities | Cypher Variants & Behavior |
| :--- | :--- | :--- |
| `driver_season_stats` | `driver` + `season` (or career cue) | `driver_season_stats`, `driver_career_stats` (`hint_only`, optional `start_year`/`end_year`) |
| `driver_circuit_record` | `driver` + `circuit` (+ optional years) | `driver_circuit_record` (**subgraph**: up to 8 best-finish paths) |
| `constructor_performance` | `constructor` + `start_year`..`end_year` | `constructor_performance` (entries, points, wins, podiums, finish rate) |
| `head_to_head` | `driver_a` + `driver_b` (+ `constructor`, years) | `head_to_head` (**subgraph**: up to 6 latest shared race paths; counts any shared race, or teammates if team given) |
| `race_circuit_facts` | `race` (`gp` + `year`) OR `circuit` | `race_podium` (**subgraph**), `circuit_facts` |
| `qualifying_grid` | `race` OR `driver` | `grid_gains_in_race` (**subgraph**, tie-broken by `finish ASC`), `driver_qualifying_record` |
| `pit_stops` | `race` OR (`driver` + `year`) | `fastest_pit_stops` (**subgraph**), `stops_per_driver` |
| `season_history` | `season` OR `year_range` | `season_points_leaders`, `season_drivers` (`hint_only`), `team_changes` |
| `retirements` | `race` OR `driver` (+ optional `season`) | `race_retirements`, `driver_finish_record` (joins `Result` → `Status`) |
| `podium_prediction` | `driver` + optional `race`/`grid`/`constructor` | No Q&A Cypher; routes to Predictor View (`PREDICTION_FACTS` run on Predict) |
| `out_of_scope` | None (rule guard) | Fixed refusal, no Cypher, no retrieval trace, session cache preserved |

---

### Stage 4: Door A — Fact Question (Chat View)

Here is how **Door A (Grounded Q&A in Chat View)** works step by step on `origin/MS3`, from the moment you hit Enter to the final side-by-side cards and retrieval trace.

#### 1. Chat Turn & Preprocessing (`app/chat_view.py` → `intent/classifier.py`)
1. `conversation()` captures the message from `st.chat_input` (or a quick-prompt / candidate button) and calls `run_turn(question)`.
2. `classify(question, ss.cache, method=ss.method)` and `update_cache()` extract entities, merge any follow-up slots with the session cache, and pick an intent + template variant.
3. **Early exits before touching Neo4j:**
   - **Out-of-scope (`kind="refused"`):** Returns the fixed refusal text (`llm/answer.py: refusal()`), leaves the session cache unchanged, runs **no Cypher**, and shows no trace.
   - **Needs clarification (`kind="clarify"`):** If a surname is ambiguous (`"Hamilton"`) or a required slot is missing (`"Which season?"`), it pauses and asks the user (rendering clickable candidate buttons when applicable).

#### 2. Parameterized Neo4j Retrieval (`retrieval/graph.py` & `retrieval/templates.py`)
Once an in-domain graph intent has all required parameters, `run_turn()` calls:
```python
run_template(intent, classification["params"], classification["template"])
```
1. **Selects the fixed Cypher query (`pick_variant`):** Picks the named template variant (out of 17 across 9 graph intents) and binds only its declared `required`, `one_of`, and `optional` `$parameters` (`session.run(variant["cypher"], query_params)`). User text is never concatenated into Cypher.
2. **Extracts subgraphs (`_collect_graph`):** For the 5 graph-enabled variants (`driver_circuit_record`, `head_to_head`, `race_podium`, `grid_gains_in_race`, `fastest_pit_stops`), the Cypher query returns a `_paths` column. `run_template()` **pops `_paths`** out of the rows (so the LLM doesn't receive raw graph objects) and converts it into deduplicated `nodes` and `edges`.
3. **Handles errors & empty results:**
   - If Neo4j is unreachable/paused → `kind="graph_error"` (`"graph unavailable"`).
   - If `rows == []` → `kind="no_data"` with `"The knowledge graph has no data for that question."` **The LLM is not called**, preventing it from inventing answers from memory.

#### 3. Prompt Building (`llm/prompts.py: build_messages`)
When `rows` is non-empty, `build_messages()` formats the same prompt for both models:
- **System (`PERSONA`):** Instructs the model to act as an F1 results desk reporting only database outputs.
- **Optional `FEW_SHOT` block** (toggled in Settings): Two worked examples using **invented** names/years (`"Alex Rivers"`, `"3001"`, `"Lunar Grand Prix"`) so any example leak is immediately detectable.
- **`CONTEXT`:** The user's question, detected intent + template name, readable merged entities (including carried-over cache slots), `_tidy(rows)` (converting `198.0` → `198`), and `scope_note()` (what the graph covers/excludes, plus a warning if `LIMIT` truncated the rows).
- **`TASK`:** Strict rules—quote numbers/names verbatim, never calculate or invent facts, state when rows only partially answer the question, end with the scope sentence, and stay under 120 words.

#### 4. Parallel Dual-Model Generation & Fallback (`llm/answer.py` & `llm/client.py`)
1. `answer_many()` uses a `ThreadPoolExecutor` to call **`model_a` and `model_b` in parallel** with the exact same prompt (`temperature = 0.0`, `max_tokens = 1500`) via OpenAI-compatible `/chat/completions` (`Groq` or local `Ollama`).
2. `call_llm()` retries once on HTTP 429 rate limits (up to `30s`), strips any `<think>...</think>` blocks, and records latency + prompt/completion token counts.
3. **API Failure Fallback:** If `call_llm()` raises `LLMError` (missing key, offline, timeout, rate limit), `answer()` keeps the internal reason in `debug` (only `"API connection error"` is shown in the UI) and sets `answer = read_rows(retrieval)`—a deterministic bullet-point reading of the returned rows + scope.

#### 5. Rendering & Logging (`app/chat_view.py`, `app/subgraph.py`, `llm/turn_log.py`)
1. **Logging:** `log_turn()` writes one JSON line per model answer to `logs/turns.jsonl`.
2. **Entity Cache Strip:** Updates the top context bar (`DRV`, `DRV B`, `TEAM`, `CIR`, `RACE`, `SEA`/`YRS`, `INTENT`, plus active models/style).
3. **Side-by-Side Answer Cards:** Renders `MODEL A` and `MODEL B` columns labeled with provider model IDs (e.g. `openai/gpt-oss-120b (groq)`), latency, and token counts.
4. **Retrieval Trace Panel (`trace_panel()`):** Clicking **"Show trace"** displays:
   - Intent, confidence, follow-up flag, and message vs. cached entities.
   - The exact parameterized Cypher query and bound `$parameters`.
   - The raw result table (`st.dataframe`), scope note, and expandable LLM prompt.
   - If `is_graph` is true, `subgraph.show()` embeds an interactive **`pyvis` network graph**, relationship summary statements (e.g. `(Result)-[:BY_DRIVER]->(Driver) × 8`), and `Nodes` / `Edges` tables.

---

### Stage 5: Offline Feature Export & Form Spec (`prediction/export_features.py`, `prediction/feature_spec.py`)

Because Neo4j does not store pre-race standings or rolling statistics (and extending the Milestone 2 schema is forbidden), MS3 computes pre-race features strictly from Milestone 1 CSVs (`archive/`):

1. **Notebook Execution & Verification (`prediction/export_features.py`):**
   - Executes the cleaning (`Steps 1–2`) and Task 12 feature cells directly from [formula-1.ipynb](file:///d:/GUC/Semester%209/ACL/Project/Formula%201/formula-1.ipynb) (preserving `shift(1)` temporal leakage control).
   - Writes `artifacts/feature_table.csv.gz` (`24,482` rows across `1950–2024`, containing the 21 model features, `positionOrder`, `finish_position`, `points`, `driver_name`, `constructor_name`, and `circuitId`).
   - Writes `artifacts/feature_ranges.json` with all-season `min`/`max` (for validation) and training-season (`<= 2019`, `22,355` rows) `median` (defaults) and `p01`/`p99` (typical range hints).
   - Self-checks by scoring the saved LightGBM model on test rows (`>= 2022`) and asserting exact match to [model_meta.json](file:///d:/GUC/Semester%209/ACL/Project/Formula%201/artifacts/model_meta.json) (**PR-AUC `0.7088`**, **ROC-AUC `0.9393`**).
2. **Input Form Specification (`prediction/feature_spec.py`):**
   - Defines `FEATURE_SPEC` for all 21 features grouped into 6 UI sections: `Grid`, `Qualifying`, `Driver form`, `Team form`, `Championship before the race`, and `Race context`.
   - Sets `q3_reached` default to `None` (`"unknown"`, since it is missing in `74%` of training rows).
   - `derive()` computes `front_row` (`grid in (1, 2)`) and `missing_quali_flag` automatically so users cannot enter contradictory values.
   - `validate()` enforces required fields (`optional=False`), integer/boolean checks, and data-derived min–max bounds—converting empty `optional=True` fields to `math.nan` rather than imputing them.

---

### Stage 6: Door B — Podium Predictor View

Here is how **Door B (Podium Predictor View)** works step by step on `origin/MS3`, from chat routing or manual entry to the final probability, SHAP chart, and grounded LLM explanation.

#### 1. Two Ways Into the Predictor (`app/chat_view.py` & `app/prediction_view.py`)
1. **From Chat (`podium_prediction` intent):**
   - A prompt like *"Predict Norris at the 2024 Miami Grand Prix starting P3"* extracts `{driver_id, race_id, grid, constructor_id}`, stores it in `st.session_state.prefill_request`, bumps `prefill_version` (so Streamlit refreshes all form inputs), and switches `st.session_state.view` to `"Predictor"`.
2. **Directly in the Predictor View:**
   - The user can click **"Start from a race in the data"** (`_picker()` selects Season → Race → Driver from `artifacts/feature_table.csv.gz` and clicks **Load**) or type all values manually.

#### 2. Pre-Race Feature Prefill (`prediction/features.py: prefill`)
`prefill()` builds the 21 Milestone 1 features from `artifacts/feature_table.csv.gz` (exported directly from [formula-1.ipynb](file:///d:/GUC/Semester%209/ACL/Project/Formula%201/formula-1.ipynb) with identical `shift(1)` leakage rules), covering three cases:
- **Case 1 — Driver entered that race:** Loads that exact historical 21-feature row and actual finish (`actual`).
- **Case 2 — Known race, driver did not enter:** Takes the race's `round` and `field_size + 1`, and recomputes `_driver_form()` and `_constructor_form()` using only rows strictly before `race["date"]`; qualifying/standings stay unset.
- **Case 3 — No race named:** Loads the driver's and team's form after their latest race in the data.
- **Chat `grid` override (`with_grid`):** If the chat message gave a starting slot (or `grid = 0` for pit-lane start, placed 1 slot behind the last grid car per DEC-010), it updates `grid` (tagged `from chat`) plus `pit_start`, `front_row`, and `teammate_grid_diff` (tagged `from grid`). Any unfilled features fall back to **training-median defaults shown in gray** (`prediction/feature_spec.py`).

#### 3. Input Validation & Derived Fields (`app/prediction_view.py`)
The form displays **19 editable inputs** across 6 groups (`Grid`, `Qualifying`, `Driver form`, `Team form`, `Championship before the race`, `Race context`), while `front_row` and `missing_quali_flag` are derived automatically. When the user clicks **Predict**:
1. `_follow_grid()` keeps `teammate_grid_diff` consistent if the user edited `grid` without touching the gap field.
2. `derive()` computes `front_row` and `missing_quali_flag`.
3. `validate()` checks every value against the data-derived min–max bounds in `artifacts/feature_ranges.json`. **If any required field is missing or out of range, no prediction or probability is returned** and an error list is shown.

#### 4. Milestone 1 Model + Live SHAP (`prediction/predictor.py`)
Once validated, `PodiumPredictor().predict(row)` runs **without retraining**:
1. **No imputation:** Missing optional features (e.g., `quali_position`, `gap_to_pole`, `q3_reached`) stay `NaN`, and LightGBM ([podium_model.joblib](file:///d:/GUC/Semester%209/ACL/Project/Formula%201/artifacts/podium_model.joblib)) routes them down its learned missing-value branches.
2. **Two separate thresholds:**
   - **Class label** (`Podium` / `Not podium`) is decided on the **raw model score**: `score >= 0.7473`.
   - **Displayed probability** is mapped via the saved Platt calibrator ([calibrator.joblib](file:///d:/GUC/Semester%209/ACL/Project/Formula%201/artifacts/calibrator.joblib)), whose equivalent cut-off is `0.4069`.
3. **Live local SHAP (`TreeExplainer`):** Computes per-feature SHAP contributions in raw log-odds (`tree_path_dependent`, base value `-1.0920`) and extracts the top 3 positive (`top_positive`) and top 3 negative (`top_negative`) pushes.

#### 5. Pre-Race Graph Facts & Grounded Explanation (`prediction/explain.py`)
1. **Pre-race Neo4j facts (`run_prediction_facts`):** If a driver and race are known, runs up to 3 Cypher queries (`PREDICTION_FACTS` in `retrieval/templates.py`), all strictly filtered by `ra.date < $before_date` (so no race-day or future data leaks in). If Neo4j is paused, the explanation proceeds without graph facts.
2. **Explanation context (`build_context`):** Packs:
   - Predicted probability & class, plus all 21 feature values under their exact UI labels.
   - **Top 3 positive & top 3 negative SHAP contributions** (with `|SHAP| >= 0.05`), each paired with a qualitative size word (`strongly` / `moderately` / `slightly` / `very slightly`) and an **"about N percentage points"** effect computed in Python (`contribution_effects()` removes one SHAP term at a time from the raw log-odds and passes it through the Platt calibrator—the LLM never does math).
   - **Milestone 1 global importance** ([shap_global_importance.csv](file:///d:/GUC/Semester%209/ACL/Project/Formula%201/artifacts/shap_global_importance.csv)) and the **4 zero-weight features** (`is_home_race`, `circuit_historical_podium_rate`, `pit_start`, `missing_quali_flag`), which the prompt forbids citing as reasons.
   - The pre-race Neo4j facts (marked as background only, not model inputs).
3. **Non-causal prompt & fallback (`explain()`):** Prompts the selected LLM (≤170 words, plain fan-friendly language, no ML jargon like "SHAP" or "log-odds", and strictly **non-causal** phrasing like *"the model counts this in favour"* rather than *"caused"*). On API failure, it shows `"API connection error"` and falls back to `fallback_text()` listing the top positive/negative features directly.

#### 6. Results Display & Live Fidelity Check (`app/prediction_view.py: _results`)
- **Top Metrics:** Podium probability (`%`), Predicted class, and Actual finish (when the race is in the historical dataset).
- **Left Column:** Horizontal SHAP bar chart (`plot_contributions()` — green bars toward podium, red bars away) with an explicit non-causality caption.
- **Right Column:** Model selector + LLM explanation + live automated checks (`score_explanation()`) reporting `fidelity_recall`, `fidelity_precision`, any unsupported numbers, and any accidentally used causal words, plus expanders showing the exact LLM prompt context and the executed pre-race Cypher queries.

---

### Stage 7: Evaluation Suite, Benchmarks & Remaining Work (`eval/`)

#### 1. Smoke, UI & Preflight Checks
- `eval/check_predictor.py` — smoke-tests Milestone 1 artifacts (`podium_model.joblib`, `calibrator.joblib`, SHAP).
- `retrieval/try_templates.py` — runs 21 live Neo4j checks across all 17 template variants, empty results, and missing slots.
- `intent/try_intent.py` & `llm/try_llm.py` — standalone sanity tests for intent/entities and LLM calls.
- `app/try_app.py` (24 `AppTest` checks) & `eval/check_ui.py` (full UI walkthrough across chat, subgraphs, and prediction view).
- `eval/preflight.py` — 20-second demo-day check for Python 3.11, packages, `.env` keys, artifacts, Neo4j Aura status, all 4 models, and Streamlit server health.

#### 2. Quantitative & Qualitative Evaluation Harnesses
- **Intent Evaluation (`eval/eval_intent.py`, `eval/sweep_embedding.py`):** Evaluates Rules (`100%`) vs. MiniLM Embedding (`87.14%`) on `eval/intent_set.csv` (70 items) and plots confusion matrices to `eval/results/`.
- **Q&A Pipeline & LLM Benchmark (`eval/make_qa_snapshot.py`, `eval/eval_llm.py`, `eval/llm_metrics.py`, `eval/ask_bot.py`):**
  - Freezes gold Neo4j rows for `eval/qa_set.csv` (48 multi-turn/ambiguous/empty/OOS items) into `eval/qa_snapshot.json`.
  - Runs all 4 models × zero-shot/few-shot (pacing Groq calls at `7,000` tokens/min/model under the `8,000` free-tier cap).
  - **Deterministic metrics (no LLM judge):** `correctness` (all `ask` numbers/names present), `fact_recall`, `faithfulness` (no ungrounded numbers or names from `lookups.json`), `example_leaks` (reused fictional names/topics from `FEW_SHOT`), latency, tokens, and stage error labels.
  - **Baseline results (`eval/results/llm_summary_baseline.json`):** `93/93` retrieval match gold, `9/9` OOS refused, `4/4` empty handled, `6/6` ambiguous resolved, `0` API errors. Model correctness ranged **0.900–0.988** and faithfulness **0.950–1.000** (`gpt-oss-120b` few-shot: `0.988` correctness, `1.000` faithfulness, `0.83s` latency).
- **Blind Human Rating (`eval/rating_sheet.py`):** Anonymizes the 4 models as `A–D` into `eval/results/rating_sheet_baseline.csv` for two independent raters to score fluency (`1–5`) and causal flags (`Y/N`).
- **Prediction Explanation Eval (`eval/eval_explain.py`):** Runs 8 cases in `eval/explain_cases.csv` (predicted podiums, non-podiums, misses, pit-lane start, what-if grid) across all models and scores `fidelity_recall`, `fidelity_precision`, `zero_weight_cited`, `unsupported_numbers`, and `causal_words`.

#### 3. What Remains Before Submission
1. **Clean `--tag after` LLM run:** Re-run `eval/eval_llm.py --tag after` with Groq connectivity (the last committed run hit `70–71` `ConnectError`s on the 3 Groq models).
2. **Run & commit `eval/eval_explain.py`:** Generate and commit `explain_results.csv`, `explain_summary.csv`, and `explain_answers.md`.
3. **Complete blind human ratings:** Fill `rater1_*` / `rater2_*` in `rating_sheet_baseline.csv` (+ 4 `podium_prediction` items) and run `--score`.
4. **Write a held-out intent test set:** Measure unbiased rules vs. embedding accuracy on unseen questions, and confirm ≥6 new intents vs. Milestone 2's 5 verification queries.
5. **Update `README.md` & write the Milestone 3 report PDF:** Currently `README.md` is still Milestone 1's; the final report needs the architecture diagram, intent/LLM comparisons, zero- vs. few-shot, before/after note, error analysis, and remaining limitations.
6. **Final branch & submission:** Run `preflight.py` + `check_ui.py` cleanly, rename `MS3` → `Milestone3`, keep the repo private until the first 5 minutes of the evaluation, and submit via the form.
