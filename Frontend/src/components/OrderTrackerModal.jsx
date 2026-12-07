import React, { useEffect, useState } from "react";
import { Clock, RefreshCw, X } from "lucide-react";
import { menuApi } from "../api/menuApi";

const STEPS = ["Placed", "Preparing", "Out for Delivery", "Delivered"];

function statusClass(status) {
  if (status === "Placed") return "placed";
  if (status === "Preparing") return "preparing";
  if (status === "Out for Delivery") return "out";
  if (status === "Delivered") return "delivered";
  return "cancelled";
}

export default function OrderTrackerModal({ orderIds, activeOrderId, onSelectOrderId, onClose }) {
  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const fetchOrder = async (id) => {
    if (!id) return;
    setLoading(true);
    setError("");
    try {
      const data = await menuApi.getOrderById(id);
      setOrder(data);
    } catch (err) {
      setError(err.message || `Order #${id} could not be loaded.`);
      setOrder(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!activeOrderId) return;
    fetchOrder(activeOrderId);

    // Poll every 5 seconds while the order is active
    const interval = setInterval(async () => {
      try {
        const latest = await menuApi.getOrderById(activeOrderId);
        setOrder(latest);
        if (latest.status === "Delivered" || latest.status === "Cancelled") {
          clearInterval(interval);
        }
      } catch {
        // Ignore transient polling errors
      }
    }, 5000);

    return () => clearInterval(interval);
  }, [activeOrderId]);

  const currentIdx = order ? STEPS.indexOf(order.status) : -1;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" style={{ maxWidth: 540 }} onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2 className="modal-title" style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <Clock size={20} /> Live Order Tracker
          </h2>
          <button type="button" className="modal-close" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        {orderIds.length === 0 ? (
          <div className="state-card">
            <h3 style={{ fontSize: "1.05rem", fontWeight: 800 }}>No orders placed yet</h3>
            <p style={{ color: "#686b78", fontSize: "0.86rem", marginTop: "0.35rem" }}>
              Add dishes to your cart and place an order to track its live status here.
            </p>
          </div>
        ) : (
          <>
            {orderIds.length > 1 && (
              <div className="category-pills" style={{ marginBottom: "1rem" }}>
                {orderIds.map((id) => (
                  <button
                    key={id}
                    type="button"
                    className={`cat-pill ${id === activeOrderId ? "active" : ""}`}
                    onClick={() => onSelectOrderId(id)}
                  >
                    Order #{id}
                  </button>
                ))}
              </div>
            )}

            {error && <div className="form-error">{error}</div>}

            {loading && !order ? (
              <p style={{ color: "#686b78", fontSize: "0.9rem" }}>Loading order details...</p>
            ) : order ? (
              <div>
                <div className="order-head">
                  <div>
                    <div style={{ fontSize: "1.12rem", fontWeight: 800 }}>Order #{order.id}</div>
                    <div style={{ fontSize: "0.82rem", color: "#686b78" }}>
                      {order.customer_name} • {order.customer_contact}
                    </div>
                    <div style={{ fontSize: "0.76rem", color: "#686b78", marginTop: "0.15rem" }}>
                      Placed at {order.created_at}
                    </div>
                  </div>
                  <span className={`order-status-pill ${statusClass(order.status)}`}>
                    {order.status}
                  </span>
                </div>

                {order.status === "Cancelled" ? (
                  <div className="form-error" style={{ margin: "1rem 0" }}>
                    This order was cancelled by the restaurant.
                  </div>
                ) : (
                  <div className="progress-steps">
                    {STEPS.map((step, idx) => {
                      const cls =
                        idx < currentIdx
                          ? "done"
                          : idx === currentIdx
                          ? "current"
                          : "";
                      return (
                        <div key={step} className={`progress-step ${cls}`}>
                          {idx + 1}. {step}
                        </div>
                      );
                    })}
                  </div>
                )}

                <div className="order-items-box">
                  {order.items.map((line) => (
                    <div key={line.item_id} className="order-item-line">
                      <span>
                        <strong>{line.quantity} ×</strong> {line.name}
                      </span>
                      <strong>₹{Number(line.subtotal).toFixed(2)}</strong>
                    </div>
                  ))}
                  <div
                    className="order-item-line"
                    style={{
                      borderTop: "1px dashed #d1d5db",
                      paddingTop: "0.5rem",
                      marginTop: "0.3rem",
                      fontWeight: 800,
                    }}
                  >
                    <span>Total Paid</span>
                    <span>₹{Number(order.total_amount).toFixed(2)}</span>
                  </div>
                </div>

                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    marginTop: "1rem",
                  }}
                >
                  <span style={{ fontSize: "0.78rem", color: "#686b78", fontWeight: 600 }}>
                    {order.status === "Delivered" || order.status === "Cancelled"
                      ? "Order finalized"
                      : "Auto-refreshing every 5 seconds..."}
                  </span>
                  <button
                    type="button"
                    className="btn-secondary"
                    style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem", padding: "0.45rem 0.85rem" }}
                    onClick={() => fetchOrder(order.id)}
                  >
                    <RefreshCw size={14} /> Refresh
                  </button>
                </div>
              </div>
            ) : null}
          </>
        )}
      </div>
    </div>
  );
}
