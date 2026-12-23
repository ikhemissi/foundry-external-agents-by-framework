<div align="center">

# External agents in Foundry, by framework

**Microsoft Foundry external agents in practice: trace and evaluate agents that run outside Foundry, on demand and on a schedule. Shown with Agent Framework, LangGraph and CrewAI on Container Apps, deployed with azd and Terraform.**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg?style=flat-square)](LICENSE)
[![IaC: Terraform](https://img.shields.io/badge/IaC-Terraform-623CE4?style=flat-square&logo=terraform)](infra)
[![Deploy: azd](https://img.shields.io/badge/deploy-azd-0078D4?style=flat-square)](azure.yaml)

[**What and why**](#what-external-agents-are) · [**Screenshots**](#what-it-looks-like-in-foundry) · [**How it works**](#how-it-works) · [**Quick start**](#quick-start) · [**Cost**](#cost) · [**Documentation**](#documentation)

</div>

![Three agents built with Agent Framework, LangGraph and CrewAI run on your own compute, call the tools of an orders MCP server next to them, and send OpenTelemetry spans with their agent ID to Application Insights; the Foundry project, where each agent is registered once under its agent ID, reads the spans to show every agent's traces in one place and to evaluate them on demand and every hour, with the Foundry model as judge](docs/overview.svg)

## What external agents are

An **external agent** is an agent that runs outside Foundry, on your own compute, in any framework, and that Foundry
still observes and evaluates. Foundry doesn't host it, call it or sit in its path: the agent keeps its runtime, its
endpoint and its identity, and only shares its telemetry
([Learn](https://learn.microsoft.com/azure/foundry/agents/how-to/register-external-agent)).

It takes three steps:

1. **The agent sends OpenTelemetry spans** to the Application Insights resource connected to the Foundry project, with
   its agent ID on each turn (`gen_ai.agent.id`).
2. **You register it once** in the Foundry project, under that agent ID (one API call; here, an azd postdeploy step).
3. **Foundry matches the spans to the registration**: the agent gets a trace view in Foundry, and its real traffic
   can be evaluated, on demand or on a schedule.

## What you get

- **One place for every agent's traces and evaluations,** whatever the framework or the host. In this sample, 25 of
  25 turns of each of the three agents were matched to their registration.
- **Evaluation of real traffic, without building a dataset:** Foundry's evaluators run on the recorded turns, one by
  one or as whole conversations, on demand (offline) or every hour on a sample of new traces (online).
- **No migration:** no change to the agent's hosting, endpoint, identity or network path.
- **Little code:** nothing Foundry-specific for Agent Framework, one option for LangGraph, a span helper for CrewAI.
- **Little overhead:** no measurable latency added, about 1–2.5 MB of telemetry per 100 turns.

What it doesn't do: control the agent. Foundry sees what the agent reports, after the fact; it doesn't authenticate
its callers, filter its traffic or stop it. Those stay with your platform, or come with hosting the agent in Foundry.

## What it looks like in Foundry

Screenshots of this sample's project, December 2026.

**One list for every agent,** whatever the framework: the three agents, registered as External.

![The Foundry Agents page listing order-desk-crewai, order-desk-langgraph and order-desk-maf, each Running and of type External](docs/images/agents-list.png)

**Every turn as a trace:** the HTTP request, the agent, its model calls and its tool calls, with the inputs and outputs
of each step.

![A trace of the LangGraph agent: POST /chat, invoke_agent, two chat calls and an execute_tool get_order call, with the system message, the user input and the tool call shown on the right](docs/images/trace-detail.png)

**Monitoring without a dashboard to build:** runs, tokens, tool calls and error rate per agent.

![The Monitor tab of order-desk-langgraph: charts of agent runs, runs and tokens, tool calls and request error rate over a week](docs/images/monitor.png)

**Online evaluation:** an hourly rule scores a sample of the new traces, and skips the hours without traffic.

![The runs of the hourly trace evaluation of order-desk-langgraph: skipped runs in hours without traffic, and scored runs with intent resolution, task adherence and tool call accuracy](docs/images/scheduled-evaluation-runs.png)

**Results per turn:** each evaluated turn with its question, answer, conversation, trace and scores.

![The results of one scheduled run: overall scores per evaluator, then one row per turn with the query, the response, the conversation ID, the trace ID and the intent resolution score](docs/images/scheduled-run-results.png)

## External, hosted or neither

The same Agent Framework agent, three ways.

| | No integration | External agent (this sample) | Hosted agent in Foundry |
|---|---|---|---|
| Where it runs | Your compute | **Your compute**, any cloud or on-premises | Foundry, a Microsoft-managed sandbox per session |
| What you change | Nothing | **Add OpenTelemetry and one registration** | Package the agent for Foundry's hosting (Responses or Invocations) |
| Traces in Foundry | No (Application Insights only) | **Yes**, per agent | Yes, built in |
| Evaluations in Foundry | No | **Yes, on recorded traffic:** on demand (turns and conversations) and scheduled (a sample of new turns every hour) | Yes, also on each response as it completes (continuous), by calling the agent with a dataset, and red teaming |
| Identity | Your host's | Your host's; the registration creates an Entra Agent ID the agent doesn't use | Its own Entra Agent ID, used for every call |
| Who may call it | Your endpoint's rules | Your endpoint's rules | Foundry's endpoint: Entra authentication and Foundry roles |
| Controls on what it does | Yours | Yours: Foundry observes, it doesn't block | Foundry's: egress rules, toolbox authentication, Microsoft 365 publishing |

Sources: Learn [external agents](https://learn.microsoft.com/azure/foundry/agents/how-to/register-external-agent),
[hosted agents](https://learn.microsoft.com/azure/foundry/agents/concepts/hosted-agents),
[hosted agent permissions](https://learn.microsoft.com/azure/foundry/agents/concepts/hosted-agent-permissions),
[scheduled and continuous evaluation](https://learn.microsoft.com/azure/foundry/observability/how-to/continuous-scheduled-evaluation),
[AI red teaming](https://learn.microsoft.com/azure/foundry/concepts/ai-red-teaming-agent),
[hosted agent egress](https://learn.microsoft.com/azure/foundry/agents/how-to/govern-hosted-agent-egress-azure-policy)
(December 2026); this sample's [verification](docs/verification.md).

**Choose external agents** when the agent must stay where it is (another cloud, Kubernetes, an existing platform, a
framework Foundry doesn't host) and you want Foundry's traces and evaluations for it. **Choose a hosted agent** when
you also want Foundry to run, secure and publish it. **Neither** leaves tracing and evaluation to your own tools.

## What it shows

- The same agent built with **Microsoft Agent Framework**, **LangGraph** and **CrewAI**, side by side: only
  `agent.py` and `telemetry.py` differ between the three.
- What each framework needs to send Foundry an `invoke_agent` span with `gen_ai.agent.id`: nothing extra for Agent
  Framework, one option for LangGraph, a span opened by hand for CrewAI.
- One registration per agent as an external agent, from an azd postdeploy step.
- Multi-turn conversations traced with one `gen_ai.conversation.id`, whatever the framework.
- Evaluation of the agents' recorded traffic: on demand (turns and whole conversations) and every hour on a sample of
  new traces (an evaluation rule per agent).
- Keyless model calls (managed identities, Foundry User) and Entra-only telemetry to Application Insights.

The scenario: the order desk of Pelican Outdoor, a fictional outdoor-gear shop, answering questions about fictional
orders (order 42, reference `PELICAN-4410`).

### The three frameworks side by side

| | Agent Framework | LangGraph | CrewAI |
|---|---|---|---|
| What the agent needs for Foundry | Nothing: the agent ID comes from `Agent(id=…)` | One distro option (`agent_id`) | A span helper: agent and tool spans by hand (the distro doesn't cover CrewAI) |
| Telemetry code | 26 lines | 26 lines | [96 lines](docs/crewai-telemetry.md) (OpenInference and CrewAI's own tracing compared) |
| Turns matched in Foundry | 25/25 | 25/25 | 25/25 |
| Trace evaluation, 3 runs: intent · task adherence¹ · tool calls | 23–25/25 · 4–10/22 · 17–18/22 | 23–25/25 · 9–11/22–24 · 16/22–24 | 24–25/25 · 8–9/24 · 18–20/24 |
| Conversations, 5: completion · tool use · coherence | 4/5 · 4/5 · 5/5 | 5/5 · 5/5 · 5/5 | 5/5 · 5/5 · 5/5 |
| Hourly rule, 10 new traces: intent · task adherence¹ · tool calls | 10/10 · 1/8 · 8/8 | 10/10 · 4/9 · 9/9 | 10/10 · 4/10 · 9/10 |
| Latency median, telemetry on / off | 1.69 / 1.74 s | 1.86 / 1.89 s | 2.18 / 2.30 s |
| Telemetry per 100 turns | about 2.1 MB | about 1.2 MB | about 2.5 MB |

¹ Judged on the trace's tool calls ([D11](docs/DECISIONS.md)). All three run with their Container Apps managed
identity, and set `reasoning_effort: none` for the model ([D5](docs/DECISIONS.md)). Details and dates:
[verification](docs/verification.md); what each framework needed in this sample:
[framework pitfalls](docs/framework-pitfalls.md).

## How it works

Each agent runs in its own container app with its own managed identity and agent ID. It calls the model with that
identity, the orders MCP server inside the Container Apps environment, and sends its spans to Application Insights.
Foundry reads the spans of the agents registered in the project; it doesn't call the agents.

```mermaid
flowchart LR
    caller(["Caller<br/>(deployer's address only)"]) --> agents["Order-desk agent ×3<br/>Agent Framework · LangGraph · CrewAI<br/>(Container Apps)"]
    agents -->|"managed identity"| model["Foundry model<br/>gpt-6-luna"]
    agents --> mcp["Orders MCP server<br/>(internal)"]
    agents -->|"OpenTelemetry spans,<br/>managed identity"| appi["Application Insights"]
    foundry["Foundry project<br/>3 external agents"] -->|"reads traces by agent ID"| appi
    deployer(["Deployer"]) -->|"registers the agents<br/>(postdeploy)"| foundry
```

## Agents outside Azure

An external agent never talks to Foundry at run time. It sends its spans to the Application Insights resource
connected to the Foundry project; Foundry reads them from there, with the project's own identity, and matches them to
the registration by agent ID. The registration is a single API call, made once from anywhere.

```mermaid
flowchart LR
    agent["Agent<br/>(any host)"] -->|"1. spans, to the<br/>ingestion endpoint"| appi["Application Insights"]
    deployer["Deployer"] -->|"2. registers the agent ID once"| foundry["Foundry project"]
    foundry -->|"3. reads the spans by agent ID<br/>(project's identity)"| appi
```

What the agent needs to send depends on the Application Insights resource
([Learn](https://learn.microsoft.com/azure/azure-monitor/app/azure-ad-authentication)):

| Application Insights | The agent sends | Who can send |
|---|---|---|
| Local authentication off (this sample) | the connection string (it names the endpoint and the resource) and an Entra token | an Entra identity with Monitoring Metrics Publisher on the resource |
| Local authentication on | the connection string alone | anyone who has the connection string |

The Entra identity, by where the agent runs:

- **Azure:** a managed identity (this sample: one per container app, `DefaultAzureCredential` in `telemetry.py`).
- **A server connected with Azure Arc:** the server's managed identity
  ([Learn](https://learn.microsoft.com/azure/azure-arc/servers/managed-identity-authentication)).
- **On-premises, another cloud, Kubernetes:** a service principal, with a federated credential where the platform
  issues tokens, such as a Kubernetes cluster's OIDC issuer
  ([Learn](https://learn.microsoft.com/entra/workload-id/workload-identity-federation)), or a certificate.
- **Many agents:** an OpenTelemetry Collector next to them that holds one identity and forwards their spans.

The network path is outbound HTTPS to the ingestion endpoint, or private through Azure Monitor Private Link
([Learn](https://learn.microsoft.com/azure/azure-monitor/logs/private-link-security)) over a VPN or ExpressRoute.
This sample runs its agents on Container Apps only; the other hosts follow the same steps and weren't tested here.

## What runs where

| Folder | What it holds |
|---|---|
| `docs/` | Decisions, verification, the overview image |
| `services/agent-maf/`, `services/agent-langgraph/`, `services/agent-crewai/` | The same agent in three frameworks: `main.py` (HTTP), `order_desk.py` (instructions and local tool) and `conversation.py` are identical; `agent.py` and `telemetry.py` are each framework's own |
| `services/orders-mcp/` | The orders MCP server (fictional orders, read-only) |
| `evaluation/` | The 20 questions and the script that sends them to an agent; on-demand trace and conversation evaluations (`evaluate_traces.py`, `evaluate_conversations.py`); the hourly evaluation rules (`schedule_evaluations.py`); the KQL query that counts the agents' spans |
| `infra/agents.tf` | The sample's own resources: the four container apps, their identities and roles |
| `infra/scripts/register_external_agents.py` | The external-agent registrations (run by `infra/hooks/postdeploy/`) |
| `infra/` | The infrastructure: one Terraform root, its modules and azd hooks |

## Quick start

Prerequisites:

- An Azure subscription where you can create resource groups and role assignments (Owner, or Contributor and User
  Access Administrator).
- Azure CLI, Azure Developer CLI (1.41 or later), Terraform 1.15, uv, Python 3.12; no local Docker (images are built in
  the registry).
- Model quota in the region for `gpt-6-luna` (checked before provisioning).

The infrastructure is one Terraform root (`infra/`), one file per part, built from the modules in `infra/modules/`. azd runs the steps of `infra/hooks/<event>/` around it (state backend and quota check before, configuration after, a clean teardown).

```bash
az login && azd auth login
azd env new foundry-external-agents-by-framework --location francecentral
azd env set RESOURCE_TAGS "key=value,key=value"   # tags your tenant's policies require, if any
azd hooks run preprovision                        # remote state backend and model quota: once before the first preview
azd provision --preview                           # read the plan
azd up                                            # provision, then deploy the services
```

Later changes: `azd provision --preview`, read the plan, then `azd provision`.

Tear it down with `azd down --purge` (see [Clean up](#clean-up)).

## Daily use

```bash
curl -s "$(azd env get-value AGENT_MAF_URL)/chat" -H 'content-type: application/json' \
  -d '{"message": "Until when can I return order 42?"}'
python3 evaluation/run_questions.py "$(azd env get-value AGENT_LANGGRAPH_URL)" langgraph   # the 20 questions
```

Then, in the [Foundry portal](https://ai.azure.com): the project → **Build** → **Agents** → `order-desk-maf` (or
`-langgraph`, `-crewai`) → **Traces**. Spans take a few minutes to arrive. The list filters by day; to find a run by
time, sort by **Created at**, or query Application Insights with `evaluation/spans-by-agent.kql`. A turn that called
tools shows them under its `invoke_agent` span (ask "Until when can I return order 42?" to see two).

Evaluate the recorded traffic (with the values of `azd env get-values` exported):

```bash
python3 evaluation/evaluate_traces.py order-desk-maf <start UTC> <end UTC>                # turns, on demand
python3 evaluation/evaluate_conversations.py order-desk-maf evaluation/results-maf.jsonl  # whole conversations
python3 evaluation/schedule_evaluations.py   # an hourly rule per agent; results on the agent's Monitor tab
```

Each needs `azure-ai-projects`, `azure-identity` and `azure-monitor-query` (see the scripts' headers). The hourly
rules spend judge tokens only when the hour had traffic; disable them when you're done.

## Design notes

- **The same agent, three times** ([D1](docs/DECISIONS.md)): the shared files are checked to be identical, so a diff
  of two agents shows exactly what the framework needs.
- **External agents, not hosted ones** ([D2](docs/DECISIONS.md)): Foundry stores only a registration; the agents keep
  their own runtime and endpoint.
- **One telemetry setup** ([D3](docs/DECISIONS.md)): the Microsoft OpenTelemetry distro in all three; for CrewAI, which
  it doesn't instrument, the agent span is opened by hand.
- **One conversation ID on every span** ([D4](docs/DECISIONS.md)), for multi-turn evaluation.
- **The same model API** ([D5](docs/DECISIONS.md)): Chat Completions with `reasoning_effort: none`, keyless.
- **Task adherence on the tool calls** ([D11](docs/DECISIONS.md)): in trace data the response is the final answer
  only; task adherence needs the tool calls to see what an answer rests on.
- **The registration's Entra Agent ID stays unused** ([D12](docs/DECISIONS.md)): the agents keep their managed identity.
- **The Foundry project's identity is Foundry User on the account:** scheduled evaluations run as the project and call
  the judge model with that identity ([V08.3](docs/verification.md)).

## Tech stack

| Technology | Role | Version |
|---|---|---|
| Microsoft Agent Framework (`agent-framework-core`) | Agent, MCP client | 1.29.0 (2026-12-21) |
| LangGraph, LangChain, `langchain-mcp-adapters` | Agent graph, MCP client | 1.3.5, 1.7.1, 0.3.2 (2026-12-21) |
| CrewAI | Agent, MCP client | 1.15.54 (2026-12-21) |
| Microsoft OpenTelemetry distro (`microsoft-opentelemetry`) | Spans to Application Insights | 1.6.1 (2026-12-21) |
| `azure-ai-projects` | External-agent registration | 2.12.1 (2026-12-21) |
| MCP Python SDK | Orders MCP server | 2.4.0 (2026-12-21) |
| Azure Container Apps, Microsoft Foundry, Application Insights | Hosting, model and agent registry, traces | 2026-12-21 |
| Terraform, azd | Infrastructure and deployment | 1.15.8, 1.41.0 |

## Documentation

| Document | Content |
|---|---|
| [Decisions](docs/DECISIONS.md) | Each design choice and why |
| [Verification](docs/verification.md) | What was checked, how and when |
| [Framework pitfalls](docs/framework-pitfalls.md) | What each framework needed in this sample |
| [Security](SECURITY.md) | How to report a vulnerability, and how to use the sample safely |
| [AGENTS.md](AGENTS.md) | How the sample is built, for people and coding agents |

## Versions and preview notes

Dated, factual and neutral: pre-release packages, settings in preview, what depends on the tenant or the region.

- External agents and trace-based evaluation: as documented on 2026-12-16
  ([Learn](https://learn.microsoft.com/azure/foundry/agents/how-to/register-external-agent)).
- `gpt-6-luna` 2026-09-22 with function tools on Chat Completions: `reasoning_effort: none` (observed 2026-12-21, see
  [verification](docs/verification.md) V00.5).
- CrewAI: no instrumentation in the Microsoft OpenTelemetry distro 1.6.1; the agent span is added by the sample.
- Trace and conversation evaluation use preview data sources (`azure_ai_traces`, `azure_ai_trace_data_source_preview`),
  as documented on 2026-12-16
  ([Learn](https://learn.microsoft.com/azure/foundry/observability/how-to/cloud-evaluation-deployed-interactions)).
- Scheduled evaluation of an external agent: a scheduled trace evaluation keyed on its agent ID; per-response
  continuous evaluation applies to agents Foundry runs
  ([Learn](https://learn.microsoft.com/azure/foundry/observability/how-to/continuous-scheduled-evaluation)).

## Clean up

`azd down --purge` deletes the resource group and everything in it. The three external-agent registrations and the
hourly evaluation rules live in the Foundry project, so they go with it.

## Cost

Measured with Cost Management (actual cost of the resource group, [V09](docs/verification.md)), December 2026:

| Day | Use | Cost (USD) |
|---|---|---|
| A day of use | about 600 turns, 30 evaluation runs, hourly evaluation rules | about 1.2: Log Analytics 0.52, model tokens 0.37, Container Registry 0.22, Container Apps 0.13 |
| Idle | no traffic; the hourly rules skip | about 0.3 for 8 hours (Container Apps idle replicas, registry, Log Analytics) |

Defender for Cloud plans enabled on a subscription add their own charges (here 1.76 on the day of use, mostly AI threat
protection on model tokens). Evaluations use the judge model's tokens; telemetry adds about 1–2.5 MB of Application
Insights ingestion per 100 turns ([V06.4](docs/verification.md)).

## License

[MIT](LICENSE)
