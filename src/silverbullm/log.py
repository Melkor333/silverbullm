from pathlib import Path
from enum import Enum
import datetime

LOG_NAME = "history.md"


def now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

class Source(Enum):
    INGEST = "ingest"
    INDEX = "index"
    SYNC = "update"
    LINK = "link"

def update_log(root: Path, source: Source, title: str, desc: str, date: str) -> None:
    with open(root / LOG_NAME, "a") as logfile:
        logfile.write(f"## [{date}] {source.value} | {title}\n{desc}\n")

