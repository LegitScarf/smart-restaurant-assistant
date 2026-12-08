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
    {
        "id": 1, "name": "Tomato Soup", "category": "Starter", "price": 120.0, "available": True,
        "image": "/images/tomato_soup.jpg",
        "description": "Warm, velvety roasted tomato soup finished with fresh basil, black pepper, and crispy croutons.",
        "spice_level": "Mild",
        "flavor_tags": "warm, tangy, comforting, light, creamy, vegetarian",
        "ingredients": "ripe tomatoes, basil, garlic, butter, cream, croutons, black pepper",
    },
    {
        "id": 2, "name": "Margherita Pizza", "category": "Main Course", "price": 299.0, "available": True,
        "image": "/images/margherita_pizza.jpg",
        "description": "Classic hand-tossed thin crust pizza topped with tangy San Marzano tomato sauce, melted mozzarella, and fresh basil.",
        "spice_level": "Mild",
        "flavor_tags": "cheesy, savory, crispy, classic, Italian, vegetarian",
        "ingredients": "pizza dough, tomato sauce, mozzarella cheese, fresh basil, olive oil",
    },
    {
        "id": 3, "name": "Gulab Jamun", "category": "Dessert", "price": 90.0, "available": True,
        "image": "/images/gulab_jamun.jpg",
        "description": "Soft golden-brown milk-solid dumplings soaked in warm rose and cardamom sugar syrup.",
        "spice_level": "None",
        "flavor_tags": "sweet, rich, warm, traditional, Indian dessert, syrupy",
        "ingredients": "khoya, milk powder, sugar syrup, cardamom, rose water, ghee",
    },
    {
        "id": 4, "name": "Cold Coffee", "category": "Beverage", "price": 110.0, "available": True,
        "image": "/images/cold_coffee.jpg",
        "description": "Chilled frothy iced coffee blended with rich espresso, creamy milk, and a light chocolate drizzle.",
        "spice_level": "None",
        "flavor_tags": "cold, creamy, refreshing, caffeinated, lightly sweet",
        "ingredients": "espresso coffee, chilled milk, sugar, ice cubes, cocoa powder",
    },
    {
        "id": 5, "name": "Paneer Tikka", "category": "Starter", "price": 249.0, "available": True,
        "image": "/images/paneer_tikka.jpg",
        "description": "Smoky char-grilled cottage cheese cubes marinated in spicy hung yogurt, Kashmiri chili, and aromatic tandoori spices.",
        "spice_level": "Spicy",
        "flavor_tags": "spicy, smoky, tangy, grilled, high-protein, North Indian, vegetarian",
        "ingredients": "paneer, hung yogurt, Kashmiri red chili, bell pepper, onion, tandoori masala, lemon",
    },
    {
        "id": 6, "name": "Crispy Veg Spring Rolls", "category": "Starter", "price": 180.0, "available": True,
        "image": "/images/spring_rolls.jpg",
        "description": "Golden fried crunchy pastry rolls stuffed with stir-fried cabbage, carrots, glass noodles, and peppery Indo-Chinese seasoning.",
        "spice_level": "Medium",
        "flavor_tags": "crispy, crunchy, savory, Indo-Chinese, snack, vegetarian",
        "ingredients": "spring roll wrapper, cabbage, carrot, capsicum, soy sauce, chili sauce, garlic",
    },
    {
        "id": 7, "name": "Garlic Bread Supreme", "category": "Starter", "price": 149.0, "available": True,
        "image": "/images/garlic_bread.jpg",
        "description": "Oven-toasted artisan baguette slices generously brushed with roasted garlic herb butter and melted mozzarella.",
        "spice_level": "Mild",
        "flavor_tags": "garlicky, cheesy, crispy, buttery, savory, vegetarian",
        "ingredients": "baguette bread, roasted garlic, butter, mozzarella cheese, oregano, chili flakes",
    },
    {
        "id": 8, "name": "Hara Bhara Kabab", "category": "Starter", "price": 210.0, "available": True,
        "image": "/images/hara_bhara_kabab.jpg",
        "description": "Pan-seared spiced green patties made from spinach, green peas, and potatoes, served with zesty mint chutney.",
        "spice_level": "Medium",
        "flavor_tags": "herby, mildly spicy, crispy outside, healthy, North Indian, vegetarian",
        "ingredients": "spinach, green peas, potato, green chili, ginger, chaat masala, cashew",
    },
    {
        "id": 9, "name": "Hyderabadi Veg Biryani", "category": "Main Course", "price": 279.0, "available": True,
        "image": "/images/veg_biryani.jpg",
        "description": "Fragrant long-grain basmati rice slow-cooked dum style with spicy marinated vegetables, saffron, caramelized onions, and whole spices.",
        "spice_level": "Spicy",
        "flavor_tags": "spicy, aromatic, bold, fiery, fragrant, Hyderabadi, filling, vegetarian",
        "ingredients": "basmati rice, mixed vegetables, green chili, saffron, mint, fried onions, garam masala, yogurt",
    },
    {
        "id": 10, "name": "Paneer Butter Masala", "category": "Main Course", "price": 310.0, "available": True,
        "image": "/images/paneer_butter_masala.jpg",
        "description": "Soft cottage cheese cubes simmered in a rich, creamy spiced tomato-cashew gravy finished with butter and kasuri methi.",
        "spice_level": "Medium",
        "flavor_tags": "creamy, rich, buttery, mildly spicy, North Indian curry, comforting, vegetarian",
        "ingredients": "paneer, tomato puree, cashew paste, butter, fresh cream, Kashmiri chili, kasuri methi",
    },
    {
        "id": 11, "name": "Hakka Veg Noodles", "category": "Main Course", "price": 220.0, "available": True,
        "image": "/images/hakka_noodles.jpg",
        "description": "Wok-tossed noodles with crunchy julienned vegetables, fiery green chilies, garlic, and smoky soy-vinegar sauce.",
        "spice_level": "Spicy",
        "flavor_tags": "spicy, wok-tossed, smoky, Indo-Chinese, savory, street-style, vegetarian",
        "ingredients": "noodles, cabbage, carrot, bell pepper, spring onion, garlic, green chili, soy sauce",
    },
    {
        "id": 12, "name": "Masala Dosa", "category": "Main Course", "price": 160.0, "available": True,
        "image": "/images/masala_dosa.jpg",
        "description": "Crisp golden fermented rice-lentil crepe stuffed with spiced potato masala, served with tangy sambar and coconut chutney.",
        "spice_level": "Medium",
        "flavor_tags": "crispy, savory, South Indian, tangy, light, gluten-free, vegetarian",
        "ingredients": "rice lentil batter, spiced potato, mustard seeds, curry leaves, turmeric, coconut chutney, sambar",
    },
    {
        "id": 13, "name": "Classic Veg Burger", "category": "Main Course", "price": 199.0, "available": True,
        "image": "/images/veg_burger.jpg",
        "description": "Crispy herb-spiced vegetable patty layered with cheddar cheese, fresh lettuce, tomato, and smoky chipotle mayo in a toasted brioche bun.",
        "spice_level": "Medium",
        "flavor_tags": "crispy, juicy, cheesy, smoky, fast food, filling, vegetarian",
        "ingredients": "brioche bun, crispy veg patty, cheddar cheese, lettuce, tomato, chipotle mayo",
    },
    {
        "id": 14, "name": "Creamy Alfredo Pasta", "category": "Main Course", "price": 289.0, "available": True,
        "image": "/images/alfredo_pasta.jpg",
        "description": "Al dente fettuccine tossed in a silky parmesan garlic cream sauce with sautéed mushrooms, olives, and Italian herbs.",
        "spice_level": "Mild",
        "flavor_tags": "creamy, cheesy, rich, garlicky, comforting, Italian, non-spicy, vegetarian",
        "ingredients": "fettuccine pasta, heavy cream, parmesan cheese, garlic, butter, mushrooms, herbs",
    },
    {
        "id": 15, "name": "Chocolate Lava Cake", "category": "Dessert", "price": 145.0, "available": True,
        "image": "/images/chocolate_lava_cake.jpg",
        "description": "Warm decadent dark chocolate sponge cake with a gooey molten chocolate center.",
        "spice_level": "None",
        "flavor_tags": "sweet, chocolaty, warm, gooey, rich, indulgent",
        "ingredients": "dark chocolate, butter, cocoa powder, sugar, flour, vanilla",
    },
    {
        "id": 16, "name": "Rasmalai", "category": "Dessert", "price": 130.0, "available": True,
        "image": "/images/rasmalai.jpg",
        "description": "Delicate spongy cottage cheese discs chilled in saffron-infused sweetened milk garnished with pistachios.",
        "spice_level": "None",
        "flavor_tags": "sweet, chilled, creamy, royal, saffron, Indian dessert, light",
        "ingredients": "chhena paneer, saffron milk, cardamom, sugar, pistachios, almonds",
    },
    {
        "id": 17, "name": "Classic Tiramisu", "category": "Dessert", "price": 210.0, "available": True,
        "image": "/images/tiramisu.jpg",
        "description": "Chilled Italian dessert layering espresso-soaked ladyfingers with whipped mascarpone cream and dark cocoa dust.",
        "spice_level": "None",
        "flavor_tags": "sweet, coffee-flavored, creamy, chilled, Italian dessert, rich",
        "ingredients": "mascarpone cheese, espresso, ladyfinger biscuits, cocoa powder, cream, sugar",
    },
    {
        "id": 18, "name": "Belgian Waffle", "category": "Dessert", "price": 175.0, "available": True,
        "image": "/images/belgian_waffle.jpg",
        "description": "Crisp outside, fluffy inside golden waffle topped with melted Belgian chocolate, maple drizzle, and whipped cream.",
        "spice_level": "None",
        "flavor_tags": "sweet, crispy, warm, chocolaty, indulgent",
        "ingredients": "waffle batter, Belgian chocolate, maple syrup, whipped cream, butter",
    },
    {
        "id": 19, "name": "Mango Lassi", "category": "Beverage", "price": 125.0, "available": True,
        "image": "/images/mango_lassi.jpg",
        "description": "Thick, chilled Alphonso mango yogurt smoothie lightly scented with green cardamom.",
        "spice_level": "None",
        "flavor_tags": "sweet, fruity, chilled, creamy, refreshing, tropical, Indian drink",
        "ingredients": "Alphonso mango pulp, fresh yogurt, milk, sugar, cardamom",
    },
    {
        "id": 20, "name": "Fresh Lime Soda", "category": "Beverage", "price": 85.0, "available": True,
        "image": "/images/fresh_lime_soda.jpg",
        "description": "Sparkling chilled fresh lime juice with mint leaves, rock salt, and sparkling soda — super refreshing and light.",
        "spice_level": "None",
        "flavor_tags": "tangy, citrusy, fizzy, refreshing, cooling, low-calorie, light",
        "ingredients": "fresh lime juice, sparkling soda, mint leaves, black salt, sugar, ice",
    },
]

