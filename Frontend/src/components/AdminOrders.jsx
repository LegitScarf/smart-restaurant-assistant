import React, { useCallback, useEffect, useMemo, useState } from "react";
import { ArrowRight, CheckCircle2, RefreshCw, XCircle } from "lucide-react";
import { menuApi } from "../api/menuApi";

const STATUS_FILTERS = ["All", "Placed", "Preparing", "Out for Delivery", "Delivered", "Cancelled"];

const NEXT_STATE_MAP = {
  Placed: { next: "Preparing", label: "Accept & Prepare" },
  Preparing: { next: "Out for Delivery", label: "Send Out for Delivery" },
  "Out for Delivery": { next: "Delivered", label: "Mark as Delivered" },
};

function statusClass(status) {
  if (status === "Placed") return "placed";
  if (status === "Preparing") return "preparing";
  if (status === "Out for Delivery") return "out";
  if (status === "Delivered") return "delivered";
  return "cancelled";
}

export default function AdminOrders({ showToast }) {
  const [orders, setOrders] = useState([]);
  const [statusFilter, setStatusFilter] = useState("All");
  const [loading, setLoading] = useState(true);
  const [busyOrderId, setBusyOrderId] = useState(null);

  const loadOrders = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const data = await menuApi.getOrders("All");
      setOrders(data);
    } catch (err) {
      if (!silent) showToast(err.message, "error");
    } finally {
      if (!silent) setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadOrders(false);
    const interval = setInterval(() => loadOrders(true), 5000);
    return () => clearInterval(interval);
  }, [loadOrders]);

  const handleStatusChange = async (orderId, newStatus) => {
    setBusyOrderId(orderId);
    try {
      const updated = await menuApi.updateOrderStatus(orderId, newStatus);
      setOrders((prev) => prev.map((o) => (o.id === orderId ? updated : o)));
      showToast(`Order #${orderId} updated to "${updated.status}".`);
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setBusyOrderId(null);
    }
  };

  const kpis = useMemo(() => {
    const active = orders.filter(
      (o) => o.status !== "Delivered" && o.status !== "Cancelled"
    ).length;
    const preparing = orders.filter((o) => o.status === "Preparing").length;
    const delivered = orders.filter((o) => o.status === "Delivered").length;
    const revenue = orders
      .filter((o) => o.status !== "Cancelled")
      .reduce((sum, o) => sum + Number(o.total_amount), 0);
    return { active, preparing, delivered, revenue };
  }, [orders]);

  const filteredOrders = useMemo(() => {
    if (statusFilter === "All") return orders;
    return orders.filter((o) => o.status === statusFilter);
  }, [orders, statusFilter]);

  return (
    <section>
      <div className="kpi-strip">
        <div className="kpi-box">
          <div className="kpi-label">Active Orders</div>
          <div className="kpi-val">{kpis.active}</div>
        </div>
        <div className="kpi-box">
          <div className="kpi-label">In Kitchen (Preparing)</div>
          <div className="kpi-val">{kpis.preparing}</div>
        </div>
        <div className="kpi-box">
          <div className="kpi-label">Delivered</div>
          <div className="kpi-val">{kpis.delivered}</div>
        </div>
        <div className="kpi-box">
          <div className="kpi-label">Order Revenue</div>
          <div className="kpi-val">₹{Math.round(kpis.revenue)}</div>
        </div>
      </div>

      <div
        className="filter-panel"
        style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "0.75rem" }}
      >
        <div className="category-pills">
          {STATUS_FILTERS.map((st) => (
            <button
              key={st}
              type="button"
              className={`cat-pill ${statusFilter === st ? "active" : ""}`}
              onClick={() => setStatusFilter(st)}
            >
              {st}
            </button>
          ))}
        </div>

        <button
          type="button"
          className="btn-secondary"
          style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem" }}
          onClick={() => loadOrders(false)}
        >
          <RefreshCw size={15} /> Refresh Orders
        </button>
      </div>

      {loading ? (
        <div className="orders-grid">
          {[1, 2].map((n) => (
            <div key={n} className="skeleton-card" style={{ height: 220 }} />
          ))}
        </div>
      ) : filteredOrders.length === 0 ? (
        <div className="state-card">
          <h3 style={{ fontSize: "1.15rem", fontWeight: 800 }}>No orders in this queue</h3>
          <p style={{ color: "#686b78", marginTop: "0.35rem" }}>
            Orders placed by customers on the storefront will appear here automatically within 5 seconds.
          </p>
        </div>
      ) : (
        <div className="orders-grid">
          {filteredOrders.map((order) => {
            const nextAction = NEXT_STATE_MAP[order.status];
            const isTerminal = order.status === "Delivered" || order.status === "Cancelled";
            const isBusy = busyOrderId === order.id;

            return (
              <article key={order.id} className="order-card">
                <div className="order-head">
                  <div>
                    <div style={{ fontSize: "1.12rem", fontWeight: 800 }}>Order #{order.id}</div>
                    <div style={{ fontSize: "0.85rem", fontWeight: 600, color: "#4d4d4d" }}>
                      {order.customer_name} • {order.customer_contact}
                    </div>
                    <div style={{ fontSize: "0.76rem", color: "#686b78", marginTop: "0.15rem" }}>
                      {order.created_at}
                    </div>
                  </div>
                  <span className={`order-status-pill ${statusClass(order.status)}`}>
                    {order.status}
                  </span>
                </div>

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
                      paddingTop: "0.45rem",
                      marginTop: "0.25rem",
                      fontWeight: 800,
                    }}
                  >
                    <span>Total Amount</span>
                    <span>₹{Number(order.total_amount).toFixed(2)}</span>
                  </div>
                </div>

                {!isTerminal && (
                  <div className="order-actions">
                    {nextAction && (
                      <button
                        type="button"
                        className="btn-primary"
                        style={{ flex: 1 }}
                        disabled={isBusy}
                        onClick={() => handleStatusChange(order.id, nextAction.next)}
                      >
                        {nextAction.next === "Delivered" ? (
                          <CheckCircle2 size={16} />
                        ) : (
                          <ArrowRight size={16} />
                        )}
                        {isBusy ? "Updating..." : nextAction.label}
                      </button>
                    )}
                    <button
                      type="button"
                      className="btn-card danger"
                      style={{ padding: "0.68rem 1rem" }}
                      disabled={isBusy}
                      onClick={() => handleStatusChange(order.id, "Cancelled")}
                    >
                      <XCircle size={15} /> Cancel
                    </button>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
