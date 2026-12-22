"""Experiment 05, multi-turn: a Foundry conversation-level evaluation of one agent's two-turn conversations (questions
q16 to q20), found in Application Insights by their gen_ai.conversation.id (Learn: cloud-evaluation-deployed-
conversations, preview). The conversation IDs come from a results file of run_questions.py.
    python evaluation/evaluate_conversations.py <agent ID> <results.jsonl>
Needs FOUNDRY_PROJECT_ENDPOINT and FOUNDRY_MODEL_DEPLOYMENT_NAME (azd env get-values)."""

import json
import os
import sys
import time
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import TestingCriterionAzureAIEvaluator
from azure.identity import DefaultAzureCredential

EVALUATORS = ["task_completion", "tool_use_quality", "coherence"]


def multi_turn_conversations(results: Path) -> list[str]:
    """The IDs of the conversations that had a second turn."""
    records = [json.loads(line) for line in results.read_text().splitlines() if line.strip()]
    return sorted({record["conversation_id"] for record in records if record["turn"] == 2})


def main(agent_id: str, results: str) -> None:
    conversation_ids = multi_turn_conversations(Path(results))
    print(f"{agent_id}: {len(conversation_ids)} conversations")
    judge = os.environ["FOUNDRY_MODEL_DEPLOYMENT_NAME"]
    project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
    client = project.get_openai_client()
    evaluation = client.evals.create(
        name=f"Conversation evaluation {agent_id}",
        data_source_config={"type": "azure_ai_source", "scenario": "traces"},
        testing_criteria=[
            TestingCriterionAzureAIEvaluator(
                type="azure_ai_evaluator",
                name=name,
                evaluator_name=f"builtin.{name}",
                data_mapping={"messages": "{{item.messages}}"},
                initialization_parameters={"model": judge},
            )
            for name in EVALUATORS
        ],
    )
    run = client.evals.runs.create(
        eval_id=evaluation.id,
        name=f"{agent_id} conversations",
        data_source={
            "type": "azure_ai_trace_data_source_preview",
            "trace_source": {
                "type": "conversation_id_source",
                "conversation_ids": conversation_ids,
                "lookback_hours": 48,
            },
        },
        extra_body={"evaluation_level": "conversation"},
    )
    while run.status not in ("completed", "failed", "canceled"):
        time.sleep(20)
        run = client.evals.runs.retrieve(run_id=run.id, eval_id=evaluation.id)
    print(json.dumps({"agent_id": agent_id, "eval_id": evaluation.id, "run_id": run.id, "status": run.status}))
    print(json.dumps(run.to_dict().get("per_testing_criteria_results"), indent=1))
    if run.status != "completed":
        print(json.dumps(run.to_dict().get("error"), indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
