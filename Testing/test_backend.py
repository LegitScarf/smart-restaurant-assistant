import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

import uvicorn

# Allow importing backend modules regardless of working directory
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import main
from menu_manager import MenuManager
from order_manager import OrderManager
from rag_chatbot import build_dish_document


def _http_request(url: str, method: str = "GET", payload: dict | None = None):
    """Send a simple HTTP request using Python's built-in urllib and return (status_code, json_body)."""
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        with err:
            return err.code, json.loads(err.read().decode("utf-8"))


class TestMenuManager(unittest.TestCase):
    """Unit tests for the OOP + Pandas MenuManager class."""

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.csv_path = os.path.join(self.tmp_dir.name, "test_menu.csv")
        self.manager = MenuManager(csv_path=self.csv_path)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_initial_seed_and_csv_creation(self):
        self.assertTrue(os.path.exists(self.csv_path))
        items = self.manager.get_all_items()
        self.assertEqual(len(items), 20)
        self.assertEqual(items[0]["name"], "Tomato Soup")
        self.assertEqual(items[0]["image"], "/images/tomato_soup.jpg")

    def test_category_filter_case_insensitive(self):
        starters = self.manager.get_all_items(category="starter")
        self.assertEqual(len(starters), 5)
        self.assertEqual(starters[0]["name"], "Tomato Soup")

    def test_add_and_monotonic_id_after_delete(self):
        added = self.manager.add_item("Crispy Corn", "Starter", 190.0, True)
        self.assertEqual(added["id"], 21)

        # Delete item 21 and add a new item -> ID should be 22 (not reusing 21)
        self.assertTrue(self.manager.delete_item(21))
        added_next = self.manager.add_item("Chole Bhature", "Main Course", 220.0, True)
        self.assertEqual(added_next["id"], 22)

    def test_duplicate_name_rejected(self):
        with self.assertRaises(ValueError):
            self.manager.add_item("tomato soup", "Starter", 150.0, True)

    def test_update_item_and_not_found(self):
        updated = self.manager.update_item(
            1, "Creamy Tomato Soup", "Starter", 140.0, False, "/images/tomato_soup.jpg"
        )
        self.assertIsNotNone(updated)
        self.assertEqual(updated["name"], "Creamy Tomato Soup")
        self.assertEqual(updated["price"], 140.0)
        self.assertFalse(updated["available"])

        self.assertIsNone(self.manager.update_item(999, "Ghost Dish", "Starter", 100.0, True))

    def test_empty_menu_stats_and_reload_persistence(self):
        for item_id in range(1, 21):
            self.assertTrue(self.manager.delete_item(item_id))

        stats = self.manager.get_stats()
        self.assertEqual(stats, {"total_items": 0, "avg_price": 0.0, "min_price": 0.0, "max_price": 0.0})

        self.manager.add_item("Masala Chai", "Beverage", 40.0, True)
        reloaded = MenuManager(csv_path=self.csv_path)
        items = reloaded.get_all_items()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["name"], "Masala Chai")


