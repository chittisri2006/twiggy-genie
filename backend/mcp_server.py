
import sqlite3
import json
from pathlib import Path
from contextvars import ContextVar

import httpx

from mcp.server import MCPServer
from mcp.shared.exceptions import MCPError

# DATABASE LOCATION
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "twiggy.db"

# AUTHENTICATED USER AND TOKEN
current_user_id = ContextVar("current_user_id", default=None)
current_auth_token = ContextVar("current_auth_token", default=None)

# CREATE MCP SERVER
mcp = MCPServer("Twiggy Genie", version="1.0.0")

def connect_db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection

# AUTHENTICATION MIDDLEWARE
async def authentication_middleware(ctx, call_next):

    if ctx.method != "tools/call":
        return await call_next(ctx)

    request = ctx.request

    if request is None:
        raise MCPError(-32001, "Unauthorized: HTTP request unavailable")

    authorization = request.headers.get("authorization", "")

    if not authorization.startswith("Bearer "):
        raise MCPError(-32001, "Unauthorized: Bearer token required")

    token = authorization[7:].strip()

    if not token:
        raise MCPError(-32001, "Unauthorized: Invalid token")

    connection = connect_db()

    try:
        row = connection.execute(
            """
            SELECT user_id
            FROM tokens
            WHERE token = ?
            """,
            (token,)
        ).fetchone()

        if row is None:
            raise MCPError(-32001, "Unauthorized: Invalid bearer token")

        user_id = row["user_id"]

    finally:
        connection.close()

    user_context = current_user_id.set(user_id)
    token_context = current_auth_token.set(token)

    try:
        return await call_next(ctx)

    finally:
        current_user_id.reset(user_context)
        current_auth_token.reset(token_context)

# REGISTER AUTHENTICATION MIDDLEWARE
mcp.middleware.insert(0, authentication_middleware)

# TOOL 1: SEARCH RESTAURANTS
@mcp.tool()
def search_restaurants(
    city: str,
    cuisine: str = "",
    min_rating: float = 0
) -> dict:
    """Search open restaurants by city, cuisine and minimum rating."""

    connection = connect_db()

    try:
        query = """
            SELECT id, name, city, cuisine, rating, is_open
            FROM restaurants
            WHERE lower(city) = lower(?)
            AND is_open = 1
            AND rating >= ?
        """

        params = [city, min_rating]

        if cuisine:
            query += " AND lower(cuisine) = lower(?)"
            params.append(cuisine)

        query += " ORDER BY rating DESC"

        rows = connection.execute(query, params).fetchall()

        return {
            "count": len(rows),
            "restaurants": [dict(row) for row in rows]
        }

    finally:
        connection.close()

# TOOL 2: GET RESTAURANT MENU
@mcp.tool()
def get_menu(restaurant_id: str) -> dict:
    """Get all dishes from a selected restaurant."""

    connection = connect_db()

    try:
        rows = connection.execute(
            """
            SELECT *
            FROM dishes
            WHERE restaurant_id = ?
            ORDER BY price ASC
            """,
            (restaurant_id,)
        ).fetchall()

        dishes = []

        for row in rows:
            dish = dict(row)

            if isinstance(dish.get("allergens"), str):
                dish["allergens"] = json.loads(dish["allergens"])

            dishes.append(dish)

        return {
            "restaurant_id": restaurant_id,
            "count": len(dishes),
            "dishes": dishes
        }

    finally:
        connection.close()

