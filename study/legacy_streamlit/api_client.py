from typing import Any, Optional

import requests

API_BASE_URL = "http://127.0.0.1:8000"
REQUEST_TIMEOUT = 5


class MenuAPIClient:
    """Thin HTTP client wrapping FastAPI CRUD endpoints for the Streamlit frontend."""

    def __init__(self, base_url: str = API_BASE_URL, timeout: int = REQUEST_TIMEOUT):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.last_call: Optional[dict[str, Any]] = None

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[dict[str, Any]] = None,
        payload: Optional[dict[str, Any]] = None,
        record: bool = True,
    ) -> tuple[bool, Any, Optional[int]]:
        url = f"{self.base_url}{endpoint}"
        try:
            response = requests.request(
                method=method,
                url=url,
                params=params,
                json=payload,
                timeout=self.timeout,
            )
            try:
                body = response.json()
            except ValueError:
                body = {"detail": response.text or "Unexpected non-JSON response"}

            if record:
                full_url = response.url
                self.last_call = {
                    "method": method,
                    "url": full_url,
                    "status_code": response.status_code,
                    "request_body": payload,
                    "response_body": body,
                }

            if 200 <= response.status_code < 300:
                return True, body, response.status_code

            detail = body.get("detail", "Request failed")
            if isinstance(detail, list) and detail:
                first = detail[0]
                loc = " -> ".join(str(x) for x in first.get("loc", []))
                detail = f"{loc}: {first.get('msg', 'Invalid input')}"
            return False, str(detail), response.status_code

        except requests.exceptions.ConnectionError:
            error_msg = (
                f"Cannot reach FastAPI backend at {self.base_url}. "
                "Start it with: python -m uvicorn Backend.main:app --reload"
            )
            if record:
                self.last_call = {
                    "method": method,
                    "url": url,
                    "status_code": 0,
                    "request_body": payload,
                    "response_body": {"error": error_msg},
                }
            return False, error_msg, None

        except requests.exceptions.Timeout:
            error_msg = f"Request to {url} timed out after {self.timeout}s."
            if record:
                self.last_call = {
                    "method": method,
                    "url": url,
                    "status_code": 0,
                    "request_body": payload,
                    "response_body": {"error": error_msg},
                }
            return False, error_msg, None

    def check_health(self) -> tuple[bool, Any, Optional[int]]:
        return self._request("GET", "/", record=False)

    def get_menu(self, category: Optional[str] = None, record: bool = True) -> tuple[bool, Any, Optional[int]]:
        params = {"category": category} if category and category != "All" else None
        return self._request("GET", "/menu", params=params, record=record)

    def get_stats(self, record: bool = False) -> tuple[bool, Any, Optional[int]]:
        return self._request("GET", "/menu/stats", record=record)

    def create_item(self, name: str, category: str, price: float, available: bool) -> tuple[bool, Any, Optional[int]]:
        payload = {
            "name": name,
            "category": category,
            "price": float(price),
            "available": bool(available),
        }
        return self._request("POST", "/menu", payload=payload, record=True)

    def update_item(
        self,
        item_id: int,
        name: str,
        category: str,
        price: float,
        available: bool,
    ) -> tuple[bool, Any, Optional[int]]:
        payload = {
            "name": name,
            "category": category,
            "price": float(price),
            "available": bool(available),
        }
        return self._request("PUT", f"/menu/{item_id}", payload=payload, record=True)

    def delete_item(self, item_id: int) -> tuple[bool, Any, Optional[int]]:
        return self._request("DELETE", f"/menu/{item_id}", record=True)