TEXT_METADATA_COLS = ["image", "description", "spice_level", "flavor_tags", "ingredients"]


class MenuManager:
    """Manages restaurant menu items using a Pandas DataFrame backed by a local CSV file."""

    def __init__(self, csv_path: str = DEFAULT_CSV_PATH):
        self.csv_path = csv_path
        self.columns = ["id", "name", "category", "price", "available"] + TEXT_METADATA_COLS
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
            for col in TEXT_METADATA_COLS:
                if col not in df.columns:
                    df[col] = ""
                df[col] = df[col].astype(object).fillna("").astype(str).str.strip()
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
        result = {
            "id": int(row["id"]),
            "name": str(row["name"]),
            "category": str(row["category"]),
            "price": float(row["price"]),
            "available": bool(row["available"]),
        }
        for col in TEXT_METADATA_COLS:
            val = row.get(col, "")
            result[col] = "" if pd.isna(val) else str(val)
        return result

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
        description: str = "",
        spice_level: str = "",
        flavor_tags: str = "",
        ingredients: str = "",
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
                "description": str(description or ""),
                "spice_level": str(spice_level or ""),
                "flavor_tags": str(flavor_tags or ""),
                "ingredients": str(ingredients or ""),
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
        description: Optional[str] = None,
        spice_level: Optional[str] = None,
        flavor_tags: Optional[str] = None,
        ingredients: Optional[str] = None,
    ) -> Optional[dict]:
        """Update an existing menu item by ID. Preserves metadata if omitted."""
        with self._lock:
            mask = self.df["id"] == item_id
            if not mask.any():
                return None

            duplicate_mask = (self.df["name"].str.lower() == name.lower()) & (~mask)
            if duplicate_mask.any():
                raise ValueError(f"Another item named '{name}' already exists in the menu.")

            existing = self.get_item_by_id(item_id)
            self.df.loc[
                mask,
                ["name", "category", "price", "available", "image", "description", "spice_level", "flavor_tags", "ingredients"],
            ] = [
                name,
                category,
                float(price),
                bool(available),
                str(image or ""),
                str(existing["description"] if description is None or description == "" else description),
                str(existing["spice_level"] if spice_level is None or spice_level == "" else spice_level),
                str(existing["flavor_tags"] if flavor_tags is None or flavor_tags == "" else flavor_tags),
                str(existing["ingredients"] if ingredients is None or ingredients == "" else ingredients),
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
