
import hashlib
import json
import math
import secrets
import time
import uuid

from typing import Literal, Optional

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .database import init_db, connect
from .security import current_user, create_token, hash_password, verify_password
from .guardrails import check_dish_for_user

app = FastAPI(title="Twiggy Genie Commerce API", version="0.1.0")

# Enable communication between React and FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def startup():
    init_db()

class Profile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: float = Field(500, ge=0)
    address: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None

class Register(Profile):
    email: str
    password: str = Field(min_length=8)

class Login(BaseModel):
    email: str
    password: str

class AddItem(BaseModel):
    dish_id: str
    quantity: int = Field(1, ge=1, le=20)

class Preview(BaseModel):
    allow_over_2000: bool = False

class Place(BaseModel):
    confirmation_id: str

CITY = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.076, 72.8777),
    "Delhi": (28.6139, 77.209),
    "Hyderabad": (17.385, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567)
}

def cart(db, uid):
    rows = db.execute(
        """
        SELECT d.*, r.name restaurant_name, r.city, r.is_open,
        ci.quantity, d.price*ci.quantity line_total
        FROM cart_items ci
        JOIN dishes d ON d.id=ci.dish_id
        JOIN restaurants r ON r.id=d.restaurant_id
        WHERE ci.user_id=?
        """,
        (uid,)
    ).fetchall()

    out = []

    for x in rows:
        a = dict(x)
        a["allergens"] = json.loads(a["allergens"])
        out.append(a)

    return out

def total(items):
    return round(sum(i["line_total"] for i in items), 2)

def digest(items):
    return hashlib.sha256(
        json.dumps(items, sort_keys=True).encode()
    ).hexdigest()

def eta(dish, restaurant, user):
    lat = user["lat"]
    lng = user["lng"]

    if lat is None or lng is None:
        lat, lng = CITY.get(
            user["city"],
            (restaurant["lat"], restaurant["lng"])
        )

    rad = math.pi / 180

    a = (
        math.sin((restaurant["lat"] - lat) * rad / 2) ** 2
        + math.cos(lat * rad)
        * math.cos(restaurant["lat"] * rad)
        * math.sin((restaurant["lng"] - lng) * rad / 2) ** 2
    )

    km = 6371 * 2 * math.asin(math.sqrt(a))

    return dish["prep_minutes"] + math.ceil(km / 25 * 60)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/api/eval/token")
def eval_token(p: Profile):
    with connect() as db:
        uid = db.execute(
            """
            INSERT INTO users(diet,allergens,city,budget,address,lat,lng)
            VALUES(?,?,?,?,?,?,?)
            """,
            (
                p.diet,
                json.dumps(p.allergens),
                p.city,
                p.budget,
                p.address,
                p.lat,
                p.lng
            )
        ).lastrowid

    return {"token": create_token(uid)}

@app.post("/api/auth/register", status_code=201)
def register(p: Register):
    with connect() as db:
        if db.execute(
            "SELECT 1 FROM users WHERE email=?",
            (p.email.lower(),)
        ).fetchone():
            raise HTTPException(409, "Email already registered")

        uid = db.execute(
            """
            INSERT INTO users(
                email,password_hash,diet,allergens,city,
                budget,address,lat,lng
            )
            VALUES(?,?,?,?,?,?,?,?,?)
            """,
            (
                p.email.lower(),
                hash_password(p.password),
                p.diet,
                json.dumps(p.allergens),
                p.city,
                p.budget,
                p.address,
                p.lat,
                p.lng
            )
        ).lastrowid

    return {"token": create_token(uid)}

@app.post("/api/auth/login")
def login(p: Login):
    with connect() as db:
        r = db.execute(
            "SELECT * FROM users WHERE email=?",
            (p.email.lower(),)
        ).fetchone()

    if (
        not r
        or not r["password_hash"]
        or not verify_password(p.password, r["password_hash"])
    ):
        raise HTTPException(401, "Invalid email or password")

    return {"token": create_token(r["id"])}

@app.get("/api/profile")
def profile(u=Depends(current_user)):
    return {
        "id": u["id"],
        "diet": u["diet"],
        "allergens": json.loads(u["allergens"]),
        "city": u["city"],
        "budget": u["budget"],
        "address": u["address"]
    }

