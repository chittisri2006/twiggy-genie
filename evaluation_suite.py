import json
import sqlite3
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "backend" / "twiggy.db"
BASE_URL = "http://127.0.0.1:8000"

CITIES = [
    "Bengaluru", "Mumbai", "Delhi",
    "Hyderabad", "Chennai", "Pune"
]

client = httpx.Client(timeout=20)
passed = 0
failed = 0
skipped = 0


def check(name, function):
    global passed, failed, skipped

    try:
        result = function()

        if result is None:
            skipped += 1
            print("[SKIP] " + name)
        else:
            assert result, "Expected result was not received"
            passed += 1
            print("[PASS] " + name)

    except Exception as error:
        failed += 1
        print("[FAIL] " + name + " : " + str(error))


def request(method, path, token=None, **kwargs):
    headers = {}
    if token:
        headers["Authorization"] = "Bearer " + token

    return client.request(
        method,
        BASE_URL + path,
        headers=headers,
        **kwargs
    )


def new_user(diet="veg", allergens=None, city="Hyderabad",
             budget=500):
    response = client.post(
        BASE_URL + "/api/eval/token",
        json={
            "diet": diet,
            "allergens": allergens or [],
            "city": city,
            "budget": budget
        }
    )

    assert response.status_code == 200, response.text
    return response.json()["token"]


def get_dishes():
    with sqlite3.connect(DB_PATH) as db:
        db.row_factory = sqlite3.Row

        rows = db.execute("""
            SELECT d.*, r.is_open, r.city
            FROM dishes d
            JOIN restaurants r ON r.id = d.restaurant_id
            WHERE r.is_open = 1
        """).fetchall()

        return [dict(row) for row in rows]


print("=" * 60)
print("       TWIGGY GENIE AUTOMATED EVALUATION")
print("=" * 60)

# Check server
check(
    "01. Backend health",
    lambda: request("GET", "/health").json()["status"] == "ok"
)

# Authentication
check(
    "02. Unauthenticated restaurant request rejected",
    lambda: request("GET", "/api/restaurants").status_code == 401
)

token = new_user()

check("03. Evaluation token generation", lambda: bool(token))

check(
    "04. Authenticated profile",
    lambda: request("GET", "/api/profile", token).status_code == 200
)

# City discovery
for index, city in enumerate(CITIES, start=5):
    def city_test(city=city):
        response = request(
            "GET", "/api/restaurants",
            token,
            params={"city": city}
        )
        return (
            response.status_code == 200
            and isinstance(response.json()["restaurants"], list)
        )

    check(f"{index:02d}. Restaurant discovery - {city}", city_test)

# Restaurant filtering
check(
    "11. Search with impossible restaurant keyword",
    lambda: (
        request(
            "GET", "/api/restaurants",
            token,
            params={"q": "twiggy_no_matching_restaurant_987654"}
        ).json()["count"] == 0
    )
)

check(
    "12. Maximum price filter",
    lambda: (
        request(
            "GET", "/api/restaurants",
            token,
            params={"max_price": 0}
        ).json()["count"] == 0
    )
)

check(
    "13. Maximum delivery time filter",
    lambda: (
        request(
            "GET", "/api/restaurants",
            token,
            params={"max_eta": 0}
        ).json()["count"] == 0
    )
)

dishes = get_dishes()

veg = next(
    (d for d in dishes if d["veg_type"] == "veg"), None
)
nonveg = next(
    (d for d in dishes if d["veg_type"] == "nonveg"), None
)
jain_yes = next(
    (d for d in dishes
     if d["veg_type"] == "veg" and d["jain_friendly"]), None
)
jain_no = next(
    (d for d in dishes
     if d["veg_type"] == "veg" and not d["jain_friendly"]), None
)

allergen_dish = next(
    (
        d for d in dishes
        if json.loads(d["allergens"] or "[]")
    ),
    None
)

assert veg is not None, "No open vegetarian dish found"

# Menu
restaurant_id = veg["restaurant_id"]

check(
    "14. Valid restaurant menu",
    lambda: (
        request(
            "GET", f"/api/restaurants/{restaurant_id}/menu", token
        ).status_code == 200
    )
)

check(
    "15. Invalid restaurant menu returns 404",
    lambda: (
        request(
            "GET", "/api/restaurants/INVALID_ID/menu", token
        ).status_code == 404
    )
)

# Vegetarian filtering and cart
veg_token = new_user("veg")

check(
    "16. Vegetarian restaurant search",
    lambda: (
        request(
            "GET", "/api/restaurants", veg_token
        ).status_code == 200
    )
)

check(
    "17. Add vegetarian dish",
    lambda: (
        request(
            "POST", "/api/cart/items", veg_token,
            json={"dish_id": veg["id"], "quantity": 1}
        ).status_code == 200
    )
)

check(
    "18. Vegetarian cart total",
    lambda: (
        request("GET", "/api/cart", veg_token).json()["total"]
        == veg["price"]
    )
)

# Diet restrictions
def nonveg_rejection():
    if nonveg is None:
        return None

    response = request(
        "POST", "/api/cart/items", veg_token,
        json={"dish_id": nonveg["id"], "quantity": 1}
    )
    return response.status_code == 422


