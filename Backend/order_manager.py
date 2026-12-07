import json
import os
import threading
from datetime import datetime
from typing import Optional

import pandas as pd

try:
    from Backend.menu_manager import MenuManager
except ImportError:
    from menu_manager import MenuManager

DEFAULT_ORDERS_CSV_PATH = os.getenv(
    "ORDERS_CSV_PATH",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Database", "orders.csv")),
)

ALLOWED_TRANSITIONS = {
    "Placed": ["Preparing", "Cancelled"],
    "Preparing": ["Out for Delivery", "Cancelled"],
    "Out for Delivery": ["Delivered", "Cancelled"],
    "Delivered": [],
    "Cancelled": [],
}


class OrderManager:
    """Manages customer food orders using a Pandas DataFrame backed by Database/orders.csv."""

    def __init__(self, menu_manager: MenuManager, csv_path: str = DEFAULT_ORDERS_CSV_PATH):
        self.menu_manager = menu_manager
        self.csv_path = csv_path
        self.columns = [
            "id",
            "customer_name",
            "customer_contact",
            "items_json",
            "total_amount",
            "status",
            "created_at",
        ]
        self._lock = threading.Lock()
        self.df = self._load_data()
        self.next_id = 101 if self.df.empty else int(self.df["id"].max()) + 1

    def _load_data(self) -> pd.DataFrame:
        """Load orders from CSV, or start with an empty orders table."""
        if os.path.exists(self.csv_path):
            df = pd.read_csv(self.csv_path)
            df = df.dropna(how="all")
            if df.empty:
                return pd.DataFrame(columns=self.columns)

            df["id"] = df["id"].astype(int)
            df["customer_name"] = df["customer_name"].astype(str).str.strip()
            df["customer_contact"] = df["customer_contact"].astype(str).str.strip()
            df["items_json"] = df["items_json"].astype(str)
            df["total_amount"] = df["total_amount"].astype(float)
            df["status"] = df["status"].astype(str).str.strip()
            df["created_at"] = df["created_at"].astype(str)
            return df[self.columns].reset_index(drop=True)

        df = pd.DataFrame(columns=self.columns)
        self._save_df(df)
        return df

    def _save_df(self, df: pd.DataFrame) -> None:
        parent_dir = os.path.dirname(self.csv_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        df.to_csv(self.csv_path, index=False)

    @staticmethod
    def _to_native_dict(row: pd.Series) -> dict:
        return {
            "id": int(row["id"]),
            "customer_name": str(row["customer_name"]),
            "customer_contact": str(row["customer_contact"]),
            "items": json.loads(str(row["items_json"])),
            "total_amount": round(float(row["total_amount"]), 2),
            "status": str(row["status"]),
            "created_at": str(row["created_at"]),
        }

    def create_order(self, customer_name: str, customer_contact: str, items: list[dict]) -> dict:
        """Validate items against MenuManager, compute total server-side, and save the order."""
        with self._lock:
            resolved_items = []
            total = 0.0

            for entry in items:
                menu_item = self.menu_manager.get_item_by_id(int(entry["item_id"]))
                if not menu_item:
                    raise ValueError(f"Menu item with ID {entry['item_id']} does not exist.")
                if not menu_item["available"]:
                    raise ValueError(f"'{menu_item['name']}' is currently sold out.")

                qty = int(entry["quantity"])
                price = float(menu_item["price"])
                subtotal = round(price * qty, 2)
                total += subtotal

                resolved_items.append(
                    {
                        "item_id": int(menu_item["id"]),
                        "name": str(menu_item["name"]),
                        "price": price,
                        "quantity": qty,
                        "subtotal": subtotal,
                    }
                )

            order_id = self.next_id
            self.next_id += 1
            created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            new_row = {
                "id": order_id,
                "customer_name": customer_name,
                "customer_contact": customer_contact,
                "items_json": json.dumps(resolved_items),
                "total_amount": round(total, 2),
                "status": "Placed",
                "created_at": created_at,
            }
            self.df = pd.concat([self.df, pd.DataFrame([new_row])], ignore_index=True)
            self._save_df(self.df)

            return {
                "id": order_id,
                "customer_name": customer_name,
                "customer_contact": customer_contact,
                "items": resolved_items,
                "total_amount": round(total, 2),
                "status": "Placed",
                "created_at": created_at,
            }

    def get_all_orders(self, status: Optional[str] = None) -> list[dict]:
        """Return all orders (newest first), optionally filtered by status."""
        if self.df.empty:
            return []
        data = self.df
        if status and status.strip().lower() != "all":
            data = data[data["status"].str.lower() == status.strip().lower()]
        # Sort newest orders first
        data = data.sort_values(by="id", ascending=False)
        return [self._to_native_dict(row) for _, row in data.iterrows()]

    def get_order_by_id(self, order_id: int) -> Optional[dict]:
        """Return a single order by ID, or None if not found."""
        if self.df.empty:
            return None
        match = self.df[self.df["id"] == order_id]
        if match.empty:
            return None
        return self._to_native_dict(match.iloc[0])

    def update_status(self, order_id: int, new_status: str) -> Optional[dict]:
        """Advance or cancel an order after validating allowed state transitions."""
        with self._lock:
            if self.df.empty:
                return None
            mask = self.df["id"] == order_id
            if not mask.any():
                return None

            current_status = str(self.df.loc[mask, "status"].iloc[0])
            allowed = ALLOWED_TRANSITIONS.get(current_status, [])
            if new_status not in allowed:
                raise ValueError(
                    f"Cannot change order #{order_id} from '{current_status}' to '{new_status}'."
                )

            self.df.loc[mask, "status"] = new_status
            self._save_df(self.df)
            return self.get_order_by_id(order_id)
