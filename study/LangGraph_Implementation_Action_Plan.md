# Action Plan & Code Blueprint: Adding Modular LangGraph Agentic Capabilities to CraveBite

> **Scope:** Tier 1 + Tier 2 (**excluding** order cancellation)  
> **Included Capabilities:**  
> 1. **Intent Router (`StateGraph`)** — Routes every customer message cleanly  
> 2. **Menu RAG Discovery** — Reuses `MenuRAGChatbot` + Capgemini Titan embeddings (`amazon.titan-embed-text-v2:0`)  
> 3. **Budget Combo & Meal Planner Loop** — Plans multi-course meals with a deterministic Python math-check retry loop  
> 4. **Conversational Live Order Tracking** — Checks real-time order status via `OrderManager.get_order_by_id()`  
> 5. **Conversational Cart Management** — Adds, updates, removes, or clears cart items via declarative `cart_actions`  
> 6. **Safe 2-Step Conversational Checkout** — Validates name, contact/table, and items, asks for a `Yes` confirmation, and places the order via `OrderManager.create_order()`  

---

## 1. Design Principles (Keeping It Simple & Modular)

1. **Zero edits to existing business logic:** `MenuManager`, `OrderManager`, `CGGenerativeEngineEmbeddings`, and `MenuRAGChatbot` stay **100% untouched**.
2. **One new file for all LangGraph code:** Everything lives in `Backend/agent_graph.py` (~210 lines of clean, readable Python).
3. **No external session DB or complex LangGraph interrupts:**
   - The shopping cart remains in React state (`App.jsx`) and is passed in `POST /chat`.
   - The 2-step checkout confirmation uses a simple Python dictionary (`self.pending_checkouts[session_id]`) instead of complex checkpoint/thread databases.
4. **100% backward-compatible API:** All new fields on `ChatRequest` and `ChatResponse` have defaults (`[]` / `None`), so existing tests and API clients continue working without breaking.

---

## 2. The LangGraph Architecture (`StateGraph` Flow)

```mermaid
flowchart TD
    Start(["START (POST /chat)"]) --> Router["router_node\n(Fast Regex + 1 Short LLM Intent Check)"]

    Router -->|"menu_rag"| RAG["rag_node\n(Calls existing MenuRAGChatbot.ask)"]
    Router -->|"combo_planner"| Combo["combo_planner_node\n(Picks multi-dish combo JSON)"]
    Combo --> Verify["verify_budget_node\n(Pure Python sum(prices) <= budget)"]
    Verify -->|"Over budget & attempts < 2"| Combo
    Verify -->|"Within budget"| End(["END (ChatResponse)"])

    Router -->|"track_order"| Track["order_tracker_node\n(Calls OrderManager.get_order_by_id)"]
    Router -->|"cart_action"| Cart["cart_node\n(Validates items & emits cart_actions)"]
    Router -->|"checkout / checkout_confirm"| Checkout["checkout_node\n(Stages confirmation -> OrderManager.create_order)"]

    RAG --> End
    Track --> End
    Cart --> End
    Checkout --> End
```

