"""Orders MCP server: two read tools (get_order, list_customer_orders) over streamable HTTP at /mcp, stateless. The three
agents call it; only apps of the Container Apps environment reach it (internal ingress, infra/agents.tf)."""

import logging

import orders
from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger("orders")
server = MCPServer(
    name="orders",
    instructions="Look up the orders of Pelican Outdoor, a fictional outdoor-gear shop.",
    version="1.0.0",
)


@server.tool(description="Get one order by its number: status, items, total, order and delivery dates.")
def get_order(order_id: int) -> dict:
    """order_id: the order number, e.g. 42."""
    logger.info("get_order order_id=%s", order_id)
    return orders.get_order(order_id)


@server.tool(description="List a customer's orders, newest first.")
def list_customer_orders(customer_id: str) -> list[dict]:
    """customer_id: the customer number, e.g. C-1001."""
    logger.info("list_customer_orders customer_id=%s", customer_id)
    return orders.list_customer_orders(customer_id)


@server.custom_route("/health", methods=["GET"])
async def health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


def create_app():
    """The ASGI app serving /mcp and /health (a new one each call: its session manager runs once per app)."""
    return server.streamable_http_app(
        stateless_http=True,
        json_response=True,
        # DNS-rebinding protection guards servers on localhost against browsers; this one runs behind Container Apps'
        # ingress, under a host name that depends on the environment.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
app = create_app()
