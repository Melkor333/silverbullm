from pathlib import Path

from silverbullm.chat import ChatClient
from silverbullm.index_agent import INDEX_FILE, IndexAgent, _parse_index, _sanitize
from silverbullm.log import Source
from silverbullm.sync import SyncStatus


def test_index_agent_source():
    chat = ChatClient(model="ollama:nop")
    index_agent = IndexAgent(Path("/tmp"), chat)
    assert index_agent.source() == Source.INDEX


def test_sanitize_trims_whitespace():
    assert _sanitize("  hello world  ") == "hello world"


def test_sanitize_collapses_multiple_spaces():
    assert _sanitize("hello   world") == "hello world"


def test_sanitize_truncates_long_summaries():
    long = "a" * 300
    result = _sanitize(long)
    assert len(result) <= 250
    assert not result.endswith(" ")


def test_parse_index_empty():
    assert _parse_index("") == {}


def test_parse_index_entries():
    text = "- [page_a.md] - A page about concepts\n- [subdir/page_c.md] - A nested page\n"
    entries = _parse_index(text)
    assert entries == {"page_a.md": "A page about concepts", "subdir/page_c.md": "A nested page"}


def test_parse_index_ignores_malformed():
    text = "just some text\n- [page_a.md] - A summary\n* not an entry\n"
    entries = _parse_index(text)
    assert entries == {"page_a.md": "A summary"}


def test_index_new_file(wiki_dir, real_model):
    chat = ChatClient(model=real_model)
    index_agent = IndexAgent(wiki_dir, chat)

    index_path = wiki_dir / INDEX_FILE
    if index_path.exists():
        index_path.unlink()

    changes = [
        ("page_a.md", SyncStatus.NEW),
    ]
    result = index_agent.invoke(changes)
    assert result is not None
    assert isinstance(result, str)
    assert "NEW: page_a.md" in result

    assert index_path.exists(), "file_index.md should be created"
    content = index_path.read_text()
    assert "page_a.md" in content
    assert " - " in content


def test_index_new_file_summary_matches_content(wiki_dir, real_model):
    chat = ChatClient(model=real_model)
    index_agent = IndexAgent(wiki_dir, chat)

    index_path = wiki_dir / INDEX_FILE
    if index_path.exists():
        index_path.unlink()

    changes = [
        ("page_a.md", SyncStatus.NEW),
    ]
    index_agent.invoke(changes)

    content = index_path.read_text()
    summary_lower = content.lower()
    assert any(
        word in summary_lower for word in ("concept", "section", "reference", "page")
    ), f"summary should reflect file content, got: {content}"


def test_index_idempotent(wiki_dir, real_model):
    chat = ChatClient(model=real_model)
    index_agent = IndexAgent(wiki_dir, chat)

    index_path = wiki_dir / INDEX_FILE
    if index_path.exists():
        index_path.unlink()

    changes = [
        ("page_a.md", SyncStatus.NEW),
    ]
    index_agent.invoke(changes)
    first_content = index_path.read_text()
    assert first_content, "first index should produce content"

    result = index_agent.invoke([("page_a.md", SyncStatus.UPDATED)])
    assert "OK: page_a.md" in result, (
        f"unchanged file should be recognized as OK, got: {result!r}"
    )
    second_content = index_path.read_text()
    assert second_content == first_content, (
        f"unchanged file should not modify the index:\n"
        f"first:  {first_content!r}\n"
        f"second: {second_content!r}"
    )


def test_index_new_file_summary_for_page_b(wiki_dir, real_model):
    chat = ChatClient(model=real_model)
    index_agent = IndexAgent(wiki_dir, chat)

    index_path = wiki_dir / INDEX_FILE
    if index_path.exists():
        index_path.unlink()

    changes = [
        ("page_b.md", SyncStatus.NEW),
    ]
    index_agent.invoke(changes)

    assert index_path.exists(), "file_index.md should be created"
    content = index_path.read_text()
    summary_lower = content.lower()
    assert any(
        word in summary_lower for word in ("page a", "important", "topic", "overview", "reference")
    ), f"summary should reflect file content, got: {content}"


def test_index_updated_file(wiki_dir, real_model):
    chat = ChatClient(model=real_model)
    index_agent = IndexAgent(wiki_dir, chat)

    # Prime the index with a known entry
    index_path = wiki_dir / INDEX_FILE
    index_path.write_text("- [page_a.md] - A page about concepts and details\n")

    changes = [
        ("page_a.md", SyncStatus.UPDATED),
    ]
    result = index_agent.invoke(changes)
    assert result is not None
    assert isinstance(result, str)


def test_index_multiple_files(wiki_dir, real_model):
    chat = ChatClient(model=real_model)
    index_agent = IndexAgent(wiki_dir, chat)

    changes = [
        ("page_a.md", SyncStatus.NEW),
        ("page_b.md", SyncStatus.NEW),
        ("subdir/page_c.md", SyncStatus.UPDATED),
    ]
    result = index_agent.invoke(changes)
    assert result is not None
    assert isinstance(result, str)