"""OpenTelemetry of the CrewAI agent. The Microsoft OpenTelemetry distro has no CrewAI instrumentation (1.6.1), so:
- the model calls are traced by the distro's OpenAI instrumentation (chat spans);
- each turn opens the invoke_agent span with the agent ID by hand (invoke_agent_span), following the OpenTelemetry
  GenAI conventions, as Learn shows for frameworks that don't set gen_ai.agent.id
  (https://learn.microsoft.com/azure/foundry/agents/how-to/register-external-agent).
CrewAI's own anonymous telemetry to its servers is turned off."""

import json
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from azure.identity import DefaultAzureCredential
from conversation import ConversationIdProcessor
from microsoft.opentelemetry import use_microsoft_opentelemetry
from opentelemetry import trace

AGENT_ID = os.environ.get("AGENT_ID", "order-desk-crewai")
CAPTURE_MESSAGE_CONTENT = os.environ.get("CAPTURE_MESSAGE_CONTENT", "true").lower() == "true"


def configure() -> None:
    """Without a connection string (on a laptop), spans go to the console instead of Application Insights."""
    os.environ["CREWAI_DISABLE_TELEMETRY"] = "true"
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
        span_processors=[ConversationIdProcessor()],
        enable_sensitive_data=CAPTURE_MESSAGE_CONTENT,
        instrumentation_options={"fastapi": {"enabled": False}, "openai": {"enabled": True}},
    )


@contextmanager
def invoke_agent_span(messages: list[dict[str, str]]) -> Iterator[Callable[[str], None]]:
    """The turn's invoke_agent span; the block records the reply with the function it gets."""
    tracer = trace.get_tracer("order-desk")
    with tracer.start_as_current_span(f"invoke_agent {AGENT_ID}") as span:
        span.set_attribute("gen_ai.operation.name", "invoke_agent")
        span.set_attribute("gen_ai.agent.id", AGENT_ID)
        span.set_attribute("gen_ai.agent.name", AGENT_ID)
        span.set_attribute("gen_ai.request.model", os.environ.get("MODEL_DEPLOYMENT", ""))
        if CAPTURE_MESSAGE_CONTENT:
            span.set_attribute("gen_ai.input.messages", json.dumps(_as_gen_ai_messages(messages)))

        def record_reply(reply: str) -> None:
            if CAPTURE_MESSAGE_CONTENT:
                assistant = [{"role": "assistant", "content": reply}]
                span.set_attribute("gen_ai.output.messages", json.dumps(_as_gen_ai_messages(assistant)))

        yield record_reply


def _as_gen_ai_messages(messages: list[dict[str, str]]) -> list[dict]:
    """Messages in the GenAI conventions' shape: a role and a list of parts."""
    return [
        {"role": message["role"], "parts": [{"type": "text", "content": message["content"]}]} for message in messages
    ]
