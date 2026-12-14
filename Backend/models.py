from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class MenuItemCreate(BaseModel):
    """Schema for creating or updating a menu item (request body)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=1, examples=["Paneer Tikka"])
    category: str = Field(..., min_length=1, examples=["Starter"])
    price: float = Field(..., gt=0, examples=[250.0])
    available: bool = True
    image: Optional[str] = ""
    description: Optional[str] = ""
    spice_level: Optional[str] = ""
    flavor_tags: Optional[str] = ""
    ingredients: Optional[str] = ""


class MenuItem(MenuItemCreate):
    """Schema for returning a menu item with its unique ID (response body)."""

    id: int


class MenuStats(BaseModel):
    """Schema for summary price statistics across the menu."""

    total_items: int
    avg_price: float
    min_price: float
    max_price: float


class OrderItemRequest(BaseModel):
    """Single dish + quantity sent by the customer when placing an order."""

    item_id: int
    quantity: int = Field(..., ge=1, le=20)


class OrderCreate(BaseModel):
    """Request payload when a customer places a new order."""

    model_config = ConfigDict(str_strip_whitespace=True)

    customer_name: str = Field(..., min_length=1, examples=["Arpan"])
    customer_contact: str = Field(..., min_length=1, examples=["9876543210 • Flat 402"])
    items: list[OrderItemRequest] = Field(..., min_length=1)


class OrderItemDetail(BaseModel):
    """Snapshot of an ordered dish with server-verified price and subtotal."""

    item_id: int
    name: str
    price: float
    quantity: int
    subtotal: float


class Order(BaseModel):
    """Full order record returned to customers and the restaurant admin."""

    id: int
    customer_name: str
    customer_contact: str
    items: list[OrderItemDetail]
    total_amount: float
    status: str
    created_at: str


class OrderStatusUpdate(BaseModel):
    """Payload used by the restaurant admin to advance or cancel an order."""

    status: Literal["Preparing", "Out for Delivery", "Delivered", "Cancelled"]


class ChatMessage(BaseModel):
    """Single conversation turn for history-aware RAG query reframing."""

    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    """Request payload for the Menu RAG & LangGraph Agentic Assistant."""

    model_config = ConfigDict(str_strip_whitespace=True)

    message: str = Field(..., min_length=1, examples=["I want something spicy. What dishes do you have?"])
    history: list[ChatMessage] = []
    cart: list[OrderItemRequest] = []
    session_id: str = "default"


class MatchedDish(BaseModel):
    """Compact dish card metadata returned alongside a chatbot answer."""

    id: int
    name: str
    category: str
    price: float
    spice_level: str = ""
    available: bool = True


class CartAction(BaseModel):
    """Declarative cart update instruction returned by the LangGraph agent to the React UI."""

    action: Literal["add", "set", "remove", "clear"]
    item_id: Optional[int] = None
    quantity: int = 1


class ChatResponse(BaseModel):
    """Grounded chatbot response with recommended dishes, cart actions, or placed order."""

    answer: str
    matched_dishes: list[MatchedDish] = []
    cart_actions: list[CartAction] = []
    created_order: Optional[Order] = None
