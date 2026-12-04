import os
import threading
from typing import Optional

import numpy as np
import pandas as pd


DEFAULT_CSV_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "Database", "menu.csv")
)


class MenuManager:
    """Manages restaurant menu items using a Pandas DataFrame backed by a local CSV file."""

    def __init__(self, csv_path: str = DEFAULT_CSV_PATH):
        self.csv_path = csv_path
        self.columns = ["id", "name", "category", "price", "available"]
        self._lock = threading.Lock()
        self.df = self._load_data()
        # Monotonic ID counter prevents reusing IDs after deletions
        self.next_id = 1 if self.df.empty else int(self.df["id"].max()) + 1

    def _load_data(self) -> pd.DataFrame:
        """Load menu data from CSV, or create a default starter menu if no CSV exists."""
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
            return df[self.columns].reset_index(drop=True)

        # Seed initial sample menu on first run
        initial_data = [
            {"id": 1, "name": "Tomato Soup", "category": "Starter", "price": 120.0, "available": True},
            {"id": 2, "name": "Margherita Pizza", "category": "Main Course", "price": 299.0, "available": True},
            {"id": 3, "name": "Gulab Jamun", "category": "Dessert", "price": 90.0, "available": True},
            {"id": 4, "name": "Cold Coffee", "category": "Beverage", "price": 110.0, "available": True},
        ]
        df = pd.DataFrame(initial_data, columns=self.columns)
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
        return {
            "id": int(row["id"]),
            "name": str(row["name"]),
            "category": str(row["category"]),
            "price": float(row["price"]),
            "available": bool(row["available"]),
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

    def add_item(self, name: str, category: str, price: float, available: bool = True) -> dict:
        """Add a new item to the menu and save to CSV."""
        with self._lock:
            # Prevent duplicate dish names (case-insensitive)
            if not self.df.empty and (self.df["name"].str.lower() == name.lower()).any():
                raise ValueError(f"Item '{name}' already exists in the menu.")

            new_item = {
                "id": self.next_id,
                "name": name,
                "category": category,
                "price": float(price),
                "available": bool(available),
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
    ) -> Optional[dict]:
        """Update an existing menu item by ID. Returns updated item or None if not found."""
        with self._lock:
            mask = self.df["id"] == item_id
            if not mask.any():
                return None

            # Prevent renaming to another existing item's name
            duplicate_mask = (self.df["name"].str.lower() == name.lower()) & (~mask)
            if duplicate_mask.any():
                raise ValueError(f"Another item named '{name}' already exists in the menu.")

            self.df.loc[mask, ["name", "category", "price", "available"]] = [
                name,
                category,
                float(price),
                bool(available),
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
