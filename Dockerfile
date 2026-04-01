FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml README.md /app/
COPY src /app/src

RUN pip install --no-cache-dir -U pip \
    && pip install --no-cache-dir .

RUN python -m playwright install --with-deps chromium

RUN mkdir -p /app/data /app/logs /app/storage /app/artifacts

EXPOSE 3010

CMD ["uvicorn", "fawu_monitor.main:app", "--host", "0.0.0.0", "--port", "3010"]
