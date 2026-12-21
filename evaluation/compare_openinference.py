"""Experiment 03, comparison: the CrewAI agent with OpenInference's CrewAI instrumentation added to the sample's own
telemetry, run locally with the spans printed to the console. Not part of the deployed agent.
    uv run --no-project --python 3.12 --with-requirements services/agent-crewai/requirements.txt \
      --with openinference-instrumentation-crewai==1.1.34 python evaluation/compare_openinference.py > spans.log
Needs MODEL_ENDPOINT, MODEL_DEPLOYMENT and ORDERS_MCP_URL, as the agent does."""

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "services" / "agent-crewai"))
os.environ.pop("APPLICATIONINSIGHTS_CONNECTION_STRING", None)

import telemetry

telemetry.configure()

from openinference.instrumentation.crewai import CrewAIInstrumentor

CrewAIInstrumentor().instrument()

import agent
from conversation import in_conversation

QUESTIONS = ["Until when can I return order 42?", "What is the status of order 999?"]


async def main() -> None:
    for number, question in enumerate(QUESTIONS, start=1):
        conversation_id = f"conv-openinference-{number}"
        with in_conversation(conversation_id):
            print(await agent.answer(question, conversation_id), file=sys.stderr)


asyncio.run(main())
