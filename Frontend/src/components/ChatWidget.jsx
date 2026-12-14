import React, { useEffect, useRef, useState } from "react";
import { Check, Clock, MessageCircle, Plus, Send, Sparkles, X } from "lucide-react";
import { menuApi } from "../api/menuApi";

const STARTER_PROMPTS = [
  "I want something spicy. What dishes do you have?",
  "Build a starter + main + drink combo under ₹500",
  "Add 2 Paneer Tikkas and 1 Mango Lassi to my cart",
  "Show me delicious options under ₹150",
];

function renderFormattedText(text) {
  return String(text || "")
    .split(/(\*\*[^*]+\*\*)/g)
    .map((part, i) =>
      part.startsWith("**") && part.endsWith("**") ? (
        <strong key={i}>{part.slice(2, -2)}</strong>
      ) : (
        <React.Fragment key={i}>{part}</React.Fragment>
      )
    );
}

export default function ChatWidget({
  allItems,
  cartEntries = [],
  hasFloatingCart,
  onQuickAddToCart,
  onApplyCartActions,
  onOrderCreatedFromChat,
  onOpenOrderTracker,
}) {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [sessionId] = useState(() =>
    typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : `sess-${Math.random().toString(36).slice(2, 10)}`
  );
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content:
        "Hi! I'm CraveBite's AI Assistant. Ask me for spicy dishes, budget meal combos, adding items to your cart, checking out, or tracking an order!",
      matched_dishes: [],
    },
  ]);

  const listEndRef = useRef(null);

  useEffect(() => {
    if (open) {
      listEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, open, sending]);

  const sendMessage = async (text) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;

    const historyForApi = messages
      .filter((_, idx) => idx > 0) // skip greeting
      .slice(-6)
      .map((m) => ({ role: m.role, content: m.content }));

    const cartPayload = cartEntries.map((entry) => ({
      item_id: entry.item.id,
      quantity: entry.quantity,
    }));

    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setInput("");
    setSending(true);

    try {
      const data = await menuApi.askMenuAssistant(
        trimmed,
        historyForApi,
        cartPayload,
        sessionId
      );

      if (data.created_order && onOrderCreatedFromChat) {
        onOrderCreatedFromChat(data.created_order);
      } else if (data.cart_actions && data.cart_actions.length > 0 && onApplyCartActions) {
        onApplyCartActions(data.cart_actions);
      }

      const asksConfirm =
        typeof data.answer === "string" &&
        data.answer.toLowerCase().includes("reply **yes** to place your order");

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.answer,
          matched_dishes: data.matched_dishes || [],
          created_order: data.created_order || null,
          awaitingConfirm: asksConfirm,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: err.message || "Sorry, I couldn't reach the Menu Assistant right now.",
          matched_dishes: [],
          isError: true,
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  const handleAddRecommended = (dishMeta) => {
    const fullItem = allItems.find((item) => item.id === dishMeta.id);
    if (fullItem && fullItem.available) {
      onQuickAddToCart(fullItem);
    }
  };

  const bottomOffset = hasFloatingCart ? "5.6rem" : "1.4rem";

  return (
    <>
      {!open && (
        <button
          type="button"
          className="chat-fab"
          style={{ bottom: bottomOffset }}
          onClick={() => setOpen(true)}
          aria-label="Open CraveBite Menu Assistant"
        >
          <MessageCircle size={20} />
          <span>Ask Menu AI</span>
        </button>
      )}

      {open && (
        <section
          className="chat-panel"
          style={{ bottom: bottomOffset }}
          aria-label="CraveBite Menu Assistant"
        >
          <div className="chat-header">
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <Sparkles size={18} />
              <div>
                <div style={{ fontWeight: 800, fontSize: "0.95rem" }}>CraveBite Menu Assistant</div>
                <div style={{ fontSize: "0.72rem", opacity: 0.9 }}>
                  Powered by LangGraph + ChromaDB RAG
                </div>
              </div>
            </div>
            <button
              type="button"
              className="chat-close-btn"
              onClick={() => setOpen(false)}
              aria-label="Close chat"
            >
              <X size={16} />
            </button>
          </div>

          <div className="chat-messages">
            {messages.map((msg, idx) => {
              const isLatest = idx === messages.length - 1;
              return (
                <div key={idx} className={`chat-bubble-wrap ${msg.role}`}>
                  <div
                    className={`chat-bubble ${msg.role} ${msg.isError ? "error" : ""}`}
                    style={{ whiteSpace: "pre-line" }}
                  >
                    {renderFormattedText(msg.content)}
                  </div>

                  {msg.role === "assistant" && msg.matched_dishes && msg.matched_dishes.length > 0 && (
                    <div className="chat-dish-chips">
                      {msg.matched_dishes.map((dish) => (
                        <button
                          key={dish.id}
                          type="button"
                          className="chat-dish-chip"
                          onClick={() => handleAddRecommended(dish)}
                          title={`Add ${dish.name} to cart`}
                        >
                          <span>
                            {dish.name} • ₹{Math.round(dish.price)}
                          </span>
                          <span className="chat-dish-add">
                            <Plus size={12} strokeWidth={3} /> Add
                          </span>
                        </button>
                      ))}
                    </div>
                  )}

                  {msg.role === "assistant" && msg.awaitingConfirm && isLatest && !sending && (
                    <div className="chat-dish-chips">
                      <button
                        type="button"
                        className="chat-dish-chip"
                        onClick={() => sendMessage("Yes")}
                      >
                        <span className="chat-dish-add">
                          <Check size={12} strokeWidth={3} /> Yes, Place Order
                        </span>
                      </button>
                      <button
                        type="button"
                        className="chat-dish-chip"
                        onClick={() => sendMessage("No")}
                      >
                        <span>No, Keep Editing</span>
                      </button>
                    </div>
                  )}

                  {msg.role === "assistant" && msg.created_order && onOpenOrderTracker && (
                    <div className="chat-dish-chips">
                      <button
                        type="button"
                        className="chat-dish-chip"
                        onClick={() => onOpenOrderTracker(msg.created_order.id)}
                      >
                        <span style={{ display: "inline-flex", alignItems: "center", gap: "0.3rem" }}>
                          <Clock size={12} /> Track Order #{msg.created_order.id}
                        </span>
                      </button>
                    </div>
                  )}
                </div>
              );
            })}

            {sending && (
              <div className="chat-bubble-wrap assistant">
                <div className="chat-bubble assistant">Thinking &amp; running agent...</div>
              </div>
            )}
            <div ref={listEndRef} />
          </div>

          {messages.length <= 2 && (
            <div className="chat-starters">
              {STARTER_PROMPTS.map((q) => (
                <button
                  key={q}
                  type="button"
                  className="chat-starter-chip"
                  disabled={sending}
                  onClick={() => sendMessage(q)}
                >
                  {q}
                </button>
              ))}
            </div>
          )}

          <form
            className="chat-input-row"
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage(input);
            }}
          >
            <input
              type="text"
              className="chat-input"
              placeholder="Ask for dishes, combos, cart updates, or order status..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={sending}
            />
            <button
              type="submit"
              className="chat-send-btn"
              disabled={sending || !input.trim()}
              aria-label="Send message"
            >
              <Send size={16} />
            </button>
          </form>
        </section>
      )}
    </>
  );
}
