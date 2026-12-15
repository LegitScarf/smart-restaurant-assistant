import os
import sys
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from menu_manager import MenuManager
from models import (
    ChatRequest,
    ChatResponse,
    MenuItem,
    MenuItemCreate,
    MenuStats,
    Order,
    OrderCreate,
    OrderStatusUpdate,
)
from order_manager import OrderManager

_AGENT_IMPORT_ERROR: Optional[str] = None
try:
    from agent_graph import CraveBiteAgent
except Exception as exc:
    CraveBiteAgent = None  # type: ignore[assignment]
    _AGENT_IMPORT_ERROR = f"Failed to load LangGraph agent dependencies: {exc}"

app = FastAPI(
    title="Restaurant Menu API",
    description="A simple FastAPI + Pandas + OOP backend for performing CRUD operations on a restaurant menu.",
    version="1.1.0",
)

# Enable CORS for local dev and deployed Vercel origins (configurable via ALLOWED_ORIGINS)
raw_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve locally downloaded dish photos from root/menu_images at /images/<filename>
MENU_IMAGES_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "menu_images")
)
os.makedirs(MENU_IMAGES_DIR, exist_ok=True)
app.mount("/images", StaticFiles(directory=MENU_IMAGES_DIR), name="images")

manager = MenuManager()
order_manager = OrderManager(menu_manager=manager)
_agent: Optional[CraveBiteAgent] = None


def get_agent():
    """Lazy-initialize the LangGraph + RAG agent on first /chat request (and retry if prior init failed)."""
    global _agent
    if CraveBiteAgent is None:
        return None
    if _agent is None or not _agent.is_ready:
        _agent = CraveBiteAgent(menu_manager=manager, order_manager=order_manager)
    return _agent


def _sync_rag_if_loaded() -> None:
    if _agent is not None and _agent.is_ready:
        _agent.sync_menu()


@app.get("/", tags=["General"])
def home():
    """Health check and welcome message."""
    return {
        "message": "Welcome to the Restaurant Menu API! Visit /docs to test the endpoints."
    }


@app.get("/menu", response_model=list[MenuItem], tags=["Menu CRUD"])
def read_menu(category: Optional[str] = None):
    """Get all menu items, optionally filtered by category."""
    return manager.get_all_items(category=category)


# IMPORTANT: Static route '/menu/stats' must be declared BEFORE '/menu/{item_id}'
@app.get("/menu/stats", response_model=MenuStats, tags=["Analytics"])
def read_stats():
    """Get summary statistics (count, average, min, and max price) of the menu."""
    return manager.get_stats()


@app.get("/menu/{item_id}", response_model=MenuItem, tags=["Menu CRUD"])
def read_item(item_id: int):
    """Get a single menu item by its ID."""
    item = manager.get_item_by_id(item_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"Menu item with ID {item_id} not found.")
    return item


@app.post("/menu", response_model=MenuItem, status_code=201, tags=["Menu CRUD"])
def create_item(item: MenuItemCreate):
    """Add a new item to the restaurant menu."""
    try:
        created = manager.add_item(
            name=item.name,
            category=item.category,
            price=item.price,
            available=item.available,
            image=item.image or "",
            description=item.description or "",
            spice_level=item.spice_level or "",
            flavor_tags=item.flavor_tags or "",
            ingredients=item.ingredients or "",
        )
        _sync_rag_if_loaded()
        return created
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PermissionError:
        raise HTTPException(
            status_code=500,
            detail="Could not save menu.csv. Please close it if open in Excel and try again.",
        )


@app.put("/menu/{item_id}", response_model=MenuItem, tags=["Menu CRUD"])
def update_item(item_id: int, item: MenuItemCreate):
    """Update an existing menu item by its ID."""
    try:
        updated = manager.update_item(
            item_id=item_id,
            name=item.name,
            category=item.category,
            price=item.price,
            available=item.available,
            image=item.image or "",
            description=item.description,
            spice_level=item.spice_level,
            flavor_tags=item.flavor_tags,
            ingredients=item.ingredients,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PermissionError:
        raise HTTPException(
            status_code=500,
            detail="Could not save menu.csv. Please close it if open in Excel and try again.",
        )

    if not updated:
        raise HTTPException(status_code=404, detail=f"Menu item with ID {item_id} not found.")
    _sync_rag_if_loaded()
    return updated


@app.delete("/menu/{item_id}", tags=["Menu CRUD"])
def delete_item(item_id: int):
    """Delete a menu item by its ID."""
    try:
        deleted = manager.delete_item(item_id)
    except PermissionError:
        raise HTTPException(
            status_code=500,
            detail="Could not save menu.csv. Please close it if open in Excel and try again.",
        )

    if not deleted:
        raise HTTPException(status_code=404, detail=f"Menu item with ID {item_id} not found.")
    _sync_rag_if_loaded()
    return {"message": f"Menu item with ID {item_id} deleted successfully."}


# ==================== ORDER ENDPOINTS (Customer + Admin) ====================


@app.post("/orders", response_model=Order, status_code=201, tags=["Orders"])
def create_order(payload: OrderCreate):
    """Place a new customer food order (prices & availability verified server-side)."""
    try:
        items_data = [item.model_dump() for item in payload.items]
        return order_manager.create_order(
            customer_name=payload.customer_name,
            customer_contact=payload.customer_contact,
            items=items_data,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PermissionError:
        raise HTTPException(
            status_code=500,
            detail="Could not save orders.csv. Please close it if open in Excel and try again.",
        )


@app.get("/orders", response_model=list[Order], tags=["Orders"])
def read_orders(status: Optional[str] = None):
    """List all customer orders newest-first (Admin dashboard)."""
    return order_manager.get_all_orders(status=status)


@app.get("/orders/{order_id}", response_model=Order, tags=["Orders"])
def read_order(order_id: int):
    """Track a single order by ID (Customer live tracker)."""
    order = order_manager.get_order_by_id(order_id)
    if not order:
        raise HTTPException(status_code=404, detail=f"Order #{order_id} not found.")
    return order


@app.patch("/orders/{order_id}/status", response_model=Order, tags=["Orders"])
def update_order_status(order_id: int, payload: OrderStatusUpdate):
    """Upgrade an order's state or cancel it (Admin action)."""
    try:
        updated = order_manager.update_status(order_id=order_id, new_status=payload.status)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PermissionError:
        raise HTTPException(
            status_code=500,
            detail="Could not save orders.csv. Please close it if open in Excel and try again.",
        )

    if not updated:
        raise HTTPException(status_code=404, detail=f"Order #{order_id} not found.")
    return updated


# ==================== LANGGRAPH + RAG ASSISTANT ENDPOINT ====================


@app.post("/chat", response_model=ChatResponse, tags=["Menu Assistant (LangGraph + RAG)"])
def chat_with_menu(payload: ChatRequest):
    """Ask the LangGraph + ChromaDB Menu Assistant to discover dishes, plan combos, manage cart, checkout, or track orders."""
    agent = get_agent()
    if agent is None:
        raise HTTPException(
            status_code=503,
            detail=_AGENT_IMPORT_ERROR or "Menu Assistant dependencies are not installed on the server.",
        )
    if not agent.is_ready:
        raise HTTPException(
            status_code=503,
            detail=agent.init_error or "Menu Assistant is currently unavailable.",
        )

    try:
        history = [msg.model_dump() for msg in payload.history]
        cart = [item.model_dump() for item in payload.cart]
        return agent.invoke(
            message=payload.message,
            history=history,
            cart=cart,
            session_id=payload.session_id,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Menu Assistant error: {exc}")
