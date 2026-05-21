FROM python:3.12-slim

WORKDIR /app

# Install dependencies first for better layer caching.
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir ".[postgres]"

# Data dir for the default SQLite database (mount a volume here to persist it).
ENV CLAUDE_COLLAB_DATABASE_URL=sqlite:////data/claude_collab.db
ENV CLAUDE_COLLAB_HOST=0.0.0.0
ENV CLAUDE_COLLAB_PORT=8000
RUN mkdir -p /data

EXPOSE 8000

# Admin commands run via:  docker compose exec app claude-collab <cmd>
CMD ["claude-collab", "serve"]
