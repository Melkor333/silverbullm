# SilverBullLM

An LLM-powered wiki maintainer for [SilverBullet](https://silverbullet.md).
It connects to a SilverBullet space, syncs Markdown files, and uses an AI agent to automatically enhance pages with cross-links (`[[page]]` syntax).

## What it does

- **Sync** — Two-way file synchronization with a SilverBullet server via its HTTP API. Simple python implementation that always prefers the Server side.
- **Link** — Reviews new and changed files and inserts cross-links where appropriate, using a deep agent with filesystem access.

## Testing

### With OpenRouter (free tier)

Build the container image and run tests using the OpenRouter free model:

```bash
podman build -t silverbullm .
podman run -e OPENROUTER_API_KEY="$OPENROUTER_API_KEY" --rm silverbullm pytest tests/ -v
```

### With local Ollama

**WARNING: THE FOLLOWING MIGHT USE A LOT OF LOCAL RESOURCES AND BE EXTREMELY SLOW!**

If no `OPENROUTER_API_KEY` is set, tests fall back to the last available Ollama model. Start Ollama, pull `qwen3.5:4b`, then run:

```bash
podman build -t silverbullm .

# Start ollama, pull a model, execute tests
# Tests will automatically detect ollama and use whatever model is available
model=qwen3.5:4b
podman run --rm silverbullm sh -c "ollama serve & sleep 3; ollama pull $model && cd tests && python -m pytest -v"
```
