# StockLab AI · Technical field guide

[Installation](README.md) · [Tests](VALIDATION.md) · [Voice](VOICE.md) · [Interview questions](RELEASE.md)

## Demonstrate the retail workflow

A planner can compare last week's demand with an order that penalizes lost sales more than waste. Choose **Policy replay**, select a store, set both unit costs and inspect the daily decisions. The policy uses the previous 30 days at each decision. Demand, shortage, waste and cost assumptions belong to a single simulated product.

For real operator-supplied records, use **Product ledger** in the Python edition. Preview assets/movements.csv in a fresh database. Six rows describe three store and product pairs. Delhi-1 milk closes with 3 units. Its 55 units sold and 5 unmet units imply a 91.67% fill rate. Commit only after reviewing the result. Ask about turnover with **Saved product ledger** selected. This uses all saved product pairs and shows up to ten with low stock first. The store field applies to simulation and document questions.

~~~sh
curl -H 'Content-Type: text/csv' --data-binary @assets/movements.csv http://127.0.0.1:8001/api/movements
curl -H 'Content-Type: application/json' -d '{"question":"Compare stores 2 and 7"}' http://127.0.0.1:8001/api/ask
~~~

Append ?commit=true to the first URL only to write reviewed records. GET /api/movements reads the history summary. POST /api/import remains a temporary simulation-format preview. The two formats have separate templates. A new batch can contain up to 10,000 rows or 2 MB. The local ledger holds up to 50,000 rows and 500 store–product pairs. Values are whole units and prices in paise. Sold plus waste cannot exceed opening plus receipts. A repeated ID with different values fails. The next day must start at the previous close. The transaction rolls back on validation failure. Turnover divides total cost of goods sold by mean daily inventory at cost, using the midpoint of opening and closing inventory each day. Unmet value uses reported lost units times selling price. It is neither measured lost profit nor inferred demand.

## Components and data flow

~~~mermaid
flowchart TD
  UI[Dashboard and planner] --> API[FastAPI validation]
  API --> L[Movement ledger]
  API --> G[LangGraph state]
  G --> D[Forecast and policy tools]
  G --> Q[Retrieve scoped evidence]
  G --> L
  G --> C[Clarification]
  Q --> R[BM25 and cosine fusion]
  R --> S[Rerank and select quotes]
  S --> V[Validate references]
  L --> V
  D --> V
  V --> UI
  C --> UI
~~~

~~~mermaid
erDiagram
  movement {
    text id PK
    text store
    text sku
    text date
    int opening
    int sold
    int lost
  }
  batches {
    int id PK
    text sha
    int rows
    text at_utc
  }
  retail_revisions {
    text name
    text version
    text event
    text changed
  }
  chunks {
    text name PK
    int seq PK
    text version
    int store
    int page
    blob vector
  }
  retail_revisions ||..o{ chunks : "tracks active version"
~~~

The diagram shows selected fields. Revisions are logical links by source ID and digest. Batch checksums record accepted uploads separately. Enforce unique store, SKU and date for one movement per day. Back up inventory.sqlite3 and evidence.sqlite3 under private/ when stopped. A dedicated process can set STOCKLAB_API_KEY and require X-API-Key for protected routes. The UI prompts on first protected request. Reload to clear it. This single-operator service belongs on loopback.

## Document search and testing

Use **Ask StockLab → Manage indexed documents**. Select a store first to scope a trusted document. POST /api/documents?name=returns&ext=txt accepts raw application/octet-stream. Specify store=3 for scoped evidence and replace=true to replace an existing ID. GET /api/documents lists active sources. GET /api/documents/history lists up to 100 recent revision events. POST /api/documents/remove takes the name and exact current version in the query. Removal retains the ID, hash, event, count and timestamp. PDF, DOCX, UTF-8 text and CSV are supported. Scans need text extraction first. Back up source documents separately.

[Evaluation](evidence/retrieval.json) uses 17 author-labelled questions against 21 short text entries. Reciprocal rank at three was 0.912 for lexical search, 0.971 for dense, 0.961 for fusion and 1.000 after query expansion and reranking. Reranking uses the top 12 candidates, combining cosine, scaled reciprocal ranks and query-term coverage. All 17 expected sources and fact strings appeared. All selected quotes matched the retrieved source, page and digest. These are narrow checks. A quote can match exactly while missing the user's intent. Seven routing fixtures matched, including two clarification cases. Six unsupported questions were declined. No live LLM was used for these numbers.

The [chunking experiment](evidence/chunks.json) concatenated those entries into one synthetic report. Full supporting passages appeared among the first three results for 13 fixed-window queries, 16 overlapping, 17 recursive and 17 adjacent-semantic. Paragraph boundaries in this fixture favor recursive splitting. Arbitrary uploads use bounded 95-word windows with 15-word overlap to tolerate PDF line breaks. Run python chunk_study.py to compare the alternatives.

## Interview notes

- **Why this design?** Pandas supports validated daily transforms. FastAPI supplies a narrow typed contract. LangGraph records the decision between clarification, read-only computations and search. Ordinary Python owns the numbers.
- **Why a forest?** A lag-seven baseline and expanding time splits test whether it captures more than seasonality. Final demand MAE was 6.6723 versus 10.7333 units. Stockout ROC AUC was 0.8809. Inspect the confusion matrix before setting an alert threshold.
- **What fails at scale?** Local scans, synchronous embedding and the single SQLite writer cap throughput. Queue ingestion, pool a managed database and measure recall before introducing approximate search. Caching the immutable model saves startup work. Avoid shared caches for private questions.
- **Resume line.** Built a demand and stockout pipeline over 2,160 simulated store-days, verified 360 browser forecasts against Python and benchmarked four retrieval strategies with cited evidence.

## Optional search infrastructure

The default index uses SQLite and a local quantized 384-dimensional MiniLM encoder. For PostgreSQL, install the driver with python -m pip install "psycopg[binary]==3.3.10". Set GENESIS_VECTOR_URL outside the repository to a private database with the vector extension available. With migration privileges run the command below, then switch to a role restricted to the application's data and required tables. Re-index original authorized sources after switching. Existing SQLite rows are not automatically copied.
~~~sh
python semantic_pg.py retail
~~~

A B-tree narrows metadata. Exact cosine ordering in PostgreSQL returns at most 120 candidate excerpts before application ranking. This can exclude a lexical match outside that pool. Benchmark a larger collection before adopting a specialized nearest-neighbor index. SQLite scans the bounded collection directly. Filters serve retrieval scope, not identity isolation.

For optional local selection, set GENESIS_OLLAMA_MODEL to a model already installed on the machine running the service. The adapter uses the [local chat protocol](https://docs.ollama.com/api/chat) on 127.0.0.1 port 11434. It requests JSON, up to 80 output tokens and a 3,072-token context. It accepts only verified sentence IDs and constructs answers from exact excerpts. Up to nine sentences from at most three hits are considered. A timeout or invalid response gets one retry before local extraction. An empty selection abstains. Only use an operator-controlled local model for sensitive text. This adapter was tested with controlled inputs. No live model quality, latency or cost is claimed.

For an eligible single-store simulation question, the same optional model can choose among read-only forecast, inventory, comparison and retrieval tools. Python validates the store and computes all figures. An unsupported model choice falls back to rules. Store comparisons and private ledger writes remain explicit.
