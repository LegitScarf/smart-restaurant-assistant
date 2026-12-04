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
        self.assertEqual(len(items), 4)
        self.assertEqual(items[0]["name"], "Tomato Soup")

    def test_category_filter_case_insensitive(self):
        starters = self.manager.get_all_items(category="starter")
        self.assertEqual(len(starters), 1)
        self.assertEqual(starters[0]["name"], "Tomato Soup")

    def test_add_and_monotonic_id_after_delete(self):
        added = self.manager.add_item("Paneer Tikka", "Starter", 250.0, True)
        self.assertEqual(added["id"], 5)

        # Delete item 5 and add a new item -> ID should be 6 (not reusing 5)
        self.assertTrue(self.manager.delete_item(5))
        added_next = self.manager.add_item("Veg Biryani", "Main Course", 220.0, True)
        self.assertEqual(added_next["id"], 6)

    def test_duplicate_name_rejected(self):
        with self.assertRaises(ValueError):
            self.manager.add_item("tomato soup", "Starter", 150.0, True)

    def test_update_item_and_not_found(self):
        updated = self.manager.update_item(1, "Creamy Tomato Soup", "Starter", 140.0, False)
        self.assertIsNotNone(updated)
        self.assertEqual(updated["name"], "Creamy Tomato Soup")
        self.assertEqual(updated["price"], 140.0)
        self.assertFalse(updated["available"])

        self.assertIsNone(self.manager.update_item(999, "Ghost Dish", "Starter", 100.0, True))

    def test_empty_menu_stats_and_reload_persistence(self):
        # Delete all 4 seeded items
        for item_id in [1, 2, 3, 4]:
            self.assertTrue(self.manager.delete_item(item_id))

        stats = self.manager.get_stats()
        self.assertEqual(stats, {"total_items": 0, "avg_price": 0.0, "min_price": 0.0, "max_price": 0.0})

        # Add one item and verify persistence by reloading from the same CSV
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
        cls.original_manager = main.manager
        main.manager = MenuManager(csv_path=cls.csv_path)

        # Pick an available free local port
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            cls.port = s.getsockname()[1]

        cls.base_url = f"http://127.0.0.1:{cls.port}"
        config = uvicorn.Config(main.app, host="127.0.0.1", port=cls.port, log_level="error")
        cls.server = uvicorn.Server(config)
        cls.server.install_signal_handlers = lambda: None
        cls.thread = threading.Thread(target=cls.server.run, daemon=True)
        cls.thread.start()

        # Wait until the server accepts connections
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
        cls.tmp_dir.cleanup()

    def test_01_home_and_read_menu(self):
        status, body = _http_request(f"{self.base_url}/")
        self.assertEqual(status, 200)
        self.assertIn("Welcome", body["message"])

        status, items = _http_request(f"{self.base_url}/menu")
        self.assertEqual(status, 200)
        self.assertEqual(len(items), 4)

    def test_02_filter_and_stats_route_order(self):
        status, filtered = _http_request(f"{self.base_url}/menu?category=dessert")
        self.assertEqual(status, 200)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["name"], "Gulab Jamun")

        status, stats = _http_request(f"{self.base_url}/menu/stats")
        self.assertEqual(status, 200)
        self.assertEqual(stats["total_items"], 4)
        self.assertEqual(stats["min_price"], 90.0)
        self.assertEqual(stats["max_price"], 299.0)

    def test_03_read_single_and_not_found(self):
        status, item = _http_request(f"{self.base_url}/menu/2")
        self.assertEqual(status, 200)
        self.assertEqual(item["name"], "Margherita Pizza")

        status, _ = _http_request(f"{self.base_url}/menu/999")
        self.assertEqual(status, 404)

    def test_04_create_validation_and_duplicate(self):
        # Valid POST
        status, created = _http_request(
            f"{self.base_url}/menu",
            method="POST",
            payload={"name": "  Paneer Tikka  ", "category": "Starter", "price": 250.0, "available": True},
        )
        self.assertEqual(status, 201)
        self.assertEqual(created["id"], 5)
        self.assertEqual(created["name"], "Paneer Tikka")

        # Duplicate POST -> 400
        status, _ = _http_request(
            f"{self.base_url}/menu",
            method="POST",
            payload={"name": "paneer tikka", "category": "Starter", "price": 260.0, "available": True},
        )
        self.assertEqual(status, 400)

        # Invalid negative price -> 422
        status, _ = _http_request(
            f"{self.base_url}/menu",
            method="POST",
            payload={"name": "Bad Dish", "category": "Starter", "price": -50.0, "available": True},
        )
        self.assertEqual(status, 422)

        # Whitespace-only name -> 422
        status, _ = _http_request(
            f"{self.base_url}/menu",
            method="POST",
            payload={"name": "   ", "category": "Starter", "price": 100.0, "available": True},
        )
        self.assertEqual(status, 422)

    def test_05_update_and_delete(self):
        # Update item 5
        status, updated = _http_request(
            f"{self.base_url}/menu/5",
            method="PUT",
            payload={"name": "Tandoori Paneer Tikka", "category": "Starter", "price": 275.0, "available": False},
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["name"], "Tandoori Paneer Tikka")
        self.assertEqual(updated["price"], 275.0)
        self.assertFalse(updated["available"])

        # Update non-existent -> 404
        status, _ = _http_request(
            f"{self.base_url}/menu/999",
            method="PUT",
            payload={"name": "Ghost", "category": "Starter", "price": 100.0, "available": True},
        )
        self.assertEqual(status, 404)

        # Delete item 5 -> 200, then second delete -> 404
        status, body = _http_request(f"{self.base_url}/menu/5", method="DELETE")
        self.assertEqual(status, 200)
        self.assertIn("deleted successfully", body["message"])

        status, _ = _http_request(f"{self.base_url}/menu/5", method="DELETE")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
