# LangGraph Automation Functionality — Complete Step-by-Step Codebase Walkthrough

> **Goal of this document:** Explain **every single line, constant, state field, helper, node, and graph edge** of `Backend/agent_graph.py` (all 541 lines!), plus its schemas in `Backend/models.py`, its FastAPI route in `Backend/main.py`, and how `ChatWidget.jsx` + `App.jsx` execute agentic actions in the browser.

---

## Files Covered in This Guide
1. **`Backend/agent_graph.py`** (100% complete step-by-step walkthrough from Line 1 to Line 541)
2. **`Backend/models.py`** (`ChatRequest`, `CartAction`, `ChatResponse`)
3. **`Backend/main.py`** (`get_agent()` singleton & `POST /chat` route)
4. **Frontend Agentic Integration (`ChatWidget.jsx` & `App.jsx`)**

---

## Part 1: Complete Line-by-Line Walkthrough of `Backend/agent_graph.py`

### 1. Imports & Confirmation Vocabulary Sets (Lines 1–38)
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
```
- **`StateGraph`, `START`, `END` (`langgraph.graph`):** Core LangGraph primitives used to define a stateful directed graph (including cycles!) and compile it into an executable workflow.
- **`TypedDict`:** Defines the schema of the shared state dictionary passed from node to node.
- **Imports `MenuManager`, `OrderManager`, and `MenuRAGChatbot`:** Notice how `CraveBiteAgent` sits at the top of the backend architecture as the **orchestrator**, uniting all three subsystems!

```python
AFFIRMATIVE_REPLIES = {
    "yes", "y", "confirm", "place order", "place it",
    "yes place order", "yes confirm", "sure", "ok", "okay", "go ahead",
}
NEGATIVE_REPLIES = {
    "no", "n", "cancel", "never mind", "nevermind",
    "dont place", "do not place", "stop",
}
```
- Pre-defined normalized reply sets (`set` lookup in Python is `O(1)` instant!). Used by `router_node` and `checkout_node` to handle Step 2 of checkout confirmation (`"Yes"` vs `"No"`) deterministically with **0 LLM calls**.

---

### 2. The Shared Graph Memory: `AgentState` (Lines 41–56)
```python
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
    # Output fields (mapped directly to ChatResponse)
    answer: str
    matched_dishes: list[dict]
    cart_actions: list[dict]
    created_order: Optional[dict]
```
In LangGraph, **every node takes `state: AgentState` as input and returns a dictionary of only the fields it wants to update**, which LangGraph merges into `AgentState`. The 14 fields fall into 3 clear groups:
1. **Inputs (4 fields):**
   - `message`: Latest customer message string.
   - `history`: Recent conversation turns (`[{"role": "user"|"assistant", "content": "..."}]`).
   - `cart`: Snapshot of browser cart (`[{"item_id": 5, "quantity": 2}]`).
   - `session_id`: Unique browser tab ID for isolating staged checkouts.
2. **Internal Graph Control & Loop Fields (5 fields):**
   - `intent`: Chosen route (`"menu_rag"`, `"combo_planner"`, `"track_order"`, `"cart_action"`, `"checkout"`, or `"checkout_confirm"`).
   - `max_budget`: Optional rupee cap extracted from the query (e.g., `400.0`).
   - `combo_attempts`: Counter (`0 -> 1 -> 2`) preventing infinite retry loops.
   - `budget_feedback`: Exact math error message fed back to `combo_planner` on retry.
   - `combo_valid`: Boolean flag telling the conditional edge after `verify_budget` whether to loop (`False`) or finish (`True`).
3. **Final Outputs (4 fields — mapped 1-to-1 to `ChatResponse`):**
   - `answer`: Assistant text/Markdown response.
   - `matched_dishes`: Dish cards to show as `+ Add` chips.
   - `cart_actions`: Declarative cart mutations (`add`, `set`, `remove`, `clear`) for React.
   - `created_order`: Full `Order` receipt object when a 2-step checkout completes.

---

### 3. Defensive Parsing Helpers: `_parse_json` & `_extract_budget_fallback` (Lines 59–78)
```python
def _parse_json(text: str) -> dict:
    """Safely extract a JSON object from an LLM response without crashing on fences or prose."""
    match = re.search(r"\{.*\}", text or "", flags=re.DOTALL)
    if not match:
        return {}
    try:
        data = json.loads(match.group(0))
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}
```
- Uses `re.search(r"\{.*\}", ..., flags=re.DOTALL)` to grab everything from the first `{` to the last `}` across newlines, stripping away ` ```json ... ``` ` wrappers or stray text, and safely returning `{}` if parsing fails.

```python
def _extract_budget_fallback(text: str) -> Optional[float]:
    """Fallback regex extractor for explicit ₹ budget ceilings like 'under ₹500' or 'budget 450'."""
    match = re.search(
        r"(?:under|below|within|max|maximum|budget(?:\s+of)?|up\s+to)\s*(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d+)?)",
        text.lower(),
    )
    return float(match.group(1)) if match else None
```
- Catches phrases like `"under ₹500"`, `"below rs. 400"`, `"within INR 350"`, `"budget of 450"`, or `"max 200"` even if the LLM router returned `"max_budget": null`.

---

### 4. `CraveBiteAgent.__init__` & Graph Wiring `_build_graph` (Lines 80–146)
```python
class CraveBiteAgent:
    def __init__(
        self,
        menu_manager: MenuManager,
        order_manager: OrderManager,
        rag_bot: Optional[MenuRAGChatbot] = None,
    ):
        self.menu_manager = menu_manager
        self.order_manager = order_manager
        self.rag_bot = rag_bot or MenuRAGChatbot(menu_manager=menu_manager)
        # Lightweight per-session staging for 2-step order placement confirmation
        self.pending_checkouts: dict[str, dict] = {}
        self.graph = self._build_graph()
```
- Accepts optional `rag_bot` (making unit testing with a mock LLM fast and offline in `Testing/test_backend.py`!), initializes `self.pending_checkouts = {}`, and compiles the `StateGraph` once via `self._build_graph()`.
- Exposes delegation properties `is_ready`, `init_error`, and `sync_menu()` forwarding to `self.rag_bot`.

Let's examine `_build_graph(self)` (Lines 107–146) line by line:
```python
    def _build_graph(self):
        workflow = StateGraph(AgentState)

        workflow.add_node("router", self.router_node)
        workflow.add_node("rag", self.rag_node)
        workflow.add_node("combo_planner", self.combo_planner_node)
        workflow.add_node("verify_budget", self.verify_budget_node)
        workflow.add_node("track_order", self.order_tracker_node)
        workflow.add_node("cart_action", self.cart_node)
        workflow.add_node("checkout", self.checkout_node)

        workflow.add_edge(START, "router")
```
- Registers **7 named nodes** and connects `START -> "router"` so every `/chat` message enters through `router_node`.

```python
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
```
- **Conditional Branching #1:** Reads `state["intent"]` set by `router_node` and dispatches execution to the matching specialist node. Notice both `"checkout"` (Step 1) and `"checkout_confirm"` (Step 2) route to `"checkout"`.

```python
        # Cyclic Budget Verification Loop: combo_planner -> verify_budget -> (retry OR END)
        workflow.add_edge("combo_planner", "verify_budget")
        workflow.add_conditional_edges(
            "verify_budget",
            lambda state: "end" if state["combo_valid"] else "retry",
            {"retry": "combo_planner", "end": END},
        )

        workflow.add_edge("rag", END)
        workflow.add_edge("track_order", END)
        workflow.add_edge("cart_action", END)
        workflow.add_edge("checkout", END)

        return workflow.compile()
```
- **Conditional Branching #2 (The Cycle!):** `"combo_planner"` always flows into `"verify_budget"`. `"verify_budget"` checks `state["combo_valid"]`: if `False`, it loops back to `"combo_planner"`; if `True`, it finishes at `END`.
- All other action/RAG nodes (`rag`, `track_order`, `cart_action`, `checkout`) connect directly to `END`.
- `workflow.compile()` validates all node/edge connections and produces the runnable graph object `self.graph`.

---

### 5. Node 1: `router_node` (Lines 150–203)
1. Normalizes punctuation out of `state["message"]` (`normalized = re.sub(r"[^\w\s]", "", msg_lower).strip()`) so `"Yes!"`, `"yes."`, and `"YES"` all normalize cleanly to `"yes"`.
2. **Fast-Path 1 (Lines 157–161):** If `sid in self.pending_checkouts`:
   - If `normalized` is in `AFFIRMATIVE_REPLIES` or `NEGATIVE_REPLIES`, returns `{"intent": "checkout_confirm"}`.
   - Else (user changed subject!), removes stale draft (`self.pending_checkouts.pop(sid, None)`) and continues routing.
3. **Fast-Path 2 (Lines 164–165):** Detects `"cancel ... order"` / `"order ... cancel"` -> returns `{"intent": "checkout"}`.
4. **Fast-Path 3 (Lines 168–169):** Detects explicit order lookup like `"order #101"`, `"track 103"`, `"status of #102"` -> returns `{"intent": "track_order"}`.
5. **Fast-Path 4 (Lines 172–178):** Detects bare 2+ digit number (`"#103"` or `"103"`) right after the assistant asked for an `"order id"` or `"order number"` -> returns `{"intent": "track_order"}`.
6. **LLM Classification (Lines 181–202):** Passes the last 2 history turns (`state['history'][-2:]`) and `msg` to `self.rag_bot.llm.invoke(prompt)`, extracts `intent` and `max_budget` via `_parse_json`, falls back to `"menu_rag"` if unrecognized, and applies `_extract_budget_fallback(msg)` if `raw_budget is None`.

---

### 6. Node 2: `rag_node` (Lines 206–211)
```python
    def rag_node(self, state: AgentState) -> dict:
        result = self.rag_bot.ask(message=state["message"], history=state["history"])
        return {
            "answer": result["answer"],
            "matched_dishes": result["matched_dishes"],
        }
```
- Cleanly delegates general menu questions (*"What spicy dishes do you have?"*, *"Anything with paneer?"*) to `MenuRAGChatbot.ask()` and writes `answer` and `matched_dishes` into `AgentState`.

---

### 7. Node 3A & Node 3B: `combo_planner_node` & `verify_budget_node` (Lines 215–307)

#### `combo_planner_node` (Lines 215–257):
- Filters `self.menu_manager.get_all_items()` to `available == True` dishes only and formats a compact catalog line per dish (`ID`, `Name`, `Category`, `₹Price`, `Spice`, `Flavor Tags`).
- Builds `budget_rule` (if `max_budget` exists) and `feedback` (if `budget_feedback` was set by a failed first attempt!).
- Prompts the LLM for `{"dish_ids": [id1, id2, ...], "note": "..."}`.
- Sanitizes `dish_ids`: casts to `int`, skips invalid/duplicate IDs via `seen`, and verifies each dish exists and is `available` in `MenuManager`.
- Updates `matched_dishes`, `answer` (temporary pairing note), and increments `combo_attempts` by `+ 1`.

#### `verify_budget_node` (Lines 259–307):
- Sums exact prices in Python: `total = sum(float(d["price"]) for d in chosen)`.
- **Case 1 — Over Budget on Attempt 1 (`total > budget and state["combo_attempts"] < 2`):**
  Returns `{"combo_valid": False, "budget_feedback": "Your previous selection totaled ₹..., exceeding the ₹... limit by ₹..."}` -> **triggers the LangGraph retry cycle!**
- **Case 2 — Empty Selection or Still Over Budget After Retry (`not chosen or total > budget`):**
  Computes `min_price` across available items, sets `combo_valid: True` (to exit loop), clears `matched_dishes: []`, and explains politely that the budget is too tight.
- **Case 3 — Valid Combo! (`total <= budget` or no budget constraint):**
  Appends a clean itemized Markdown list of chosen dishes + `**Combo Total: ₹{total:.0f}** *(within your ₹{budget:.0f} budget)*`, formats `matched_dishes` matching `MatchedDish`, and returns `{"combo_valid": True, ...}` to finish at `END`.

---

### 8. Node 4: `order_tracker_node` (Lines 311–332)
- Searches `state["message"]` for a 2+ digit Order ID (`re.search(r"\b(\d{2,})\b", state["message"])`).
- If missing: asks the customer to share their Order ID (e.g., `Order #101`).
- Calls `self.order_manager.get_order_by_id(order_id)`.
- If `None`: tells the customer `Order #{order_id}` could not be found.
- If found: builds a clean status card showing `Order #{id}`, `customer_name`, current `status` (`Placed`, `Preparing`, `Out for Delivery`, `Delivered`, or `Cancelled`), itemized quantities (`2× Margherita Pizza, 1× Cold Coffee`), `total_amount`, and `created_at` timestamp—all in **0 LLM calls**!

---

### 9. Node 5: `cart_node` (Lines 336–394)
- Builds the complete menu catalog (including `Available=True/False` so the LLM can see stock status) and enriches `state["cart"]` with dish names.
- Prompts the LLM to translate natural language (e.g., *"Add 2 Paneer Tikkas and empty everything else"*, or *"What's in my cart?"*) into `{"actions": [{"action": "add"|"set"|"remove"|"clear", "item_id": ..., "quantity": ...}], "reply": "..."}`.
- **Deterministic Action Validation Loop (Lines 361–383):**
  - Ignores any action not in `{"add", "set", "remove", "clear"}`.
  - Handles `"clear"` immediately (`{"action": "clear", "item_id": None, "quantity": 1}`).
  - Looks up `dish = self.menu_manager.get_item_by_id(dish_id)` and drops non-existent IDs.
  - **Sold-Out Check:** If `kind in {"add", "set"} and not dish["available"]`, skips the action and records `dish["name"]` in `unavailable_names`.
  - Clamps `qty = max(1, min(20, int(act.get("quantity") or 1)))`.
- **Smart Sold-Out Messaging (Lines 387–392):**
  - If *all* requested dishes were sold out -> replaces `reply` with `"Sorry, **Cold Coffee** is currently **Sold Out** and cannot be added to your cart."`
  - If *some* dishes succeeded and one was sold out -> keeps the confirmation and appends `*(Note: **Cold Coffee** is currently Sold Out and was skipped.)*`!
- Returns `{"answer": reply, "cart_actions": valid_actions}`.

---

### 10. Node 6: `checkout_node` (Lines 398–505)
Handles 3 distinct responsibilities cleanly:
1. **Branch A — Step 2 Confirmation (`if state["intent"] == "checkout_confirm":`, Lines 404–423):**
   - Pops `pending = self.pending_checkouts.pop(sid, None)`.
   - If `not pending` or user replied `"No"` (`normalized in NEGATIVE_REPLIES`), confirms the order was **not** placed and cart items remain saved.
   - If user replied `"Yes"`, calls `self.order_manager.create_order(...)` to persist the order to `Database/orders.csv`, and returns:
     - `answer`: `"**Order #104** has been placed for **Arpan**! Total: **₹320**..."`
     - `created_order`: the created `Order` dict.
     - `cart_actions`: `[{"action": "clear", "item_id": None, "quantity": 1}]`.
2. **Branch B — Explicit No-Cancellation Guardrail (Lines 426–429):**
   - Refuses chat-based order cancellation and directs the customer to restaurant staff.
3. **Branch C — Step 1 Detail Extraction & Staging (Lines 431–505):**
   - Uses the LLM to extract `customer_name`, `customer_contact`, and optional explicit `items` from `message` + `history[-4:]` + `state["cart"]` (strictly forbidding inventing name or contact!).
   - Falls back to `state["cart"]` when `parsed.get("items")` is empty.
   - If both explicit items and cart are empty -> tells the user their cart is empty!
   - Validates every item against `MenuManager` (`available == True`, `qty` clamped `1..20`) and computes exact server-side `total` and `preview_lines`.
   - If `name` or `contact` is still missing -> previews the bill (`2× Masala Dosa (₹320) — ₹320`) and asks specifically for whichever field(s) are missing (`Name` and/or `Table Number / Delivery Address`).
   - Once items + `name` + `contact` are all present -> saves draft to `self.pending_checkouts[sid]` and asks `"Reply **Yes** to place your order (or **No** to keep editing)."`

---

### 11. Public Entrypoint: `CraveBiteAgent.invoke` (Lines 509–541)
```python
    def invoke(
        self,
        message: str,
        history: Optional[list[dict]] = None,
        cart: Optional[list[dict]] = None,
        session_id: str = "default",
    ) -> dict:
        if not self.is_ready:
            raise RuntimeError(self.init_error or "RAG & LangGraph assistant is not initialized.")

        final_state = self.graph.invoke(
            {
                "message": message,
                "history": history or [],
                "cart": cart or [],
                "session_id": session_id or "default",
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
- Initializes all 14 `AgentState` fields with clean defaults on every turn, executes `self.graph.invoke(...)` from `START` to `END`, and extracts the 4 response fields matching `ChatResponse`.

---

## Part 2: Connecting Schemas (`models.py`), API (`main.py`), and React (`ChatWidget.jsx` + `App.jsx`)

1. **`Backend/models.py` (Lines 89–125):**
   - `ChatRequest`: Accepts `message`, `history: list[ChatMessage] = []`, `cart: list[OrderItemRequest] = []`, and `session_id: str = "default"`.
   - `CartAction`: `{ action: Literal["add", "set", "remove", "clear"], item_id: Optional[int] = None, quantity: int = 1 }`.
   - `ChatResponse`: `{ answer: str, matched_dishes: list[MatchedDish] = [], cart_actions: list[CartAction] = [], created_order: Optional[Order] = None }`.
2. **`Backend/main.py` (Lines 68–77 & 245–265):**
   - `get_agent()` lazily creates one singleton `CraveBiteAgent(menu_manager=manager, order_manager=order_manager)` so `self.pending_checkouts` persists in server memory across Step 1 and Step 2 HTTP `/chat` requests!
   - `POST /chat` converts Pydantic `history` and `cart` items with `.model_dump()`, invokes `agent.invoke(...)`, and returns the validated `ChatResponse`.
3. **`Frontend/src/components/ChatWidget.jsx` & `Frontend/src/App.jsx`:**
   - `ChatWidget` generates a persistent per-tab `sessionId` (`crypto.randomUUID()`).
   - On every `/chat` response:
     - If `data.created_order` is returned -> calls `onOrderCreatedFromChat(data.created_order)` in `App.jsx` (clears cart, adds Order ID to `localStorage`, shows order toast) AND renders a **`[Track Order #104]`** button inside the chat message that opens `OrderTrackerModal`!
     - Else if `data.cart_actions.length > 0` -> calls `onApplyCartActions(data.cart_actions)` in `App.jsx` to mutate the live React cart and trigger `"Cart updated by Menu Assistant!"`.
     - If `data.answer` asks `"reply **yes** to place your order"` -> renders quick-reply **`[✓ Yes, Place Order]`** and **`[No, Keep Editing]`** chips right below the assistant bubble!
