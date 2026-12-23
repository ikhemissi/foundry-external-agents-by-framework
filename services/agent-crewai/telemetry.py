"""OpenTelemetry of the CrewAI agent. The Microsoft OpenTelemetry distro has no CrewAI instrumentation (1.6.1), so:
- the model calls are traced by the distro's OpenAI instrumentation (chat spans);
- each turn opens the invoke_agent span with the agent ID by hand (invoke_agent_span), following the OpenTelemetry
  GenAI conventions, as Learn shows for frameworks that don't set gen_ai.agent.id
  (https://learn.microsoft.com/azure/foundry/agents/how-to/register-external-agent);
- each tool call gets an execute_tool span from CrewAI's tool hooks (trace_tool_calls).
CrewAI's own anonymous telemetry to its servers is turned off."""

import json
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from azure.identity import DefaultAzureCredential
from conversation import ConversationIdProcessor
from crewai.hooks import ToolCallHookContext, after_tool_call, before_tool_call
from microsoft.opentelemetry import use_microsoft_opentelemetry
from opentelemetry import trace
from opentelemetry.trace import Span

AGENT_ID = os.environ.get("AGENT_ID", "order-desk-crewai")
CAPTURE_MESSAGE_CONTENT = os.environ.get("CAPTURE_MESSAGE_CONTENT", "true").lower() == "true"
# The part type of a tool result in the invoke_agent output: the OpenTelemetry GenAI conventions name it
# tool_call_response, Learn's trace-evaluation mapping tool_result. Experiment 05 compares the two.
TOOL_RESULT_PART_TYPE = os.environ.get("TOOL_RESULT_PART_TYPE", "tool_call_response")
# Experiment 03b: "openinference" lets OpenInference's CrewAI instrumentation make the tool spans instead of the
# tool hooks below (docs/verification.md, V03.8).
TOOL_SPANS = os.environ.get("TOOL_SPANS", "hooks")


def configure() -> None:
    """Without a connection string (on a laptop), spans go to the console instead of Application Insights.
    TELEMETRY=off: no tracing at all (experiment 06 measures the overhead)."""
    if os.environ.get("TELEMETRY") == "off":
        return
    os.environ["CREWAI_DISABLE_TELEMETRY"] = "true"
    if CAPTURE_MESSAGE_CONTENT:
        # The distro's enable_sensitive_data covers LangChain and Agent Framework; the OpenAI instrumentation reads these.
        os.environ.setdefault("OTEL_SEMCONV_STABILITY_OPT_IN", "gen_ai_latest_experimental")
        os.environ.setdefault("OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "SPAN_AND_EVENT")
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
    if TOOL_SPANS == "openinference":
        from openinference.instrumentation.crewai import CrewAIInstrumentor

        CrewAIInstrumentor().instrument()
    else:
        trace_tool_calls()


@contextmanager
def invoke_agent_span(user_message: str) -> Iterator[Callable[[str], None]]:
    """The turn's invoke_agent span; the block records the reply with the function it gets."""
    tracer = trace.get_tracer("order-desk")
    with tracer.start_as_current_span(f"invoke_agent {AGENT_ID}") as span:
        span.set_attribute("gen_ai.operation.name", "invoke_agent")
        span.set_attribute("gen_ai.agent.id", AGENT_ID)
        span.set_attribute("gen_ai.agent.name", AGENT_ID)
        span.set_attribute("gen_ai.request.model", os.environ.get("MODEL_DEPLOYMENT", ""))
        if CAPTURE_MESSAGE_CONTENT:
            # The turn's new message only: Foundry rebuilds a conversation from its turns' spans, so the earlier
            # messages CrewAI is given again would appear twice (docs/verification.md, V05.6).
            user = [{"role": "user", "content": user_message}]
            span.set_attribute("gen_ai.input.messages", json.dumps(_as_gen_ai_messages(user)))

        tool_calls: list[dict] = []
        token = _turn_tool_calls.set(tool_calls)

        def record_reply(reply: str) -> None:
            if CAPTURE_MESSAGE_CONTENT:
                assistant = _as_gen_ai_messages([{"role": "assistant", "content": reply}])
                output = _tool_call_messages(tool_calls) + assistant
                span.set_attribute("gen_ai.output.messages", json.dumps(output))

        try:
            yield record_reply
        finally:
            _turn_tool_calls.reset(token)


def _as_gen_ai_messages(messages: list[dict[str, str]]) -> list[dict]:
    """Messages in the GenAI conventions' shape: a role and a list of parts."""
    return [
        {"role": message["role"], "parts": [{"type": "text", "content": message["content"]}]} for message in messages
    ]


def _tool_call_messages(tool_calls: list[dict]) -> list[dict]:
    """The turn's tool calls and results, as Agent Framework puts them in its invoke_agent output: what trace
    evaluation reads as the agent's tool calls."""
    messages = []
    for call in tool_calls:
        request = {"type": "tool_call", "id": call["id"], "name": call["name"], "arguments": call["arguments"]}
        response = {"type": TOOL_RESULT_PART_TYPE, "id": call["id"], "response": call["result"]}
        messages += [{"role": "assistant", "parts": [request]}, {"role": "tool", "parts": [response]}]
    return messages


# The tool calls of the current turn, filled by the tool hooks for the invoke_agent span's output.
_turn_tool_calls: ContextVar[list[dict] | None] = ContextVar("turn_tool_calls", default=None)

# Tool spans not yet ended, by the tool call's input dict: CrewAI passes the same dict to the hooks before and after a
# call (crewai/utilities/agent_utils.py, 1.15.54).
_open_tool_spans: dict[int, Span] = {}


def trace_tool_calls() -> None:
    """An execute_tool span around each tool call, local or MCP, from CrewAI's global tool hooks."""
    tracer = trace.get_tracer("order-desk")

    @before_tool_call
    def start_tool_span(context: ToolCallHookContext) -> None:
        span = tracer.start_span(f"execute_tool {context.tool_name}")
        span.set_attribute("gen_ai.operation.name", "execute_tool")
        span.set_attribute("gen_ai.tool.name", context.tool_name)
        if CAPTURE_MESSAGE_CONTENT:
            span.set_attribute("gen_ai.tool.call.arguments", json.dumps(context.tool_input))
        _open_tool_spans[id(context.tool_input)] = span

    @after_tool_call
    def end_tool_span(context: ToolCallHookContext) -> None:
        span = _open_tool_spans.pop(id(context.tool_input), None)
        if span is None:
            return
        if CAPTURE_MESSAGE_CONTENT and context.tool_result is not None:
            span.set_attribute("gen_ai.tool.call.result", str(context.tool_result))
        span.end()
        turn_tool_calls = _turn_tool_calls.get()
        if turn_tool_calls is not None:
            call_id = f"call-{len(turn_tool_calls) + 1}"
            result = str(context.tool_result)
            turn_tool_calls.append(
                {"id": call_id, "name": context.tool_name, "arguments": context.tool_input, "result": result}
            )
