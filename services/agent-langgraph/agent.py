"""The order-desk agent with LangGraph: LangChain's create_agent (a LangGraph graph) on the Foundry model (Chat
Completions, the app's managed identity), with the local return_deadline tool and the orders MCP server's tools
(langchain-mcp-adapters). One LangGraph thread per conversation, checkpointed in memory."""

import os

import order_desk
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from telemetry import AGENT_ID

# The model's OpenAI v1 endpoint, as Agent Framework uses it; the API key is an Entra token, renewed when needed.
model = ChatOpenAI(
    base_url=f"{os.environ['MODEL_ENDPOINT']}openai/v1/",
    model=os.environ["MODEL_DEPLOYMENT"],
    api_key=get_bearer_token_provider(DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"),
    # The model takes function tools on Chat Completions only without reasoning (docs/DECISIONS.md).
    reasoning_effort="none",
)

orders_server = MultiServerMCPClient(
    {"orders": {"transport": "streamable_http", "url": os.environ["ORDERS_MCP_URL"]}},
)
checkpointer = InMemorySaver()


async def answer(message: str, conversation_id: str) -> str:
    """One turn: the orders server's tools are listed for the turn, then the graph runs on the conversation's thread."""
    orders_tools = await orders_server.get_tools()
    graph = create_agent(
        model,
        tools=[order_desk.return_deadline, *orders_tools],
        system_prompt=order_desk.INSTRUCTIONS,
        checkpointer=checkpointer,
        name=AGENT_ID,
    )
    result = await graph.ainvoke(
        {"messages": [{"role": "user", "content": message}]},
        config={"configurable": {"thread_id": conversation_id}},
    )
    return result["messages"][-1].text
