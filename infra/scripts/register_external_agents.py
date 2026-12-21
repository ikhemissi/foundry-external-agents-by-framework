"""Registers the three agents in the Foundry project as external agents, so that Foundry's trace view and trace-based
evaluations find their spans (matched by gen_ai.agent.id = the agent's name here). Foundry stores only this
registration: it doesn't host, call or proxy the agents. Safe to run again: an agent already registered with the same
OpenTelemetry ID is left as it is (https://learn.microsoft.com/azure/foundry/agents/how-to/register-external-agent).
    FOUNDRY_PROJECT_ENDPOINT=... python infra/scripts/register_external_agents.py"""

import os

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import ExternalAgentDefinition
from azure.core.exceptions import ResourceNotFoundError
from azure.identity import DefaultAzureCredential

# The AGENT_ID of each container app (infra/agents.tf).
AGENTS = {
    "order-desk-maf": "Order desk of Pelican Outdoor (fictional), built with Microsoft Agent Framework.",
    "order-desk-langgraph": "Order desk of Pelican Outdoor (fictional), built with LangGraph.",
    "order-desk-crewai": "Order desk of Pelican Outdoor (fictional), built with CrewAI.",
}


def registered_otel_agent_id(project: AIProjectClient, name: str) -> str | None:
    """The OpenTelemetry ID the agent is registered with, or None when it isn't registered."""
    try:
        agent = project.agents.get(agent_name=name)
    except ResourceNotFoundError:
        return None
    return agent.versions.latest.definition.get("otel_agent_id")


def main() -> None:
    project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
    for name, description in AGENTS.items():
        if registered_otel_agent_id(project, name) == name:
            print(f"{name}: already registered")
            continue
        project.agents.create_version(
            agent_name=name, description=description, definition=ExternalAgentDefinition(otel_agent_id=name)
        )
        print(f"{name}: registered")


if __name__ == "__main__":
    main()
