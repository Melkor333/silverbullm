# SilverBullLM

An LLM-powered wiki maintainer for [SilverBullet](https://silverbullet.md).
It connects to a SilverBullet space, syncs Markdown files, and uses an AI agent to automatically enhance pages with cross-links (`[[page]]` syntax).

## What it does

- **Sync** — Two-way file synchronization with a SilverBullet server via its HTTP API. Simple python implementation that always prefers the Server side.
- **Link** — Reviews new and changed files and inserts cross-links where appropriate, using a deep agent with filesystem access.

## Usage

### Running as a service

Build the container, then mount a local directory for persistent storage of the synced wiki:

```bash
podman build -t silverbullm .
podman run -d --name silverbullm \
  -e OPENROUTER_API_KEY="$OPENROUTER_API_KEY" \
  -e SILVERBULLET_SERVER="https://your-silverbullet.example.com" \
  -e SILVERBULLET_TOKEN="$SILVERBULLET_TOKEN" \
   -e LLM_MODEL="openrouter:upstage/solar-pro4" \ # if unset, the container will start ollama in the backgorund
  -v ./wiki:/data \
  /data --interval 120 # the arguments to `silverbullm`
```

Flags:

- `DIRECTORY`  — Local path to store the synced wiki files (required positional argument)
- `--server`   — SilverBullet server URL (required; can also be set via `SILVERBULLET_SERVER` env var)
- `--token`    — SilverBullet authentication token (optional; can also be set via `SILVERBULLET_TOKEN` env var)
- `--model`    — The LLM model to use, in the form `provider:model` (default `ollama:qwen3.5:4b`; can also be set via `LLM_MODEL` env var). Unless the `ollama` provider is used, a matching API token needs to be passed via an env variable (e.g. `OPENROUTER_API_KEY` for openrouter)
- `--interval` — Seconds between sync cycles (default 60)
- `--once`     — Sync once and exit

The loop syncs with the remote, runs the link agent on any changed files, uploads the linked files, and repeats — re-syncing immediately as long as the remote keeps changing. A `history.md` log is written to the local directory.

### Running once

```bash
podman run --rm -e OPENROUTER_API_KEY="$OPENROUTER_API_KEY" \
  -e SILVERBULLET_SERVER="https://your-silverbullet.example.com" \
  -e SILVERBULLET_TOKEN="$SILVERBULLET_TOKEN" \
  -e LLM_MODEL="openrouter:upstage/solar-pro4" \
  -v ./wiki:/data \
  silverbullm /data --once
```

## Testing

### Prerequisites

Tests need a local version of silverbullet as `./bin/silverbullet`.
Run `./fetch_silverbullet.sh` if on linux-x84_64 to fetch it.

Then install python dependencies:

```shell
python3 -m venv .venv
. ./.venv/bin/activate

pip install .[test]
```

### With OpenRouter (free tier)

export an `OPENROUTER_API_KEY` and tests will automatically use the [free model router](https://openrouter.ai/openrouter/free):

```bash
export OPENROUTER_API_KEY=...
pytest tests/ -v
```

### With local Ollama

**WARNING: THE FOLLOWING MIGHT USE A LOT OF LOCAL RESOURCES AND BE EXTREMELY SLOW!**

If no `OPENROUTER_API_KEY` is set, tests fall back to the last available Ollama model. Start Ollama, pull `qwen3.5:4b`, then run:

```bash
ollama server & # might already be started as a service
sleep 3
ollama pull qwen3.5:4b

pytest
```
