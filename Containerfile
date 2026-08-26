FROM python:3.14-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl zstd wget unzip \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL https://ollama.com/install.sh | sh

WORKDIR /app

COPY pyproject.toml .
COPY src/ ./src/

RUN pip install --no-cache-dir .[test]

COPY fetch_silverbullet.sh .
RUN bash fetch_silverbullet.sh

COPY tests/ ./tests/

COPY entrypoint.sh .

ENV OLLAMA_HOST=0.0.0.0

ENTRYPOINT ["./entrypoint.sh"]

CMD []
