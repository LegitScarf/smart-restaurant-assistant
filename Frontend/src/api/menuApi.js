export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

export const IS_LOCAL_API =
  API_BASE_URL.includes("127.0.0.1") || API_BASE_URL.includes("localhost");

const REQUEST_TIMEOUT_MS = 75000;

export function resolveImageUrl(imagePath) {
  if (!imagePath) return "";
  if (imagePath.startsWith("http://") || imagePath.startsWith("https://")) {
    return imagePath;
  }
  return `${API_BASE_URL}${imagePath.startsWith("/") ? imagePath : `/${imagePath}`}`;
}

async function request(endpoint, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const res = await fetch(`${API_BASE_URL}${endpoint}`, {
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
      signal: controller.signal,
      ...options,
    });

    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      let msg = data.detail || `Request failed (${res.status})`;
      if (Array.isArray(msg) && msg.length > 0) {
        const first = msg[0];
        const loc = (first.loc || []).join(" -> ");
        msg = `${loc}: ${first.msg || "Invalid input"}`;
      }
      throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
    }
    return data;
  } catch (err) {
    if (err.name === "AbortError") {
      throw new Error(
        IS_LOCAL_API
          ? "Request timed out. Please check if FastAPI is running."
          : "Request timed out while waiting for the server/AI gateway. If Render just woke up, please try sending your message once more."
      );
    }
    if (err instanceof TypeError) {
      throw new Error(
        IS_LOCAL_API
          ? `Cannot reach FastAPI backend at ${API_BASE_URL}. Start it with: python -m uvicorn Backend.main:app --reload`
          : `Cannot reach backend API at ${API_BASE_URL}. The server may be waking up—please retry in a moment.`
      );
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

export const menuApi = {
  checkHealth: () => request("/"),
  getMenu: (category) => {
    const query =
      category && category !== "All"
        ? `?category=${encodeURIComponent(category)}`
        : "";
    return request(`/menu${query}`);
  },
  getStats: () => request("/menu/stats"),
  createItem: (payload) =>
    request("/menu", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateItem: (id, payload) =>
    request(`/menu/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteItem: (id) =>
    request(`/menu/${id}`, {
      method: "DELETE",
    }),
  // Order endpoints (Customer + Admin)
  placeOrder: (payload) =>
    request("/orders", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getOrders: (status) => {
    const query =
      status && status !== "All" ? `?status=${encodeURIComponent(status)}` : "";
    return request(`/orders${query}`);
  },
  getOrderById: (id) => request(`/orders/${id}`),
  updateOrderStatus: (id, status) =>
    request(`/orders/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  // LangGraph + RAG Menu Assistant endpoint
  askMenuAssistant: (message, history = [], cart = [], session_id = "default") =>
    request("/chat", {
      method: "POST",
      body: JSON.stringify({ message, history, cart, session_id }),
    }),
};
