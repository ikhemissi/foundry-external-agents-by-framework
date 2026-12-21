"""The order-desk agent with Microsoft Agent Framework: an Agent on the Foundry model (Chat Completions, the app's managed
identity), with the local return_deadline tool and the orders MCP server's tools. The Agent's id is the OpenTelemetry
agent ID (gen_ai.agent.id) that Foundry matches traces with; one AgentSession per conversation, in memory."""

import os

import order_desk
from agent_framework import Agent, AgentSession, MCPStreamableHTTPTool
from agent_framework.openai import OpenAIChatCompletionClient
from azure.identity import DefaultAzureCredential
from telemetry import AGENT_ID

client = OpenAIChatCompletionClient(
    model=os.environ["MODEL_DEPLOYMENT"],
    azure_endpoint=os.environ["MODEL_ENDPOINT"],
    credential=DefaultAzureCredential(),
)

order_desk_agent = Agent(
    client,
    order_desk.INSTRUCTIONS,
    id=AGENT_ID,
    name=AGENT_ID,
    description=order_desk.DESCRIPTION,
    tools=[order_desk.return_deadline],
    # The model takes function tools on Chat Completions only without reasoning (docs/DECISIONS.md).
    default_options={"reasoning_effort": "none"},
)

sessions: dict[str, AgentSession] = {}


async def answer(message: str, conversation_id: str) -> str:
    """One turn: the agent connects to the orders MCP server for the turn, then answers within the conversation."""
    session = sessions.setdefault(conversation_id, order_desk_agent.create_session(session_id=conversation_id))
    async with MCPStreamableHTTPTool(name="orders", url=os.environ["ORDERS_MCP_URL"]) as orders:
        response = await order_desk_agent.run(message, session=session, tools=[orders])
    return response.text
