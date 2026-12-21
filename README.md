<div align="center">

# External agents in Foundry, by framework

**The same agent built with Agent Framework, LangGraph and CrewAI, running on Azure Container Apps, traced and evaluated in Microsoft Foundry as external agents. Deployed with azd and Terraform.**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg?style=flat-square)](LICENSE)
[![IaC: Terraform](https://img.shields.io/badge/IaC-Terraform-623CE4?style=flat-square&logo=terraform)](infra)
[![Deploy: azd](https://img.shields.io/badge/deploy-azd-0078D4?style=flat-square)](azure.yaml)

[**Why**](#why-this-sample) · [**How it works**](#how-it-works) · [**Quick start**](#quick-start) · [**Cost**](#cost) · [**Documentation**](#documentation)

</div>

> **Status:** in progress. The design is in [the decisions](docs/DECISIONS.md); what is checked, how and when, in [the verification table](docs/verification.md).

![TODO: what the overview shows, in one or two sentences, for screen readers](docs/overview.svg)

## Why this sample

Most agents are built with a framework of the team's choice and run on the team's own compute. Microsoft Foundry can
observe and evaluate such agents without hosting them: the agent sends OpenTelemetry spans to the Application Insights
connected to the Foundry project, it is registered as an **external agent**, and Foundry's trace view and trace-based
evaluations then find its traces by agent ID
([Learn](https://learn.microsoft.com/azure/foundry/agents/how-to/register-external-agent)). What each framework needs
for that is not the same: this sample builds the same agent three times and shows the difference.

## What it shows

- The same agent built with **Microsoft Agent Framework**, **LangGraph** and **CrewAI**, side by side: only
  `agent.py` and `telemetry.py` differ between the three.
- What each framework needs to send Foundry an `invoke_agent` span with `gen_ai.agent.id`: nothing extra for Agent
  Framework, one option for LangGraph, a span opened by hand for CrewAI.
- One registration per agent as an external agent, from an azd postdeploy step.
- Multi-turn conversations traced with one `gen_ai.conversation.id`, whatever the framework.
- Keyless model calls (managed identities, Foundry User) and Entra-only telemetry to Application Insights.

The scenario: the order desk of Pelican Outdoor, a fictional outdoor-gear shop, answering questions about fictional
orders (order 42, reference `PELICAN-4410`).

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

## What runs where

| Folder | What it holds |
|---|---|
| `docs/` | Decisions, verification, the overview image |
| `services/agent-maf/`, `services/agent-langgraph/`, `services/agent-crewai/` | The same agent in three frameworks: `main.py` (HTTP), `order_desk.py` (instructions and local tool) and `conversation.py` are identical; `agent.py` and `telemetry.py` are each framework's own |
| `services/orders-mcp/` | The orders MCP server (fictional orders, read-only) |
| `evaluation/` | The 20 questions, the script that sends them to an agent, and the KQL query that counts the agents' spans |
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
`-langgraph`, `-crewai`) → **Traces**. Spans take a few minutes to arrive.

## Design notes

- **The same agent, three times** ([D1](docs/DECISIONS.md)): the shared files are checked to be identical, so a diff
  of two agents shows exactly what the framework needs.
- **External agents, not hosted ones** ([D2](docs/DECISIONS.md)): Foundry stores only a registration; the agents keep
  their own runtime and endpoint.
- **One telemetry setup** ([D3](docs/DECISIONS.md)): the Microsoft OpenTelemetry distro in all three; for CrewAI, which
  it doesn't instrument, the agent span is opened by hand.
- **One conversation ID on every span** ([D4](docs/DECISIONS.md)), for multi-turn evaluation.
- **The same model API** ([D5](docs/DECISIONS.md)): Chat Completions with `reasoning_effort: none`, keyless.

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
| [Security](SECURITY.md) | How to report a vulnerability, and how to use the sample safely |
| [AGENTS.md](AGENTS.md) | How the sample is built, for people and coding agents |

## Versions and preview notes

Dated, factual and neutral: pre-release packages, settings in preview, what depends on the tenant or the region.

- External agents and trace-based evaluation: as documented on 2026-12-16
  ([Learn](https://learn.microsoft.com/azure/foundry/agents/how-to/register-external-agent)).
- `gpt-6-luna` 2026-09-22 with function tools on Chat Completions: `reasoning_effort: none` (observed 2026-12-21, see
  [verification](docs/verification.md) V00.5).
- CrewAI: no instrumentation in the Microsoft OpenTelemetry distro 1.6.1; the agent span is added by the sample.

## Clean up

`azd down --purge` deletes the resource group and everything in it.

## Cost

TODO: measured, per day and per month, with the date (Cost Management), and the list prices it compares with. Prices go here, not in the overview image.

## License

[MIT](LICENSE)
