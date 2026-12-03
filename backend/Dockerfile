FROM python:3.12-slim AS local
WORKDIR /app
ARG INSTALL_SEMANTIC=0
COPY requirements.txt requirements-semantic.txt ./
RUN pip install --no-cache-dir -r requirements.txt && \
    if [ "$INSTALL_SEMANTIC" = 1 ]; then \
      pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && \
      pip install --no-cache-dir -r requirements-semantic.txt; \
    fi
COPY . .
EXPOSE 8000

FROM local AS production
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/home/aureon
RUN groupadd --gid 10001 aureon && useradd --uid 10001 --gid aureon --create-home aureon
USER aureon
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-proxy-headers"]
