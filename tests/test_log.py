import re
from pathlib import Path

from silverbullm.log import LOG_NAME, Source, now, update_log


def test_update_log_creates_file(tmp_path):
    root = tmp_path / "wiki"
    root.mkdir()

    update_log(root, Source.SYNC, "Test sync", "- page_a.md: new", now())

    log_path = root / LOG_NAME
    assert log_path.exists()


def test_update_log_appends(tmp_path):
    root = tmp_path / "wiki"
    root.mkdir()

    update_log(root, Source.SYNC, "First", "first desc", now())
    update_log(root, Source.INGEST, "Second", "second desc", now())

    content = (root / LOG_NAME).read_text()
    lines = content.splitlines()
    assert len(lines) == 4
    assert lines[0].startswith("## [")
    assert "update | First" in lines[0]
    assert lines[1] == "first desc"
    assert lines[2].startswith("## [")
    assert "ingest | Second" in lines[2]
    assert lines[3] == "second desc"


def test_update_log_format(tmp_path):
    root = tmp_path / "wiki"
    root.mkdir()

    update_log(root, Source.INDEX, "Indexed space", "- 42 files indexed", now())

    content = (root / LOG_NAME).read_text()
    assert re.match(
        r"^## \[\d{4}-\d{2}-\d{2} \d{2}:\d{2}\] index \| Indexed space\n- 42 files indexed\n$",
        content,
    ), f"unexpected format: {content!r}"


def test_update_log_empty_desc(tmp_path):
    root = tmp_path / "wiki"
    root.mkdir()

    update_log(root, Source.SYNC, "No changes", "", now())

    content = (root / LOG_NAME).read_text()
    assert content.endswith("No changes\n\n")


def test_update_log_multiline_desc(tmp_path):
    root = tmp_path / "wiki"
    root.mkdir()

    update_log(root, Source.SYNC, "Multi", "- page_a.md: new\n- page_b.md: updated", now())

    content = (root / LOG_NAME).read_text()
    lines = content.splitlines()
    assert lines[0].startswith("## [")
    assert lines[1] == "- page_a.md: new"
    assert lines[2] == "- page_b.md: updated"
    assert content.endswith("\n")
