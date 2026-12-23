# Verification

What was checked, how and when. The README states only what this page shows, or says "expected" and why. One section
per experiment; the measurements come from one run of the 20 evaluation questions (25 turns) against each deployed
agent, sent one agent after the other (`evaluation/run_questions.py`), and from Application Insights
(`evaluation/spans-by-agent.kql`).

Versions (2026-12-21): `microsoft-opentelemetry` 1.6.1, `agent-framework-core` 1.29.0, `langgraph` 1.3.5 with
`langchain` 1.7.1, `crewai` 1.15.54, `azure-ai-projects` 2.12.1, model `gpt-6-luna` 2026-09-22 (DataZoneStandard,
150K tokens per minute), francecentral.

## 00 — Environment and pre-flight

| # | Check | How | Result |
|---|---|---|---|
| V00.1 | The model is offered with quota in the region | `infra/hooks/preprovision/10-check-model-quota.sh` (`az cognitiveservices model list` and `usage list`) | passed 2026-12-21: offered with DataZoneStandard, 0 of 333K tokens per minute used |
| V00.2 | The deployer can register agents and read traces | Foundry User on the account (`infra/foundry.tf`); Owner on the subscription, so Reader on Application Insights | passed 2026-12-21: the registration script ran with the deployer's identity |
| V00.3 | The agents call the model without keys | Each app's managed identity has Foundry User on the account (`infra/agents.tf`); no key in settings | passed 2026-12-21: 75 of 75 turns answered |
| V00.4 | Only the deployer can call the agents | Ingress allow list with the deployer's address (`allowed_ip_ranges`) | configured 2026-12-21: one `Allow` rule, a /32; a call from another address is expected to be refused (not yet tested from another network) |
| V00.5 | The model accepts the three agents' tool calls | First local calls of each agent | 2026-12-21: with function tools on Chat Completions, the model answered HTTP 400 until `reasoning_effort` was `none`; all three agents set it (D5) |
| V00.6 | The model's throughput holds a run | Three agents at once at 50K tokens per minute | 2026-12-21: HTTP 429 after 15 turns; capacity raised to 150K (D6) and the agents run one after the other |
| V00.7 | The conversation's ID goes on the spans of its turns only | `tests/test_conversation.py` (in-memory span exporter, `opentelemetry-sdk` 1.46.2), in CI | passed 2026-12-21: set inside `in_conversation`, absent outside and after it, a value already set kept |
| V00.8 | The registration creates a version only for the agents not yet registered with their own name | `tests/test_register_external_agents.py` (fake project client, no Azure access), in CI | passed 2026-12-21: missing agent gives `None`; `main()` registers the others and prints "already registered" |

## 01 — Agent Framework agent, the distro's switch on

| # | Check | How | Result |
|---|---|---|---|
| V01.1 | Each turn is an `invoke_agent` span with the agent ID | `spans-by-agent.kql` | 25 of 25 turns, `gen_ai.agent.id = order-desk-maf` (from `Agent(id=…)`) |
| V01.2 | Model and tool calls appear | Same query | 51 `chat` spans with messages and token counts; 27 `execute_tool` spans with arguments, plus 23 MCP client spans (`tools/call …`) that the MCP SDK marks as `execute_tool` too |
| V01.3 | Lines of telemetry code | `services/agent-maf/telemetry.py` | 23 code lines, the distro's setup only; nothing specific to Foundry |

## 02 — LangGraph agent, the distro's LangChain instrumentation