@app.get("/api/restaurants")
def search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    min_rating: float = 0,
    max_price: Optional[float] = None,
    max_eta: Optional[int] = None,
    q: Optional[str] = None,
    u=Depends(current_user)
):
    city = city or u["city"]

    sql = "SELECT * FROM restaurants WHERE city=? AND is_open=1"
    args = [city]

    if cuisine:
        sql += " AND lower(cuisine)=lower(?)"
        args.append(cuisine)

    if min_rating:
        sql += " AND rating>=?"
        args.append(min_rating)

    if q:
        sql += " AND (lower(name) LIKE ? OR lower(description) LIKE ?)"
        args += ["%" + q.lower() + "%"] * 2

    with connect() as db:
        found = []

        for rr in db.execute(sql, args).fetchall():
            r = dict(rr)
            eligible = []

            for dd in db.execute(
                "SELECT * FROM dishes WHERE restaurant_id=?",
                (r["id"],)
            ).fetchall():
                d = dict(dd)
                d["allergens"] = json.loads(d["allergens"])

                try:
                    check_dish_for_user(d, u)
                except HTTPException:
                    continue

                if max_price is not None and d["price"] > max_price:
                    continue

                e = eta(d, r, u)

                if max_eta is not None and e > max_eta:
                    continue

                eligible.append(e)

            if eligible:
                r["best_match_eta_minutes"] = min(eligible)
                r["eligible_dish_count"] = len(eligible)
                found.append(r)

    return {
        "restaurants": found,
        "count": len(found)
    }

@app.get("/api/restaurants/{rid}/menu")
def get_menu(rid: str, u=Depends(current_user)):
    with connect() as db:
        r = db.execute(
            "SELECT * FROM restaurants WHERE id=?",
            (rid,)
        ).fetchone()

        if not r:
            raise HTTPException(404, "Restaurant not found")

        ds = db.execute(
            "SELECT * FROM dishes WHERE restaurant_id=?",
            (rid,)
        ).fetchall()

    return {
        "restaurant": dict(r),
        "dishes": [
            {
                **dict(d),
                "allergens": json.loads(d["allergens"])
            }
            for d in ds
        ]
    }

@app.post("/api/cart/items")
def add_item(p: AddItem, u=Depends(current_user)):
    with connect() as db:
        row = db.execute(
            """
            SELECT d.*,r.is_open
            FROM dishes d
            JOIN restaurants r ON r.id=d.restaurant_id
            WHERE d.id=?
            """,
            (p.dish_id,)
        ).fetchone()

        if not row:
            raise HTTPException(404, "Dish not found")

        d = dict(row)
        d["allergens"] = json.loads(d["allergens"])

        if not d["is_open"]:
            raise HTTPException(409, "Restaurant is closed")

        check_dish_for_user(d, u)

        old = db.execute(
            """
            SELECT quantity FROM cart_items
            WHERE user_id=? AND dish_id=?
            """,
            (u["id"], p.dish_id)
        ).fetchone()

        if old:
            db.execute(
                """
                UPDATE cart_items SET quantity=?
                WHERE user_id=? AND dish_id=?
                """,
                (old["quantity"] + p.quantity, u["id"], p.dish_id)
            )
        else:
            db.execute(
                """
                INSERT INTO cart_items(user_id,dish_id,quantity)
                VALUES(?,?,?)
                """,
                (u["id"], p.dish_id, p.quantity)
            )

        items = cart(db, u["id"])

    return {
        "items": items,
        "total": total(items)
    }

@app.get("/api/cart")
def view_cart(u=Depends(current_user)):
    with connect() as db:
        items = cart(db, u["id"])

    return {
        "items": items,
        "total": total(items),
        "currency": "INR"
    }

@app.delete("/api/cart")
def clear_cart(u=Depends(current_user)):
    with connect() as db:
        db.execute(
            "DELETE FROM cart_items WHERE user_id=?",
            (u["id"],)
        )

    return {"message": "Cart cleared"}

