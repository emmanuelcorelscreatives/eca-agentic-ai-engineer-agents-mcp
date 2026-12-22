# Production Remote MCP Server — Non-Root Pinned Slim Image
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MCP_PORT=3016

WORKDIR /app

# Create dedicated non-root user before copying application files
RUN useradd --create-home --shell /usr/sbin/nologin --uid 10001 mcpuser

COPY pyproject.toml ./
RUN pip install --no-cache-dir uv && uv pip install --system --no-cache .

COPY src/ ./src/
COPY ui/ ./ui/
RUN chown -R mcpuser:mcpuser /app

USER mcpuser
EXPOSE 3016

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:3016/healthz', timeout=2)" || exit 1

CMD ["uvicorn", "src.server:app", "--host", "0.0.0.0", "--port", "3016"]
