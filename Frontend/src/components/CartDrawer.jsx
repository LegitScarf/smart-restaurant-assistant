import React, { useState } from "react";
import { Minus, Plus, ShoppingBag, Trash2, X } from "lucide-react";

export default function CartDrawer({
  cartItems,
  onUpdateQty,
  onClearCart,
  onPlaceOrder,
  onClose,
}) {
  const [customerName, setCustomerName] = useState("");
  const [customerContact, setCustomerContact] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const totalAmount = cartItems.reduce(
    (sum, entry) => sum + Number(entry.item.price) * entry.quantity,
    0
  );

  const handleCheckout = async (e) => {
    e.preventDefault();
    setError("");
    if (!customerName.trim()) {
      setError("Please enter your name.");
      return;
    }
    if (!customerContact.trim()) {
      setError("Please enter your phone number, address, or table number.");
      return;
    }
    if (cartItems.length === 0) {
      setError("Your cart is empty.");
      return;
    }

    setSubmitting(true);
    try {
      await onPlaceOrder({
        customer_name: customerName.trim(),
        customer_contact: customerContact.trim(),
        items: cartItems.map((entry) => ({
          item_id: entry.item.id,
          quantity: entry.quantity,
        })),
      });
      onClose();
    } catch (err) {
      setError(err.message || "Could not place order.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer-panel" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2 className="modal-title" style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <ShoppingBag size={20} /> Your Cart ({cartItems.reduce((s, e) => s + e.quantity, 0)})
          </h2>
          <button type="button" className="modal-close" onClick={onClose} aria-label="Close cart">
            <X size={18} />
          </button>
        </div>

        {cartItems.length === 0 ? (
          <div className="state-card" style={{ marginTop: "1rem" }}>
            <h3 style={{ fontSize: "1.05rem", fontWeight: 800 }}>Your cart is empty</h3>
            <p style={{ color: "#686b78", fontSize: "0.86rem", marginTop: "0.35rem" }}>
              Add delicious dishes from the menu to place an order.
            </p>
          </div>
        ) : (
          <>
            <div className="cart-items-list">
              {cartItems.map(({ item, quantity }) => (
                <div key={item.id} className="cart-item-row">
                  <div style={{ minWidth: 0, flex: 1 }}>
                    <div style={{ fontWeight: 800, fontSize: "0.92rem" }}>{item.name}</div>
                    <div style={{ color: "#686b78", fontSize: "0.8rem", fontWeight: 600 }}>
                      ₹{Number(item.price).toFixed(2)} × {quantity} ={" "}
                      <strong style={{ color: "#02060c" }}>
                        ₹{(Number(item.price) * quantity).toFixed(2)}
                      </strong>
                    </div>
                  </div>

                  <div style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
                    <button
                      type="button"
                      className="modal-close"
                      style={{ width: 28, height: 28 }}
                      onClick={() => onUpdateQty(item, quantity - 1)}
                      aria-label={`Decrease quantity of ${item.name}`}
                    >
                      <Minus size={14} />
                    </button>
                    <span style={{ fontWeight: 800, minWidth: 20, textAlign: "center" }}>
                      {quantity}
                    </span>
                    <button
                      type="button"
                      className="modal-close"
                      style={{ width: 28, height: 28 }}
                      onClick={() => onUpdateQty(item, quantity + 1)}
                      aria-label={`Increase quantity of ${item.name}`}
                    >
                      <Plus size={14} />
                    </button>
                  </div>
                </div>
              ))}
            </div>

            <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: "0.9rem" }}>
              <button
                type="button"
                className="btn-secondary"
                style={{ padding: "0.4rem 0.75rem", fontSize: "0.78rem", display: "inline-flex", alignItems: "center", gap: "0.3rem" }}
                onClick={onClearCart}
              >
                <Trash2 size={13} /> Clear Cart
              </button>
            </div>

            <div className="cart-summary-box">
              <span>Grand Total</span>
              <span>₹{totalAmount.toFixed(2)}</span>
            </div>

            {error && <div className="form-error">{error}</div>}

            <form onSubmit={handleCheckout}>
              <div className="form-group">
                <label className="form-label" htmlFor="checkout-name">
                  Your Name
                </label>
                <input
                  id="checkout-name"
                  type="text"
                  className="form-input"
                  placeholder="e.g., Arpan"
                  value={customerName}
                  onChange={(e) => setCustomerName(e.target.value)}
                />
              </div>

              <div className="form-group">
                <label className="form-label" htmlFor="checkout-contact">
                  Delivery Address / Phone / Table No.
                </label>
                <input
                  id="checkout-contact"
                  type="text"
                  className="form-input"
                  placeholder="e.g., 9876543210 • Flat 402"
                  value={customerContact}
                  onChange={(e) => setCustomerContact(e.target.value)}
                />
              </div>

              <button
                type="submit"
                className="btn-primary"
                style={{ width: "100%", padding: "0.82rem 1rem", fontSize: "0.95rem" }}
                disabled={submitting}
              >
                {submitting ? "Placing Order..." : `Place Order • ₹${totalAmount.toFixed(2)}`}
              </button>
            </form>
          </>
        )}
      </aside>
    </div>
  );
}
