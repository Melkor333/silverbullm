import subprocess
from pathlib import Path

class GitDir:
    def __init__(self, root: Path):
        self._root = root

    def snapshot(self) -> None:
        self._run("init")
        self._run("add", "-A")
        self._run("commit", "-m", "snapshot", "--allow-empty")

    def diff(self, timestamp: str) -> None:
        diffs_dir = self._root / "diffs"
        diffs_dir.mkdir(parents=True, exist_ok=True)
        safe_name = timestamp.replace(" ", "_").replace(":", "-")
        diff_path = diffs_dir / f"{safe_name}.diff"
        self._run("add", "-A")
        result = subprocess.run(
            ["git", "diff", "--staged"],
            capture_output=True,
            text=True,
            cwd=self._root,
        )
        diff_path.write_text(result.stdout)

    def _run(self, *args: str) -> None:
        subprocess.run(
            ["git", *args],
            capture_output=True,
            text=True,
            cwd=self._root,
            check=True,
        )
