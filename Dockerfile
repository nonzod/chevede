FROM python:3.13-slim-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HUB_OFFLINE=1

WORKDIR /app
COPY pyproject.toml uv.lock ./
ARG CHEVEDE_INSTALL_MAINTENANCE=0
ARG CHEVEDE_INSTALL_WEB_EMBEDDING=0
RUN pip install --no-cache-dir uv==0.9.26 \
    && if [ "$CHEVEDE_INSTALL_WEB_EMBEDDING" = "1" ]; then uv sync --frozen --no-install-project --extra web-embedding; elif [ "$CHEVEDE_INSTALL_MAINTENANCE" = "1" ]; then uv sync --frozen --no-install-project --extra maintenance; else uv sync --frozen --no-install-project; fi
COPY . .
RUN if [ "$CHEVEDE_INSTALL_WEB_EMBEDDING" = "1" ]; then uv sync --frozen --extra web-embedding; elif [ "$CHEVEDE_INSTALL_MAINTENANCE" = "1" ]; then uv sync --frozen --extra maintenance; else uv sync --frozen; fi
ENV PATH="/app/.venv/bin:${PATH}"
