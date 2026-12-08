# tutor-coach web app. Tutor answers and the LLM cache live on a volume mounted at /data.
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
# The code reads data/, prompts/ and docs/ relative to the repo root, so the project stays installed from /app.
RUN uv sync --frozen --no-dev && ln -s /data/cache /app/.cache

ENV HOST=0.0.0.0 PORT=8080 TUTOR_COACH_DB=/data/tutor_coach.sqlite3
EXPOSE 8080
CMD ["sh", "-c", "mkdir -p /data/cache && exec /app/.venv/bin/tutor-coach-app"]
