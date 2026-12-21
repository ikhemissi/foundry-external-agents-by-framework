"""The order-desk agent with CrewAI: a single CrewAI Agent on the Foundry model (CrewAI's OpenAI provider on the model's
OpenAI v1 endpoint, Chat Completions, an Entra token of the app's managed identity on each request), with the local
return_deadline tool and the orders MCP server (CrewAI's native MCP support). The conversation's messages are kept in memory and passed to each
kickoff. CrewAI emits no GenAI agent span, so each turn opens the invoke_agent span with the agent ID (telemetry.py)."""

import os

import httpx
import order_desk
import telemetry
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from crewai import LLM, Agent
from crewai.llms.hooks import BaseInterceptor
from crewai.mcp import MCPServerHTTP
from crewai.tools import tool


class EntraToken(BaseInterceptor[httpx.Request, httpx.Response]):
    """Signs each model request with a fresh Entra token. CrewAI's Azure provider is keyless too, but drops
    reasoning_effort on Chat Completions (crewai 1.15.54), which the model needs with function tools."""

    def __init__(self) -> None:
        self.token = get_bearer_token_provider(DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default")

    def on_outbound(self, message: httpx.Request) -> httpx.Request:
        message.headers["Authorization"] = f"Bearer {self.token()}"
        return message

    def on_inbound(self, message: httpx.Response) -> httpx.Response:
        return message

    async def aon_outbound(self, message: httpx.Request) -> httpx.Request:
        return self.on_outbound(message)

    async def aon_inbound(self, message: httpx.Response) -> httpx.Response:
        return message


llm = LLM(
    model=os.environ["MODEL_DEPLOYMENT"],
    provider="openai",
    base_url=f"{os.environ['MODEL_ENDPOINT']}openai/v1/",
    api_key="entra-token-in-each-request",
    interceptor=EntraToken(),
    # The model takes function tools on Chat Completions only without reasoning (docs/DECISIONS.md).
    reasoning_effort="none",
)

order_desk_agent = Agent(
    role="Order desk",
    goal="Answer customers' questions about their Pelican Outdoor orders and returns.",
    # CrewAI builds its system prompt from role, goal and backstory: the shared instructions go in the backstory.
    backstory=order_desk.INSTRUCTIONS,
    llm=llm,
    tools=[tool("return_deadline")(order_desk.return_deadline)],
    mcps=[MCPServerHTTP(url=os.environ["ORDERS_MCP_URL"])],
)

histories: dict[str, list[dict[str, str]]] = {}


async def answer(message: str, conversation_id: str) -> str:
    """One turn: the conversation so far plus the new message, inside the invoke_agent span."""
    history = histories.setdefault(conversation_id, [])
    history.append({"role": "user", "content": message})
    with telemetry.invoke_agent_span(history) as record_reply:
        output = await order_desk_agent.kickoff_async(history)
        record_reply(output.raw)
    history.append({"role": "assistant", "content": output.raw})
    return output.raw
