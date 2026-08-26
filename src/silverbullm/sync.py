#!/usr/bin/env python3

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from urllib.parse import quote

import requests


SNAPSHOT_FILE = ".silverbullet-sync.json"


class SyncStatus(Enum):
    NEW = "new"
    UPDATED = "updated"
    DELETED = "deleted"
    UNCHANGED = "unchanged"
    CONFLICT = "conflict"
    EDITED = "edited"


@dataclass
class FileState:
    hash: str
    exists: bool = True


def file_hash(path: Path) -> str:
    h = hashlib.sha256()

    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)

    return h.hexdigest()


class Remote:
    def __init__(self, base_url: str, token: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()

        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"

    def url(self, path: str) -> str:
        encoded = quote(path, safe="/")
        return f"{self.base_url}/.fs/{encoded}"

    def list(self) -> dict[str, FileState]:
        r = self.session.get(self.url(""))
        r.raise_for_status()

        try:
            files = r.json()
        except requests.exceptions.JSONDecodeError:
            content_type = r.headers.get("content-type", "")
            preview = r.text[:500]
            raise RuntimeError(
                f"Server returned non-JSON response from {self.url('')}: "
                f"content-type={content_type}, body={preview}"
            )

        result = {}

        for item in files:
            path = item["name"]

            if item.get("perm") == "ro":
                continue

            result[path] = FileState(hash=str(item["lastModified"]))

        return result

    def read(self, path: str) -> bytes:
        r = self.session.get(self.url(path))
        r.raise_for_status()
        return r.content

    def write(self, path: str, data: bytes) -> str:
        r = self.session.put(self.url(path), data=data)
        r.raise_for_status()
        return r.headers.get("X-Last-Modified", "")

    def delete(self, path: str):
        r = self.session.delete(self.url(path))
        r.raise_for_status()


def _load_snapshot(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}

    with path.open() as f:
        data = json.load(f)

    return data.get("files", {})


def _save_snapshot(path: Path, snapshot: dict[str, dict[str, str]]):
    tmp = path.with_suffix(".tmp")

    with tmp.open("w") as f:
        json.dump(
            {
                "version": 1,
                "files": snapshot,
            },
            f,
            indent=2,
            sort_keys=True,
        )
        f.write("\n")

    tmp.replace(path)


def _local_files(root: Path) -> dict[str, FileState]:
    result = {}

    for path in root.rglob("*"):
        if not path.is_file():
            continue

        rel = path.relative_to(root).as_posix()

        if rel == SNAPSHOT_FILE:
            continue

        result[rel] = FileState(hash=file_hash(path))

    return result


def _rename_conflict(root: Path, path: str) -> str:
    original = root / path
    directory = original.parent

    stem = original.stem
    suffix = original.suffix

    n = 1

    while True:
        candidate_name = (
            f"{stem}.conflicted-{n}{suffix}"
        )

        candidate = directory / candidate_name

        if not candidate.exists():
            original.rename(candidate)

            return candidate.relative_to(root).as_posix()

        n += 1


class Sync:
    def __init__(self, root: Path, remote: Remote, snapshot_path: Path):
        self.root = root
        self.remote = remote
        self.snapshot_path = snapshot_path
        self._snapshot: dict[str, dict[str, str]] = _load_snapshot(snapshot_path)

    def sync(self) -> list[tuple[str, SyncStatus]]:
        print("Reading local files...")
        local = _local_files(self.root)

        print("Reading remote files...")
        remote_files = self.remote.list()

        paths = (
            set(self._snapshot)
            | set(local)
            | set(remote_files)
        )

        results: list[tuple[str, SyncStatus]] = []

        for path in sorted(paths):
            status = self._sync_file(
                path,
                local,
                remote_files,
            )

            if status is not None:
                results.append((path, status))

        _save_snapshot(self.snapshot_path, self._snapshot)

        print(f"Synchronized {len(paths)} files.")

        return results

    def _sync_file(
        self,
        path: str,
        local: dict[str, FileState],
        remote_files: dict[str, FileState],
    ) -> SyncStatus | None:
        return sync_file(
            self.root,
            self.remote,
            path,
            self._snapshot,
            local,
            remote_files,
        )


def sync_file(
    root: Path,
    remote: Remote,
    path: str,
    snapshot: dict[str, dict[str, str]],
    local: dict[str, FileState],
    remote_files: dict[str, FileState],
) -> SyncStatus | None:
    was_in_snapshot = path in snapshot
    entry = snapshot.get(path, {})
    base_remote = entry.get("remote")
    base_local = entry.get("local")

    local_state = local.get(path)
    remote_state = remote_files.get(path)

    local_exists = local_state is not None
    remote_exists = remote_state is not None

    local_hash = local_state.hash if local_state else None
    remote_hash = remote_state.hash if remote_state else None

    local_changed = False
    if local_exists:
        if base_local is None:
            local_changed = True
        elif local_hash != base_local:
            local_changed = True
    else:
        if base_local is not None:
            local_changed = True

    remote_changed = False
    if remote_exists:
        if base_remote is None:
            remote_changed = True
        elif remote_hash != base_remote:
            remote_changed = True
    else:
        if base_remote is not None:
            remote_changed = True

    if not local_exists and not remote_exists:
        if path in snapshot:
            del snapshot[path]
        return SyncStatus.DELETED if was_in_snapshot else None

    if local_exists and remote_exists and local_hash == remote_hash:
        snapshot[path] = {
            "remote": remote_hash,
            "local": local_hash,
        }
        return SyncStatus.NEW if not was_in_snapshot else SyncStatus.UNCHANGED

    if not local_changed and not remote_changed:
        return SyncStatus.UNCHANGED

    if not local_changed and remote_changed:
        if remote_exists:
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(remote.read(path))
            new_hash = file_hash(target)
            snapshot[path] = {
                "remote": remote_hash,
                "local": new_hash,
            }
            return SyncStatus.NEW if not was_in_snapshot else SyncStatus.UPDATED
        else:
            target = root / path

            if target.exists():
                target.unlink()

            if path in snapshot:
                del snapshot[path]

            return SyncStatus.DELETED

    if local_changed and not remote_changed:
        if local_exists:
            new_remote_hash = remote.write(
                path,
                (root / path).read_bytes(),
            )

            snapshot[path] = {
                "remote": new_remote_hash,
                "local": local_hash,
            }
            return SyncStatus.NEW if not was_in_snapshot else SyncStatus.UPDATED
        else:
            remote.delete(path)

            if path in snapshot:
                del snapshot[path]

            return SyncStatus.DELETED

    if local_exists and remote_exists:
        remote_data = remote.read(path)
        local_data = (root / path).read_bytes()

        if remote_data == local_data:
            snapshot[path] = {
                "remote": remote_hash,
                "local": local_hash,
            }
            return SyncStatus.NEW if not was_in_snapshot else SyncStatus.UNCHANGED

    conflict_occurred = False

    if local_exists:
        conflict_path = _rename_conflict(root, path)
        print(f"CONFLICT {path}")
        print(f"  keeping remote")
        print(f"  renamed local -> {conflict_path}")
        conflict_occurred = True

    if remote_exists:
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(remote.read(path))
        new_hash = file_hash(target)
        snapshot[path] = {
            "remote": remote_hash,
            "local": new_hash,
        }
        return SyncStatus.CONFLICT if conflict_occurred else (
            SyncStatus.NEW if not was_in_snapshot else SyncStatus.UPDATED
        )
    else:
        target = root / path

        if target.exists():
            target.unlink()

        if path in snapshot:
            del snapshot[path]

        return SyncStatus.CONFLICT if conflict_occurred else SyncStatus.DELETED


def sync(root: Path, remote: Remote, snapshot_path: Path) -> list[tuple[str, SyncStatus]]:
    s = Sync(root, remote, snapshot_path)
    return s.sync()


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "directory",
        type=Path,
    )

    parser.add_argument(
        "--server",
        required=True,
        help="SilverBullet server URL",
    )

    parser.add_argument(
        "--token",
        help="Silverbullet authentication token",
    )

    parser.add_argument(
        "--snapshot",
        type=Path,
        help="Snapshot file",
    )

    args = parser.parse_args()

    root = args.directory.resolve()

    if not root.is_dir():
        print(f"Not a directory: {root}", file=sys.stderr)
        return 1

    snapshot = (
        args.snapshot
        if args.snapshot
        else root / SNAPSHOT_FILE
    )

    remote = Remote(
        args.server,
        args.token,
    )

    s = Sync(root, remote, snapshot)
    s.sync()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
