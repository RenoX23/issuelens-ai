FROM python:3.11.18-slim-trixie
WORKDIR /srv/issuelens
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements-app.txt .
RUN pip install --no-cache-dir -r requirements-app.txt
COPY app.py .
COPY scripts/ scripts/
COPY web/ web/
COPY data/demo-passages.json data/demo-passages.json
COPY data/react-corpus.json data/react-corpus.json
COPY results/classification/ results/classification/
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
