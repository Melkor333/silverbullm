import socket
import subprocess
import time
from pathlib import Path

import pytest
import requests

from silverbullet_sync import SNAPSHOT_FILE, Remote, SyncStatus, sync


SB = Path(__file__).parent.parent / "bin" / "silverbullet"


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def sb_server(tmp_path):
    space = tmp_path / "space"
    space.mkdir()

    port = _find_free_port()

    process = subprocess.Popen(
        [
            str(SB),
            "--single",
            "--port",
            str(port),
            str(space),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    server_url = f"http://127.0.0.1:{port}"

    deadline = time.time() + 10

    while time.time() < deadline:
        if process.poll() is not None:
            stdout = process.stdout.read()
            stderr = process.stderr.read()
            raise RuntimeError(
                f"SilverBullet exited early: {stdout}\n{stderr}"
            )

        try:
            r = requests.get(
                f"{server_url}/.fs/",
                timeout=1,
            )

            if r.status_code == 200:
                break
        except requests.RequestException:
            pass

        time.sleep(0.2)
    else:
        process.terminate()
        raise RuntimeError("SilverBullet did not start within 10s")

    try:
        yield space, server_url

    finally:
        process.terminate()

        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


@pytest.fixture
def fake_local(tmp_path):
    return tmp_path / "local-space"


def write_local(root: Path, path: str, content: bytes):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def read_remote(space: Path, path: str) -> bytes:
    return (space / path).read_bytes()


def write_remote(space: Path, path: str, content: bytes):
    target = space / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def test_initial_remote_file_is_downloaded(
    sb_server,
    fake_local,
):
    space, server = sb_server
    fake_local.mkdir()

    write_remote(
        space,
        "hello.md",
        b"Hello from SilverBullet\n",
    )

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert ("hello.md", SyncStatus.NEW) in results

    assert (
        fake_local / "hello.md"
    ).read_bytes() == b"Hello from SilverBullet\n"


def test_initial_local_file_is_uploaded(
    sb_server,
    fake_local,
):
    space, server = sb_server
    fake_local.mkdir()

    write_local(
        fake_local,
        "hello.md",
        b"Hello from local\n",
    )

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert ("hello.md", SyncStatus.NEW) in results

    assert (
        space / "hello.md"
    ).read_bytes() == b"Hello from local\n"


def test_remote_change_wins(
    sb_server,
    fake_local,
):
    space, server = sb_server
    fake_local.mkdir()

    write_remote(space, "hello.md", b"version 1\n")

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert ("hello.md", SyncStatus.NEW) in results

    assert (fake_local / "hello.md").read_bytes() == b"version 1\n"

    write_remote(space, "hello.md", b"version 2\n")

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert ("hello.md", SyncStatus.UPDATED) in results

    assert (fake_local / "hello.md").read_bytes() == b"version 2\n"


def test_local_change_is_uploaded(
    sb_server,
    fake_local,
):
    space, server = sb_server
    fake_local.mkdir()

    write_remote(space, "hello.md", b"version 1\n")

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert ("hello.md", SyncStatus.NEW) in results

    write_local(
        fake_local,
        "hello.md",
        b"version 2\n",
    )

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert ("hello.md", SyncStatus.UPDATED) in results

    assert (
        space / "hello.md"
    ).read_bytes() == b"version 2\n"


def test_conflict_renames_local_and_keeps_remote(
    sb_server,
    fake_local,
):
    space, server = sb_server
    fake_local.mkdir()

    write_remote(space, "hello.md", b"version 1\n")

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert ("hello.md", SyncStatus.NEW) in results

    write_local(
        fake_local,
        "hello.md",
        b"local version\n",
    )

    write_remote(
        space,
        "hello.md",
        b"remote version\n",
    )

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert results[0][0] == "hello.md"
    assert results[0][1] == SyncStatus.CONFLICT

    assert (
        fake_local / "hello.md"
    ).read_bytes() == b"remote version\n"

    conflicts = list(
        fake_local.glob("hello.conflicted-*.md")
    )

    assert len(conflicts) == 1
    assert conflicts[0].read_bytes() == b"local version\n"

    assert (
        space / "hello.md"
    ).read_bytes() == b"remote version\n"


def test_remote_deletion_is_propagated(
    sb_server,
    fake_local,
):
    space, server = sb_server
    fake_local.mkdir()

    write_remote(space, "hello.md", b"hello\n")

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert ("hello.md", SyncStatus.NEW) in results

    assert (
        space / "hello.md"
    ).read_bytes() == b"hello\n"

    (space / "hello.md").unlink()

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert ("hello.md", SyncStatus.DELETED) in results

    assert not (fake_local / "hello.md").exists()


def test_local_deletion_is_propagated(
    sb_server,
    fake_local,
):
    space, server = sb_server
    fake_local.mkdir()

    write_remote(space, "hello.md", b"hello\n")

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert ("hello.md", SyncStatus.NEW) in results

    (fake_local / "hello.md").unlink()

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert ("hello.md", SyncStatus.DELETED) in results

    assert not (space / "hello.md").exists()


def test_same_change_is_not_a_conflict(
    sb_server,
    fake_local,
):
    space, server = sb_server
    fake_local.mkdir()

    write_remote(space, "hello.md", b"version 1\n")

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert ("hello.md", SyncStatus.NEW) in results

    write_local(
        fake_local,
        "hello.md",
        b"version 2\n",
    )

    write_remote(
        space,
        "hello.md",
        b"version 2\n",
    )

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert ("hello.md", SyncStatus.UNCHANGED) in results

    assert (
        fake_local / "hello.md"
    ).read_bytes() == b"version 2\n"

    assert not list(
        fake_local.glob("hello.conflicted-*.md")
    )


def test_nested_files(
    sb_server,
    fake_local,
):
    space, server = sb_server
    fake_local.mkdir()

    write_remote(
        space,
        "notes/work/project.md",
        b"project\n",
    )

    write_remote(
        space,
        "notes/personal/todo.md",
        b"todo\n",
    )

    results = sync(
        fake_local,
        Remote(server),
        fake_local / SNAPSHOT_FILE,
    )

    assert ("notes/personal/todo.md", SyncStatus.NEW) in results
    assert ("notes/work/project.md", SyncStatus.NEW) in results

    assert (
        fake_local / "notes/work/project.md"
    ).read_bytes() == b"project\n"

    assert (
        fake_local / "notes/personal/todo.md"
    ).read_bytes() == b"todo\n"
