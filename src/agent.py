"""LangChain shopping agent backed by gpt-oss-120b on GroqCloud."""

from __future__ import annotations

import json
import os
from typing import Optional

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import InMemorySaver

from src import database as db

load_dotenv()

MODEL_NAME = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

SYSTEM_PROMPT = """You are ShopBot, a friendly AI shopping assistant for an online store.

You can:
- Search the product catalog with filters (keywords, price range, minimum rating, organic).
- Show product details.
- Place orders (this inserts a row into the orders table).
- Show recent orders.

Rules:
- Always use the search_products tool to find items; never invent products, prices or ratings.
- Present results as a concise markdown table with columns: ID, Product, Brand, Price, Rating, Stock.
- Before placing an order you need: product ID, quantity, customer name, and shipping address.
  If any of these are missing, ask the user for them. Default quantity is 1 if the user doesn't say.
- Confirm the item and total with the user before calling place_order, unless the user has
  already clearly asked you to place that specific order with all details.
- After an order is placed, report the order ID, item, quantity, and total.
"""


@tool
def search_products(
    query: Optional[str] = None,
    category: Optional[str] = None,
    max_price: Optional[float] = None,
    min_price: Optional[float] = None,
    min_rating: Optional[float] = None,
    organic_only: bool = False,
) -> str:
    """Search the store catalog.

    Args:
        query: Keywords to match in product name/description/brand, e.g. "honey" or "manuka honey".
        category: Optional category: honey, coffee, tea, pantry, snacks, personal care.
        max_price: Maximum price in USD (inclusive), e.g. 20 for "under $20".
        min_price: Minimum price in USD (inclusive).
        min_rating: Minimum star rating 0-5 (inclusive), e.g. 4.5 for "4.5+ rating".
        organic_only: True to return only certified organic products.
    """
    results = db.search_products(
        query=query,
        category=category,
        max_price=max_price,
        min_price=min_price,
        min_rating=min_rating,
        organic_only=organic_only,
    )
    if not results:
        return "No products matched those filters."
    return json.dumps(results)


@tool
def get_product_details(product_id: int) -> str:
    """Get full details for one product by its ID."""
    product = db.get_product(product_id)
    return json.dumps(product) if product else f"No product with id {product_id}."


@tool
def place_order(
    product_id: int, quantity: int, customer_name: str, shipping_address: str
) -> str:
    """Place an order for a product. Inserts a row into the orders table.

    Args:
        product_id: ID of the product to order.
        quantity: Number of units (>= 1).
        customer_name: Full name of the customer.
        shipping_address: Shipping address for delivery.
    """
    try:
        order = db.create_order(product_id, quantity, customer_name, shipping_address)
    except ValueError as exc:
        return f"Order failed: {exc}"
    return json.dumps({"status": "success", "order": order})


@tool
def get_recent_orders(limit: int = 5) -> str:
    """List the most recent orders that have been placed."""
    orders = db.list_orders(limit)
    return json.dumps(orders) if orders else "No orders have been placed yet."


TOOLS = [search_products, get_product_details, place_order, get_recent_orders]


def build_agent():
    """Create the agent. Conversation memory is keyed by `thread_id` in the run config."""
    db.init_db()
    load_dotenv()  # re-read in case .env was added after the app started
    if not os.getenv("GROQ_API_KEY"):
        raise RuntimeError("GROQ_API_KEY is not set. Add it to a .env file in the project root.")
    llm = ChatGroq(model=MODEL_NAME, temperature=0.2, reasoning_effort="medium")
    return create_agent(
        model=llm,
        tools=TOOLS,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=InMemorySaver(),
    )
