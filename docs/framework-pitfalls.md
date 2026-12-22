# Framework pitfalls

What each framework needed, beyond the documentation, to run this sample's agent and send Foundry its telemetry
(December 2026, versions in [the verification table](verification.md)). Each line: the symptom, then what the sample
does.

## All three

- The model (`gpt-6-luna` 2026-09-22) answers HTTP 400 to function tools on Chat Completions unless
  `reasoning_effort` is `none`: each agent sets it ([D5](DECISIONS.md)).
- Three agents running the evaluation questions at once exceeded 50K tokens per minute (HTTP 429): the model has
  150K, and the agents run one after the other ([D6](DECISIONS.md)).

## Microsoft Agent Framework

- Its MCP client (`MCPStreamableHTTPTool`) needs `tenacity`, which `agent-framework-core` 1.29.0 doesn't install:
  pinned in `services/agent-maf/requirements.txt`.
- The distro's `[agent-framework]` extra installs the whole `agent-framework` package, whose pins conflict with recent
  FastAPI: the sample installs `microsoft-opentelemetry` without the extra (the instrumentation only needs
  `agent-framework-core`).

## LangGraph

- Nothing beyond the model setting: the distro's `langchain` instrumentation sets the agent ID from its `agent_id`
  option.

## CrewAI

- The Microsoft OpenTelemetry distro 1.6.1 has no CrewAI instrumentation: the agent span and the tool spans are
  written by the sample (`services/agent-crewai/telemetry.py`), the model calls traced by the distro's OpenAI
  instrumentation.
- CrewAI's Azure provider authenticates without a key, but in 1.15.54 doesn't pass `reasoning_effort` on Chat
  Completions: the sample uses CrewAI's OpenAI provider on the model's v1 endpoint, with an interceptor that adds an
  Entra token to each request.
- CrewAI names MCP tools after the server's URL (`mcp_<host>_<port>_mcp_get_order`), which is what Foundry shows for
  the tool calls.
- CrewAI sends its own anonymous telemetry unless `CREWAI_DISABLE_TELEMETRY=true`: the sample sets it.
- CrewAI has no conversation memory of its own: the sample passes the history on each turn, and records only the
  turn's new message on the agent span, so that Foundry rebuilds the conversation without repeats (V05.7).
