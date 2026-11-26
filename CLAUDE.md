# Formula-1 project: instructions for Claude Code

We are working on **Milestone 3** (Graph-RAG F1 assistant, due 10 Dec 2026). Before doing anything, read:
1. `docs/ms3_context.md`: full context, progress, rules and next steps
2. `docs/milestone_3.md`: the official brief
3. `docs/ms3_interfaces.md`: the formats each module returns
4. `docs/graph_schema.md`: the live Neo4j schema

Rules:
- Never `git push` without explicit consent. Commit only when asked.
- Never read aloud, print, log or commit `.env` or any key/password.
- Do not change the Milestone 2 graph schema or retrain the Milestone 1 model.
- Cypher only from `retrieval/templates.py`, user values only as `$parameters`.
- Python 3.11; keep `requirements.txt` up to date when adding packages.
- After changing a module, run its check script (`eval/check_predictor.py`, `retrieval/try_templates.py`, ...) and report the result.
- Update `docs/ms3_context.md` (sections 4 and 8) when a step is finished.
