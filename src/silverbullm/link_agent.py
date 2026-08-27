from functools import reduce

from .agent import DeepAgent
from .log import Source
from .sync import SyncStatus

LINK_PROMPT = """
Your task is to review new/changed files and create cross-links to other files where reasonable.

Links are of the form [[path/to/file]] and the user will only see the filename.
If there is ambiguity or the filename is not nice, a name can be added: [[path/to/file|name]]

When new files are added, don't just add link to them, but find other files that could link to those new files.
"""


class LinkAgent:
    def __init__(self, agent: DeepAgent):
        self._agent = agent
        self._agent.set_prompt(LINK_PROMPT)

    def source(self) -> Source:
        return Source.LINK

    def invoke(self, changes: list[tuple[str, SyncStatus]]) -> str:
        changes_str = reduce(lambda s, c: s + f"- {c[0]}: {c[1].value}\n", changes, "")

        return self._agent.invoke(f"The following files have changed:\n{changes_str}")