### Why This Graph Is Fast & Reliable on Capgemini's Network
- **Order Tracking (`"Where is order #101?"`)** and **Checkout Confirmation (`"Yes"`)** are caught by fast Python checks in `router_node` -> **0 LLM calls**!
- **Normal Menu RAG / Cart / Checkout staging** -> **1–2 fast LLM calls**.
- **Budget Combo Planner** -> **1 LLM call** (or **2** only if the first draft exceeded the user's `₹` budget).

---

## 3. Exact File-by-File Action Plan

| Step | File | Change Type | Lines Changed | Purpose |
| :-: | :--- | :---: | :---: | :--- |
| **1** | `Backend/requirements.txt` | Minor Edit | `+1` line | Add `langgraph` *(already installed locally in your Python environment!)* |
| **2** | `Backend/models.py` | Small Extension | `~18` lines | Add `CartAction`; extend `ChatRequest` (`cart`, `session_id`) & `ChatResponse` (`cart_actions`, `created_order`) |
| **3** | `Backend/agent_graph.py` | **New File** | `~210` lines | Define `AgentState`, 6 focused node methods, and compile `StateGraph` inside `CraveBiteAgent` |
| **4** | `Backend/main.py` | Small Swap | `~10` lines | Wire `POST /chat` to `CraveBiteAgent` while keeping `_sync_rag_if_loaded()` intact |
| **5** | `Frontend/src/api/menuApi.js`, `ChatWidget.jsx`, `App.jsx` | Small UI Hook | `~25` lines | Send `cart` + `sessionId` to `/chat`; apply returned `cart_actions` and `created_order` to React state |
| **6** | `Testing/test_backend.py` | Add Unit Tests | `~45` lines | Verify graph routing, budget retry math, cart actions, order tracking, and 2-step checkout |

---

## 4. How the LangGraph Code Looks (Complete Blueprint)

### Step 2 Blueprint — `Backend/models.py` (Schema Additions)

```python
class CartAction(BaseModel):
    """Declarative cart update instruction returned by the LangGraph agent to the React UI."""

    action: Literal["add", "set", "remove", "clear"]
    item_id: Optional[int] = None
    quantity: int = 1


class ChatRequest(BaseModel):
    """Request payload for the Agentic Menu Assistant."""

    model_config = ConfigDict(str_strip_whitespace=True)

    message: str = Field(..., min_length=1)
    history: list[ChatMessage] = []
    cart: list[OrderItemRequest] = []          # Current client cart snapshot
    session_id: str = "default"                # Browser tab UUID for 2-step checkout confirmation


class ChatResponse(BaseModel):
    """Grounded agent response with optional dish pills, cart mutations, or newly placed order."""

    answer: str
    matched_dishes: list[MatchedDish] = []
    cart_actions: list[CartAction] = []
    created_order: Optional[Order] = None
```

---

### Step 3 Blueprint — `Backend/agent_graph.py` (The Complete LangGraph Module)

Notice how clean LangGraph is when written as a single OOP class where **each node is just a short Python method** taking `state: AgentState` and returning a dictionary of updated state fields:

```python
import json
import re
from typing import Optional, TypedDict

from langgraph.graph import END, START, StateGraph

try:
    from Backend.menu_manager import MenuManager
    from Backend.order_manager import OrderManager
    from Backend.rag_chatbot import MenuRAGChatbot
except ImportError:
    from menu_manager import MenuManager
    from order_manager import OrderManager
    from rag_chatbot import MenuRAGChatbot


# 1. Shared Graph State (Flows cleanly from node to node)
class AgentState(TypedDict):
    message: str
    history: list[dict]
    cart: list[dict]
    session_id: str
    # Routing & Combo-Loop fields
    intent: str
    max_budget: Optional[float]
    combo_attempts: int
    budget_feedback: str
    combo_valid: bool
    # Final output fields (mapped directly to ChatResponse)
    answer: str
    matched_dishes: list[dict]
    cart_actions: list[dict]
    created_order: Optional[dict]


def _parse_json(text: str) -> dict:
    """Safely extract a JSON object from an LLM response."""
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    return json.loads(match.group(0)) if match else {}


class CraveBiteAgent:
    """Modular LangGraph StateGraph wrapping MenuRAGChatbot, MenuManager, and OrderManager."""

    def __init__(self, menu_manager: MenuManager, order_manager: OrderManager):
        self.menu_manager = menu_manager
        self.order_manager = order_manager
        self.rag_bot = MenuRAGChatbot(menu_manager=menu_manager)
        # Lightweight in-memory staging for 2-step order confirmation: {session_id: order_draft}
        self.pending_checkouts: dict[str, dict] = {}
        self.graph = self._build_graph()

    @property
    def is_ready(self) -> bool:
        return self.rag_bot.is_ready

    @property
    def init_error(self) -> Optional[str]:
        return self.rag_bot.init_error

    def sync_menu(self) -> int:
        return self.rag_bot.sync_menu()

    # -------------------- GRAPH CONSTRUCTION --------------------

    def _build_graph(self):
        workflow = StateGraph(AgentState)

        # Register the 6 modular nodes
        workflow.add_node("router", self.router_node)
        workflow.add_node("rag", self.rag_node)
        workflow.add_node("combo_planner", self.combo_planner_node)
        workflow.add_node("verify_budget", self.verify_budget_node)
        workflow.add_node("track_order", self.order_tracker_node)
        workflow.add_node("cart_action", self.cart_node)
        workflow.add_node("checkout", self.checkout_node)

        # Entry point -> Router
        workflow.add_edge(START, "router")

        # Conditional routing from Router to specialist nodes
        workflow.add_conditional_edges(
            "router",
            lambda state: state["intent"],
            {
                "menu_rag": "rag",
                "combo_planner": "combo_planner",
                "track_order": "track_order",
                "cart_action": "cart_action",
                "checkout": "checkout",
                "checkout_confirm": "checkout",
            },
        )

        # Budget Combo Loop: combo_planner -> verify_budget -> (retry OR END)
        workflow.add_edge("combo_planner", "verify_budget")
        workflow.add_conditional_edges(
            "verify_budget",
            lambda state: "end" if state["combo_valid"] else "retry",
            {"retry": "combo_planner", "end": END},
        )

        # All other specialist nodes finish directly at END
        workflow.add_edge("rag", END)
        workflow.add_edge("track_order", END)
        workflow.add_edge("cart_action", END)
        workflow.add_edge("checkout", END)

        return workflow.compile()

    # -------------------- NODE 1: ROUTER --------------------

    def router_node(self, state: AgentState) -> dict:
        msg = state["message"].strip()
        msg_lower = msg.lower()
        sid = state["session_id"]

        # Fast-path A: User is replying "Yes" / "No" to a staged checkout confirmation (0 LLM calls)
        if sid in self.pending_checkouts:
            if msg_lower in {"yes", "y", "confirm", "place order", "place it", "yes place order"}:
                return {"intent": "checkout_confirm"}
            if msg_lower in {"no", "n", "cancel", "never mind"}:
                self.pending_checkouts.pop(sid, None)
                return {
                    "intent": "checkout_confirm",  # handled cleanly in checkout_node
                }

        # Fast-path B: Explicit order ID tracking like "order #101" or "track 102" (0 LLM calls)
        if re.search(r"\b(order|track)\s*#?\s*\d{2,}\b", msg_lower):
            return {"intent": "track_order"}

        # Otherwise: 1 compact LLM classification call
        prompt = (
            "Classify the restaurant customer's message into ONE intent and optional max_budget.\n"
            "Intents:\n"
            '- "menu_rag": asking about dishes, spice, ingredients, prices, or general recommendations\n'
            '- "combo_planner": asking to build a multi-dish meal/combo (e.g. starter + main + drink) or group meal\n'
            '- "cart_action": adding, removing, changing quantity, or clearing items in their cart\n'
            '- "checkout": asking to place/checkout/submit their food order (NOTE: order cancellation is NOT supported)\n'
            '- "track_order": asking about the status of an existing order\n\n'
            'Return ONLY JSON: {"intent": "...", "max_budget": number_or_null}\n'
            f"Customer Message: {msg}"
        )
        try:
            parsed = _parse_json(self.rag_bot.llm.invoke(prompt).content)
            intent = parsed.get("intent", "menu_rag")
            if intent not in {"menu_rag", "combo_planner", "cart_action", "checkout", "track_order"}:
                intent = "menu_rag"
            budget = parsed.get("max_budget")
            return {
                "intent": intent,
                "max_budget": float(budget) if budget is not None else None,
            }
        except Exception:
            return {"intent": "menu_rag", "max_budget": None}

    # -------------------- NODE 2: MENU RAG --------------------

    def rag_node(self, state: AgentState) -> dict:
        result = self.rag_bot.ask(message=state["message"], history=state["history"])
        return {
            "answer": result["answer"],
            "matched_dishes": result["matched_dishes"],
        }

    # -------------------- NODE 3A & 3B: COMBO PLANNER + MATH VERIFIER LOOP --------------------

    def combo_planner_node(self, state: AgentState) -> dict:
        available = [i for i in self.menu_manager.get_all_items() if i["available"]]
        catalog = "\n".join(
            f"- ID {i['id']}: {i['name']} ({i['category']}, ₹{i['price']:.0f}, Spice: {i.get('spice_level') or 'None'})"
            for i in available
        )
        feedback = f"\nIMPORTANT CORRECTION: {state['budget_feedback']}" if state.get("budget_feedback") else ""
        prompt = (
            "Pick a delicious combination of available dishes from the catalog that satisfies the customer's request.\n"
            f"{feedback}\n"
            f"Available Catalog:\n{catalog}\n\n"
            f"Customer Request: {state['message']}\n"
            'Return ONLY JSON: {"dish_ids": [id1, id2, ...], "note": "1-2 appetizing sentences explaining why this combo works"}'
        )
        parsed = _parse_json(self.rag_bot.llm.invoke(prompt).content)
        chosen = []
        for raw_id in parsed.get("dish_ids", []):
            dish = self.menu_manager.get_item_by_id(int(raw_id))
            if dish and dish["available"]:
                chosen.append(dish)

        return {
            "matched_dishes": chosen,
            "answer": parsed.get("note", "Here is a curated meal combo for you!"),
            "combo_attempts": state.get("combo_attempts", 0) + 1,
        }

    def verify_budget_node(self, state: AgentState) -> dict:
        chosen = state.get("matched_dishes", [])
        budget = state.get("max_budget")
        total = sum(float(d["price"]) for d in chosen)

        # If over budget and we haven't retried yet -> loop back to combo_planner_node!
        if budget and chosen and total > budget and state["combo_attempts"] < 2:
            return {
                "combo_valid": False,
                "budget_feedback": (
                    f"Your previous combo totaled ₹{total:.0f}, which is over the ₹{budget:.0f} budget. "
                    f"Choose cheaper items so the sum is <= ₹{budget:.0f}."
                ),
            }

        if not chosen:
            return {
                "combo_valid": True,
                "answer": "I couldn't assemble a combo within that exact budget—try increasing the budget slightly!",
            }

        lines = "\n".join(
            f"- **{d['name']}** ({d['category']}) — ₹{d['price']:.0f}" for d in chosen
        )
        summary = f"{state['answer']}\n\n{lines}\n\n**Combo Total: ₹{total:.0f}**"
        compact = [
            {
                "id": d["id"],
                "name": d["name"],
                "category": d["category"],
                "price": d["price"],
                "spice_level": d.get("spice_level", ""),
                "available": True,
            }
            for d in chosen
        ]
        return {"combo_valid": True, "answer": summary, "matched_dishes": compact}

    # -------------------- NODE 4: LIVE ORDER TRACKER --------------------

    def order_tracker_node(self, state: AgentState) -> dict:
        match = re.search(r"\b(\d{2,})\b", state["message"])
        if not match:
            return {
                "answer": "Please share your **Order ID** (for example, `Order #101`) so I can look up its live kitchen status!"
            }

        order_id = int(match.group(1))
        order = self.order_manager.get_order_by_id(order_id)
        if not order:
            return {"answer": f"I couldn't find **Order #{order_id}**. Please double-check the order number!"}

        items_text = ", ".join(f"{it['quantity']}× {it['name']}" for it in order["items"])
        return {
            "answer": (
                f"**Order #{order['id']}** for **{order['customer_name']}** is currently **{order['status']}**.\n"
                f"- **Items:** {items_text}\n"
                f"- **Total:** ₹{order['total_amount']:.0f} (placed at {order['created_at']})"
            )
        }

    # -------------------- NODE 5: CART ACTIONS --------------------

    def cart_node(self, state: AgentState) -> dict:
        all_items = self.menu_manager.get_all_items()
        catalog = "\n".join(
            f"- ID {i['id']}: {i['name']} (₹{i['price']:.0f}, Available={i['available']})"
            for i in all_items
        )
        prompt = (
            "Translate the customer's cart request into JSON cart actions using exact item IDs from the catalog.\n"
            'Allowed actions: "add" (adds quantity), "set" (sets exact quantity), "remove", or "clear".\n'
            f"Catalog:\n{catalog}\n"
            f"Current Cart: {state['cart']}\n"
            f"Customer Request: {state['message']}\n"
            'Return ONLY JSON: {"actions": [{"action": "add", "item_id": 5, "quantity": 2}], "reply": "..."}'
        )
        parsed = _parse_json(self.rag_bot.llm.invoke(prompt).content)
        valid_actions = []
        unavailable_names = []

        for act in parsed.get("actions", []):
            kind = act.get("action")
            if kind == "clear":
                valid_actions.append({"action": "clear", "item_id": None, "quantity": 0})
                continue
            dish = self.menu_manager.get_item_by_id(int(act.get("item_id") or 0))
            if not dish:
                continue
            if kind in {"add", "set"} and not dish["available"]:
                unavailable_names.append(dish["name"])
                continue
            valid_actions.append(
                {"action": kind, "item_id": dish["id"], "quantity": max(1, int(act.get("quantity", 1)))}
            )

        reply = parsed.get("reply", "Updated your cart!")
        if unavailable_names:
            reply += f" (Note: {', '.join(unavailable_names)} is currently sold out and could not be added.)"

        return {"answer": reply, "cart_actions": valid_actions}

    # -------------------- NODE 6: 2-STEP CHECKOUT (NO CANCELLATION) --------------------

    def checkout_node(self, state: AgentState) -> dict:
        sid = state["session_id"]

        # Step 2: Confirming (or declining) an already-staged checkout
        if state["intent"] == "checkout_confirm":
            pending = self.pending_checkouts.pop(sid, None)
            if not pending or state["message"].strip().lower() in {"no", "n", "cancel", "never mind"}:
                return {"answer": "No problem—your order was not placed, and your cart items are still saved."}

            created = self.order_manager.create_order(
                customer_name=pending["customer_name"],
                customer_contact=pending["customer_contact"],
                items=pending["items"],
            )
            return {
                "answer": (
                    f"Order **#{created['id']}** has been placed for **{created['customer_name']}**! "
                    f"Total: **₹{created['total_amount']:.0f}**. You can track its live status anytime."
                ),
                "created_order": created,
                "cart_actions": [{"action": "clear", "item_id": None, "quantity": 0}],
            }

        # Guardrail: Politely refuse order cancellation if a user asks to cancel an existing placed order
        if "cancel" in state["message"].lower() and re.search(r"\border\b", state["message"].lower()):
            return {
                "answer": "Orders cannot be cancelled through chat once placed—please contact the restaurant staff directly for changes."
            }

        # Step 1: Extract name, contact/table, and items (from cart or message) to stage confirmation
        available = [i for i in self.menu_manager.get_all_items() if i["available"]]
        catalog = "\n".join(f"- ID {i['id']}: {i['name']} (₹{i['price']:.0f})" for i in available)
        recent_hist = "\n".join(f"{t['role']}: {t['content']}" for t in state["history"][-4:])

        prompt = (
            "Extract checkout details from the conversation and current cart.\n"
            "If the customer didn't specify new items in their message, use Current Cart items.\n"
            f"Available Catalog:\n{catalog}\n"
            f"Current Cart: {state['cart']}\n"
            f"Recent History:\n{recent_hist}\n"
            f"Latest Message: {state['message']}\n"
            'Return ONLY JSON: {"customer_name": "str_or_empty", "customer_contact": "str_or_empty", "items": [{"item_id": 5, "quantity": 1}]}'
        )
        parsed = _parse_json(self.rag_bot.llm.invoke(prompt).content)
        items = parsed.get("items") or state["cart"]
        name = (parsed.get("customer_name") or "").strip()
        contact = (parsed.get("customer_contact") or "").strip()

        if not items:
            return {"answer": "Your cart is currently empty! Tell me which dishes you'd like to add first."}

        if not name or not contact:
            return {
                "answer": "Almost ready to place your order! Please share your **Name** and **Table Number / Delivery Address**."
            }

        # Validate items & calculate exact server-side preview total
        preview_lines = []
        clean_items = []
        total = 0.0
        for entry in items:
            dish = self.menu_manager.get_item_by_id(int(entry["item_id"]))
            if not dish or not dish["available"]:
                continue
            qty = max(1, min(20, int(entry["quantity"])))
            sub = dish["price"] * qty
            total += sub
            clean_items.append({"item_id": dish["id"], "quantity": qty})
            preview_lines.append(f"{qty}× {dish['name']} (₹{sub:.0f})")

        if not clean_items:
            return {"answer": "Those items are currently unavailable—please pick available dishes from the menu."}

        self.pending_checkouts[sid] = {
            "customer_name": name,
            "customer_contact": contact,
            "items": clean_items,
        }
        return {
            "answer": (
                f"Please confirm your order for **{name}** ({contact}):\n"
                f"- {', '.join(preview_lines)}\n"
                f"- **Total: ₹{total:.0f}**\n\n"
                "Reply **Yes** to place your order!"
            )
        }

    # -------------------- PUBLIC ENTRYPOINT --------------------

    def invoke(
        self,
        message: str,
        history: Optional[list[dict]] = None,
        cart: Optional[list[dict]] = None,
        session_id: str = "default",
    ) -> dict:
        if not self.is_ready:
            raise RuntimeError(self.init_error or "Menu Assistant is not initialized.")

        final_state = self.graph.invoke(
            {
                "message": message,
                "history": history or [],
                "cart": cart or [],
                "session_id": session_id,
                "intent": "menu_rag",
                "max_budget": None,
                "combo_attempts": 0,
                "budget_feedback": "",
                "combo_valid": False,
                "answer": "",
                "matched_dishes": [],
                "cart_actions": [],
                "created_order": None,
            }
        )
        return {
            "answer": final_state["answer"],
            "matched_dishes": final_state["matched_dishes"],
            "cart_actions": final_state["cart_actions"],
            "created_order": final_state["created_order"],
        }
