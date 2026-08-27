import os
import shutil
import warnings
from pathlib import Path

import pytest
import requests
from langchain_core.language_models.fake_chat_models import FakeListChatModel

os.environ["SILVERBULLM_VERBOSE"] = "1"

TESTDATA = Path(__file__).parent / "testdata"


class FakeModel(FakeListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


@pytest.fixture
def fake_model():
    return FakeModel(responses=["I have reviewed the files and added cross-links."])


def _ollama_models() -> list[str]:
    try:
        r = requests.get("http://localhost:11434/api/tags", timeout=3)
        return [t["name"] for t in r.json().get("models", [])]
    except Exception:
        return []


@pytest.fixture
def wiki_dir(tmp_path):
    dst = tmp_path / "wiki"
    shutil.copytree(TESTDATA, dst)
    return dst


@pytest.fixture
def real_model():
    if os.environ.get("OPENROUTER_API_KEY"):
        return "openrouter:openrouter/free"
    models = _ollama_models()
    if models:
        warnings.warn(f"Using ollama model {models[-1]}")
        return f"ollama:{models[-1]}"
    pytest.skip("no real model available (OPENROUTER_API_KEY not set, no ollama models)")
