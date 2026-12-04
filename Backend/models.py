from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class MenuItemCreate(BaseModel):
    """Schema for creating or updating a menu item (request body)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=1, examples=["Paneer Tikka"])
    category: str = Field(..., min_length=1, examples=["Starter"])
    price: float = Field(..., gt=0, examples=[250.0])
    available: bool = True
    image: Optional[str] = ""


class MenuItem(MenuItemCreate):
    """Schema for returning a menu item with its unique ID (response body)."""

    id: int


class MenuStats(BaseModel):
    """Schema for summary price statistics across the menu."""

    total_items: int
    avg_price: float
    min_price: float
    max_price: float