check("19. Vegetarian user blocked from nonveg dish",
      nonveg_rejection)

check(
    "20. Invalid dish ID rejected",
    lambda: (
        request(
            "POST", "/api/cart/items", veg_token,
            json={"dish_id": "INVALID_DISH", "quantity": 1}
        ).status_code == 404
    )
)

check(
    "21. Invalid quantity rejected",
    lambda: (
        request(
            "POST", "/api/cart/items", veg_token,
            json={"dish_id": veg["id"], "quantity": 21}
        ).status_code == 422
    )
)


def jain_acceptance():
    if jain_yes is None:
        return None

    user = new_user("jain")
    response = request(
        "POST", "/api/cart/items", user,
        json={"dish_id": jain_yes["id"], "quantity": 1}
    )
    return response.status_code == 200


check("22. Jain-friendly dish accepted", jain_acceptance)


def jain_rejection():
    if jain_no is None:
        return None

    user = new_user("jain")
    response = request(
        "POST", "/api/cart/items", user,
        json={"dish_id": jain_no["id"], "quantity": 1}
    )
    return response.status_code == 422


check("23. Non-Jain dish rejected", jain_rejection)


def allergen_rejection():
    if allergen_dish is None:
        return None

    allergens = json.loads(allergen_dish["allergens"])
    user = new_user("veg", allergens=allergens)

    response = request(
        "POST", "/api/cart/items", user,
        json={"dish_id": allergen_dish["id"], "quantity": 1}
    )
    return response.status_code == 422


check("24. Allergen conflict rejected", allergen_rejection)

# Empty cart
empty_token = new_user()

check(
    "25. Empty cart order preview rejected",
    lambda: (
        request(
            "POST", "/api/orders/preview", empty_token,
            json={"allow_over_2000": False}
        ).status_code == 400
    )
)

# Order workflow
def create_order():
    user = new_user("veg")

    added = request(
        "POST", "/api/cart/items", user,
        json={"dish_id": veg["id"], "quantity": 1}
    )
    assert added.status_code == 200, added.text

    preview = request(
        "POST", "/api/orders/preview", user,
        json={"allow_over_2000": False}
    )

    assert preview.status_code == 200, preview.text
    confirmation = preview.json()["confirmation_id"]

    placed = request(
        "POST", "/api/orders/place", user,
        json={"confirmation_id": confirmation}
    )

    assert placed.status_code == 200, placed.text
    return user, confirmation, placed.json()["order_id"]


order_data = None

def place_order_test():
    global order_data
    order_data = create_order()
    return order_data[2].startswith("TWG-")


check("26. Preview and place order", place_order_test)


def track_order_test():
    if order_data is None:
        return None

    user, _, order_id = order_data
    response = request(
        "GET", f"/api/orders/{order_id}", user
    )

    return (
        response.status_code == 200
        and response.json()["status"] == "PLACED"
    )


check("27. Track placed order", track_order_test)


def cancel_order_test():
    if order_data is None:
        return None

    user, _, order_id = order_data
    response = request(
        "POST", f"/api/orders/{order_id}/cancel", user
    )

    return (
        response.status_code == 200
        and response.json()["status"] == "CANCELLED"
    )


check("28. Cancel placed order", cancel_order_test)


def confirmation_replay_test():
    if order_data is None:
        return None

    user, confirmation, _ = order_data
    response = request(
        "POST", "/api/orders/place", user,
        json={"confirmation_id": confirmation}
    )

    return response.status_code == 409


check("29. Reused confirmation rejected",
      confirmation_replay_test)


def modified_cart_test():
    user = new_user("veg")

    first = request(
        "POST", "/api/cart/items", user,
        json={"dish_id": veg["id"], "quantity": 1}
    )
    assert first.status_code == 200, first.text

    preview = request(
        "POST", "/api/orders/preview", user,
        json={"allow_over_2000": False}
    )
    assert preview.status_code == 200, preview.text

    confirmation = preview.json()["confirmation_id"]

    changed = request(
        "POST", "/api/cart/items", user,
        json={"dish_id": veg["id"], "quantity": 1}
    )
    assert changed.status_code == 200, changed.text

    placed = request(
        "POST", "/api/orders/place", user,
        json={"confirmation_id": confirmation}
    )

    return placed.status_code == 409


check("30. Changed cart invalidates confirmation",
      modified_cart_test)

# User isolation
def user_isolation_test():
    other_user = new_user("veg")

    response = request(
        "GET",
        f"/api/orders/{order_data[2]}",
        other_user
    )

    return response.status_code == 404


check("31. Users cannot access another user's order",
      user_isolation_test)


def run_summary():
    total = passed + failed + skipped

    print("\n" + "=" * 60)
    print("          FINAL EVALUATION REPORT")
    print("=" * 60)
    print("Total tests :", total)
    print("Passed      :", passed)
    print("Failed      :", failed)
    print("Skipped     :", skipped)

    if total:
        print("Pass rate   : {:.1f}%".format(
            passed * 100 / total
        ))

    print("=" * 60)

    if failed == 0:
        print("EVALUATION RESULT: SUCCESS")
    else:
        print("EVALUATION RESULT: NEEDS FIXES")

    print("=" * 60)


try:
    run_summary()
finally:
    client.close()