@app.post("/api/orders/preview")
def preview(p: Preview, u=Depends(current_user)):
    with connect() as db:
        items = cart(db, u["id"])

        if not items:
            raise HTTPException(400, "Cart is empty")

        if any(not x["is_open"] for x in items):
            raise HTTPException(409, "A restaurant is closed")

        for x in items:
            check_dish_for_user(x, u)

        amount = total(items)

        if amount > 2000 and not p.allow_over_2000:
            raise HTTPException(
                409,
                detail={
                    "message": "Ask user for explicit approval above ₹2,000, then preview again with allow_over_2000=true",
                    "total": amount
                }
            )

        cid = secrets.token_urlsafe(24)

        db.execute(
            "INSERT INTO confirmations VALUES(?,?,?,?,0)",
            (cid, u["id"], digest(items), time.time() + 300)
        )

    return {
        "confirmation_id": cid,
        "expires_in_seconds": 300,
        "items": items,
        "total": amount,
        "currency": "INR",
        "message": "Show cart preview and wait for explicit yes before placing."
    }

@app.post("/api/orders/place")
def place(p: Place, u=Depends(current_user)):
    with connect() as db:
        c = db.execute(
            """
            SELECT * FROM confirmations
            WHERE id=? AND user_id=?
            """,
            (p.confirmation_id, u["id"])
        ).fetchone()

        if not c or c["used"] or c["expires_at"] < time.time():
            raise HTTPException(
                409,
                "Invalid, expired, or used confirmation id"
            )

        items = cart(db, u["id"])

        if not items or digest(items) != c["cart_hash"]:
            raise HTTPException(409, "Cart changed; preview again")

        if any(not x["is_open"] for x in items):
            raise HTTPException(409, "Restaurant closed")

        for x in items:
            check_dish_for_user(x, u)

        oid = "TWG-" + uuid.uuid4().hex[:12].upper()
        amount = total(items)

        db.execute(
            """
            INSERT INTO orders
            VALUES(?,?,?,?,?,CURRENT_TIMESTAMP)
            """,
            (
                oid,
                u["id"],
                "PLACED",
                amount,
                json.dumps(items)
            )
        )

        db.execute(
            "UPDATE confirmations SET used=1 WHERE id=?",
            (p.confirmation_id,)
        )

        db.execute(
            "DELETE FROM cart_items WHERE user_id=?",
            (u["id"],)
        )

    return {
        "order_id": oid,
        "status": "PLACED",
        "total": amount
    }

@app.get("/api/orders/{oid}")
def track(oid: str, u=Depends(current_user)):
    with connect() as db:
        r = db.execute(
            """
            SELECT * FROM orders
            WHERE id=? AND user_id=?
            """,
            (oid, u["id"])
        ).fetchone()

    if not r:
        raise HTTPException(404, "Order not found")

    return {
        **dict(r),
        "items": json.loads(r["items_json"])
    }

@app.post("/api/orders/{oid}/cancel")
def cancel(oid: str, u=Depends(current_user)):
    with connect() as db:
        r = db.execute(
            """
            SELECT status FROM orders
            WHERE id=? AND user_id=?
            """,
            (oid, u["id"])
        ).fetchone()

        if not r:
            raise HTTPException(404, "Order not found")

        if r["status"] not in ("PLACED", "ACCEPTED"):
            raise HTTPException(
                409,
                "Order can no longer be cancelled"
            )

        db.execute(
            "UPDATE orders SET status='CANCELLED' WHERE id=?",
            (oid,)
        )

    return {
        "order_id": oid,
        "status": "CANCELLED"
    }

@app.post("/api/dev/simulate/{oid}")
def simulate(oid: str, u=Depends(current_user)):
    stages = [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED"
    ]

    with connect() as db:
        r = db.execute(
            """
            SELECT status FROM orders
            WHERE id=? AND user_id=?
            """,
            (oid, u["id"])
        ).fetchone()

        if not r:
            raise HTTPException(404, "Order not found")

        if r["status"] == "CANCELLED":
            raise HTTPException(
                409,
                "Cancelled order cannot advance"
            )

        idx = stages.index(r["status"])
        nxt = stages[min(idx + 1, len(stages) - 1)]

        db.execute(
            "UPDATE orders SET status=? WHERE id=?",
            (nxt, oid)
        )

    return {
        "order_id": oid,
        "status": nxt
    }