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

## 03 — CrewAI agent (in progress)

| # | Check | How | Result |
|---|---|---|---|
| V03.1 | The distro instruments CrewAI | Its supported list (`_SUPPORTED_INSTRUMENTED_LIBRARIES`, 1.6.1) | no: `langchain`, `openai`, `openai_agents`, `semantic_kernel`, `agent_framework` |
| V03.2 | Each turn is an `invoke_agent` span with the agent ID | `spans-by-agent.kql` | 25 of 25 turns, from the span opened in `telemetry.invoke_agent_span` |
| V03.3 | Model calls appear | Same query | 55 `chat` spans (the distro's OpenAI instrumentation) with token counts, **without messages**: `enable_sensitive_data` applies to LangChain and Agent Framework only; to do |
| V03.4 | Tool calls appear | Same query | **no `execute_tool` spans yet**; to do, then OpenInference as a comparison (D7) |
| V03.5 | Lines of telemetry code | `services/agent-crewai/telemetry.py` | 44 code lines: the setup of 01 plus 21 for the `invoke_agent` span |

## 04 — Registration and trace matching

| # | Check | How | Result |
|---|---|---|---|
| V04.1 | The three agents are registered as external agents | `infra/scripts/register_external_agents.py` (postdeploy step), run twice | 2026-12-21: registered; the second run changed nothing |
| V04.2 | Share of turns Foundry can match to an agent | `invoke_agent` spans whose `gen_ai.agent.id` is a registered name, over turns sent | 25 of 25 for each agent (100%) |
| V04.3 | Turns of a conversation share an ID | `gen_ai.conversation.id` on `invoke_agent` spans | 25 of 25 for each agent (`conversation.py`, the same in the three) |
| V04.4 | The traces appear in Foundry's trace view | Foundry portal → Build → Agents → the agent → Traces | pending: the owner checks in the portal |
| V04.5 | What appears without registration | An agent ID that isn't registered | pending |

## 05–07 — Evaluation, overhead, content capture

| # | Check | How | Result |
|---|---|---|---|
| V05 | Trace-based evaluation per agent, three runs | Foundry trace evaluation over each agent's traces | pending |
| V06.1 | Latency per turn, telemetry on (client side, run 1) | `evaluation/run_questions.py`, 25 turns each | median / p90 / max: Agent Framework 1,521 / 1,968 / 2,765 ms; LangGraph 1,718 / 2,501 / 2,770 ms; CrewAI 2,418 / 4,037 / 7,093 ms |
| V06.2 | Latency with telemetry off | Same run without a connection string | pending |
| V07 | What reaches Application Insights with capture on and off | `CAPTURE_MESSAGE_CONTENT` | pending |
| V08 | The cost of an idle day, and of a day of use | Cost Management, by meter and day | pending |
