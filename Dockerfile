# One image, two roles: ShopSim API (uvicorn) or the Streamlit console. The command is set in docker-compose.yml.
# NOTE: not built or run in development; the tested path is the local venv (see README).
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# Pre-fetch Chroma's default ONNX embedding model (~80 MB) so the first retrieval does not need internet.
RUN python -c "from chromadb.utils import embedding_functions as e; e.DefaultEmbeddingFunction()(['warm up'])"

COPY . .
EXPOSE 8001 8501
# Default: the console. docker-compose overrides this for the shopsim service.
CMD ["python", "-m", "streamlit", "run", "ui/streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