# TOOL 3: ADD DISH TO CART
@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    """Add a dish to the authenticated user's cart."""

    user_id = current_user_id.get()

    if user_id is None:
        raise MCPError(-32001, "Authentication required")

    if quantity < 1:
        raise ValueError("Quantity must be at least 1")

    connection = connect_db()

    try:
        dish = connection.execute(
            """
            SELECT d.*, r.is_open, r.name AS restaurant_name
            FROM dishes d
            JOIN restaurants r ON r.id = d.restaurant_id
            WHERE d.id = ?
            """,
            (dish_id,)
        ).fetchone()

        if dish is None:
            raise ValueError("Dish not found")

        if not dish["is_open"]:
            raise ValueError("Restaurant is closed")

        existing = connection.execute(
            """
            SELECT id, quantity
            FROM cart_items
            WHERE user_id = ? AND dish_id = ?
            """,
            (user_id, dish_id)
        ).fetchone()

        if existing:
            new_quantity = existing["quantity"] + quantity

            connection.execute(
                "UPDATE cart_items SET quantity = ? WHERE id = ?",
                (new_quantity, existing["id"])
            )

        else:
            new_quantity = quantity

            connection.execute(
                """
                INSERT INTO cart_items (user_id, dish_id, quantity)
                VALUES (?, ?, ?)
                """,
                (user_id, dish_id, quantity)
            )

        connection.commit()

        return {
            "message": "Dish added to cart",
            "dish_id": dish_id,
            "restaurant": dish["restaurant_name"],
            "quantity": new_quantity
        }

    finally:
        connection.close()

# TOOL 4: VIEW CART
@mcp.tool()
def view_cart() -> dict:
    """View the authenticated user's cart and total price."""

    user_id = current_user_id.get()

    if user_id is None:
        raise MCPError(-32001, "Authentication required")

    connection = connect_db()

    try:
        rows = connection.execute(
            """
            SELECT
                d.id AS dish_id,
                d.name AS dish_name,
                d.price,
                r.name AS restaurant_name,
                ci.quantity
            FROM cart_items ci
            JOIN dishes d ON d.id = ci.dish_id
            JOIN restaurants r ON r.id = d.restaurant_id
            WHERE ci.user_id = ?
            ORDER BY r.name, d.name
            """,
            (user_id,)
        ).fetchall()

        items = []
        total = 0

        for row in rows:
            item = dict(row)
            item["subtotal"] = item["price"] * item["quantity"]
            total += item["subtotal"]
            items.append(item)

        return {
            "items": items,
            "item_count": len(items),
            "total": round(total, 2),
            "currency": "INR"
        }

    finally:
        connection.close()

# BACKEND API HELPER FOR ORDER TOOLS
async def call_backend(method, path, body=None):

    token = current_auth_token.get()

    if not token:
        raise ValueError("Authentication required")

    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8000",
        headers={"Authorization": f"Bearer {token}"},
        timeout=20
    ) as client:

        response = await client.request(
            method,
            path,
            json=body
        )

        if response.is_error:
            raise ValueError(
                f"Backend error {response.status_code}: {response.text}"
            )

        return response.json()

# TOOL 5: PREVIEW ORDER
@mcp.tool()
async def preview_order(allow_over_2000: bool = False) -> dict:
    """Preview the cart and generate an order confirmation."""

    return await call_backend(
        "POST",
        "/api/orders/preview",
        {"allow_over_2000": allow_over_2000}
    )

# TOOL 6: PLACE ORDER
@mcp.tool()
async def place_order(confirmation_id: str) -> dict:
    """Place an order using a valid preview confirmation ID."""

    return await call_backend(
        "POST",
        "/api/orders/place",
        {"confirmation_id": confirmation_id}
    )

# TOOL 7: TRACK ORDER
@mcp.tool()
async def track_order(order_id: str) -> dict:
    """Track an order and retrieve its current status."""

    return await call_backend(
        "GET",
        f"/api/orders/{order_id}"
    )

# TOOL 8: CANCEL ORDER
@mcp.tool()
async def cancel_order(order_id: str) -> dict:
    """Request cancellation of an existing order."""

    return await call_backend(
        "POST",
        f"/api/orders/{order_id}/cancel"
    )

# START MCP SERVER
if __name__ == "__main__":

    print("Starting Twiggy Genie MCP Server...")

    mcp.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8001
    )
