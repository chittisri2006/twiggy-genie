Twiggy Genie – System Architecture

## 1. Overview

Twiggy Genie is an AI food-ordering application built using React, FastAPI, SQLite and Model Context Protocol (MCP).

The application contains four main components:

1. React frontend
2. Commerce API
3. MCP server
4. Genie Bridge

## 2. Architecture Diagram

```text
                 USER
                   |
                   v
             React Frontend
                Port 5173
                   |
                   v
              Genie Bridge
                Port 8002
                   |
                   v
                MCP Server
                Port 8001
                   |
                   v
              Commerce API
                Port 8000
                   |
                   v
                SQLite DB
                   |
                   v
              Dataset Files
```

## 3. Component Responsibilities

### Frontend
Location: `frontend/`

- React user interface.
- Restaurant discovery.
- Menu browsing.
- Chat and food-ordering interface.
- Communicates with the Genie Bridge.

### Commerce API
Location: `backend/app/`

- `main.py`: API endpoints and order operations.
- `database.py`: SQLite database and dataset initialization.
- `security.py`: Authentication and token management.
- `guardrails.py`: Dietary and allergen validation.

Port: 8000

### MCP Server
Location: `backend/mcp_server.py`

Provides eight tools:

1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

Port: 8001

### Genie Bridge
Location: `backend/genie_bridge.py`

- Provides the chat endpoint.
- Validates bearer-token headers.
- Connects to the MCP server.
- Executes MCP tools for supported requests.

Port: 8002

### Dataset
Location: `dataset/`

Contains restaurant, dish and intent data in JSON and CSV formats.

The backend initializes the SQLite database from the JSON files.

## 4. Order Workflow

1. User enters a food-ordering request.
2. React sends the request to the Genie Bridge.
3. The Bridge invokes an appropriate MCP tool.
4. MCP communicates with the Commerce API.
5. The Commerce API validates authentication and business rules.
6. Database operations are performed.
7. The result returns to the frontend.

## 5. Security

- Bearer-token authentication.
- Server-side dietary and allergen validation.
- Restaurant descriptions treated as untrusted data.
- User-bound confirmation IDs.
- Five-minute confirmation expiry.
- Single-use confirmation IDs.
- Cart snapshot validation before order placement.

## 6. Database

Database file: `backend/twiggy.db`

The backend creates and initializes the SQLite database from the project dataset.

The local database is excluded from Git.

## 7. Development Ports

| Component | Port |
|---|---:|
| React frontend | 5173 |
| Commerce API | 8000 |
| MCP server | 8001 |
| Genie Bridge | 8002 |

## 8. Testing

- `evaluation_suite.py`: Automated backend evaluation.
- `test_mcp_client.py`: MCP tool discovery and order workflow testing.