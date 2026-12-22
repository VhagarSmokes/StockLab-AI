# StockLab AI · Release and interview notes

[Desktop](evidence/overview-1440.png) · [Mobile](evidence/overview-375.png) · [Changes](CHANGELOG.md)

[Voice and analytics release checks](VOICE.md)

## Acceptance status

| Area | Outcome | Scope |
| --- | --- | --- |
| Application | Pass | [Desktop and mobile workflows](evidence/web.txt) in Chromium |
| Core tests | Pass | [Regression and validation checks](evidence/back.txt) and isolated Python 3.12 installation |
| Model and data | Partial | Scoped findings and limitations in this guide and the README |
| Browser deployment | Pending | This revision was checked locally. Upload and check the new deployment separately. |
| Containers and CI | Unverified | Configuration included. No local Docker engine or hosted workflow run. |
| Public production | Open | Verify GitHub and Vercel release status separately. The hosted browser demo excludes the local Python services. Identity, hardening and operational monitoring remain outstanding. |

## Operations

The full service is designed for a single trusted operator. The read-only simulation comes from verified local artifacts. Back up private/evidence.sqlite3 with the service stopped and separately retain the original authorized source files. Recover into a clean checkout and compare the version hashes returned by /api/ask. No automatic model promotion occurs. Roll back the entire release including the manifest, estimator weights and feature definitions together.

Watch /api/health, JSON request durations and HTTP failures. Run one document query after startup to exercise the separate encoder. Do not enable external tracing with private data. A public deployment needs separate identities, access checks for document scope, request budgets, persistence and monitored inference capacity. Sales CSV imports are temporary. The separate product ledger persists validated movements. The browser edition excludes imported files and uses keyword ranking. The separate Vapi call is optional. See ENGINEERING.md for multi-SKU data. No live retailer is connected.

For the optional Linux container build, run docker build -t stocklab . and then docker run --rm -p 127.0.0.1:8001:8001 stocklab. Use a private host. Publish only the intended static output. For a rollback redeploy the previous verified static archive or rebuild from an earlier trusted checkout. Preserve any private operator data separately. The static demo has no paid model API dependency. Hosting charges, external data contracts and production compute costs have not been measured.

## Interview preparation

| Level | Question | Answer |
| --- | --- | --- |
| Beginner | Why compare against lag seven? | A weekly baseline tests whether the additional predictors improve on simple repeat demand. |
| Intermediate | What prevents future leakage? | Shift demand within each store before rolling. A test changes future rows and verifies that earlier features stay fixed. |
| Advanced | Why retain two retrieval methods? | Exact identifiers favour lexical hits and paraphrases can favour embeddings. Compare the same labels and disclose that reranking won on this developer fixture. |

**Portfolio wording**

Built a tested retail forecasting pipeline for 2,160 simulated store-days and evaluated local hybrid evidence retrieval with explicit abstention checks.
