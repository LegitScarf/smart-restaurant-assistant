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

from unittest.mock import MagicMock, patch

import main
from agent_graph import CraveBiteAgent
from embedding_connection import CGGenerativeEngineEmbeddings
from menu_manager import MenuManager
from order_manager import OrderManager
from rag_chatbot import MenuRAGChatbot, build_dish_document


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


class TestCapgeminiEmbeddingsAndRAG(unittest.TestCase):
    """Tests for Capgemini CGGenerativeEngineEmbeddings and smart ChromaDB menu syncing."""

    @patch("embedding_connection.requests.post")
    def test_cg_embeddings_payload_and_sync_delta(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {"data": [{"embedding": [0.25, 0.5, 0.75, 1.0]}]}
        mock_post.return_value = mock_resp

        emb = CGGenerativeEngineEmbeddings(
            api_key="dummy-key",
            model="amazon.titan-embed-text-v2:0",
            base_url="https://example.capgemini.internal/v1/",
        )
        self.assertEqual(emb.embeddings_url, "https://example.capgemini.internal/v1/embeddings")
        vec = emb.embed_query("something spicy")
        self.assertEqual(vec, [0.25, 0.5, 0.75, 1.0])
        self.assertEqual(mock_post.call_count, 1)

        mock_post.reset_mock()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            mgr = MenuManager(csv_path=os.path.join(tmp, "menu.csv"))
            chroma_dir = os.path.join(tmp, "chroma_db")
            with patch.dict(
                os.environ,
                {
                    "GENAI_API_KEY": "dummy-key",
                    "GENAI_BASE_URL": "https://example.capgemini.internal/v1",
                    "GENAI_MODEL": "dummy-llm",
                    "MY_EMBED_MODEL": "amazon.titan-embed-text-v2:0",
                },
            ):
                bot = MenuRAGChatbot(menu_manager=mgr, persist_directory=chroma_dir)
                self.assertTrue(bot.is_ready)
                # First sync embeds all 20 seeded dishes
                self.assertEqual(mock_post.call_count, 20)

                # Re-sync with zero changes -> 0 HTTP calls
                mock_post.reset_mock()
                bot.sync_menu()
                self.assertEqual(mock_post.call_count, 0)

                # Update 1 dish availability -> only 1 HTTP call
                mgr.update_item(5, "Paneer Tikka", "Starter", 249.0, False, "/images/paneer_tikka.jpg")
                bot.sync_menu()
                self.assertEqual(mock_post.call_count, 1)


class TestLangGraphAgentCapabilities(unittest.TestCase):
    """Unit tests for CraveBiteAgent StateGraph routing, budget loop, cart actions, order tracking, and 2-step checkout."""

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.menu_mgr = MenuManager(csv_path=os.path.join(self.tmp_dir.name, "menu.csv"))
        self.order_mgr = OrderManager(
            menu_manager=self.menu_mgr,
            csv_path=os.path.join(self.tmp_dir.name, "orders.csv"),
        )
        self.mock_rag = MagicMock()
        self.mock_rag.is_ready = True
        self.mock_rag.init_error = None
        self.mock_llm = MagicMock()
        self.mock_rag.llm = self.mock_llm
        self.agent = CraveBiteAgent(
            menu_manager=self.menu_mgr,
            order_manager=self.order_mgr,
            rag_bot=self.mock_rag,
        )

    def tearDown(self):
        self.tmp_dir.cleanup()

    @staticmethod
    def _llm_msg(text: str):
        resp = MagicMock()
        resp.content = text
        return resp

    def test_01_budget_combo_retry_loop(self):
        # Router -> combo_planner (max_budget=400). Attempt 1 picks IDs 5 (249) + 10 (310) = 559 (>400 -> retry!)
        # Attempt 2 picks IDs 1 (120) + 12 (160) + 20 (85) = 365 (<=400 -> valid!)
        self.mock_llm.invoke.side_effect = [
            self._llm_msg('{"intent": "combo_planner", "max_budget": 400}'),
            self._llm_msg('{"dish_ids": [5, 10], "note": "Expensive first try"}'),
            self._llm_msg('{"dish_ids": [1, 12, 20], "note": "Balanced 3-course meal!"}'),
        ]
        res = self.agent.invoke("Build me a 3-course meal under ₹400")
        self.assertEqual(self.mock_llm.invoke.call_count, 3)
        self.assertIn("₹365", res["answer"])
        self.assertEqual([d["id"] for d in res["matched_dishes"]], [1, 12, 20])

    def test_02_cart_actions_and_sold_out_filter(self):
        # Mark Cold Coffee (#4) sold out; try adding Paneer Tikka (#5 x 2) and Cold Coffee (#4 x 1)
        self.menu_mgr.update_item(4, "Cold Coffee", "Beverage", 110.0, False, "/images/cold_coffee.jpg")
        self.mock_llm.invoke.side_effect = [
            self._llm_msg('{"intent": "cart_action", "max_budget": null}'),
            self._llm_msg(
                '{"actions": [{"action": "add", "item_id": 5, "quantity": 2}, {"action": "add", "item_id": 4, "quantity": 1}], "reply": "Added Paneer Tikka to your cart!"}'
            ),
        ]
        res = self.agent.invoke("Add 2 Paneer Tikkas and 1 Cold Coffee to my cart")
        self.assertEqual(res["cart_actions"], [{"action": "add", "item_id": 5, "quantity": 2}])
        self.assertIn("Cold Coffee", res["answer"])
        self.assertIn("Sold Out", res["answer"])

    def test_03_two_step_checkout_and_live_order_tracking_and_no_cancel(self):
        # Step 1: Stage checkout from current cart
        self.mock_llm.invoke.side_effect = [
            self._llm_msg('{"intent": "checkout", "max_budget": null}'),
            self._llm_msg('{"customer_name": "Arpan", "customer_contact": "Table 4", "items": []}'),
        ]
        stage = self.agent.invoke(
            "Place my order for Arpan, Table 4",
            cart=[{"item_id": 12, "quantity": 2}],
            session_id="tab-1",
        )
        self.assertIsNone(stage["created_order"])
        self.assertIn("Reply **Yes** to place your order", stage["answer"])
        self.assertIn("₹320", stage["answer"])

        # Step 2: Confirm with "Yes" -> 0 extra LLM calls!
        self.mock_llm.invoke.reset_mock()
        confirmed = self.agent.invoke("Yes", cart=[{"item_id": 12, "quantity": 2}], session_id="tab-1")
        self.assertEqual(self.mock_llm.invoke.call_count, 0)
        self.assertIsNotNone(confirmed["created_order"])
        self.assertEqual(confirmed["created_order"]["id"], 101)
        self.assertEqual(confirmed["created_order"]["total_amount"], 320.0)
        self.assertEqual(confirmed["cart_actions"][0]["action"], "clear")

        # Step 3: Track Order #101 -> 0 LLM calls!
        tracked = self.agent.invoke("Where is my order #101?")
        self.assertEqual(self.mock_llm.invoke.call_count, 0)
        self.assertIn("Order #101", tracked["answer"])
        self.assertIn("Placed", tracked["answer"])

        # Step 4: Order cancellation guardrail -> 0 LLM calls, order stays Placed!
        refused = self.agent.invoke("Cancel order #101")
        self.assertEqual(self.mock_llm.invoke.call_count, 0)
        self.assertIn("cannot be cancelled", refused["answer"].lower())
        self.assertEqual(self.order_mgr.get_order_by_id(101)["status"], "Placed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
