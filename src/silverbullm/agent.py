import json
import os
import pathlib
import time
from uuid import UUID

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from deepagents.middleware.filesystem import FilesystemPermission
from langchain.agents.middleware import ToolRetryMiddleware, ToolErrorMiddleware
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import BaseMessage
from langchain_core.outputs import LLMResult

from .log import LOG_NAME

BASE_PROMPT = """
You are a Member of a Wiki Maintainer team.
"""

VERBOSE = os.environ.get("SILVERBULLM_VERBOSE", "").lower() in ("1", "true", "yes")

model = "ollama:qwen3.5:4b"


def on_error(error: Exception) -> str:
    return f"Error: {error}"


MAX_RETRIES = 3
RETRY_DELAY = 5


def _indent(text: str, prefix: str = "  ") -> str:
    return "\n".join(prefix + line for line in text.splitlines())


class VerboseCallbackHandler(BaseCallbackHandler):
    def on_chat_model_start(
        self,
        serialized: dict,
        messages: list[list[BaseMessage]],
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        **kwargs,
    ):
        print("╔══ LLM INPUT ══╗")
        for msg_list in messages:
            for msg in msg_list:
                role = getattr(msg, "type", "unknown")
                content = getattr(msg, "content", "")
                print(f"║ [{role}]")
                if isinstance(content, str):
                    print(_indent(content, "║ │ "))
                elif isinstance(content, list):
                    for block in content:
                        if isinstance(block, dict):
                            print(_indent(json.dumps(block, indent=2), "║ │ "))
                        else:
                            print(_indent(str(block), "║ │ "))
        print("╚══════════════╝")

    def on_llm_end(
        self,
        response: LLMResult,
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        **kwargs,
    ):
        print("╔══ LLM OUTPUT ══╗")
        for gen_list in response.generations:
            for gen in gen_list:
                text = getattr(gen, "text", "")
                message = getattr(gen, "message", None)
                if message:
                    content = getattr(message, "content", "")
                    tool_calls = getattr(message, "tool_calls", []) or []
                    if content:
                        print(_indent(str(content), "║ │ "))
                    for tc in tool_calls:
                        name = getattr(tc, "name", "?")
                        args = getattr(tc, "args", {})
                        print(f"║ [tool_call] {name}")
                        print(_indent(json.dumps(args, indent=2), "║ │ "))
                elif text:
                    print(_indent(text, "║ │ "))
        print("╚══════════════╝")

    def on_tool_start(
        self,
        serialized: dict,
        input_str: str,
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        inputs: dict | None = None,
        **kwargs,
    ):
        name = serialized.get("name", "?")
        print(f"╔══ TOOL: {name} ══╗")
        if inputs:
            print(_indent(json.dumps(inputs, indent=2), "║ "))

    def on_tool_end(
        self,
        output,
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        **kwargs,
    ):
        print(f"║ result: {str(output)[:200]}")
        print("╚══════════════╝")


class DeepAgent:
    def __init__(self, root: pathlib.Path, model=model, verbose: bool | None = None):
        self.root = root
        self.model = model
        self.agent = None
        self.verbose = verbose if verbose is not None else VERBOSE

        self.fs = FilesystemBackend(
            root,
            True,
            2,
        )

    def set_prompt(self, prompt: str):
        self.agent = create_deep_agent(
            model=self.model,
            system_prompt=BASE_PROMPT + prompt,
            backend=self.fs,
            middleware=[
                ToolRetryMiddleware(max_retries=3),
                ToolErrorMiddleware(on_error=on_error),
            ],
            permissions=[
                FilesystemPermission(operations=["write"], paths=[str(self.root / LOG_NAME)], mode="deny"),
                FilesystemPermission(operations=["write"], paths=[str(self.root)], mode="allow"),
            ]
        )

    def invoke(self, content: str) -> str:
        if self.agent is None:
            raise Exception("Must set prompt first")

        config = {"callbacks": [VerboseCallbackHandler()]} if self.verbose else {}

        for attempt in range(MAX_RETRIES):
            try:
                result = self.agent.invoke(
                    {"messages": [{
                        "role": "user",
                        "content": content,
                    }]},
                    config,
                )
                break
            except Exception as e:
                if attempt == MAX_RETRIES - 1:
                    raise
                time.sleep(RETRY_DELAY * (attempt + 1))

        for entry in result["messages"][-1].content_blocks:
            if entry["type"] == 'text':
                return entry["text"]
        return ""
