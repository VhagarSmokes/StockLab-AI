[Live Dashboard on Vercel](https://stocklab-ai-seven.vercel.app)

# StockLab AI - https://stocklab-ai-seven.vercel.app/

Retail demand forecasting, inventory risk analytics and a local AI business assistant built with simulated daily milk demand. This is an educational capstone developed with AI-assisted coding.

## Highlights

- 2,160 store-day observations across 12 stores, four cities and 180 days.
- SQLite analytics using joins, CTEs and window functions.
- Chronological validation and held-out evaluation of demand and stockout models.
- K-Means store segmentation, PCA visualization and Isolation Forest anomaly detection.
- PyTorch CNN and RNN demand forecasts.
- TF-IDF and logistic regression for illustrative English customer feedback.
- Local Qwen 2.5 3B assistant with Nomic embeddings, cosine similarity retrieval, and five callable business tools using LangChain.
- Nine-page Streamlit dashboard, MLflow experiment tracking and FastAPI endpoints with input validation and request logging.
- Docker image for the prediction API. Streamlit, Ollama and MLflow run separately on the host.

## Architecture

```mermaid
flowchart TD
    A[Simulated store-day data] --> B[SQLite and Pandas]
    B --> C[Feature engineering]
    C --> D[ML and neural models]
    D --> E[Saved models and reports]
    E --> F[Streamlit dashboard]
    E --> G[FastAPI in Docker]
    E --> H[MLflow tracking]
    B --> I[Knowledge documents and tools]
    I --> J[Local Qwen and Nomic]
    J --> F
```

## Results

Original Windows development run, evaluated on synthetic data. Demand MAE is in units per store-day.

| Test metric | Result |
|---|---:|
| Weekly baseline MAE | 10.733 |
| Random Forest MAE | 6.672 |
| MAE reduction | 37.84% |
| Random Forest R² | 0.837 |
| Stockout classifier ROC AUC | 0.8809 |
| Stockout classifier accuracy | 80.0% |
| CNN MAE | 9.1018 |
| RNN MAE | 8.9247 |
| PCA variance retained in two dimensions | 98.13% |
| Potential anomalies in 360 test observations | 8 |

Regression and classification selection used days 120–149. Test metrics use days 150–179. The neural networks use only historical demand, while the random forest also uses planned promotions, weekends and a known synthetic store baseline. The comparison reflects different input information. These results do not demonstrate real-world or production performance.

## Quick start (Windows)

Use a Python environment with compatible packages; development used Python 3.15.2. The local dependency lock can be reproduced from the original environment with `python -m pip freeze > requirements-windows.txt`. CPU PyTorch was installed from its CPU wheel index. The following commands assume the project environment is active.

```powershell
python -m pip install numpy pandas scipy scikit-learn matplotlib seaborn joblib streamlit plotly langchain langchain-core langchain-ollama ollama mlflow fastapi uvicorn
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python src/generate_data.py
python src/database.py
python src/eda.py
python src/train_model.py
python src/classification.py
python src/unsupervised.py
python src/deep_learning.py
"exit" | python src/nlp.py
python src/knowledge_base.py
```

Install Ollama and run these commands in a separate terminal:

```powershell
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
```

Start the web app, experiment dashboard, and optional API in separate terminals:

```powershell
python -m streamlit run stocklab_app.py --server.port 8502
python track_stocklab.py
python -m uvicorn stocklab_api:app --host 127.0.0.1 --port 8000
```

Open the Streamlit app at localhost:8502, MLflow at localhost:5050 and Swagger UI at localhost:8000/docs. MLflow imports existing model reports and artifacts; optionally pass --curves to retrain the neural models and log epoch values.

## Docker API

With Docker Desktop running, build from the repository root. The image trains compatible models in Python 3.12 rather than loading Windows pickle artifacts.

```powershell
docker build -t stocklab-api:1.0 .
docker run -d --name stocklab-api -p 127.0.0.1:8001:8000 stocklab-api:1.0
python verify_api.py
```

The API exposes GET /health, GET /summary, POST /forecast and POST /sentiment. The verification script tests all four and rejects invalid store identifiers. The local service is intended for demonstration, without authentication or public production deployment.

## Limitations and future work

- Synthetic demand assumes observed unmet demand, known store baselines, and daily independent inventory decisions. Real retailer data may be censored by stockouts.
- Promotion and NLP results are educational. Independent real-world validation is needed.
- RAG and tool calling can still make errors. Inspect retrieved documents and computed tool results.
- Model artifact tracking is implemented; production drift monitoring, registry promotion, public deployment, and automated retraining remain future work.
- Power BI exploration involved Power Query and a verified DAX measure; report rendering was postponed.
