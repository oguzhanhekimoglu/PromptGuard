# syntax=docker/dockerfile:1
# PromptGuard container image (NFR-30).
#
#   docker build -t promptguard .
#   docker run --rm -v "$PWD:/work" promptguard run promptguard.yaml
#
# To reach Ollama on the host, set `provider.base_url: http://host.docker.internal:11434`
# (on Linux also pass `--add-host=host.docker.internal:host-gateway`).

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS build
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.12-slim-bookworm
LABEL org.opencontainers.image.source="https://github.com/oguzhanhekimoglu/PromptGuard" \
      org.opencontainers.image.description="Regression testing for LLM prompts" \
      org.opencontainers.image.licenses="MIT"
# Run as an unprivileged user.
RUN useradd --create-home --uid 10001 promptguard
COPY --from=build /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER promptguard
WORKDIR /work
ENTRYPOINT ["promptguard"]
CMD ["--help"]
