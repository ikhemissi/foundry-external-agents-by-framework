"""Experiment 08: online evaluation of the three external agents. For each one, an evaluation rule in the Foundry
project scores a sample of the agent's new traces every hour, with the evaluators of evaluate_traces.py. For an
external agent the rule is a scheduled trace evaluation keyed on its agent ID (Learn: continuous-scheduled-
evaluation; per-response continuous evaluation applies to agents Foundry runs). Safe to run again: the rules are
updated in place.
    python evaluation/schedule_evaluations.py
Needs FOUNDRY_PROJECT_ENDPOINT and FOUNDRY_MODEL_DEPLOYMENT_NAME (azd env get-values)."""

import os
import time

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    EvaluationRule,
    EvaluationRuleEventType,
    HourlyRecurrenceSchedule,
    RecurrenceTrigger,
    TraceEvaluationRuleAction,
    TracesEvalRunDataSource,
)
from azure.identity import DefaultAzureCredential
from evaluate_traces import testing_criteria

AGENTS = ["order-desk-maf", "order-desk-langgraph", "order-desk-crewai"]
TRACES_PER_RUN = 10


def schedule(project: AIProjectClient, agent_id: str, judge: str) -> EvaluationRule:
    """The agent's hourly rule, created or updated, once Foundry has provisioned its schedule."""
    evaluation = project.get_openai_client().evals.create(
        name=f"Hourly trace evaluation {agent_id}",
        data_source_config={"type": "azure_ai_source", "scenario": "traces"},
        testing_criteria=testing_criteria(judge),
    )
    rule = project.evaluation_rules.create_or_update(
        id=f"hourly-{agent_id}",
        evaluation_rule=EvaluationRule(
            display_name=f"Hourly trace evaluation of {agent_id}",
            description="Scores a sample of the external agent's traces of the last hour.",
            action=TraceEvaluationRuleAction(
                eval_id=evaluation.id,
                source=TracesEvalRunDataSource(agent_id=agent_id, max_traces=TRACES_PER_RUN, lookback_hours=1),
            ),
            event_type=EvaluationRuleEventType.TIMER_TRIGGER,
            schedule=RecurrenceTrigger(interval=1, schedule=HourlyRecurrenceSchedule()),
            enabled=True,
        ),
    )
    while rule.provisioning_status in ("Creating", "Updating"):
        time.sleep(5)
        rule = project.evaluation_rules.get(id=rule.id)
    return rule


def main() -> None:
    project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
    for agent_id in AGENTS:
        rule = schedule(project, agent_id, os.environ["FOUNDRY_MODEL_DEPLOYMENT_NAME"])
        print(f"{agent_id}: rule {rule.id}, {rule.provisioning_status}, eval {rule.action.eval_id}")


if __name__ == "__main__":
    main()
