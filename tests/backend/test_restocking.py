"""
Tests for restocking endpoints (recommendations + order submission).
"""
import re

import pytest


@pytest.fixture(autouse=True)
def restore_orders():
    """Restore the shared in-memory orders list after each test.

    POST /api/restocking/orders mutates the shared orders list for the life of
    the process, so tests that create orders must undo that to keep tests
    independent (see tests/README.md).
    """
    from mock_data import orders
    snapshot = list(orders)
    yield
    orders[:] = snapshot


class TestRestockingRecommendationsEndpoint:
    """Test suite for GET /api/restocking/recommendations."""

    def test_get_all_recommendations(self, client):
        """Test that recommendations endpoint returns expected structure."""
        response = client.get("/api/restocking/recommendations", params={"budget": 100000})
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data["items"], list)
        assert abs(data["max_budget"] - 6820.93) < 0.01

    def test_recommendations_sorted_by_gap_descending(self, client):
        """Test that recommended items are ranked by forecasted demand gap, largest first."""
        response = client.get("/api/restocking/recommendations", params={"budget": 100000})
        items = response.json()["items"]

        gaps = [item["gap"] for item in items]
        assert gaps == sorted(gaps, reverse=True)

    def test_recommendations_respect_budget_cap(self, client):
        """Test that total allocated never exceeds the given budget."""
        response = client.get("/api/restocking/recommendations", params={"budget": 1000})
        data = response.json()

        total_line_totals = sum(item["line_total"] for item in data["items"])
        assert total_line_totals <= 1000
        assert data["total_allocated"] <= 1000

    def test_recommendations_zero_budget_returns_empty(self, client):
        """Test that a zero budget yields no recommended items."""
        response = client.get("/api/restocking/recommendations", params={"budget": 0})
        data = response.json()

        assert data["items"] == []
        assert data["total_allocated"] == 0

    def test_recommendations_partial_fill_and_continue_past_expensive_item(self, client):
        """Test the greedy allocator partially fills a gap and keeps going for cheaper items.

        At budget=5010: WDG-001 (150 @ 24.99) and FLT-405 (150 @ 8.25) fully fit.
        GSK-203 (gap 100 @ 12.75, full cost $1275) only partially fits -> quantity 1.
        BRG-102/PSU-501/SNR-420/VLV-506 are all unaffordable with what's left.
        CTL-330 (gap 1 @ 7.95) should still be picked up from the small remainder,
        which only happens if the allocator keeps scanning past unaffordable items
        instead of stopping the loop.
        """
        response = client.get("/api/restocking/recommendations", params={"budget": 5010})
        items = {item["item_sku"]: item for item in response.json()["items"]}

        assert items["GSK-203"]["quantity"] == 1
        assert "CTL-330" in items, "Allocator must not stop after an unaffordable item"
        assert items["CTL-330"]["quantity"] == 1


class TestRestockingOrdersEndpoint:
    """Test suite for POST /api/restocking/orders."""

    def test_post_creates_order_visible_in_orders_endpoint(self, client):
        """Test that a submitted restocking order shows up via GET /api/orders."""
        payload = {
            "budget": 5010,
            "items": [
                {"item_sku": "WDG-001", "item_name": "Industrial Widget Type A", "quantity": 150, "unit_cost": 24.99}
            ]
        }
        post_response = client.post("/api/restocking/orders", json=payload)
        assert post_response.status_code == 200
        created = post_response.json()

        get_response = client.get("/api/orders")
        matching = [o for o in get_response.json() if o["order_number"] == created["order_number"]]
        assert len(matching) == 1

        order = matching[0]
        assert order["order_type"] == "restocking"
        assert order["lead_time_days"] == 14

        from datetime import datetime
        order_date = datetime.fromisoformat(order["order_date"])
        expected_delivery = datetime.fromisoformat(order["expected_delivery"])
        assert (expected_delivery - order_date).days == 14

    def test_post_empty_items_returns_400(self, client):
        """Test that submitting a restocking order with no items is rejected."""
        response = client.post("/api/restocking/orders", json={"budget": 100, "items": []})
        assert response.status_code == 400

    def test_post_order_number_format(self, client):
        """Test that restocking orders get their own RST-2025-#### sequence."""
        payload = {
            "budget": 100,
            "items": [
                {"item_sku": "CTL-330", "item_name": "Logic Controller Board", "quantity": 1, "unit_cost": 7.95}
            ]
        }
        response = client.post("/api/restocking/orders", json=payload)
        order_number = response.json()["order_number"]

        assert re.match(r"^RST-2025-\d{4}$", order_number)
        assert not order_number.startswith("ORD-")
