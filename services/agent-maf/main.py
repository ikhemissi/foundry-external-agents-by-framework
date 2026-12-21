"""HTTP front of the order-desk agent: POST /chat answers one turn of a conversation, GET /health. Identical in
services/agent-* (tests/test_same_agent.py): what differs between the frameworks is agent.py and telemetry.py."""

import uuid

import telemetry

# Before the framework is imported, so that its instrumentation applies (Learn: register-external-agent).
telemetry.configure()

import agent
from conversation import in_conversation
from fastapi import FastAPI
from pydantic import BaseModel, Field


class Turn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = Field(default=None, max_length=100)


class Answer(BaseModel):
    reply: str
    conversation_id: str


app = FastAPI(title=f"Order desk ({telemetry.AGENT_ID})")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat")
async def chat(turn: Turn) -> Answer:
    conversation_id = turn.conversation_id or f"conv-{uuid.uuid4().hex[:12]}"
    with in_conversation(conversation_id):
        reply = await agent.answer(turn.message, conversation_id)
    return Answer(reply=reply, conversation_id=conversation_id)
