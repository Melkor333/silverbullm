import re

from .chat import ChatClient
from .log import Source
from .sync import SyncStatus

INDEX_FILE = "file_index.md"
MAX_SUMMARY_LEN = 250

INDEX_PROMPT = """
You are a Wiki Maintainer. Your task is to generate a one-line summary for a wiki page.

Reply with EXACTLY one line containing only the summary. Do not include any prefixes, labels, or formatting.
The summary should capture the page's key topic or purpose in a single concise sentence.
"""


def _sanitize(summary: str) -> str:
    s = summary.strip()
    s = re.sub(r"\s+", " ", s)
    if len(s) > MAX_SUMMARY_LEN:
        s = s[:MAX_SUMMARY_LEN].rsplit(" ", 1)[0]
    return s


def _parse_index(text: str) -> dict[str, str]:
    entries: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        m = re.match(r"^- \[([^\]]+)\]\s*-\s*(.*)", line)
        if m:
            entries[m.group(1)] = m.group(2).strip()
    return entries


def _format_index(entries: dict[str, str]) -> str:
    lines = []
    for path in sorted(entries.keys()):
        lines.append(f"- [{path}] - {entries[path]}")
    return "\n".join(lines) + "\n"


class IndexAgent:
    def __init__(self, root, chat: ChatClient):
        self._root = root
        self._chat = chat

    def source(self) -> Source:
        return Source.INDEX

    def invoke(self, changes: list[tuple[str, SyncStatus]]) -> str:
        index_path = self._root / INDEX_FILE
        entries = _parse_index(index_path.read_text()) if index_path.exists() else {}

        outputs = []
        for path, status in changes:
            file_path = self._root / path
            if not file_path.exists():
                outputs.append(f"SKIP: {path} (file not found)")
                continue

            content = file_path.read_text()

            if status == SyncStatus.NEW:
                summary = self._chat.invoke(
                    INDEX_PROMPT,
                    f"Generate a one-line summary for this page:\n\n{content}",
                )
                summary = _sanitize(summary)
                entries[path] = summary
                outputs.append(f"NEW: {path} | {summary}")

            elif status in (SyncStatus.UPDATED, SyncStatus.EDITED):
                existing = entries.get(path, "")
                summary = self._chat.invoke(
                    INDEX_PROMPT,
                    f"Existing summary: {existing}\n\n"
                    f"Verify if this summary is still correct. If it is, reply with OK. "
                    f"If it is outdated, reply with an updated one-line summary.\n\n"
                    f"Page content:\n\n{content}",
                )
                summary = summary.strip()
                if summary.upper() != "OK":
                    summary = _sanitize(summary)
                    entries[path] = summary
                    outputs.append(f"UPDATED: {path} | {summary}")
                else:
                    outputs.append(f"OK: {path}")

        index_path.write_text(_format_index(entries))
        return "\n".join(outputs)