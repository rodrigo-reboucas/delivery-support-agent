FROM python:3.11-slim

WORKDIR /app

# Instala dependências primeiro (aproveita cache de camadas do Docker)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Cria o índice vetorial durante o build
RUN python -m app.rag.retriever

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]