class TestFastAPIEndpoints(unittest.TestCase):
    """End-to-end HTTP tests against the live FastAPI server."""

    @classmethod
    def setUpClass(cls):
        cls.tmp_dir = tempfile.TemporaryDirectory()
        cls.csv_path = os.path.join(cls.tmp_dir.name, "api_test_menu.csv")
        cls.orders_csv_path = os.path.join(cls.tmp_dir.name, "api_test_orders.csv")
        cls.original_manager = main.manager
        cls.original_order_manager = main.order_manager
        main.manager = MenuManager(csv_path=cls.csv_path)
        main.order_manager = OrderManager(menu_manager=main.manager, csv_path=cls.orders_csv_path)

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            cls.port = s.getsockname()[1]

        cls.base_url = f"http://127.0.0.1:{cls.port}"
        config = uvicorn.Config(main.app, host="127.0.0.1", port=cls.port, log_level="error")
        cls.server = uvicorn.Server(config)
        cls.server.install_signal_handlers = lambda: None
        cls.thread = threading.Thread(target=cls.server.run, daemon=True)
        cls.thread.start()

        started = False
        for _ in range(50):
            if cls.server.started:
                started = True
                break
            time.sleep(0.1)
        if not started:
            raise RuntimeError("Test uvicorn server failed to start.")

    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True
        cls.thread.join(timeout=5)
        main.manager = cls.original_manager
        main.order_manager = cls.original_order_manager
        cls.tmp_dir.cleanup()

    def test_01_home_and_read_menu(self):
        status, body = _http_request(f"{self.base_url}/")
        self.assertEqual(status, 200)
        self.assertIn("Welcome", body["message"])

        status, items = _http_request(f"{self.base_url}/menu")
        self.assertEqual(status, 200)
        self.assertEqual(len(items), 20)

    def test_02_filter_and_stats_route_order(self):
        status, filtered = _http_request(f"{self.base_url}/menu?category=dessert")
        self.assertEqual(status, 200)
        self.assertEqual(len(filtered), 5)

        status, stats = _http_request(f"{self.base_url}/menu/stats")
        self.assertEqual(status, 200)
        self.assertEqual(stats["total_items"], 20)
        self.assertEqual(stats["min_price"], 85.0)
        self.assertEqual(stats["max_price"], 310.0)

    def test_03_read_single_and_not_found(self):
        status, item = _http_request(f"{self.base_url}/menu/2")
        self.assertEqual(status, 200)
        self.assertEqual(item["name"], "Margherita Pizza")

        status, _ = _http_request(f"{self.base_url}/menu/999")
        self.assertEqual(status, 404)

    def test_04_create_validation_and_duplicate(self):
        status, created = _http_request(
            f"{self.base_url}/menu",
            method="POST",
            payload={"name": "  Veg Manchurian  ", "category": "Starter", "price": 230.0, "available": True},
        )
        self.assertEqual(status, 201)
        self.assertEqual(created["id"], 21)
        self.assertEqual(created["name"], "Veg Manchurian")

        status, _ = _http_request(
            f"{self.base_url}/menu",
            method="POST",
            payload={"name": "veg manchurian", "category": "Starter", "price": 240.0, "available": True},
        )
        self.assertEqual(status, 400)

        status, _ = _http_request(
            f"{self.base_url}/menu",
            method="POST",
            payload={"name": "Bad Dish", "category": "Starter", "price": -50.0, "available": True},
        )
        self.assertEqual(status, 422)

        status, _ = _http_request(
            f"{self.base_url}/menu",
            method="POST",
            payload={"name": "   ", "category": "Starter", "price": 100.0, "available": True},
        )
        self.assertEqual(status, 422)

    def test_05_update_and_delete(self):
        status, updated = _http_request(
            f"{self.base_url}/menu/21",
            method="PUT",
            payload={"name": "Dry Veg Manchurian", "category": "Starter", "price": 245.0, "available": False},
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["name"], "Dry Veg Manchurian")
        self.assertFalse(updated["available"])

        status, _ = _http_request(
            f"{self.base_url}/menu/999",
            method="PUT",
            payload={"name": "Ghost", "category": "Starter", "price": 100.0, "available": True},
        )
        self.assertEqual(status, 404)

        status, body = _http_request(f"{self.base_url}/menu/21", method="DELETE")
        self.assertEqual(status, 200)
        self.assertIn("deleted successfully", body["message"])

        status, _ = _http_request(f"{self.base_url}/menu/21", method="DELETE")
        self.assertEqual(status, 404)

    def test_06_static_image_serving(self):
        req = urllib.request.Request(f"{self.base_url}/images/tomato_soup.jpg", method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertGreater(len(resp.read()), 5000)

    def test_07_order_lifecycle_and_validation(self):
        # 1. Place order (2 x Margherita Pizza @ 299 + 1 x Cold Coffee @ 110 = 708)
        status, order = _http_request(
            f"{self.base_url}/orders",
            method="POST",
            payload={
                "customer_name": "Arpan",
                "customer_contact": "9876543210 • Flat 402",
                "items": [
                    {"item_id": 2, "quantity": 2},
                    {"item_id": 4, "quantity": 1},
                ],
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(order["id"], 101)
        self.assertEqual(order["total_amount"], 708.0)
        self.assertEqual(order["status"], "Placed")

        # 2. Fetch single order and list orders
        status, fetched = _http_request(f"{self.base_url}/orders/101")
        self.assertEqual(status, 200)
        self.assertEqual(fetched["customer_name"], "Arpan")

        status, orders = _http_request(f"{self.base_url}/orders")
        self.assertEqual(status, 200)
        self.assertEqual(len(orders), 1)

        # 3. Advance state: Placed -> Preparing -> Out for Delivery -> Delivered
        for next_state in ["Preparing", "Out for Delivery", "Delivered"]:
            status, updated = _http_request(
                f"{self.base_url}/orders/101/status",
                method="PATCH",
                payload={"status": next_state},
            )
            self.assertEqual(status, 200)
            self.assertEqual(updated["status"], next_state)

        # 4. Cannot cancel an already Delivered order -> 400
        status, _ = _http_request(
            f"{self.base_url}/orders/101/status",
            method="PATCH",
            payload={"status": "Cancelled"},
        )
        self.assertEqual(status, 400)

        # 5. Place second order and cancel it -> 200
        status, order2 = _http_request(
            f"{self.base_url}/orders",
            method="POST",
            payload={
                "customer_name": "Riya",
                "customer_contact": "Table 2",
                "items": [{"item_id": 1, "quantity": 1}],
            },
        )
        self.assertEqual(status, 201)
        status, cancelled = _http_request(
            f"{self.base_url}/orders/{order2['id']}/status",
            method="PATCH",
            payload={"status": "Cancelled"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(cancelled["status"], "Cancelled")

        # 6. Mark item 1 sold out and verify ordering it fails with 400
        _http_request(
            f"{self.base_url}/menu/1",
            method="PUT",
            payload={"name": "Tomato Soup", "category": "Starter", "price": 120.0, "available": False},
        )
        status, _ = _http_request(
            f"{self.base_url}/orders",
            method="POST",
            payload={
                "customer_name": "Test",
                "customer_contact": "12345",
                "items": [{"item_id": 1, "quantity": 1}],
            },
        )
        self.assertEqual(status, 400)

    def test_08_dish_document_builder_and_enriched_metadata(self):
        status, item = _http_request(f"{self.base_url}/menu/5")
        self.assertEqual(status, 200)
        self.assertEqual(item["name"], "Paneer Tikka")
        self.assertEqual(item["spice_level"], "Spicy")
        self.assertIn("tandoor", item["description"].lower())

        doc = build_dish_document(item)
        self.assertIn("Paneer Tikka", doc.page_content)
        self.assertIn("Spicy", doc.page_content)
        self.assertEqual(doc.metadata["item_id"], 5)
        self.assertEqual(doc.metadata["spice_level"], "Spicy")
        self.assertTrue(doc.metadata["available"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
