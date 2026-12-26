
import { useEffect, useState } from "react";
import "./App.css";
import Chat from "./Chat";

const API_URL = "http://127.0.0.1:8000";

function App() {
  const [restaurants, setRestaurants] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [token, setToken] = useState("");

  const [selectedRestaurant, setSelectedRestaurant] = useState(null);
  const [menu, setMenu] = useState([]);
  const [menuLoading, setMenuLoading] = useState(false);

  const [cart, setCart] = useState([]);
  const [cartTotal, setCartTotal] = useState(0);
  const [cartLoading, setCartLoading] = useState(false);

  const [preview, setPreview] = useState(null);
  const [confirmationId, setConfirmationId] = useState("");
  const [previewLoading, setPreviewLoading] = useState(false);
  const [placingOrder, setPlacingOrder] = useState(false);
  const [orderResult, setOrderResult] = useState(null);

  // Order tracking, cancellation and simulation
  const [trackingId, setTrackingId] = useState("");
  const [trackedOrder, setTrackedOrder] = useState(null);
  const [trackingLoading, setTrackingLoading] = useState(false);
  const [cancellingOrder, setCancellingOrder] = useState(false);
  const [simulatingOrder, setSimulatingOrder] = useState(false);

  useEffect(() => {
    loadRestaurants();
  }, []);

  function updateCart(data) {
    const items = data.items || data.cart?.items || [];
    setCart(items);

    const total = data.total ?? data.cart?.total ?? 0;
    setCartTotal(Number(total));
  }

  async function loadCart(authToken) {
    const response = await fetch(`${API_URL}/api/cart`, {
      headers: {
        Authorization: `Bearer ${authToken}`
      }
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Could not load cart.");
    }

    updateCart(data);
  }

  async function loadRestaurants() {
    try {
      setLoading(true);
      setError("");

      const tokenResponse = await fetch(
        `${API_URL}/api/eval/token`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            diet: "veg",
            allergens: [],
            city: "Hyderabad",
            budget: 2000
          })
        }
      );

      if (!tokenResponse.ok) {
        throw new Error("Could not create authentication token.");
      }

      const tokenData = await tokenResponse.json();
      const authToken = tokenData.token;

      setToken(authToken);

      const response = await fetch(
        `${API_URL}/api/restaurants?city=Hyderabad`,
        {
          headers: {
            Authorization: `Bearer ${authToken}`
          }
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not load restaurants.");
      }

      setRestaurants(data.restaurants || []);

      await loadCart(authToken);

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function openMenu(restaurant) {
    try {
      setError("");
      setMessage("");
      setMenu([]);
      setSelectedRestaurant(restaurant);
      setMenuLoading(true);

      const response = await fetch(
        `${API_URL}/api/restaurants/${restaurant.id}/menu`,
        {
          headers: {
            Accept: "application/json",
            Authorization: `Bearer ${token}`
          }
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not load menu.");
      }

      const allDishes = data.dishes || data.menu || [];

      const vegetarianDishes = allDishes.filter((dish) => {
        const type = String(dish.veg_type || "")
          .toLowerCase()
          .trim();

        return type === "veg" || type === "vegetarian";
      });

      setMenu(vegetarianDishes);

      setMessage(
        vegetarianDishes.length
          ? `${vegetarianDishes.length} vegetarian dishes available.`
          : "No vegetarian dishes available."
      );

    } catch (err) {
      setError(err.message);
    } finally {
      setMenuLoading(false);
    }
  }

  async function addToCart(dish) {
    try {
      setCartLoading(true);
      setError("");
      setMessage("");
      setPreview(null);
      setConfirmationId("");

      const response = await fetch(
        `${API_URL}/api/cart/items`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`
          },
          body: JSON.stringify({
            dish_id: dish.id,
            quantity: 1
          })
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not add dish to cart.");
      }

      await loadCart(token);

      setMessage(`${dish.name} added to your cart!`);

    } catch (err) {
      setError(err.message);
    } finally {
      setCartLoading(false);
    }
  }

  async function previewOrder() {
    try {
      setPreviewLoading(true);
      setError("");
      setMessage("");
      setPreview(null);
      setConfirmationId("");
      setOrderResult(null);

      const response = await fetch(
        `${API_URL}/api/orders/preview`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`
          },
          body: JSON.stringify({
            allow_over_2000: false
          })
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not preview order.");
      }

      setPreview(data);

      const id =
        data.confirmation_id ||
        data.confirmationId ||
        data.confirmation?.id ||
        "";

      setConfirmationId(id);

      setMessage(
        id
          ? "Order preview ready. Please review and confirm."
          : "Preview received, but confirmation ID was not found."
      );

    } catch (err) {
      setError(err.message);
    } finally {
      setPreviewLoading(false);
    }
  }

  async function placeOrder() {
    if (!confirmationId) {
      setError("Please preview your order again.");
      return;
    }

    if (!window.confirm("Are you sure you want to place this order?")) {
      return;
    }

    try {
      setPlacingOrder(true);
      setError("");
      setMessage("");

      const response = await fetch(
        `${API_URL}/api/orders/place`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`
          },
          body: JSON.stringify({
            confirmation_id: confirmationId
          })
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not place order.");
      }

      setOrderResult(data);

      if (data.order_id) {
        setTrackingId(data.order_id);
        setTrackedOrder(null);
      }

      setPreview(null);
      setConfirmationId("");

      await loadCart(token);

      setMessage("Your order has been placed successfully!");

    } catch (err) {
      setError(err.message);
    } finally {
      setPlacingOrder(false);
    }
  }

  async function trackOrder() {
    const id = trackingId.trim();

    if (!id) {
      setError("Please enter your Order ID.");
      return;
    }

    try {
      setTrackingLoading(true);
      setError("");
      setMessage("");
      setTrackedOrder(null);

      const response = await fetch(
        `${API_URL}/api/orders/${encodeURIComponent(id)}`,
        {
          headers: {
            Accept: "application/json",
            Authorization: `Bearer ${token}`
          }
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not find this order.");
      }

      setTrackedOrder(data);
      setMessage("Order details retrieved successfully!");

    } catch (err) {
      setError(err.message);
    } finally {
      setTrackingLoading(false);
    }
  }

  // Cancel an order after user confirmation
  async function cancelOrder() {
    const id = trackingId.trim();

    if (!id) {
      setError("Please enter your Order ID.");
      return;
    }

    if (!trackedOrder) {
      setError("Please track your order before cancelling it.");
      return;
    }

    if (
      !["PLACED", "ACCEPTED"].includes(
        String(trackedOrder.status).toUpperCase()
      )
    ) {
      setError("This order can no longer be cancelled.");
      return;
    }

    const confirmed = window.confirm(
      `Are you sure you want to cancel order ${id}?`
    );

    if (!confirmed) {
      return;
    }

    try {
      setCancellingOrder(true);
      setError("");
      setMessage("");

      const response = await fetch(
        `${API_URL}/api/orders/${encodeURIComponent(id)}/cancel`,
        {
          method: "POST",
          headers: {
            Accept: "application/json",
            Authorization: `Bearer ${token}`
          }
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not cancel this order.");
      }

      const refreshResponse = await fetch(
        `${API_URL}/api/orders/${encodeURIComponent(id)}`,
        {
          headers: {
            Accept: "application/json",
            Authorization: `Bearer ${token}`
          }
        }
      );

      const refreshedOrder = await refreshResponse.json();

      if (!refreshResponse.ok) {
        throw new Error(
          refreshedOrder.detail || "Order cancelled, but refresh failed."
        );
      }

      setTrackedOrder(refreshedOrder);
      setMessage("Order cancelled successfully!");

    } catch (err) {
      setError(err.message);
    } finally {
      setCancellingOrder(false);
    }
  }

  // Simulate the next delivery status
  async function simulateOrder() {
    const id = trackingId.trim();

    if (!id || !trackedOrder) {
      setError("Please track your order first.");
      return;
    }

    const currentStatus = String(trackedOrder.status).toUpperCase();

    if (["CANCELLED", "DELIVERED"].includes(currentStatus)) {
      setError("This order cannot move to another status.");
      return;
    }

    try {
      setSimulatingOrder(true);
      setError("");
      setMessage("");

      const response = await fetch(
        `${API_URL}/api/dev/simulate/${encodeURIComponent(id)}`,
        {
          method: "POST",
          headers: {
            Accept: "application/json",
            Authorization: `Bearer ${token}`
          }
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not update order status.");
      }

      const refreshResponse = await fetch(
        `${API_URL}/api/orders/${encodeURIComponent(id)}`,
        {
          headers: {
            Accept: "application/json",
            Authorization: `Bearer ${token}`
          }
        }
      );

      const refreshedOrder = await refreshResponse.json();

      if (!refreshResponse.ok) {
        throw new Error("Status updated, but tracking refresh failed.");
      }

      setTrackedOrder(refreshedOrder);

      setMessage(`Order status updated to ${data.status}!`);

    } catch (err) {
      setError(err.message);
    } finally {
      setSimulatingOrder(false);
    }
  }

  function closeMenu() {
    setSelectedRestaurant(null);
    setMenu([]);
    setMessage("");
    setError("");
  }

  return (
    <div className="app">
      <header className="navbar">
        <h1>🍃 Twiggy Genie</h1>
        <span>AI Food Ordering Assistant</span>
      </header>

      <main className="main-container">

        <section className="welcome-section">
          <h2>Discover delicious food!</h2>
          <p>Explore real restaurants from our food database.</p>
          <p>🥬 Vegetarian menu enabled</p>
        </section>

        {/* TWIGGY GENIE CHAT */}
        <Chat token={token} />

        {error && (
          <p className="error-message">{error}</p>
        )}

        {message && (
          <p className="success-message">{message}</p>
        )}

        {/* RESTAURANTS */}
        <section className="restaurant-section">
          <h2>Restaurants in Hyderabad</h2>

          {loading ? (
            <p>Loading restaurants...</p>
          ) : restaurants.length === 0 ? (
            <p>No restaurants found.</p>
          ) : (
            <div className="food-grid">
              {restaurants.map((restaurant) => (
                <article
                  className="food-card"
                  key={restaurant.id}
                >
                  <div className="food-image">🍽️</div>

                  <div className="food-details">
                    <h3>{restaurant.name}</h3>
                    <p>{restaurant.cuisine}</p>
                    <p>📍 {restaurant.city}</p>

                    <button onClick={() => openMenu(restaurant)}>
                      View Menu
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>

        {/* VEGETARIAN MENU */}
        {selectedRestaurant && (
          <section className="menu-section">
            <h2>
              {selectedRestaurant.name} - Vegetarian Menu
            </h2>

            <button onClick={closeMenu}>
              Close Menu
            </button>

            {menuLoading ? (
              <p>Loading menu...</p>
            ) : menu.length === 0 ? (
              <p>No vegetarian dishes available.</p>
            ) : (
              <div className="food-grid">
                {menu.map((dish) => (
                  <article
                    className="food-card"
                    key={dish.id}
                  >
                    <div className="food-image">🥘</div>

                    <div className="food-details">
                      <h3>{dish.name}</h3>
                      <p>🥬 Vegetarian</p>
                      <p>₹{dish.price}</p>

                      <button
                        onClick={() => addToCart(dish)}
                        disabled={cartLoading}
                      >
                        {cartLoading ? "Adding..." : "Add to Cart"}
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        )}

        {/* SHOPPING CART */}
        <section className="cart-section">
          <h2>🛒 Your Cart ({cart.length})</h2>

          {cart.length === 0 ? (
            <p>Your cart is empty.</p>
          ) : (
            <>
              {cart.map((item, index) => (
                <p key={`${item.id || item.dish_id || index}-${index}`}>
                  {item.name || item.dish_name || "Dish"} - ₹{item.price}
                  {Number(item.quantity) > 1 && ` × ${item.quantity}`}
                </p>
              ))}

              <h3>Total: ₹{cartTotal.toFixed(2)}</h3>

              <button
                onClick={previewOrder}
                disabled={previewLoading || cartLoading}
              >
                {previewLoading ? "Preparing..." : "Preview Order"}
              </button>
            </>
          )}
        </section>

        {/* ORDER PREVIEW */}
        {preview && (
          <section className="cart-section">
            <h2>📋 Order Preview</h2>

            <pre
              style={{
                whiteSpace: "pre-wrap",
                overflowWrap: "anywhere"
              }}
            >
              {JSON.stringify(preview, null, 2)}
            </pre>

            {Number(preview.total ?? preview.total_amount ?? 0) > 2000 && (
              <p>
                Your order exceeds ₹2,000. Additional confirmation may be required.
              </p>
            )}

            {confirmationId ? (
              <>
                <p>
                  Please review the order details before proceeding.
                </p>

                <button
                  onClick={placeOrder}
                  disabled={placingOrder}
                >
                  {placingOrder
                    ? "Placing Order..."
                    : "Confirm and Place Order"}
                </button>
              </>
            ) : (
              <p>
                Confirmation ID was not detected. Please preview again.
              </p>
            )}

            <button
              onClick={() => {
                setPreview(null);
                setConfirmationId("");
              }}
            >
              Cancel Preview
            </button>
          </section>
        )}

        {/* ORDER PLACED RESULT */}
        {orderResult && (
          <section className="cart-section">
            <h2>🎉 Order Placed Successfully!</h2>

            <pre
              style={{
                whiteSpace: "pre-wrap",
                overflowWrap: "anywhere"
              }}
            >
              {JSON.stringify(orderResult, null, 2)}
            </pre>
          </section>
        )}

        {/* ORDER TRACKING, CANCELLATION AND SIMULATION */}
        <section className="cart-section">
          <h2>📦 Track Your Order</h2>

          <p>
            Enter your Order ID to check the latest order details.
          </p>

          <input
            type="text"
            value={trackingId}
            onChange={(e) => {
              setTrackingId(e.target.value);
              setTrackedOrder(null);
            }}
            placeholder="Enter Order ID"
            style={{
              width: "100%",
              maxWidth: "450px",
              padding: "12px",
              marginBottom: "12px",
              borderRadius: "8px",
              border: "1px solid #ccc"
            }}
          />

          <br />

          <button
            onClick={trackOrder}
            disabled={trackingLoading || !token}
          >
            {trackingLoading ? "Checking..." : "Track Order"}
          </button>

          {trackedOrder && (
            <div style={{ marginTop: "20px" }}>
              <h3>Order Details</h3>

              <p>
                <strong>Order ID:</strong> {trackedOrder.id}
              </p>

              <p>
                <strong>Status:</strong> {trackedOrder.status}
              </p>

              <p>
                <strong>Total:</strong> ₹{trackedOrder.total}
              </p>

              <p>
                <strong>Created:</strong> {trackedOrder.created_at}
              </p>

              <h4>Items</h4>

              {(trackedOrder.items || []).map((item, index) => (
                <p key={`${item.id}-${index}`}>
                  {item.name} - ₹{item.price} × {item.quantity}
                </p>
              ))}

              {/* CANCEL ORDER BUTTON */}
              {["PLACED", "ACCEPTED"].includes(
                String(trackedOrder.status).toUpperCase()
              ) ? (
                <button
                  onClick={cancelOrder}
                  disabled={cancellingOrder || trackingLoading || simulatingOrder}
                  style={{ marginTop: "12px" }}
                >
                  {cancellingOrder ? "Cancelling..." : "Cancel Order"}
                </button>
              ) : (
                <p>
                  Order cancellation is unavailable for this order status.
                </p>
              )}

              {/* SIMULATE NEXT STATUS BUTTON */}
              {!["CANCELLED", "DELIVERED"].includes(
                String(trackedOrder.status).toUpperCase()
              ) && (
                <button
                  onClick={simulateOrder}
                  disabled={simulatingOrder || trackingLoading || cancellingOrder}
                  style={{
                    marginTop: "12px",
                    marginLeft: "10px"
                  }}
                >
                  {simulatingOrder
                    ? "Updating Status..."
                    : "Simulate Next Status"}
                </button>
              )}

              {/* DELIVERY STATUS PROGRESSION */}
              <div
                style={{
                  marginTop: "20px",
                  padding: "15px",
                  background: "#f5f2ff",
                  borderRadius: "10px"
                }}
              >
                <h4>🚚 Delivery Progress</h4>

                {[
                  "PLACED",
                  "ACCEPTED",
                  "PREPARING",
                  "OUT_FOR_DELIVERY",
                  "DELIVERED"
                ].map((status, index) => {
                  const stages = [
                    "PLACED",
                    "ACCEPTED",
                    "PREPARING",
                    "OUT_FOR_DELIVERY",
                    "DELIVERED"
                  ];

                  const currentIndex = stages.indexOf(
                    String(trackedOrder.status).toUpperCase()
                  );

                  const completed = currentIndex >= index;

                  return (
                    <p
                      key={status}
                      style={{
                        color: completed ? "#218838" : "#777",
                        fontWeight: completed ? "bold" : "normal"
                      }}
                    >
                      {completed ? "✅" : "⚪"} {status.replaceAll("_", " ")}
                    </p>
                  );
                })}

                {String(trackedOrder.status).toUpperCase() === "CANCELLED" && (
                  <p style={{ color: "#c62828", fontWeight: "bold" }}>
                    ❌ ORDER CANCELLED
                  </p>
                )}
              </div>
            </div>
          )}
        </section>
      </main>

      <footer>
        <p>Twiggy Genie | Powered by MCP</p>
      </footer>
    </div>
  );
}

export default App;
