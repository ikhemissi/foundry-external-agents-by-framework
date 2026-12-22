"""Experiment 05: a Foundry trace-based evaluation of one agent's turns in a time window. Collects the operation IDs of
the agent's invoke_agent spans from Application Insights, then runs Foundry's built-in evaluators over those traces,
with the project's model as judge, and prints the run's ID and scores (Learn: cloud-evaluation-deployed-interactions).
    python evaluation/evaluate_traces.py <agent ID> <start, UTC ISO> <end, UTC ISO>
Needs FOUNDRY_PROJECT_ENDPOINT, FOUNDRY_MODEL_DEPLOYMENT_NAME and APPLICATION_INSIGHTS_ID (azd env get-values)."""

import json
import os
import sys
import time

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import TestingCriterionAzureAIEvaluator
from azure.identity import DefaultAzureCredential
from azure.monitor.query import LogsQueryClient

# Evaluators that read the turn's query, response, tool calls and tool definitions from the invoke_agent span.
EVALUATORS = ["intent_resolution", "task_adherence", "tool_call_accuracy"]
TRACE_FIELDS = {
    "query": "{{item.query}}",
    "response": "{{item.response}}",
    "tool_calls": "{{item.tool_calls}}",
    "tool_definitions": "{{item.tool_definitions}}",
}


def trace_ids(credential: DefaultAzureCredential, agent_id: str, start: str, end: str) -> list[str]:
    """The operation IDs of the agent's turns in the window."""
    query = f"""dependencies
| where timestamp between (datetime({start}) .. datetime({end}))
| where tostring(customDimensions["gen_ai.operation.name"]) == "invoke_agent"
| where tostring(customDimensions["gen_ai.agent.id"]) == "{agent_id}"
| distinct operation_Id"""
    response = LogsQueryClient(credential).query_resource(os.environ["APPLICATION_INSIGHTS_ID"], query, timespan=None)
    return [row[0] for table in response.tables for row in table.rows]


# In trace data, {{item.response}} is the final answer only and {{item.tool_calls}} holds the tool calls and their
# results. Task adherence takes no separate tool calls: given the final answer alone, it judged the answers
# unsupported; given the tool calls, it sees what the answers rest on (docs/verification.md, V05.5).
TASK_ADHERENCE_FIELDS = {
    "query": "{{item.query}}",
    "response": "{{item.tool_calls}}",
    "tool_definitions": "{{item.tool_definitions}}",
}


def testing_criteria(judge: str) -> list[TestingCriterionAzureAIEvaluator]:
    return [
        TestingCriterionAzureAIEvaluator(
            type="azure_ai_evaluator",
            name=name,
            evaluator_name=f"builtin.{name}",
            data_mapping=TASK_ADHERENCE_FIELDS if name == "task_adherence" else TRACE_FIELDS,
            initialization_parameters={"model": judge},
        )
        for name in EVALUATORS
    ]


def main(agent_id: str, start: str, end: str) -> None:
    credential = DefaultAzureCredential()
    ids = trace_ids(credential, agent_id, start, end)
    print(f"{agent_id}: {len(ids)} traces between {start} and {end}")
    project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=credential)
    client = project.get_openai_client()
    evaluation = client.evals.create(
        name=f"Trace evaluation {agent_id}",
        data_source_config={"type": "azure_ai_source", "scenario": "traces"},
        testing_criteria=testing_criteria(os.environ["FOUNDRY_MODEL_DEPLOYMENT_NAME"]),
    )
    run = client.evals.runs.create(
        eval_id=evaluation.id,
        name=f"{agent_id} {start}",
        metadata={"agent_id": agent_id, "start_time": start, "end_time": end},
        data_source={"type": "azure_ai_traces", "trace_ids": ids, "lookback_hours": 24},
    )
    while run.status not in ("completed", "failed", "canceled"):
        time.sleep(20)
        run = client.evals.runs.retrieve(run_id=run.id, eval_id=evaluation.id)
    print(json.dumps({"agent_id": agent_id, "eval_id": evaluation.id, "run_id": run.id, "status": run.status}))
    print(json.dumps(run.to_dict().get("per_testing_criteria_results"), indent=1))
    if run.status != "completed":
        print(json.dumps(run.to_dict().get("error"), indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
