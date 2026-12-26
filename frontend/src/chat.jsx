
import { useState } from "react";

const BRIDGE_URL = "http://127.0.0.1:8002";

function Chat({ token }) {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content:
        "👋 Welcome to Twiggy Genie! Tell me what food you would like to order.",
    },
  ]);

  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);

  async function sendMessage(e) {
    e.preventDefault();

    const message = input.trim();

    if (!message || loading) return;

    setMessages((previous) => [
      ...previous,
      { role: "user", content: message },
    ]);

    setInput("");
    setLoading(true);

    try {
      if (!token) {
        throw new Error("Authentication token is not ready. Please wait.");
      }

      const response = await fetch(`${BRIDGE_URL}/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ message }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Genie could not process your request.");
      }

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: data.reply || "I couldn't find a response. Please try again.",
        },
      ]);
    } catch (error) {
      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: `Sorry, something went wrong: ${error.message}`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="genie-chat">
      <div className="genie-chat-header">
        <div>
          <h2>✨ Twiggy Genie</h2>
          <p>Your AI food ordering assistant</p>
        </div>

        <span className="genie-status">
          ● {token ? "Online" : "Connecting..."}
        </span>
      </div>

      <div className="genie-chat-messages">
        {messages.map((message, index) => (
          <div
            key={index}
            className={`genie-message ${message.role}`}
          >
            <span className="genie-message-label">
              {message.role === "user" ? "You" : "Genie"}
            </span>

            <p>{message.content}</p>
          </div>
        ))}

        {loading && (
          <div className="genie-message assistant">
            <span className="genie-message-label">Genie</span>
            <p>Thinking...</p>
          </div>
        )}
      </div>

      <form className="genie-chat-form" onSubmit={sendMessage}>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Find vegetarian food in Hyderabad..."
          disabled={loading || !token}
        />

        <button type="submit" disabled={loading || !input.trim() || !token}>
          {loading ? "Sending..." : "Send"}
        </button>
      </form>
    </section>
  );
}

export default Chat;
