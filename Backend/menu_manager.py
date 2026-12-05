import os
import threading
from typing import Optional

import numpy as np
import pandas as pd

DEFAULT_CSV_PATH = os.getenv(
    "CSV_PATH",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Database", "menu.csv")),
)

SEED_MENU_ITEMS = [
    {"id": 1, "name": "Tomato Soup", "category": "Starter", "price": 120.0, "available": True, "image": "/images/tomato_soup.jpg"},
    {"id": 2, "name": "Margherita Pizza", "category": "Main Course", "price": 299.0, "available": True, "image": "/images/margherita_pizza.jpg"},
    {"id": 3, "name": "Gulab Jamun", "category": "Dessert", "price": 90.0, "available": True, "image": "/images/gulab_jamun.jpg"},
    {"id": 4, "name": "Cold Coffee", "category": "Beverage", "price": 110.0, "available": True, "image": "/images/cold_coffee.jpg"},
    {"id": 5, "name": "Paneer Tikka", "category": "Starter", "price": 249.0, "available": True, "image": "/images/paneer_tikka.jpg"},
    {"id": 6, "name": "Crispy Veg Spring Rolls", "category": "Starter", "price": 180.0, "available": True, "image": "/images/spring_rolls.jpg"},
    {"id": 7, "name": "Garlic Bread Supreme", "category": "Starter", "price": 149.0, "available": True, "image": "/images/garlic_bread.jpg"},
    {"id": 8, "name": "Hara Bhara Kabab", "category": "Starter", "price": 210.0, "available": True, "image": "/images/hara_bhara_kabab.jpg"},
    {"id": 9, "name": "Hyderabadi Veg Biryani", "category": "Main Course", "price": 279.0, "available": True, "image": "/images/veg_biryani.jpg"},
    {"id": 10, "name": "Paneer Butter Masala", "category": "Main Course", "price": 310.0, "available": True, "image": "/images/paneer_butter_masala.jpg"},
    {"id": 11, "name": "Hakka Veg Noodles", "category": "Main Course", "price": 220.0, "available": True, "image": "/images/hakka_noodles.jpg"},
    {"id": 12, "name": "Masala Dosa", "category": "Main Course", "price": 160.0, "available": True, "image": "/images/masala_dosa.jpg"},
    {"id": 13, "name": "Classic Veg Burger", "category": "Main Course", "price": 199.0, "available": True, "image": "/images/veg_burger.jpg"},
    {"id": 14, "name": "Creamy Alfredo Pasta", "category": "Main Course", "price": 289.0, "available": True, "image": "/images/alfredo_pasta.jpg"},
    {"id": 15, "name": "Chocolate Lava Cake", "category": "Dessert", "price": 145.0, "available": True, "image": "/images/chocolate_lava_cake.jpg"},
    {"id": 16, "name": "Rasmalai", "category": "Dessert", "price": 130.0, "available": True, "image": "/images/rasmalai.jpg"},
    {"id": 17, "name": "Classic Tiramisu", "category": "Dessert", "price": 210.0, "available": True, "image": "/images/tiramisu.jpg"},
    {"id": 18, "name": "Belgian Waffle", "category": "Dessert", "price": 175.0, "available": True, "image": "/images/belgian_waffle.jpg"},
    {"id": 19, "name": "Mango Lassi", "category": "Beverage", "price": 125.0, "available": True, "image": "/images/mango_lassi.jpg"},
    {"id": 20, "name": "Fresh Lime Soda", "category": "Beverage", "price": 85.0, "available": True, "image": "/images/fresh_lime_soda.jpg"},
]


