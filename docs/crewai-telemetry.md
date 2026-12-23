# CrewAI telemetry: the sample's code, OpenInference or CrewAI's own tracing

The Microsoft OpenTelemetry distro has no CrewAI instrumentation (1.6.1), so the CrewAI agent's
[`telemetry.py`](../services/agent-crewai/telemetry.py) adds what Foundry needs itself: 96 lines of code. This page
records the two alternatives tried, OpenInference's community CrewAI instrumentation and CrewAI's own OpenTelemetry
tracing, and why the sample keeps its own code. Measured on 2026-12-23 ([V03.7–V03.9](verification.md)).

## What the 95 lines do

| Part | What it gives Foundry |
|---|---|
| Imports, settings and the distro setup (about 35 lines; the other two agents need 26) | Spans sent to Application Insights; model-call spans from the distro's OpenAI instrumentation |
| The `invoke_agent` span (about 25 lines) | The agent ID (`gen_ai.agent.id`) Foundry matches with the registration, the turn's input and answer, and the turn's tool calls in its output, which trace evaluation reads |
| Tool spans from CrewAI's tool hooks (about 36 lines) | One `execute_tool` span per tool call, with the OpenTelemetry GenAI attributes (`gen_ai.tool.name`, arguments, result) |

## OpenInference

### What it covers

`openinference-instrumentation-crewai` 1.1.34 (Apache-2.0, no known vulnerabilities in OSV or GitHub's advisory
database on 2026-12-23):

- **No agent span** for a single `Agent.kickoff`, and **no model-call span** with CrewAI's OpenAI provider: the
  agent span stays hand-written whatever the choice.
- **One `TOOL` span per tool call**, in OpenInference's own conventions (`openinference.span.kind`, `input.value`,
  `output.value`), not the OpenTelemetry GenAI ones.

So it could replace only the tool-span part (about 36 lines).

### The comparison

The deployed CrewAI agent, one run of the 25 evaluation turns with each method, the hand-written agent span kept in
both, then [`evaluate_traces.py`](../evaluation/evaluate_traces.py) on each run:

| | The sample's tool hooks | OpenInference |
|---|---|---|
| Agent spans · model-call spans | 25 · 54 | 25 · 54 |
| Tool spans | 29 `execute_tool` (`gen_ai.*`), 41 KB | 29 `TOOL` (`input.value`, `output.value`), 75 KB |
| Turns with their tool calls in the agent span | 24/25 | 0/25 |
| Items Foundry evaluated | 25, one per turn | 54: each `TOOL` span becomes an item of its own |
| Intent resolution | 24/25 | 49/51 |
| Task adherence | 10/24 | error on every item: "Response list cannot be empty" |
| Tool call accuracy | 18/24 | error on every item: "Tool definitions input is required" |
| Telemetry code | 95 lines | about 59 lines |

## CrewAI's own tracing

CrewAI 1.15.54 includes OpenTelemetry tracing of its own, `crewai.telemetry.tracing.telemetry_session`: it creates
spans from CrewAI's lifecycle events with the OpenTelemetry GenAI attributes (`invoke_agent`, `chat`,
`execute_tool`, messages, tool arguments and results, `gen_ai.conversation.id`) and exports them through exporters or
span processors the application passes. On 2026-12-23 it was documented in CrewAI's `edge` docs only ("Hosted
execution sessions"), not in the docs of the released versions.

### What it took

About 58 lines instead of 96: a session per turn with an Azure Monitor exporter (CrewAI shuts down the session's
provider, and its exporter, at the end of each turn), and the registered agent ID. CrewAI's agent ID is a random UUID
per process (the `id` field can't be set) and CrewAI writes it when the agent span starts and again when it ends, so
the sample's ID had to be put on the agent span at export, on a copy of the finished span.

### The comparison

The deployed CrewAI agent, one run of the 25 turns with each, 2026-12-23 11:10–11:15 UTC:

| | The sample's code | CrewAI's own tracing |
|---|---|---|
| Agent spans with the registered agent ID | 25/25 | 25/25 (rewritten at export) |
| Model-call spans · tool spans | 54 · 29 | 54 · 54 (an MCP tool call is two nested spans) |
| Telemetry items · size | 598 · 637 KB (341 of the items are log events with the model calls' content) | 192 · 346 KB |
| Trace evaluation: intent · task adherence · tool call accuracy | 24/25 · 12/24 · 19/24 | 22/25 · 2/24 · skipped on all 25 |
| Conversations (5): completion · tool use · coherence | 5/5 · 4/5 · 5/5 | 5/5 · 5/5 · 5/5 |

### Why the evaluation scores drop

CrewAI's tracing has no setting for what it records; its only settings are size limits (`CREWAI_OTEL_MAX_ATTR_BYTES`,
the OpenTelemetry attribute-length limits) and its local trace buffer. Two things it records cost the scores:

- **Tool names differ between definitions and calls.** The tool definitions on the agent span name an MCP tool after
  the server's full host name (`ca-orders-mcp-…_azurecontainerapps_io_mcp_get_order`); the tool-call spans use a
  shortened, hashed name (`ca_orders_mcp_…_france_f1694e8b`). The tool call accuracy evaluator finds no definition for
  the tools called, and skips the item ("Tool definitions for all tool calls must be provided"). The local tool,
  `return_deadline`, has the same name in both.
- **The system prompt is an input message of the model-call spans,** with the role `system`, not the
  `gen_ai.system_instructions` attribute. The agent span's input holds only the user's message, but Foundry builds an
  evaluation item from the turn's spans: the query it extracts starts with CrewAI's system prompt, and the judge scores
  task adherence on that (2 of 25 with either mapping of the response).

Both could be corrected at export, as the agent ID is, which brings custom telemetry code back.

## Decision

The sample keeps its own agent and tool spans ([D7](DECISIONS.md)):

- with OpenInference's tool spans, the tool calls don't reach the evaluators and each tool call is counted as a turn;
- with CrewAI's own tracing, half the code and half the telemetry, but tool call accuracy can't run and task adherence
  is judged on a query that includes the system prompt.

Foundry's trace evaluation is the reason to register an external agent, so the sample keeps the code that gives it
the turn, the tool calls and the answer as Foundry reads them.

To repeat the OpenInference comparison: add `openinference-instrumentation-crewai` to the agent's requirements, call
`CrewAIInstrumentor().instrument()` instead of `trace_tool_calls()` in `configure()`, deploy, run
`evaluation/run_questions.py` and `evaluation/evaluate_traces.py` on the run's window. For a local look at the spans
only, [`compare_openinference.py`](../evaluation/compare_openinference.py) runs both side by side.

To repeat the CrewAI tracing comparison: wrap `kickoff_async` in `telemetry_session(kickoff_id=…, automation_name=…,
exporters=[AzureMonitorTraceExporter(…)], attributes={"gen_ai.conversation.id": …})` instead of `invoke_agent_span`,
skip the distro setup, and replace `gen_ai.agent.id` on the `invoke_agent` span in a wrapping exporter.
