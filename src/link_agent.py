from functools import reduce

from agent import Agent
from silverbullet_sync import SyncStatus

LINK_PROMPT = """
Your task is to review new/changed files and create cross-links to other files where reasonable.

Links are of the form [[path/to/file]] and the user will only see the filename.
If there is ambiguity or the filename is not nice, a name can be added: [[path/to/file|name]]
"""


def link(agent: Agent, changes: list[tuple[str, SyncStatus]]) -> str:
    changes_str = reduce(lambda s, c: s + f"- {c[0]}: {c[1].value}\n", changes, "")

    agent.set_prompt(LINK_PROMPT)
    return agent.invoke(f"The following files have changed:\n{changes_str}")