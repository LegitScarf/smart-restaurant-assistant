import os
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

try:
    from Backend.menu_manager import MenuManager
    from Backend.models import MenuItem, MenuItemCreate, MenuStats
except ImportError:
    from menu_manager import MenuManager
    from models import MenuItem, MenuItemCreate, MenuStats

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
        return manager.add_item(
            name=item.name,
            category=item.category,
            price=item.price,
            available=item.available,
            image=item.image or "",
        )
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
    return {"message": f"Menu item with ID {item_id} deleted successfully."}
