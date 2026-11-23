from app.agents.tools.inventory import inventory_price_tool
from app.agents.tools.order import order_lookup_tool
from app.agents.tools.policy import policy_search_tool
from app.agents.tools.product_detail import product_detail_tool
from app.agents.tools.product_search import product_search_tool


TOOL_REGISTRY = {
    "product_search": product_search_tool,
    "product_detail": product_detail_tool,
    "inventory_price": inventory_price_tool,
    "policy_search": policy_search_tool,
    "order_lookup": order_lookup_tool,
}
