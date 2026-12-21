"""Puts the conversation's ID on every span of a turn (gen_ai.conversation.id), whatever the framework, so that Foundry
can evaluate a whole conversation, not only one turn. Identical in services/agent-* (tests/test_same_agent.py)."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from opentelemetry.context import Context
from opentelemetry.sdk.trace import Span, SpanProcessor

CONVERSATION_ID = "gen_ai.conversation.id"
_current_conversation: ContextVar[str | None] = ContextVar("conversation_id", default=None)


class ConversationIdProcessor(SpanProcessor):
    """Adds the current conversation's ID to each span when it starts, unless the framework already set one."""

    def on_start(self, span: Span, parent_context: Context | None = None) -> None:
        conversation_id = _current_conversation.get()
        if conversation_id and CONVERSATION_ID not in (span.attributes or {}):
            span.set_attribute(CONVERSATION_ID, conversation_id)


@contextmanager
def in_conversation(conversation_id: str) -> Iterator[None]:
    """The spans started inside this block belong to the conversation."""
    token = _current_conversation.set(conversation_id)
    try:
        yield
    finally:
        _current_conversation.reset(token)
