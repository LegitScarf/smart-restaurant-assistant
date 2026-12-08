import React, { useEffect, useRef, useState } from "react";
import { MessageCircle, Plus, Send, Sparkles, X } from "lucide-react";
import { menuApi } from "../api/menuApi";

const STARTER_PROMPTS = [
  "I want something spicy. What dishes do you have?",
  "Show me delicious options under ₹150",
  "What sweet desserts do you recommend?",
  "Something creamy and non-spicy?",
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

export default function ChatWidget({ allItems, hasFloatingCart, onQuickAddToCart }) {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content:
        "Hi! I'm CraveBite's Menu Assistant. Ask me about spicy dishes, desserts, ingredients, or budget picks!",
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

    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setInput("");
    setSending(true);

    try {
      const data = await menuApi.askMenuAssistant(trimmed, historyForApi);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.answer,
          matched_dishes: data.matched_dishes || [],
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
                  Powered by LangChain + ChromaDB RAG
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
            {messages.map((msg, idx) => (
              <div key={idx} className={`chat-bubble-wrap ${msg.role}`}>
                <div className={`chat-bubble ${msg.role} ${msg.isError ? "error" : ""}`}>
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
              </div>
            ))}

            {sending && (
              <div className="chat-bubble-wrap assistant">
                <div className="chat-bubble assistant">Searching menu &amp; thinking...</div>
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
              placeholder="Ask about spicy dishes, prices, desserts..."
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