```

---

### Step 4 Blueprint — `Backend/main.py` (Minimal 10-Line Wiring)

In `Backend/main.py`, `POST /chat` simply calls `agent.invoke(...)`:

```python
_agent: Optional[CraveBiteAgent] = None


def get_agent() -> CraveBiteAgent:
    global _agent
    if _agent is None or not _agent.is_ready:
        _agent = CraveBiteAgent(menu_manager=manager, order_manager=order_manager)
    return _agent


@app.post("/chat", response_model=ChatResponse, tags=["Menu Assistant (LangGraph)"])
def chat_with_menu(payload: ChatRequest):
    agent = get_agent()
    if not agent.is_ready:
        raise HTTPException(status_code=503, detail=agent.init_error or "Menu Assistant unavailable.")
    try:
        return agent.invoke(
            message=payload.message,
            history=[m.model_dump() for m in payload.history],
            cart=[c.model_dump() for c in payload.cart],
            session_id=payload.session_id,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Menu Assistant error: {exc}")
```

---

### Step 5 Blueprint — `Frontend/src/components/ChatWidget.jsx` (~20 Lines to Apply Actions)

In `ChatWidget.jsx`:
1. Create a persistent per-tab `sessionId`:
   ```javascript
   const [sessionId] = useState(() => crypto.randomUUID());
   ```
2. Pass `cartSnapshot` (`cartEntries.map(e => ({ item_id: e.item.id, quantity: e.quantity }))`) and `sessionId` to `menuApi.askMenuAssistant(...)`.
3. When `POST /chat` responds:
   - If `data.cart_actions?.length > 0` -> call a small `onApplyCartActions(data.cart_actions)` prop in `App.jsx` (`add`, `set`, `remove`, `clear`) so the bottom Floating Cart Bar updates live in real time!
   - If `data.created_order` -> call `onOrderCreatedFromChat(data.created_order)` in `App.jsx` to record the new order ID in `trackedOrderIds` (`localStorage`) and pop open the confirmation toast!

---

## 5. End-to-End Verification Checklist (Once Implemented)

| Test Scenario | Sample Chat Input | Expected Graph Path & Result |
| :--- | :--- | :--- |
| **1. Semantic Menu RAG** | *"I want something spicy. What dishes do you have?"* | `router -> rag -> END` (Capgemini Titan embeddings + dish `+ Add` pills) |
| **2. Budget Combo Loop** | *"Build me a 1 starter + 1 main + 1 drink meal under ₹450"* | `router -> combo_planner -> verify_budget -> (retry if > ₹450) -> END` (exact verified total) |
| **3. Live Order Tracking** | *"Where is my order #101?"* | `router (0 LLM calls) -> track_order -> END` (live kitchen status + items) |
| **4. Chat Cart Mutation** | *"Add 2 Paneer Tikkas and 1 Mango Lassi to my cart"* | `router -> cart_action -> END` (React Floating Cart Bar updates to `3 items • ₹623` automatically) |
| **5. 2-Step Checkout** | *"Checkout my cart for Arpan, Table 4"* -> *"Yes"* | Turn 1 stages confirmation; Turn 2 (`0` router LLM calls) creates Order `#102`, clears cart, and syncs Live Order Tracker |
| **6. No Order Cancellation** | *"Cancel order #102"* | Politely informs the user that placed orders cannot be cancelled via chat |