| # | Check | How | Result |
|---|---|---|---|
| V02.1 | Each turn is an `invoke_agent` span with the agent ID | `spans-by-agent.kql` | 25 of 25 turns, `gen_ai.agent.id = order-desk-langgraph` (from the distro's `agent_id` option) |
| V02.2 | Model and tool calls appear | Same query | 50 `chat` spans with messages and token counts; 25 `execute_tool` spans with arguments |
| V02.3 | Lines of telemetry code | `services/agent-langgraph/telemetry.py` | 23 code lines, the same setup as 01 with `agent_id` and `agent_name` in the `langchain` options |

## 03 — CrewAI agent

| # | Check | How | Result |
|---|---|---|---|
| V03.1 | The distro instruments CrewAI | Its supported list (`_SUPPORTED_INSTRUMENTED_LIBRARIES`, 1.6.1) | no: `langchain`, `openai`, `openai_agents`, `semantic_kernel`, `agent_framework` |
| V03.2 | Each turn is an `invoke_agent` span with the agent ID | `spans-by-agent.kql` | 25 of 25 turns, from the span opened in `telemetry.invoke_agent_span` |
| V03.3 | Model calls appear | Same query | 55 `chat` spans (the distro's OpenAI instrumentation) with token counts; their message content arrives as log events (`gen_ai.user.message`, `gen_ai.choice`), not as span attributes. The turn's input and output are on the `invoke_agent` span. |
| V03.4 | Tool calls appear | CrewAI's tool hooks (`telemetry.trace_tool_calls`), local run | 2026-12-21: one `execute_tool` span per call, under `invoke_agent`, with arguments and result. CrewAI names MCP tools after the server's URL (`mcp_<host>_<port>_mcp_get_order`). Deployed run: see V03.6. |
| V03.5 | Lines of telemetry code | `services/agent-crewai/telemetry.py` | about 70 code lines: the setup of 01, the `invoke_agent` span and the tool spans |
| V03.6 | Deployed run with tool spans | `spans-by-agent.kql`, run of 2026-12-22 10:16 UTC | 30 `execute_tool` spans for 25 turns, under `invoke_agent` |
| V03.7 | What OpenInference adds (comparison, D7) | `evaluation/compare_openinference.py`, `openinference-instrumentation-crewai` 1.1.34, 2 turns | 2026-12-21: a `TOOL` span per tool call (`<tool>.run`, attributes `input.value`, `output.value`, no `gen_ai.*`); no agent span and no model-call span for a single `Agent.kickoff` with CrewAI's OpenAI provider. On its own it gives Foundry nothing to match by agent ID. |
| V03.8 | OpenInference instead of the sample's tool hooks, deployed (comparison, D7) | The CrewAI agent with `TOOL_SPANS=openinference` (OpenInference's CrewAI instrumentation 1.1.34 makes the tool spans; the sample's agent span kept), against the default (CrewAI tool hooks); one run of the 25 turns each, 2026-12-23 10:13–10:17 UTC; `spans-by-agent` counts and `evaluate_traces.py` | Spans: the same 25 agent and 54 model-call spans; 29 tool spans either way, `execute_tool` with `gen_ai.tool.*` (41 KB) against OpenInference `TOOL` spans with `input.value`/`output.value` (75 KB). Agent span output with the turn's tool calls: 24/25 against 0/25. Trace evaluation: hooks 24/25 intent, 10/24 task adherence, 18/24 tool calls; OpenInference 54 items instead of 25 (each `TOOL` span evaluated as an item of its own), no tool calls extracted, task adherence and tool call accuracy errored on all 54 ("Response list cannot be empty", "Tool definitions input is required"). Code: OpenInference would replace about 36 of the 100 telemetry lines |
| V03.9 | CrewAI's own tracing instead of the sample's spans, deployed | `crewai.telemetry.tracing.telemetry_session` per turn with an Azure Monitor exporter and the agent ID rewritten at export, against the sample's code; one run of the 25 turns each, 2026-12-23 11:10–11:15 UTC | 25/25 agent spans matched either way; 192 items, 346 KB against 598, 637 KB; trace evaluation intent 22/25, task adherence 2/24, tool call accuracy skipped on all 25, against 24/25, 12/24, 19/24; conversations 5/5 for each evaluator. Causes: MCP tool names differ between the definitions and the calls; the system prompt is an input message of the model-call spans. Details: [crewai-telemetry.md](crewai-telemetry.md) |

## 04 — Registration and trace matching

| # | Check | How | Result |
|---|---|---|---|
| V04.1 | The three agents are registered as external agents | `infra/scripts/register_external_agents.py` (postdeploy step), run twice | 2026-12-21: registered; the second run changed nothing |
| V04.2 | Share of turns Foundry can match to an agent | `invoke_agent` spans whose `gen_ai.agent.id` is a registered name, over turns sent | 25 of 25 for each agent (100%) |
| V04.3 | Turns of a conversation share an ID | `gen_ai.conversation.id` on `invoke_agent` spans | 25 of 25 for each agent (`conversation.py`, the same in the three) |
| V04.6 | What a registration creates | `project.agents.get()` on a registered agent, then Microsoft Graph on the identities it names (2026-12-22) | each external agent gets an **Entra Agent ID**: an agent identity (`#microsoft.graph.agentIdentity`) and an agent identity blueprint (`ManagedAgentIdentityBlueprint`), tagged with the project and agent names, with no role assignments. The running agent doesn't use it: it calls the model and Application Insights with its own Container Apps managed identity |
| V04.4 | The traces appear in Foundry's trace view | Foundry portal → Build → Agents → the agent → Traces (owner's browser, 2026-12-23) | the three agents listed as External, Running; each turn a trace (`POST /chat` → `invoke_agent` → `chat` and `execute_tool`), with conversation ID, system instructions, input, output, tokens. CrewAI's agent span shows the turn's tool calls in its output; Agent Framework's and LangGraph's show them as child spans. The trace list filters by day |
| V04.7 | No trace export alert | Agent page in the Foundry portal | 2026-12-23: "Application Insights trace export issue" (connection with an API key, local authentication off); fixed the same day: the connection uses the project's identity (`ProjectManagedIdentity`) and the project's identity has Monitoring Metrics Publisher (`infra/modules/foundry-project`); alert gone (owner's check, 2026-12-23) |
| V04.5 | What appears without registration | An agent ID that isn't registered | pending |

## 05–07 — Evaluation, overhead, content capture

| # | Check | How | Result |
|---|---|---|---|
| V05.1 | Trace-based evaluation per agent, three runs (baseline) | `evaluation/evaluate_traces.py` by trace IDs, judge `gpt-6-luna`, 25 turns per run, 2026-12-21 19:30–19:38 UTC | passed per run, three runs: intent_resolution Agent Framework 24/25, 25/25, 24/25; LangGraph 24, 25, 25; CrewAI 25, 25, 24. task_adherence Agent Framework 0, 0, 1; LangGraph 0, 0, 0; CrewAI 2, 1, 2 of 25. tool_call_accuracy Agent Framework 18/22, 18/22, 17/22; LangGraph 18/24, 16/23, 17/22; CrewAI 19/24 each (other items skipped or errored) |
| V05.2 | What the `invoke_agent` span carries for the evaluation | Its `gen_ai.input.messages` and `gen_ai.output.messages`, one turn per framework | Agent Framework: tool calls and results (`tool_call_response`) in the output; LangGraph: the turn's tool call and result in the input, the answer in the output; CrewAI (before V05.3): the answer only |
| V05.3 | Whether the span's tool-message format changes task adherence | CrewAI with its tool calls and results in the `invoke_agent` output, result parts typed `tool_call_response` (OpenTelemetry) then `tool_result` (Learn's mapping), one run each, 2026-12-21 20:06–20:10 UTC | no change: task_adherence 2/25 both times |
| V05.4 | What the evaluation gives the judge | An output item's `datasource_item`, one per framework (2026-12-22) | for the three frameworks, `tool_calls` holds the turn's tool calls and results (`tool_call` and `tool_result` parts) and `response` the final answer only; the service extracted the tool calls from each framework's spans |
| V05.5 | Task adherence with the tool calls as its response | `evaluation/evaluate_traces.py` (task adherence `response` mapped to `{{item.tool_calls}}`), the nine runs of V05.1 re-scored 2026-12-22 | task_adherence Agent Framework 10/22, 10/22, 4/22; LangGraph 11/24, 11/23, 9/22; CrewAI 8/24, 8/24, 9/24 (turns without a tool call error out: an empty response list). The failures left: the final answer isn't in what the judge sees, or a real gap (q12: an order number guessed from the reference). Same mapping, intent_resolution 23–25/25, tool_call_accuracy Agent Framework 17–18/22, LangGraph 16/22–24, CrewAI 18–20/24 |
| V05.6 | Multi-turn evaluation by conversation ID | `evaluation/evaluate_conversations.py` (preview, `conversation_id_source`, `evaluation_level: conversation`), the 5 two-turn conversations of a run, 2026-12-22 | Foundry found the 5 conversations of each agent by `gen_ai.conversation.id` (`conversation.py`). task_completion, tool_use_quality, coherence: Agent Framework 4/5, 4/5, 5/5 (one answer called the order date a shipping date); LangGraph 5/5, 5/5, 5/5; CrewAI 5/5, 5/5, 5/5 |
| V05.7 | A conversation is rebuilt without repeated messages | The evaluation items' messages | CrewAI's first spans put the whole history in each turn's input, so its conversations showed 3 user messages for 2 turns; after `invoke_agent_span` recorded the turn's new message only: 2 for 2 (2026-12-22) |
| V06.1 | Latency per turn, telemetry on (client side, run 1) | `evaluation/run_questions.py`, 25 turns each | median / p90 / max: Agent Framework 1,521 / 1,968 / 2,765 ms; LangGraph 1,718 / 2,501 / 2,770 ms; CrewAI 2,418 / 4,037 / 7,093 ms |
| V06.2 | Latency with telemetry off and on | Two runs per agent with telemetry on, then two with `TELEMETRY=off` (a temporary setting on the apps), 50 turns each, 2026-12-22 09:57–10:10 UTC | median / p90, on vs off: Agent Framework 1,688 / 2,279 vs 1,740 / 2,820 ms; LangGraph 1,860 / 2,785 vs 1,893 / 2,874 ms; CrewAI 2,178 / 3,309 vs 2,297 / 3,325 ms. No measurable overhead: the model's latency varies more than the difference |
| V06.3 | Telemetry volume | Application Insights `_BilledSize` of each agent's items over the telemetry-on runs (50 turns); the telemetry-off runs sent nothing | per 100 turns: Agent Framework about 3.0 MB, LangGraph about 2.3 MB, CrewAI about 3.8 MB (its model-call content arrives as separate log events) |
| V06.4 | Telemetry volume without the HTTP-client spans | `requests`, `urllib`, `urllib3`, `httpx`, `httpx2` instrumentations off (`HTTP_CLIENTS_OFF`), one run of the 25 turns per agent, 2026-12-23 11:08–11:12 UTC, against 2026-12-22 | items and size for 25 turns: Agent Framework 634 → 458, 761 → 529 KB; LangGraph 467 → 245, 598 → 307 KB; CrewAI 865 → 598, 982 → 637 KB; agent, model, tool and MCP spans unchanged. Per 100 turns: about 2.1, 1.2 and 2.5 MB |
| V07.1 | What reaches Application Insights with capture off | `CAPTURE_MESSAGE_CONTENT=false` (a temporary setting on the apps), one run per agent, 2026-12-22 10:14–10:18 UTC | the same spans, agent IDs, conversation IDs and token counts; no messages and no tool arguments, in the three frameworks |
| V07.2 | Trace evaluation without message content | `evaluation/evaluate_traces.py` on Agent Framework's capture-off run | the run fails: "none contained input/output message content (gen_ai.input.messages / gen_ai.output.messages were empty)". Evaluation needs capture on (D10) |
| V09 | The cost of a day of use, and of an idle day | Cost Management, actual cost of the resource group by meter and day (queried 2026-12-23) | 2026-12-21 (from about 15:00 UTC; 375 turns, 13 evaluation runs): USD 0.89. 2026-12-22 (about 600 turns, 30 evaluation runs, scheduled rules from 12:57 UTC): USD 3.00, of which **Defender for Cloud 1.76** (AI threat protection on model tokens 1.42, containers 0.34: plans enabled on the test subscription, not part of the sample), Log Analytics 0.52, model tokens 0.37, Container Registry 0.22, Container Apps 0.13 (idle replicas). Without the subscription's Defender plans, about USD 1.2 for a day of use. Idle: 2026-12-23 until about 08:00 UTC, USD 0.30 (partial day) |

## 08 — Scheduled (online) evaluation

| # | Check | How | Result |
|---|---|---|---|
| V08.1 | An hourly evaluation rule per external agent | `evaluation/schedule_evaluations.py`: a scheduled trace evaluation keyed on the agent ID, 10 traces per run, the evaluators of `evaluate_traces.py` | 2026-12-22 12:57 UTC: three rules provisioned (`Succeeded`), after the project's identity got Foundry User on the project (without it: "The project managed identity could not access the project") |
| V08.2 | The rules find new traffic | One run of the questions per agent at 2026-12-22 12:57–13:00 UTC, then the rules' runs | the 13:57 UTC run of each rule took 10 of the agent's traces of the previous hour; runs without traffic in their hour are `skipped` ("No trace data found for agent_id …"), 18 of them overnight |
| V08.3 | The scheduled runs score them | The run's output items | 2026-12-22: the items scored nothing; each one held a 401 ("Principal does not have access to API/Operation"). Check the items of a run, not only its status. The judge model is called as the project's identity, which had Foundry User on the project only. Fixed 2026-12-23: Foundry User on the account (`infra/modules/foundry-project`); then traffic at 08:41–08:44 UTC and the 08:56 UTC runs scored 10 traces per agent: intent_resolution 10/10 for each; task_adherence Agent Framework 1/8, LangGraph 4/9, CrewAI 4/10; tool_call_accuracy 8/8, 9/9, 9/10 (turns without a tool call are not scored by the last two). Results on the agent's Monitor tab and the Evaluations page |
