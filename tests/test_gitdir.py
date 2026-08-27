from silverbullm.gitdir import GitDir
from silverbullm.log import now


def test_snapshot_and_diff_tracks_creates(tmp_path):
    (tmp_path / "a.md").write_text("hello")

    gd = GitDir(tmp_path)
    gd.snapshot()

    (tmp_path / "b.md").write_text("new file")

    ts = now()
    gd.diff(ts)

    safe_name = ts.replace(" ", "_").replace(":", "-")
    diff_content = (tmp_path / "diffs" / f"{safe_name}.diff").read_text()
    assert "b.md" in diff_content
    assert "new file" in diff_content


def test_snapshot_and_diff_tracks_changes(tmp_path):
    (tmp_path / "a.md").write_text("hello")

    gd = GitDir(tmp_path)
    gd.snapshot()

    (tmp_path / "a.md").write_text("hello world")

    ts = now()
    gd.diff(ts)

    safe_name = ts.replace(" ", "_").replace(":", "-")
    diff_content = (tmp_path / "diffs" / f"{safe_name}.diff").read_text()
    assert "a.md" in diff_content
    assert "hello" in diff_content
    assert "hello world" in diff_content


def test_snapshot_and_diff_tracks_deletes(tmp_path):
    (tmp_path / "a.md").write_text("hello")

    gd = GitDir(tmp_path)
    gd.snapshot()

    (tmp_path / "a.md").unlink()

    ts = now()
    gd.diff(ts)

    safe_name = ts.replace(" ", "_").replace(":", "-")
    diff_content = (tmp_path / "diffs" / f"{safe_name}.diff").read_text()
    assert "a.md" in diff_content
    assert "hello" in diff_content


def test_snapshot_and_diff_multiple_files(tmp_path):
    (tmp_path / "a.md").write_text("alpha")
    (tmp_path / "b.md").write_text("beta")

    gd = GitDir(tmp_path)
    gd.snapshot()

    (tmp_path / "a.md").write_text("alpha changed")
    (tmp_path / "b.md").unlink()
    (tmp_path / "c.md").write_text("gamma")

    ts = now()
    gd.diff(ts)

    safe_name = ts.replace(" ", "_").replace(":", "-")
    diff_content = (tmp_path / "diffs" / f"{safe_name}.diff").read_text()
    assert "a.md" in diff_content
    assert "alpha changed" in diff_content
    assert "b.md" in diff_content
    assert "c.md" in diff_content
    assert "gamma" in diff_content


def test_diff_no_changes_produces_empty_file(tmp_path):
    (tmp_path / "a.md").write_text("hello")

    gd = GitDir(tmp_path)
    gd.snapshot()

    ts = now()
    gd.diff(ts)

    safe_name = ts.replace(" ", "_").replace(":", "-")
    diff_content = (tmp_path / "diffs" / f"{safe_name}.diff").read_text()
    assert diff_content == ""


def test_diff_nested_paths(tmp_path):
    d = tmp_path / "sub"
    d.mkdir()
    (d / "nested.md").write_text("deep")

    gd = GitDir(tmp_path)
    gd.snapshot()

    (d / "nested.md").write_text("deep changed")

    ts = now()
    gd.diff(ts)

    safe_name = ts.replace(" ", "_").replace(":", "-")
    diff_content = (tmp_path / "diffs" / f"{safe_name}.diff").read_text()
    assert "sub/nested.md" in diff_content or "sub" in diff_content
    assert "deep changed" in diff_content