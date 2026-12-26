# 🍃 Twiggy Genie

**AI Food Ordering Assistant powered by MCP**

Twiggy Genie is a food-ordering application built using React, FastAPI, SQLite and Model Context Protocol (MCP).

## Features

- Restaurant discovery across six Indian cities.
- Restaurant menus and dish search.
- Vegetarian and dietary preferences.
- Allergen filtering and backend safety guardrails.
- Shopping cart management.
- Order preview and confirmation.
- Order tracking and cancellation.
- Eight MCP tools.
- Automated backend evaluation.

## Technology Stack

- Frontend: React 19 and Vite
- Backend: Python and FastAPI
- Database: SQLite
- MCP: Python MCP SDK
- Bridge: FastAPI
- Dataset: JSON and CSV

## Project Components

- `backend/app/` — Commerce API, database, security and guardrails.
- `backend/mcp_server.py` — MCP server.
- `backend/genie_bridge.py` — Chat integration bridge.
- `dataset/` — Restaurant, dish and intent data.
- `frontend/` — React application.
- `evaluation_suite.py` — Automated backend tests.
- `test_mcp_client.py` — MCP client tests.
- `ARCHITECTURE.md` — System architecture.

## Installation

Requirements: Python 3.13, Node.js and npm.

From the project root:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
cd frontend
npm install
cd ..
```

## Running the Application

Start each service in a separate PowerShell terminal.

**1. Commerce API — Port 8000**

```powershell
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**2. MCP Server — Port 8001**

```powershell
cd backend
python mcp_server.py
```

**3. Genie Bridge — Port 8002**

```powershell
cd backend
python -m uvicorn genie_bridge:app --host 127.0.0.1 --port 8002
```

**4. Frontend — Port 5173**

```powershell
cd frontend
npm run dev
```

Open http://localhost:5173

API documentation: http://127.0.0.1:8000/docs

## MCP Tools

1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

## Testing

Run the backend evaluation suite:

```powershell
python .\evaluation_suite.py
```

Run the MCP client test after starting the Commerce API and MCP server and setting `TWIGGY_TOKEN`:

```powershell
python .\test_mcp_client.py
```

Build the frontend:

```powershell
cd frontend
npm run build
```

## Security

- Bearer-token authentication.
- Server-side dietary and allergen checks.
- User-bound order confirmations.
- Expiring, single-use confirmation IDs.
- Cart snapshot validation.
- Local database and environment secrets excluded from Git.

## Dataset

Restaurant, dish and intent data cover Bengaluru, Mumbai, Delhi, Hyderabad, Chennai and Pune.

The local SQLite database is initialized by the backend from the dataset files.