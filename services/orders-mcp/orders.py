"""The fictional orders of Pelican Outdoor, an outdoor-gear shop: the data behind the orders MCP server. Read-only and in
memory, so that every run of the evaluation dataset sees the same orders."""

ORDERS: dict[int, dict] = {
    42: {
        "order_id": 42,
        "customer_id": "C-1001",
        "reference": "PELICAN-4410",
        "status": "delivered",
        "items": ["2-person tent", "sleeping bag"],
        "total_eur": 389.90,
        "ordered_on": "2026-11-28",
        "delivered_on": "2026-12-03",
    },
    43: {
        "order_id": 43,
        "customer_id": "C-1001",
        "reference": "PELICAN-4417",
        "status": "shipped",
        "items": ["headlamp"],
        "total_eur": 34.50,
        "ordered_on": "2026-12-15",
        "delivered_on": None,
    },
    51: {
        "order_id": 51,
        "customer_id": "C-1002",
        "reference": "PELICAN-4502",
        "status": "processing",
        "items": ["hiking boots", "wool socks"],
        "total_eur": 164.00,
        "ordered_on": "2026-12-19",
        "delivered_on": None,
    },
    58: {
        "order_id": 58,
        "customer_id": "C-1003",
        "reference": "PELICAN-4588",
        "status": "cancelled",
        "items": ["camping stove"],
        "total_eur": 79.00,
        "ordered_on": "2026-12-01",
        "delivered_on": None,
    },
    60: {
        "order_id": 60,
        "customer_id": "C-1003",
        "reference": "PELICAN-4601",
        "status": "delivered",
        "items": ["rain jacket"],
        "total_eur": 129.00,
        "ordered_on": "2026-10-20",
        "delivered_on": "2026-10-24",
    },
}


def get_order(order_id: int) -> dict:
    """The order, or an error the agent can repeat to the customer."""
    order = ORDERS.get(order_id)
    if order is None:
        return {"error": f"No order {order_id}."}
    return order


def list_customer_orders(customer_id: str) -> list[dict]:
    """The customer's orders, newest first, as short summaries."""
    found = [order for order in ORDERS.values() if order["customer_id"] == customer_id.strip().upper()]
    found.sort(key=lambda order: order["ordered_on"], reverse=True)
    return [
        {"order_id": order["order_id"], "status": order["status"], "ordered_on": order["ordered_on"]} for order in found
    ]
