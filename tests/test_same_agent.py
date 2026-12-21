"""The three agents are the same agent: only agent.py and telemetry.py may differ between the frameworks."""

from pathlib import Path

import pytest

SERVICES = Path(__file__).parent.parent / "services"
FRAMEWORKS = ["maf", "langgraph", "crewai"]
SHARED_FILES = ["main.py", "order_desk.py", "conversation.py", ".dockerignore", "requirements-dev.txt"]


@pytest.mark.parametrize("shared_file", SHARED_FILES)
def test_the_shared_files_are_identical_in_the_three_agents(shared_file):
    reference = (SERVICES / "agent-maf" / shared_file).read_text()
    for framework in FRAMEWORKS[1:]:
        assert (SERVICES / f"agent-{framework}" / shared_file).read_text() == reference, framework


@pytest.mark.parametrize("framework", FRAMEWORKS)
def test_each_agent_has_its_own_agent_and_telemetry(framework):
    for own_file in ["agent.py", "telemetry.py", "requirements.txt", "Dockerfile"]:
        assert (SERVICES / f"agent-{framework}" / own_file).is_file()
