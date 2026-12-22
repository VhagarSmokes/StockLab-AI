# Change log

## 2026-12-21 · Expanded manual release

Updated app.py, documents.py, workflow.py and the dashboard. Added ledger.py, operations.py, grounded.py, semantic_pg.py, planner.js and chunk_study.py. The import path now validates a batch twice, at preview and commit. Fixed duplicate API prefixes that blocked the local dashboard. See [engineering notes](ENGINEERING.md) and [journey tests](evidence/journeys.txt). Remote deployment is pending.

## 2026-12-21 · Voice and analytics

Store comparisons, growth and fill-rate charts, a LangGraph comparison route and a perishable-stock backtest. Added the optional Vapi web SDK, typed tools and accessible microphone controls. See [VOICE.md](VOICE.md) for verification and limitations.

## 2026-12-20 · Genesis implementation release

**Objective.** Recover the training pipeline, make dashboard failures visible and turn forecasts into traceable inventory decisions.

- Changed app.py, assets/index.html, dashboard.js and requirements.txt. Added strict request handling, startup integrity checks, a paginated endpoint, request logging, responsive navigation and new planning views.
- Added retail.py, train.py, bundle.py, release.json and verify_bundle.py. Candidate training outputs are isolated from the served artifacts. Fixed readiness for a missing model and rejected booleans or strings as store IDs.
- Added retrieval.py, documents.py, workflow.py and evaluate.py. The graph reads evidence or runs a typed calculation. Added local CPU embeddings, a scoped SQLite index and reproducible ranking metrics.
- Added browser.js and build_browser.py for portable inference. The original ZIP remains the backup for the separate deployment wrapper. That wrapper and its README-only publishing path are excluded from this application release.

The upstream archive was preserved. See the original SHA-256 in evidence/original.sha256 and the release guide for tested and outstanding work.
