
import asyncio
import traceback
import os
import json

from mcp import ClientSession
from mcp.client.streamable_http import (
    streamable_http_client,
    create_mcp_http_client,
)

MCP_URL = "http://127.0.0.1:8001/mcp"

TOKEN = os.environ.get("TWIGGY_TOKEN")

if not TOKEN:
    raise RuntimeError("TWIGGY_TOKEN environment variable is missing")


def print_result(title, result):
    print("\n" + "=" * 50)
    print(title)
    print("=" * 50)

    for item in result.content:
        if hasattr(item, "text"):
            print(item.text)
        else:
            print(item)

    print("\nTool error:", result.is_error)


def get_result_data(result):
    """Extract JSON data returned by an MCP tool."""
    if result.is_error:
        raise RuntimeError("MCP tool returned an error")

    for item in result.content:
        if hasattr(item, "text"):
            try:
                return json.loads(item.text)
            except json.JSONDecodeError:
                continue

    raise ValueError("Could not find JSON data in MCP response")


async def main():

    print("=" * 50)
    print("       TWIGGY GENIE MCP CLIENT TEST")
    print("=" * 50)

    headers = {
        "Authorization": f"Bearer {TOKEN}"
    }

    http_client = create_mcp_http_client(headers=headers)

    try:
        async with http_client:

            async with streamable_http_client(
                MCP_URL,
                http_client=http_client,
            ) as (read_stream, write_stream):

                async with ClientSession(
                    read_stream,
                    write_stream,
                ) as session:

                    await session.initialize()

                    print("\nMCP CONNECTION: SUCCESS")

                    # 1. Discover tools
                    tools_result = await session.list_tools()

                    print("\nAVAILABLE MCP TOOLS:")
                    for tool in tools_result.tools:
                        print("-", tool.name)

                    print("TOTAL TOOLS:", len(tools_result.tools))

                    # 2. Restaurant search
                    search_result = await session.call_tool(
                        "search_restaurants",
                        {
                            "city": "Hyderabad",
                            "cuisine": "",
                            "min_rating": 0
                        }
                    )
                    print_result("RESTAURANT SEARCH TEST", search_result)

                    # 3. Restaurant menu
                    menu_result = await session.call_tool(
                        "get_menu",
                        {"restaurant_id": "R004"}
                    )
                    print_result("RESTAURANT MENU TEST", menu_result)

                    # 4. Add item to cart
                    add_result = await session.call_tool(
                        "add_to_cart",
                        {
                            "dish_id": "D0084",
                            "quantity": 1
                        }
                    )
                    print_result("ADD TO CART TEST", add_result)

                    # 5. View cart
                    cart_result = await session.call_tool(
                        "view_cart",
                        {}
                    )
                    print_result("CURRENT CART TEST", cart_result)

                    # 6. Preview order
                    preview_result = await session.call_tool(
                        "preview_order",
                        {"allow_over_2000": False}
                    )
                    print_result("ORDER PREVIEW TEST", preview_result)

                    confirmation_id = None
                    order_id = None

                    if not preview_result.is_error:
                        preview_data = get_result_data(preview_result)
                        confirmation_id = preview_data.get("confirmation_id")

                    if not confirmation_id:
                        print("\nCannot place order: confirmation ID missing.")
                    else:
                        # 7. Place order
                        place_result = await session.call_tool(
                            "place_order",
                            {"confirmation_id": confirmation_id}
                        )
                        print_result("PLACE ORDER TEST", place_result)

                        if not place_result.is_error:
                            place_data = get_result_data(place_result)
                            order_id = place_data.get("order_id")

                        if not order_id:
                            print("\nOrder ID missing. Cannot continue tracking.")
                        else:
                            # 8. Track order
                            track_result = await session.call_tool(
                                "track_order",
                                {"order_id": order_id}
                            )
                            print_result("TRACK ORDER TEST", track_result)

                            # 9. Cancel order
                            cancel_result = await session.call_tool(
                                "cancel_order",
                                {"order_id": order_id}
                            )
                            print_result("CANCEL ORDER TEST", cancel_result)

                    # Final summary
                    print("\n" + "=" * 50)
                    print("MCP TEST SUMMARY")
                    print("=" * 50)

                    checks = {
                        "Tool Discovery": len(tools_result.tools) == 8,
                        "Restaurant Search": not search_result.is_error,
                        "Restaurant Menu": not menu_result.is_error,
                        "Add to Cart": not add_result.is_error,
                        "View Cart": not cart_result.is_error,
                        "Order Preview": not preview_result.is_error,
                        "Place Order": (
                            confirmation_id is not None
                            and order_id is not None
                        ),
                    }

                    if order_id:
                        checks["Track Order"] = not track_result.is_error
                        checks["Cancel Order"] = not cancel_result.is_error

                    for name, passed in checks.items():
                        print(
                            f"{name}:",
                            "SUCCESS" if passed else "FAILED"
                        )

                    print(
                        "\nTOTAL:",
                        sum(checks.values()),
                        "/",
                        len(checks),
                        "tests passed"
                    )

                    if order_id:
                        print("Test order ID:", order_id)

                    print("=" * 50)

    except Exception as error:
        print("\nDETAILED ERROR:")
        traceback.print_exception(error)


if __name__ == "__main__":
    asyncio.run(main())
