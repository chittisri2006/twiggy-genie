
import asyncio
import os
import httpx

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main():

    # GET AUTHENTICATION TOKEN
    token = os.environ.get("TWIGGY_TOKEN")

    if not token:
        print("ERROR: Authentication token not found.")
        return

    url = "http://127.0.0.1:8001/mcp"

    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {token}"}
    ) as http_client:

        async with streamable_http_client(
            url,
            http_client=http_client
        ) as streams:

            read_stream, write_stream = streams

            async with ClientSession(read_stream, write_stream) as session:

                await session.initialize()

                print("\nCONNECTED TO TWIGGY GENIE MCP!")

                # LIST ALL MCP TOOLS
                tools = await session.list_tools()

                print("\nAVAILABLE MCP TOOLS:")

                for tool in tools.tools:
                    print("-", tool.name)

                # TEST 1: SEARCH RESTAURANTS
                print("\nTEST 1: Search Hyderabad restaurants")

                result = await session.call_tool(
                    "search_restaurants",
                    arguments={
                        "city": "Hyderabad",
                        "cuisine": "Biryani",
                        "min_rating": 0
                    }
                )

                for item in result.content:
                    if hasattr(item, "text"):
                        print(item.text)

                # TEST 2: GET RESTAURANT MENU
                print("\nTEST 2: Get restaurant menu")

                result = await session.call_tool(
                    "get_menu",
                    arguments={
                        "restaurant_id": "R004"
                    }
                )

                for item in result.content:
                    if hasattr(item, "text"):
                        print(item.text)

                # TEST 3: ADD DISH TO CART
                print("\nTEST 3: Add dish to cart")

                result = await session.call_tool(
                    "add_to_cart",
                    arguments={
                        "dish_id": "D0080",
                        "quantity": 1
                    }
                )

                for item in result.content:
                    if hasattr(item, "text"):
                        print(item.text)

                # TEST 4: VIEW CART
                print("\nTEST 4: View cart")

                result = await session.call_tool(
                    "view_cart",
                    arguments={}
                )

                for item in result.content:
                    if hasattr(item, "text"):
                        print(item.text)

                # TEST 5: PREVIEW ORDER
                print("\nTEST 5: Preview order")

                result = await session.call_tool(
                    "preview_order",
                    arguments={
                        "allow_over_2000": False
                    }
                )

                for item in result.content:
                    if hasattr(item, "text"):
                        print(item.text)


if __name__ == "__main__":
    asyncio.run(main())
