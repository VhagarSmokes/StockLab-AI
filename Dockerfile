FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 MPLBACKEND=Agg OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
COPY requirements-api.txt .
RUN python -m pip install --no-cache-dir -r requirements-api.txt
COPY data/processed_sales.csv data/processed_sales.csv
COPY src/train_model.py src/classification.py src/nlp.py src/
COPY stocklab_api.py .
RUN python src/train_model.py && python src/classification.py && printf 'exit\n' | python src/nlp.py
RUN useradd --create-home stocklab
USER stocklab
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"
CMD ["python", "-m", "uvicorn", "stocklab_api:app", "--host", "0.0.0.0", "--port", "8000"]
