"""The conversation-ID span processor: the spans of a turn carry the conversation's ID, and only those spans.
conversation.py is identical in the three agents (test_same_agent.py), so one copy is tested."""

import sys
from pathlib import Path

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

sys.path.insert(0, str(Path(__file__).parent.parent / "services" / "agent-maf"))
from conversation import CONVERSATION_ID, ConversationIdProcessor, in_conversation


@pytest.fixture
def exporter():
    return InMemorySpanExporter()


@pytest.fixture
def tracer(exporter):
    provider = TracerProvider()
    provider.add_span_processor(ConversationIdProcessor())
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider.get_tracer(__name__)


def finished_span(exporter, name):
    return next(span for span in exporter.get_finished_spans() if span.name == name)


def test_a_span_started_in_a_conversation_gets_its_id(tracer, exporter):
    with in_conversation("conv-1"), tracer.start_as_current_span("turn"):
        pass

    assert finished_span(exporter, "turn").attributes[CONVERSATION_ID] == "conv-1"


def test_a_span_started_outside_a_conversation_gets_no_id(tracer, exporter):
    with tracer.start_as_current_span("outside"):
        pass

    assert CONVERSATION_ID not in finished_span(exporter, "outside").attributes


def test_a_span_that_already_has_an_id_keeps_it(tracer, exporter):
    already_set = {CONVERSATION_ID: "framework-conv"}
    with in_conversation("conv-1"), tracer.start_as_current_span("framework", attributes=already_set):
        pass

    assert finished_span(exporter, "framework").attributes[CONVERSATION_ID] == "framework-conv"


def test_spans_started_after_the_conversation_get_no_id(tracer, exporter):
    with in_conversation("conv-1"), tracer.start_as_current_span("during"):
        pass

    with tracer.start_as_current_span("after"):
        pass

    assert finished_span(exporter, "during").attributes[CONVERSATION_ID] == "conv-1"
    assert CONVERSATION_ID not in finished_span(exporter, "after").attributes
