"""The MCP endpoint as an agent sees it: initialize, list the tools, call them."""

import json

import pytest
import server
from starlette.testclient import TestClient

HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


@pytest.fixture
def client():
    with TestClient(server.create_app()) as test_client:
        yield test_client


def rpc(client, method, params=None):
    message = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    response = client.post("/mcp", json=message, headers=HEADERS)
    assert response.status_code == 200, response.text
    return response.json()["result"]


def call_tool(client, name, arguments):
    """The tool's result as the model reads it: JSON text, one content item per returned value."""
    content = rpc(client, "tools/call", {"name": name, "arguments": arguments})["content"]
    values = [json.loads(item["text"]) for item in content]
    return values[0] if len(values) == 1 else values


def test_health_answers_ok(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_the_two_read_tools_are_listed(client):
    tools = rpc(client, "tools/list")["tools"]
    assert sorted(tool["name"] for tool in tools) == ["get_order", "list_customer_orders"]


def test_order_42_is_the_delivered_tent(client):
    order = call_tool(client, "get_order", {"order_id": 42})
    assert order["reference"] == "PELICAN-4410" and order["delivered_on"] == "2026-12-03"


def test_an_unknown_order_returns_an_error_to_repeat(client):
    assert call_tool(client, "get_order", {"order_id": 999}) == {"error": "No order 999."}


def test_a_customers_orders_come_newest_first(client):
    result = call_tool(client, "list_customer_orders", {"customer_id": "c-1001"})
    assert [order["order_id"] for order in result] == [43, 42]
