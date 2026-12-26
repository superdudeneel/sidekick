FROM python:3.13-slim

RUN apt-get update && apt-get install -y \
    git \
    ripgrep \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/sidekick

COPY pyproject.toml README.md ./
COPY src/ ./src/
COPY evals/run_agent.py ./run_agent.py

RUN pip install --no-cache-dir .

WORKDIR /workspace