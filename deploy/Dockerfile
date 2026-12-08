FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY agent/ /app/agent/
COPY ui/ /app/ui/
COPY eval/questions.yaml /app/eval/questions.yaml

EXPOSE 8000

CMD ["uvicorn", "ui.app:app", "--host", "0.0.0.0", "--port", "8000"]
