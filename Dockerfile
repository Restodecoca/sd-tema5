# Imagem unica para todos os servicos (pipelines e trabalho original); o comando muda no compose.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    PATH="/app/.venv/bin:${PATH}"

RUN pip install --no-cache-dir uv==0.13.7

WORKDIR /app

# Camada de dependencias (so invalida quando pyproject/uv.lock mudam).
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --extra pipelines --extra backend --no-install-project

# Codigo.
COPY src ./src
COPY pipelines ./pipelines
COPY backend ./backend
RUN uv sync --frozen --no-dev --extra pipelines --extra backend

# Usuario sem privilegios; /data guarda os SQLite do trabalho original.
RUN useradd --create-home --uid 1000 app && mkdir /data && chown app /data
USER app
VOLUME ["/data"]

CMD ["python", "-m", "sd_tema5", "--help"]
