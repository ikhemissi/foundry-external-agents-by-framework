"""The registration of the agents in Foundry as external agents, against a fake project client: no Azure access."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from azure.core.exceptions import ResourceNotFoundError

sys.path.insert(0, str(Path(__file__).parent.parent / "infra" / "scripts"))
import register_external_agents
from register_external_agents import AGENTS, main, registered_otel_agent_id


class FakeAgents:
    """Stands for project.agents: answers get() from a dict of registered OpenTelemetry IDs and records create_version."""

    def __init__(self, registered: dict[str, str]):
        self.registered = registered
        self.created_versions = []

    def get(self, agent_name):
        if agent_name not in self.registered:
            raise ResourceNotFoundError(f"{agent_name} not found")
        definition = {"otel_agent_id": self.registered[agent_name]}
        return SimpleNamespace(versions=SimpleNamespace(latest=SimpleNamespace(definition=definition)))

    def create_version(self, agent_name, description, definition):
        self.created_versions.append({"agent_name": agent_name, "description": description, "definition": definition})


def fake_project(registered: dict[str, str]):
    return SimpleNamespace(agents=FakeAgents(registered))


@pytest.fixture
def project_for_main(monkeypatch):
    """main() builds its own client: replace it and the credential with fakes, and return the fake project."""
    project = fake_project({"order-desk-maf": "order-desk-maf", "order-desk-langgraph": "another-id"})
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "https://project.example.invalid")
    monkeypatch.setattr(register_external_agents, "DefaultAzureCredential", lambda: object())
    monkeypatch.setattr(register_external_agents, "AIProjectClient", lambda endpoint, credential: project)
    return project


def test_an_agent_that_does_not_exist_has_no_registered_id():
    project = fake_project({})

    assert registered_otel_agent_id(project, "order-desk-maf") is None


def test_a_registered_agent_returns_its_registered_id():
    project = fake_project({"order-desk-maf": "order-desk-maf"})

    assert registered_otel_agent_id(project, "order-desk-maf") == "order-desk-maf"


def test_main_registers_only_the_agents_not_yet_registered_with_their_own_name(project_for_main):
    main()

    created_names = [call["agent_name"] for call in project_for_main.agents.created_versions]
    assert created_names == ["order-desk-langgraph", "order-desk-crewai"]
    for call in project_for_main.agents.created_versions:
        assert call["description"] == AGENTS[call["agent_name"]]
        assert call["definition"]["otel_agent_id"] == call["agent_name"]


def test_main_reports_the_agents_already_registered(project_for_main, capsys):
    main()

    output = capsys.readouterr().out.splitlines()
    assert output == [
        "order-desk-maf: already registered",
        "order-desk-langgraph: registered",
        "order-desk-crewai: registered",
    ]
