import re
from pathlib import Path

from silverbullm.agent import Agent
from silverbullm.link_agent import LinkAgent
from silverbullm.log import LOG_NAME, Source
from silverbullm.sync import SyncStatus


def _wiki_links(text: str) -> set[str]:
    return set(re.findall(r"\[\[([^\]]+)\]\]", text))


def test_link_agent_source():
    agent = Agent(Path("/tmp"), model="ollama:qwen3.5:4b")
    link_agent = LinkAgent(agent)
    assert link_agent.source() == Source.LINK


def test_link_new_file(wiki_dir, link_model):
    agent = Agent(wiki_dir, model=link_model)
    link_agent = LinkAgent(agent)

    file_a = wiki_dir / "page_a.md"
    file_b = wiki_dir / "page_b.md"
    file_c = wiki_dir / "subdir" / "page_c.md"

    links_a_before = _wiki_links(file_a.read_text())
    links_b_before = _wiki_links(file_b.read_text())
    links_c_before = _wiki_links(file_c.read_text())

    changes = [
        ("page_a.md", SyncStatus.NEW),
        ("page_b.md", SyncStatus.NEW),
    ]
    result = link_agent.invoke(changes)
    assert result is not None
    assert isinstance(result, str)

    links_a_after = _wiki_links(file_a.read_text())
    links_b_after = _wiki_links(file_b.read_text())
    links_c_after = _wiki_links(file_c.read_text())

    assert links_a_after != links_a_before, "page_a.md should have gained cross-links"
    assert links_b_after != links_b_before, "page_b.md should have gained cross-links"
    assert links_c_after != links_c_before, "page_c.md should also have gained cross-links from the new files"


def test_link_updated_file(wiki_dir, link_model):
    agent = Agent(wiki_dir, model=link_model)
    link_agent = LinkAgent(agent)

    file_a = wiki_dir / "page_a.md"
    file_b = wiki_dir / "page_b.md"

    links_a_before = _wiki_links(file_a.read_text())
    links_b_before = _wiki_links(file_b.read_text())

    changes = [
        ("page_a.md", SyncStatus.UPDATED),
    ]
    result = link_agent.invoke(changes)
    assert result is not None
    assert isinstance(result, str)

    links_a_after = _wiki_links(file_a.read_text())
    links_b_after = _wiki_links(file_b.read_text())

    assert links_a_after != links_a_before, "page_a.md should have gained cross-links"
    assert links_b_after != links_b_before, "page_b.md should also have gained cross-links from the updated file"


def test_history_md_is_not_modified(wiki_dir, fake_model):
    agent = Agent(wiki_dir, model=fake_model)
    link_agent = LinkAgent(agent)
    log_path = wiki_dir / LOG_NAME
    assert log_path.exists(), "setup should have placed history.md in testdata"

    original_text = log_path.read_text()

    changes = [
        ("page_a.md", SyncStatus.NEW),
        ("page_b.md", SyncStatus.NEW),
    ]
    link_agent.invoke(changes)

    assert log_path.exists(), "history.md must not be deleted"
    assert log_path.read_text() == original_text, "history.md must not be modified"
