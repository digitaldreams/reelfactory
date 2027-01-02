"""Every agent and skill in `.claude/` is also there for agy, pi and Codex (README 157).

The text lives once, in `.claude/`. The other tools get a small file that points to it, so a new
agent that is added for Claude Code only would be missing from them without a word.
"""

import tomllib

import pytest
from sample_project import SHARED_FONTS

REPO = SHARED_FONTS.parents[1]
CLAUDE_AGENTS = REPO / ".claude" / "agents"
AGENT_NAMES = sorted(path.stem for path in CLAUDE_AGENTS.glob("*.md"))


def test_there_are_agents_to_share() -> None:
    assert AGENT_NAMES


@pytest.mark.parametrize("folder", [".agents", ".pi"])
@pytest.mark.parametrize("name", AGENT_NAMES)
def test_agy_and_pi_have_the_agent(folder: str, name: str) -> None:
    text = (REPO / folder / "agents" / f"{name}.md").read_text(encoding="utf-8")
    assert text.startswith(f"---\nname: {name}\ndescription: ")
    assert f"`.claude/agents/{name}.md`" in text


@pytest.mark.parametrize("name", AGENT_NAMES)
def test_codex_has_the_agent(name: str) -> None:
    agent = tomllib.loads((REPO / ".codex" / "agents" / f"{name}.toml").read_text(encoding="utf-8"))
    assert agent["name"] == name
    assert agent["description"]
    assert f"`.claude/agents/{name}.md`" in agent["developer_instructions"]


def test_the_reviewer_gets_no_editing_tools() -> None:
    """agy gives an agent only the tools its file lists; pi takes away the ones it excludes."""
    agy = (REPO / ".agents" / "agents" / "reviewer.md").read_text(encoding="utf-8")
    pi = (REPO / ".pi" / "agents" / "reviewer.md").read_text(encoding="utf-8")
    assert "  - read_file\n" in agy
    assert "edit_file" not in agy
    assert "write_file" not in agy
    assert "\nexcludeTools: edit, write\n" in pi


@pytest.mark.parametrize("folder", [".agents", ".codex", ".pi"])
def test_no_tool_has_an_agent_that_claude_lacks(folder: str) -> None:
    assert sorted(path.stem for path in (REPO / folder / "agents").iterdir()) == AGENT_NAMES


def test_the_skills_are_the_same_folder() -> None:
    assert (REPO / ".agents" / "skills").resolve() == (REPO / ".claude" / "skills").resolve()
