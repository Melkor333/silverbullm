import pytest

from silverbullm.agent import DeepAgent


def test_agent_set_prompt_then_invoke(wiki_dir, fake_model):
    agent = DeepAgent(wiki_dir, model=fake_model)
    agent.set_prompt("Test prompt.")
    result = agent.invoke("Hello")
    assert result == "I have reviewed the files and added cross-links."


def test_agent_invoke_without_set_prompt_raises(wiki_dir, fake_model):
    agent = DeepAgent(wiki_dir, model=fake_model)
    with pytest.raises(Exception, match="Must set prompt first"):
        agent.invoke("Hello")


def test_agent_set_prompt_recreates_agent(wiki_dir, fake_model):
    agent = DeepAgent(wiki_dir, model=fake_model)
    agent.set_prompt("First prompt.")
    result1 = agent.invoke("First call")
    agent.set_prompt("Second prompt.")
    result2 = agent.invoke("Second call")
    assert result1 == "I have reviewed the files and added cross-links."
    assert result2 == "I have reviewed the files and added cross-links."