class MenuManager:
    """Manages restaurant menu items using a Pandas DataFrame backed by a local CSV file."""

    def __init__(self, csv_path: str = DEFAULT_CSV_PATH):
        self.csv_path = csv_path
        self.columns = ["id", "name", "category", "price", "available", "image"]
        self._lock = threading.Lock()
        self.df = self._load_data()
        # Monotonic ID counter prevents reusing IDs after deletions
        self.next_id = 1 if self.df.empty else int(self.df["id"].max()) + 1

    def _load_data(self) -> pd.DataFrame:
        """Load menu data from CSV, or create a default 20-item starter menu if no CSV exists."""
        if os.path.exists(self.csv_path):
            df = pd.read_csv(self.csv_path)
            df = df.dropna(how="all")
            if df.empty:
                return pd.DataFrame(columns=self.columns)

            df["id"] = df["id"].astype(int)
            df["name"] = df["name"].astype(str).str.strip()
            df["category"] = df["category"].astype(str).str.strip()
            df["price"] = df["price"].astype(float)
            df["available"] = df["available"].astype(bool)
            if "image" not in df.columns:
                df["image"] = ""
            df["image"] = df["image"].astype(object).fillna("").astype(str).str.strip()
            return df[self.columns].reset_index(drop=True)

        # Seed initial 20-item menu on first run
        df = pd.DataFrame(SEED_MENU_ITEMS, columns=self.columns)
        parent_dir = os.path.dirname(self.csv_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        df.to_csv(self.csv_path, index=False)
        return df

    def _save_data(self) -> None:
        """Persist the current DataFrame to the local CSV file."""
        parent_dir = os.path.dirname(self.csv_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        self.df.to_csv(self.csv_path, index=False)

    @staticmethod
    def _to_native_dict(row: pd.Series) -> dict:
        """Convert a Pandas row into a dict with native Python types for safe JSON serialization."""
        img = row.get("image", "")
        if pd.isna(img):
            img = ""
        return {
            "id": int(row["id"]),
            "name": str(row["name"]),
            "category": str(row["category"]),
            "price": float(row["price"]),
            "available": bool(row["available"]),
            "image": str(img),
        }

    def get_all_items(self, category: Optional[str] = None) -> list[dict]:
        """Return all menu items, optionally filtered by category (case-insensitive)."""
        data = self.df
        if category:
            data = data[data["category"].str.lower() == category.strip().lower()]
        return [self._to_native_dict(row) for _, row in data.iterrows()]

    def get_item_by_id(self, item_id: int) -> Optional[dict]:
        """Return a single menu item by ID, or None if not found."""
        match = self.df[self.df["id"] == item_id]
        if match.empty:
            return None
        return self._to_native_dict(match.iloc[0])

    def add_item(
        self,
        name: str,
        category: str,
        price: float,
        available: bool = True,
        image: str = "",
    ) -> dict:
        """Add a new item to the menu and save to CSV."""
        with self._lock:
            if not self.df.empty and (self.df["name"].str.lower() == name.lower()).any():
                raise ValueError(f"Item '{name}' already exists in the menu.")

            new_item = {
                "id": self.next_id,
                "name": name,
                "category": category,
                "price": float(price),
                "available": bool(available),
                "image": str(image or ""),
            }
            self.next_id += 1
            self.df = pd.concat([self.df, pd.DataFrame([new_item])], ignore_index=True)
            self._save_data()
            return new_item

    def update_item(
        self,
        item_id: int,
        name: str,
        category: str,
        price: float,
        available: bool,
        image: str = "",
    ) -> Optional[dict]:
        """Update an existing menu item by ID. Returns updated item or None if not found."""
        with self._lock:
            mask = self.df["id"] == item_id
            if not mask.any():
                return None

            duplicate_mask = (self.df["name"].str.lower() == name.lower()) & (~mask)
            if duplicate_mask.any():
                raise ValueError(f"Another item named '{name}' already exists in the menu.")

            self.df.loc[mask, ["name", "category", "price", "available", "image"]] = [
                name,
                category,
                float(price),
                bool(available),
                str(image or ""),
            ]
            self._save_data()
            return self.get_item_by_id(item_id)

    def delete_item(self, item_id: int) -> bool:
        """Delete a menu item by ID. Returns True if deleted, False if not found."""
        with self._lock:
            mask = self.df["id"] == item_id
            if not mask.any():
                return False
            self.df = self.df[~mask].reset_index(drop=True)
            self._save_data()
            return True

    def get_stats(self) -> dict:
        """Calculate basic menu price statistics using NumPy."""
        if self.df.empty:
            return {
                "total_items": 0,
                "avg_price": 0.0,
                "min_price": 0.0,
                "max_price": 0.0,
            }

        prices = self.df["price"].to_numpy(dtype=float)
        return {
            "total_items": int(len(prices)),
            "avg_price": round(float(np.mean(prices)), 2),
            "min_price": float(np.min(prices)),
            "max_price": float(np.max(prices)),
        }
