# CrewAI telemetry: the sample's code or OpenInference

The Microsoft OpenTelemetry distro has no CrewAI instrumentation (1.6.1), so the CrewAI agent's
[`telemetry.py`](../services/agent-crewai/telemetry.py) adds what Foundry needs itself: 95 lines of code. This page
records whether OpenInference's community CrewAI instrumentation could replace part of it, and why the sample keeps
its own code. Measured on 2026-12-23 ([V03.7, V03.8](verification.md)).

## What the 95 lines do

| Part | What it gives Foundry |
|---|---|
| Imports, settings and the distro setup (about 34 lines; the other two agents need about 25) | Spans sent to Application Insights; model-call spans from the distro's OpenAI instrumentation |
| The `invoke_agent` span (about 25 lines) | The agent ID (`gen_ai.agent.id`) Foundry matches with the registration, the turn's input and answer, and the turn's tool calls in its output, which trace evaluation reads |
| Tool spans from CrewAI's tool hooks (about 36 lines) | One `execute_tool` span per tool call, with the OpenTelemetry GenAI attributes (`gen_ai.tool.name`, arguments, result) |

## What OpenInference covers

`openinference-instrumentation-crewai` 1.1.34 (Apache-2.0, no known vulnerabilities in OSV or GitHub's advisory
database on 2026-12-23):

- **No agent span** for a single `Agent.kickoff`, and **no model-call span** with CrewAI's OpenAI provider: the
  agent span stays hand-written whatever the choice.
- **One `TOOL` span per tool call**, in OpenInference's own conventions (`openinference.span.kind`, `input.value`,
  `output.value`), not the OpenTelemetry GenAI ones.

So it could replace only the tool-span part (about 36 lines).

## The comparison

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

## Decision

The sample keeps its own tool spans ([D7](DECISIONS.md)). Foundry's trace view and evaluations read the OpenTelemetry
GenAI conventions: with OpenInference's tool spans, the tool calls don't reach the evaluators and each tool call is
counted as a turn. The 36 lines it would save are the ones that make CrewAI's tool calls visible to Foundry.

To repeat the comparison: add `openinference-instrumentation-crewai` to the agent's requirements, call
`CrewAIInstrumentor().instrument()` instead of `trace_tool_calls()` in `configure()`, deploy, run
`evaluation/run_questions.py` and `evaluation/evaluate_traces.py` on the run's window. For a local look at the spans
only, [`compare_openinference.py`](../evaluation/compare_openinference.py) runs both side by side.
