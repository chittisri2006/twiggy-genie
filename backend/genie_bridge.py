
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from mcp import ClientSession
from mcp.client.streamable_http import (
    streamable_http_client,
    create_mcp_http_client,
)

MCP_URL = "http://127.0.0.1:8001/mcp"

app = FastAPI(title="Twiggy Genie Bridge")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    message: str

def get_headers(authorization):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Bearer token required"
        )

    return {"Authorization": authorization}

@asynccontextmanager
async def get_mcp_session(headers):
    async with create_mcp_http_client(headers=headers) as http_client:
        async with streamable_http_client(
            MCP_URL,
            http_client=http_client
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream,
                write_stream
            ) as session:

                await session.initialize()
                yield session

class MCPAgent:

    async def call_tool(self, tool_name, arguments, headers):
        try:
            async with get_mcp_session(headers) as session:

                result = await session.call_tool(
                    tool_name,
                    arguments=arguments
                )

                # Compatible with MCP SDK result objects
                if getattr(result, "isError", False):
                    raise Exception(str(result.content))

                output = []

                for item in result.content:
                    if hasattr(item, "text"):
                        output.append(item.text)
                    else:
                        output.append(str(item))

                return "\n".join(output)

        except Exception as error:
            print("MCP Tool Error:", repr(error))
            raise HTTPException(
                status_code=502,
                detail=f"MCP tool error: {str(error)}"
            )

agent = MCPAgent()

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "Twiggy Genie Bridge"
    }

@app.get("/tools")
async def get_tools(authorization: str = Header(None)):
    headers = get_headers(authorization)

    try:
        async with get_mcp_session(headers) as session:
            result = await session.list_tools()

            tools = [
                {
                    "name": tool.name,
                    "description": tool.description
                }
                for tool in result.tools
            ]

            return {
                "count": len(tools),
                "tools": tools
            }

    except Exception as error:
        print("Tools Error:", repr(error))
        raise HTTPException(
            status_code=502,
            detail=f"Could not connect to MCP server: {str(error)}"
        )

def detect_city(message):
    message = message.lower()

    cities = {
        "bengaluru": "Bengaluru",
        "bangalore": "Bengaluru",
        "mumbai": "Mumbai",
        "delhi": "Delhi",
        "hyderabad": "Hyderabad",
        "hydrabad": "Hyderabad",
        "chennai": "Chennai",
        "pune": "Pune",
    }

    for key, value in cities.items():
        if key in message:
            return value

    return "Hyderabad"

def extract_id(message, pattern):
    match = re.search(pattern, message, re.IGNORECASE)

    if match:
        return match.group(0).upper()

    return None

@app.post("/chat")
async def chat(
    request: ChatRequest,
    authorization: str = Header(None)
):
    headers = get_headers(authorization)

    message = request.message.strip()
    lower = message.lower()

    if not message:
        return {"response": "Please enter a message."}

    try:

        # ADD DISH TO CART
        if "add" in lower and "cart" in lower:
            dish_id = extract_id(message, r"D\d{4}")

            if not dish_id:
                return {
                    "response": "Please provide a dish ID, for example D0084."
                }

            quantity_match = re.search(
                r"quantity\s+(\d+)|(\d+)\s*(?:items|quantity)",
                lower
            )

            quantity = 1

            if quantity_match:
                quantity = int(
                    quantity_match.group(1)
                    or quantity_match.group(2)
                )

            if quantity < 1 or quantity > 20:
                return {
                    "response": "Quantity must be between 1 and 20."
                }

            result = await agent.call_tool(
                "add_to_cart",
                {
                    "dish_id": dish_id,
                    "quantity": quantity
                },
                headers
            )

            return {"response": result}

        # GET MENU
        if "menu" in lower:
            restaurant_id = extract_id(message, r"R\d{3}")

            if not restaurant_id:
                return {
                    "response": "Please provide a restaurant ID, for example R004."
                }

            result = await agent.call_tool(
                "get_menu",
                {"restaurant_id": restaurant_id},
                headers
            )

            return {"response": result}

        # PREVIEW ORDER
        if "preview" in lower or "checkout" in lower:
            result = await agent.call_tool(
                "preview_order",
                {"allow_over_2000": False},
                headers
            )

            return {"response": result}

        # TRACK ORDER
        if "track" in lower:
            order_id = extract_id(
                message,
                r"[A-Z0-9-]{5,}"
            )

            if not order_id:
                return {
                    "response": "Please provide your order ID."
                }

            result = await agent.call_tool(
                "track_order",
                {"order_id": order_id},
                headers
            )

            return {"response": result}

        # VIEW CART
        if "cart" in lower:
            result = await agent.call_tool(
                "view_cart",
                {},
                headers
            )

            return {"response": result}

        # PLACE ORDER
        if "place order" in lower:
            return {
                "response": (
                    "Please preview your cart first. "
                    "Order placement requires a valid confirmation ID."
                )
            }

        # CANCEL ORDER
        if "cancel" in lower:
            return {
                "response": (
                    "Cancellation requires your order ID "
                    "and confirmation."
                )
            }

        # SEARCH RESTAURANTS
        if any(word in lower for word in [
            "restaurant",
            "restaurants",
            "food",
            "biryani",
            "pizza",
            "search",
            "find",
            "show",
            "hotel"
        ]):
            city = detect_city(message)

            result = await agent.call_tool(
                "search_restaurants",
                {
                    "city": city,
                    "cuisine": "",
                    "min_rating": 0
                },
                headers
            )

            return {"response": result}

        # HELP
        return {
            "response": (
                "Welcome to Twiggy Genie!\n\n"
                "I can help you:\n"
                "1. Search restaurants\n"
                "2. View menus\n"
                "3. Add dishes to cart\n"
                "4. View cart\n"
                "5. Preview orders\n"
                "6. Track orders\n\n"
                "Example: Find restaurants in Hyderabad."
            )
        }

    except HTTPException:
        raise

    except Exception as error:
        print("Chat Error:", repr(error))
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )