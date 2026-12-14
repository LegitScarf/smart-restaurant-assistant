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

AFFIRMATIVE_REPLIES = {
    "yes",
    "y",
    "confirm",
    "place order",
    "place it",
    "yes place order",
    "yes confirm",
    "sure",
    "ok",
    "okay",
    "go ahead",
}
NEGATIVE_REPLIES = {
    "no",
    "n",
    "cancel",
    "never mind",
    "nevermind",
    "dont place",
    "do not place",
    "stop",
}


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


def _extract_budget_fallback(text: str) -> Optional[float]:
    """Fallback regex extractor for explicit ₹ budget ceilings like 'under ₹500' or 'budget 450'."""
    match = re.search(
        r"(?:under|below|within|max|maximum|budget(?:\s+of)?|up\s+to)\s*(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d+)?)",
        text.lower(),
    )
    return float(match.group(1)) if match else None


class CraveBiteAgent:
    """Modular LangGraph StateGraph orchestrating MenuRAGChatbot, MenuManager, and OrderManager."""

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

    @property
    def is_ready(self) -> bool:
        return self.rag_bot.is_ready

    @property
    def init_error(self) -> Optional[str]:
        return self.rag_bot.init_error

    def sync_menu(self) -> int:
        return self.rag_bot.sync_menu()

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

    # -------------------- NODE 1: INTENT ROUTER --------------------

    def router_node(self, state: AgentState) -> dict:
        msg = state["message"].strip()
        msg_lower = msg.lower()
        normalized = re.sub(r"[^\w\s]", "", msg_lower).strip()
        sid = state["session_id"]

        # Fast-path 1: User responding to a staged 2-step checkout confirmation (0 LLM calls)
        if sid in self.pending_checkouts:
            if normalized in AFFIRMATIVE_REPLIES or normalized in NEGATIVE_REPLIES:
                return {"intent": "checkout_confirm"}
            # User switched topics instead of confirming -> clear stale draft
            self.pending_checkouts.pop(sid, None)

        # Fast-path 2: Guardrail against order cancellation (0 LLM calls)
        if re.search(r"\bcancel\b.*\border\b|\border\b.*\bcancel\b", msg_lower):
            return {"intent": "checkout"}

        # Fast-path 3: Explicit order status lookup like "Where is order #101?" (0 LLM calls)
        if re.search(r"\b(?:order|track|status(?:\s+of)?)\s*#?\s*\d{2,}\b", msg_lower):
            return {"intent": "track_order"}

        # Fast-path 4: Follow-up bare order number right after bot asked for Order ID
        if state["history"] and re.fullmatch(r"#?\s*\d{2,}", msg_lower):
            last_bot = next(
                (t["content"].lower() for t in reversed(state["history"]) if t["role"] == "assistant"),
                "",
            )
            if "order id" in last_bot or "order number" in last_bot:
                return {"intent": "track_order"}

        # Compact LLM classification for natural-language requests
        prompt = (
            "Classify the restaurant customer's message into ONE intent and optional max_budget.\n"
            "Intents:\n"
            '- "menu_rag": asking about dishes, spice levels, ingredients, categories, prices, or general dish suggestions\n'
            '- "combo_planner": asking to build/pair a multi-dish meal or combo (e.g. starter + main + drink, meal for 2, party combo)\n'
            '- "cart_action": adding, removing, updating quantity, or clearing items in their shopping cart\n'
            '- "checkout": asking to place, submit, or checkout their food order (or providing name & table/address after being asked)\n'
            '- "track_order": asking about the live status of an existing placed order\n\n'
            'Return ONLY JSON: {"intent": "...", "max_budget": number_or_null}\n'
            f"Recent History: {state['history'][-2:]}\n"
            f"Customer Message: {msg}"
        )
        try:
            parsed = _parse_json(self.rag_bot.llm.invoke(prompt).content)
            intent = parsed.get("intent", "menu_rag")
            if intent not in {"menu_rag", "combo_planner", "cart_action", "checkout", "track_order"}:
                intent = "menu_rag"
            raw_budget = parsed.get("max_budget")
            budget = float(raw_budget) if raw_budget is not None else _extract_budget_fallback(msg)
            return {"intent": intent, "max_budget": budget}
        except Exception:
            return {"intent": "menu_rag", "max_budget": _extract_budget_fallback(msg)}

    # -------------------- NODE 2: SEMANTIC MENU RAG --------------------

    def rag_node(self, state: AgentState) -> dict:
        result = self.rag_bot.ask(message=state["message"], history=state["history"])
        return {
            "answer": result["answer"],
            "matched_dishes": result["matched_dishes"],
        }

    # -------------------- NODE 3A & 3B: COMBO PLANNER + BUDGET LOOP --------------------

    def combo_planner_node(self, state: AgentState) -> dict:
        available = [i for i in self.menu_manager.get_all_items() if i["available"]]
        catalog = "\n".join(
            f"- ID {i['id']}: {i['name']} | {i['category']} | ₹{i['price']:.0f} | Spice: {i.get('spice_level') or 'None'} | {i.get('flavor_tags', '')}"
            for i in available
        )
        budget = state.get("max_budget")
        budget_rule = f"The sum of all chosen dish prices MUST be <= ₹{budget:.0f}." if budget else ""
        feedback = (
            f"\nBUDGET CORRECTION REQUIRED: {state['budget_feedback']}"
            if state.get("budget_feedback")
            else ""
        )

        prompt = (
            "You are CraveBite's meal planner. Select a great combination of available dishes from the catalog "
            "that matches the customer's request.\n"
            f"{budget_rule}{feedback}\n\n"
            f"Available Catalog:\n{catalog}\n\n"
            f"Customer Request: {state['message']}\n"
            'Return ONLY JSON: {"dish_ids": [id1, id2, ...], "note": "1-2 appetizing sentences explaining this pairing"}'
        )
        parsed = _parse_json(self.rag_bot.llm.invoke(prompt).content)

        chosen = []
        seen = set()
        for raw_id in parsed.get("dish_ids", []):
            try:
                dish_id = int(raw_id)
            except (TypeError, ValueError):
                continue
            if dish_id in seen:
                continue
            dish = self.menu_manager.get_item_by_id(dish_id)
            if dish and dish["available"]:
                seen.add(dish_id)
                chosen.append(dish)

        return {
            "matched_dishes": chosen,
            "answer": parsed.get("note") or "Here is a curated meal combo tailored for you:",
            "combo_attempts": state.get("combo_attempts", 0) + 1,
        }

    def verify_budget_node(self, state: AgentState) -> dict:
        chosen = state.get("matched_dishes", [])
        budget = state.get("max_budget")
        total = sum(float(d["price"]) for d in chosen)

        # Deterministic Python budget check -> retry once if over budget
        if budget is not None and chosen and total > budget and state["combo_attempts"] < 2:
            return {
                "combo_valid": False,
                "budget_feedback": (
                    f"Your previous selection totaled ₹{total:.0f}, exceeding the ₹{budget:.0f} limit by "
                    f"₹{total - budget:.0f}. Swap expensive dishes for cheaper ones so total <= ₹{budget:.0f}."
                ),
            }

        if not chosen or (budget is not None and total > budget):
            min_price = min(
                (float(i["price"]) for i in self.menu_manager.get_all_items() if i["available"]),
                default=0.0,
            )
            return {
                "combo_valid": True,
                "matched_dishes": [],
                "answer": (
                    f"I couldn't assemble that multi-dish combo within ₹{budget:.0f} "
                    f"(our lowest-priced item starts at ₹{min_price:.0f}). Try a slightly higher budget!"
                    if budget is not None
                    else "Sorry, I couldn't find available dishes to build that combo right now."
                ),
            }

        lines = "\n".join(
            f"- **{d['name']}** ({d['category']}, {d.get('spice_level') or 'No spice'}) — ₹{d['price']:.0f}"
            for d in chosen
        )
        budget_tag = f" *(within your ₹{budget:.0f} budget)*" if budget is not None else ""
        summary = f"{state['answer']}\n\n{lines}\n\n**Combo Total: ₹{total:.0f}**{budget_tag}"
        compact = [
            {
                "id": int(d["id"]),
                "name": str(d["name"]),
                "category": str(d["category"]),
                "price": float(d["price"]),
                "spice_level": str(d.get("spice_level") or ""),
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
                "answer": "Please share your **Order ID** (for example, `Order #101`) so I can check its live kitchen status!"
            }

        order_id = int(match.group(1))
        order = self.order_manager.get_order_by_id(order_id)
        if not order:
            return {
                "answer": f"I couldn't find **Order #{order_id}**. Please double-check the order number in your Order Tracker!"
            }

        items_summary = ", ".join(f"{it['quantity']}× {it['name']}" for it in order["items"])
        return {
            "answer": (
                f"**Order #{order['id']}** for **{order['customer_name']}** is currently **{order['status']}**.\n"
                f"- **Items:** {items_summary}\n"
                f"- **Total:** ₹{order['total_amount']:.0f} • Placed at {order['created_at']}"
            )
        }

    # -------------------- NODE 5: CONVERSATIONAL CART ACTIONS --------------------

    def cart_node(self, state: AgentState) -> dict:
        all_items = self.menu_manager.get_all_items()
        catalog = "\n".join(
            f"- ID {i['id']}: {i['name']} (₹{i['price']:.0f}, Available={i['available']})"
            for i in all_items
        )
        enriched_cart = []
        for entry in state["cart"]:
            dish = self.menu_manager.get_item_by_id(int(entry["item_id"]))
            if dish:
                enriched_cart.append(
                    {"item_id": dish["id"], "name": dish["name"], "quantity": int(entry["quantity"])}
                )

        prompt = (
            "Translate the customer's shopping cart request into JSON cart actions using exact item IDs from the catalog.\n"
            'Allowed actions: "add" (increments quantity), "set" (sets exact quantity), "remove" (removes dish), or "clear" (empties cart).\n'
            "If the customer only asks what is in their cart without changing it, return an empty actions list [] and summarize Current Cart.\n\n"
            f"Catalog:\n{catalog}\n\n"
            f"Current Cart: {enriched_cart}\n"
            f"Customer Request: {state['message']}\n"
            'Return ONLY JSON: {"actions": [{"action": "add", "item_id": 5, "quantity": 2}], "reply": "Friendly confirmation"}'
        )
        parsed = _parse_json(self.rag_bot.llm.invoke(prompt).content)

        valid_actions = []
        unavailable_names = []
        for act in parsed.get("actions", []):
            kind = act.get("action")
            if kind not in {"add", "set", "remove", "clear"}:
                continue
            if kind == "clear":
                valid_actions.append({"action": "clear", "item_id": None, "quantity": 1})
                continue

            try:
                dish_id = int(act.get("item_id") or 0)
            except (TypeError, ValueError):
                continue
            dish = self.menu_manager.get_item_by_id(dish_id)
            if not dish:
                continue
            if kind in {"add", "set"} and not dish["available"]:
                unavailable_names.append(dish["name"])
                continue
            qty = max(1, min(20, int(act.get("quantity") or 1)))
            valid_actions.append({"action": kind, "item_id": dish["id"], "quantity": qty})

        reply = parsed.get("reply") or (
            "Updated your cart!" if valid_actions else "Could not find a matching dish on the menu to update your cart."
        )
        if unavailable_names:
            sold_out_str = ", ".join(unavailable_names)
            if not valid_actions:
                reply = f"Sorry, **{sold_out_str}** is currently **Sold Out** and cannot be added to your cart."
            else:
                reply += f" *(Note: **{sold_out_str}** is currently Sold Out and was skipped.)*"

        return {"answer": reply, "cart_actions": valid_actions}

    # -------------------- NODE 6: 2-STEP CHECKOUT (NO CANCELLATION) --------------------

    def checkout_node(self, state: AgentState) -> dict:
        sid = state["session_id"]
        msg_lower = state["message"].strip().lower()
        normalized = re.sub(r"[^\w\s]", "", msg_lower).strip()

        # Step 2: Handle confirmation or decline of staged order
        if state["intent"] == "checkout_confirm":
            pending = self.pending_checkouts.pop(sid, None)
            if not pending or normalized in NEGATIVE_REPLIES:
                return {
                    "answer": "No problem—your order was **not** placed, and your cart items are still saved."
                }

            created = self.order_manager.create_order(
                customer_name=pending["customer_name"],
                customer_contact=pending["customer_contact"],
                items=pending["items"],
            )
            return {
                "answer": (
                    f"**Order #{created['id']}** has been placed for **{created['customer_name']}**! "
                    f"Total: **₹{created['total_amount']:.0f}**. You can track its live kitchen progress anytime."
                ),
                "created_order": created,
                "cart_actions": [{"action": "clear", "item_id": None, "quantity": 1}],
            }

        # Explicit guardrail: Order cancellation is excluded by design
        if re.search(r"\bcancel\b.*\border\b|\border\b.*\bcancel\b", msg_lower):
            return {
                "answer": "Placed orders cannot be cancelled through chat—please reach out to the restaurant staff directly for assistance."
            }

        # Step 1: Gather items + customer_name + customer_contact and stage confirmation
        available = [i for i in self.menu_manager.get_all_items() if i["available"]]
        catalog = "\n".join(f"- ID {i['id']}: {i['name']} (₹{i['price']:.0f})" for i in available)
        recent_hist = "\n".join(f"{t['role']}: {t['content']}" for t in state["history"][-4:])

        prompt = (
            "Extract checkout details from the customer's message, recent history, and current cart.\n"
            "Rules:\n"
            "1. If the customer explicitly names dishes to order in their message/history, extract those items.\n"
            "2. Otherwise, leave items as [] so Current Cart will be used.\n"
            "3. Only fill customer_name and customer_contact (phone, flat/address, or table number) if actually provided by the user—never invent them!\n\n"
            f"Available Catalog:\n{catalog}\n\n"
            f"Current Cart: {state['cart']}\n"
            f"Recent History:\n{recent_hist}\n"
            f"Latest Message: {state['message']}\n"
            'Return ONLY JSON: {"customer_name": "", "customer_contact": "", "items": [{"item_id": 5, "quantity": 1}]}'
        )
        parsed = _parse_json(self.rag_bot.llm.invoke(prompt).content)
        raw_items = parsed.get("items") or state["cart"]
        name = str(parsed.get("customer_name") or "").strip()
        contact = str(parsed.get("customer_contact") or "").strip()

        if not raw_items:
            return {
                "answer": "Your cart is currently empty! Add dishes to your cart (or tell me what you'd like to order) first."
            }

        clean_items = []
        preview_lines = []
        total = 0.0
        for entry in raw_items:
            try:
                dish_id = int(entry["item_id"])
                qty = max(1, min(20, int(entry["quantity"])))
            except (KeyError, TypeError, ValueError):
                continue
            dish = self.menu_manager.get_item_by_id(dish_id)
            if not dish or not dish["available"]:
                continue
            sub = float(dish["price"]) * qty
            total += sub
            clean_items.append({"item_id": dish["id"], "quantity": qty})
            preview_lines.append(f"{qty}× {dish['name']} (₹{sub:.0f})")

        if not clean_items:
            return {
                "answer": "Those items are currently unavailable—please pick available dishes from the menu."
            }

        if not name or not contact:
            missing = (
                "**Name** and **Table Number / Delivery Address**"
                if not name and not contact
                else ("**Name**" if not name else "**Table Number / Delivery Address**")
            )
            return {
                "answer": (
                    f"Ready to prepare your order ({', '.join(preview_lines)} — **₹{total:.0f}**)! "
                    f"Please share your {missing} to proceed."
                )
            }

        self.pending_checkouts[sid] = {
            "customer_name": name,
            "customer_contact": contact,
            "items": clean_items,
        }
        return {
            "answer": (
                f"Please confirm your order for **{name}** ({contact}):\n"
                f"- **Items:** {', '.join(preview_lines)}\n"
                f"- **Total:** ₹{total:.0f}\n\n"
                "Reply **Yes** to place your order (or **No** to keep editing)."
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
