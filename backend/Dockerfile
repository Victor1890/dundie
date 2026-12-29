FROM ghcr.io/astral-sh/uv:python3.10-bookworm-slim
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev
COPY app app
CMD ["uv", "run", "--no-sync", "app"]
