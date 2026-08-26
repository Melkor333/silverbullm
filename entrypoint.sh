#!/bin/bash
set -e

if [ -z "$LLM_MODEL" ] || [[ "$LLM_MODEL" == ollama:* ]]; then
    ollama serve &
    sleep 3

    if [ -n "$LLM_MODEL" ]; then
        model="${LLM_MODEL#ollama:}"
        ollama pull "$model"
    fi
fi

exec silverbullm "$@"