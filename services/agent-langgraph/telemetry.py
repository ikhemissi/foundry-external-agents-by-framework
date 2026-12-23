"""OpenTelemetry of the LangGraph agent: the Microsoft OpenTelemetry distro's LangChain instrumentation turns LangChain
callbacks into GenAI spans (invoke_agent, chat, execute_tool) and sends them to the Foundry project's Application
Insights. LangChain has no agent ID of its own: the distro puts AGENT_ID on the invoke_agent span (gen_ai.agent.id)."""

import os

from azure.identity import DefaultAzureCredential
from conversation import ConversationIdProcessor
from microsoft.opentelemetry import use_microsoft_opentelemetry

AGENT_ID = os.environ.get("AGENT_ID", "order-desk-langgraph")
CAPTURE_MESSAGE_CONTENT = os.environ.get("CAPTURE_MESSAGE_CONTENT", "true").lower() == "true"
# Spans of the HTTP clients the agent uses (model, MCP, Azure credentials) only repeat the model and tool spans, and
# add exceptions from the credential probing Azure VM metadata: off (docs/verification.md, V06.4).
HTTP_CLIENTS_OFF = {name: {"enabled": False} for name in ("requests", "urllib", "urllib3", "httpx", "httpx2")}


def configure() -> None:
    """Without a connection string (on a laptop), spans go to the console instead of Application Insights.
    TELEMETRY=off: no tracing at all (experiment 06 measures the overhead)."""
    if os.environ.get("TELEMETRY") == "off":
        return
    connection_string = os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING")
    exporter = {
        "enable_azure_monitor": True,
        "azure_monitor_connection_string": connection_string,
        # Application Insights accepts only Entra-authenticated telemetry (infra/modules/monitoring).
        "azure_monitor_exporter_credential": DefaultAzureCredential(),
    }
    use_microsoft_opentelemetry(
        **(exporter if connection_string else {"enable_console": True}),
        sampling_ratio=1.0,
        enable_sensitive_data=CAPTURE_MESSAGE_CONTENT,
        span_processors=[ConversationIdProcessor()],
        instrumentation_options={
            **HTTP_CLIENTS_OFF,
            "fastapi": {"enabled": False},
            "langchain": {"enabled": True, "agent_id": AGENT_ID, "agent_name": AGENT_ID},
        },
    )
