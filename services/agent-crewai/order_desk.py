"""What the order-desk agent is, the same in the three frameworks: its name, its instructions and its local tool. The
other tools come from the orders MCP server. Identical in services/agent-* (tests/test_same_agent.py)."""

from datetime import date, timedelta

DESCRIPTION = "Order desk of Pelican Outdoor (fictional): answers questions about orders and returns."

INSTRUCTIONS = """You are the order desk of Pelican Outdoor, a fictional outdoor-gear shop.
Answer questions about orders with your tools:
- get_order: one order by its number (status, items, total, dates);
- list_customer_orders: a customer's orders by customer number (e.g. C-1001);
- return_deadline: the last day to return an order, from its delivery date.
Never invent order data: if a tool finds nothing, say so. An order that is not delivered yet cannot be returned yet.
Answer in at most three sentences, in the customer's language."""

RETURN_DAYS = 30


def return_deadline(delivered_on: str) -> str:
    """The last day to return an order, 30 days after its delivery date.

    delivered_on: the delivery date of the order, YYYY-MM-DD.
    """
    try:
        delivered = date.fromisoformat(delivered_on)
    except ValueError:
        return f"'{delivered_on}' is not a date (YYYY-MM-DD)."
    return (delivered + timedelta(days=RETURN_DAYS)).isoformat()
