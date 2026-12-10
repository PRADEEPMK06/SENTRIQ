FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml .
RUN pip install --no-cache-dir -e .
COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
RUN python -m compileall -q app alembic
COPY docker-entrypoint.sh /usr/local/bin/sentriq-entrypoint
RUN sed -i 's/\r$//' /usr/local/bin/sentriq-entrypoint && chmod +x /usr/local/bin/sentriq-entrypoint
ENV PYTHONUNBUFFERED=1
ENTRYPOINT ["sentriq-entrypoint"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
