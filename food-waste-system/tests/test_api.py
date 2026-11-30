"""API tests:  python -m unittest -v"""
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from backend import create_app
from backend.routes import auth


def day(n):
    return (date.today() + timedelta(days=n)).isoformat()


class ApiTest(unittest.TestCase):
    def setUp(self):
        auth._failures.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app({"DATABASE": str(Path(self.tmp.name) / "t.db"),
                               "SECRET_KEY": "test", "TESTING": True})
        self.client = self.app.test_client()
        self.donor = self.register("donor", "d@x.com")
        self.receiver = self.register("receiver", "r@x.com")

    def tearDown(self):
        self.tmp.cleanup()

    def call(self, method, path, token=None, data=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return self.client.open(f"/api{path}", method=method, json=data, headers=headers)

    def register(self, role, email):
        res = self.call("POST", "/auth/register", data={
            "name": role, "email": email, "phone": "+91 98765 43210",
            "password": "password123", "role": role})
        self.assertEqual(res.status_code, 201, res.json)
        return res.json["token"]

    def food(self, **changes):
        data = {"name": "Rice", "category": "Grains", "quantity": 10, "unit": "kg",
                "expiry_date": day(3), "pickup_location": "Main Road", **changes}
        return self.call("POST", "/food", self.donor, data)

    def stock(self):
        return self.call("GET", "/food/mine", self.donor).json["items"][0]["quantity"]

    def ask(self, food_id, qty, token=None):
        return self.call("POST", "/requests", token or self.receiver,
                         {"food_id": food_id, "quantity": qty})

    def step(self, request_id, action, token=None):
        return self.call("POST", f"/requests/{request_id}/{action}", token or self.donor)

    def test_cannot_register_as_admin(self):
        res = self.call("POST", "/auth/register", data={
            "name": "x", "email": "a@x.com", "phone": "9876543210",
            "password": "password123", "role": "admin"})
        self.assertEqual(res.status_code, 400)

    def test_duplicate_email_and_login_limit(self):
        res = self.call("POST", "/auth/register", data={
            "name": "x", "email": "D@x.com", "phone": "9876543210",
            "password": "password123", "role": "donor"})
        self.assertEqual(res.status_code, 409)
        bad = {"email": "d@x.com", "password": "wrong-password"}
        codes = [self.call("POST", "/auth/login", data=bad).status_code for _ in range(6)]
        self.assertEqual(codes, [401] * 5 + [429])

    def test_login_required_and_roles(self):
        self.assertEqual(self.call("GET", "/food/mine").status_code, 401)
        self.assertEqual(self.call("GET", "/food/mine", self.receiver).status_code, 403)
        self.assertEqual(self.call("GET", "/admin/users", self.donor).status_code, 403)

    def test_validation(self):
        for bad in ({"quantity": -1}, {"quantity": "nan"}, {"quantity": "inf"},
                    {"expiry_date": day(-1)}, {"expiry_date": "2026-02-30"},
                    {"name": ""}, {"unit": "bags"}):
            self.assertEqual(self.food(**bad).status_code, 400, bad)

    def test_full_flow_and_phone_privacy(self):
        food_id = self.food().json["item"]["id"]
        listing = self.call("GET", "/food/available", self.receiver).json["items"][0]
        self.assertNotIn("donor_phone", listing)
        req = self.ask(food_id, 4).json["request"]
        self.assertIsNone(req["donor_phone"])
        res = self.step(req["id"], "approve")
        self.assertTrue(res.json["request"]["receiver_phone"])
        self.assertEqual(self.stock(), 6)
        self.assertEqual(self.step(req["id"], "approve").status_code, 409)
        self.assertEqual(self.step(req["id"], "complete").status_code, 200)
        outcomes = self.call("GET", "/dashboard", self.donor).json["outcomes"]
        self.assertEqual(outcomes, [{"action": "donated", "unit": "kg", "total": 4.0}])
        rate = f"/requests/{req['id']}/rate"
        self.assertEqual(self.call("POST", rate, self.receiver, {"rating": 5}).status_code, 200)
        self.assertEqual(self.call("POST", rate, self.receiver, {"rating": 1}).status_code, 409)
        self.assertEqual(self.call("GET", "/notifications", self.receiver).json["unread"], 2)

    def test_no_overbooking_and_cancel_returns_stock(self):
        food_id = self.food().json["item"]["id"]
        other = self.register("receiver", "r2@x.com")
        first = self.ask(food_id, 7).json["request"]["id"]
        second = self.ask(food_id, 7, other).json["request"]["id"]
        self.assertEqual(self.step(first, "approve").status_code, 200)
        self.assertEqual(self.step(second, "approve").status_code, 409)
        self.assertEqual(self.stock(), 3)
        self.assertEqual(self.step(first, "cancel", self.receiver).status_code, 200)
        self.assertEqual(self.stock(), 10)

    def test_permissions_on_requests(self):
        food_id = self.food().json["item"]["id"]
        request_id = self.ask(food_id, 1).json["request"]["id"]
        self.assertEqual(self.ask(food_id, 1).status_code, 409)  # duplicate
        self.assertEqual(self.step(request_id, "approve", self.receiver).status_code, 403)
        stranger = self.register("receiver", "s@x.com")
        self.assertEqual(self.step(request_id, "cancel", stranger).status_code, 404)
        other_donor = self.register("donor", "d2@x.com")
        self.assertEqual(self.step(request_id, "approve", other_donor).status_code, 404)
        self.assertEqual(self.call("DELETE", f"/food/{food_id}", self.donor).status_code, 409)

    def test_bad_food_id(self):
        for bad in (None, "1", True, 10**30):
            self.assertEqual(self.ask(bad, 1).status_code, 400, bad)

    def test_consume_and_expired(self):
        food_id = self.food().json["item"]["id"]
        path = f"/food/{food_id}/consume"
        self.assertEqual(self.call("POST", path, self.donor,
                                   {"action": "used", "quantity": 11}).status_code, 400)
        self.call("POST", path, self.donor, {"action": "wasted", "quantity": 2})
        self.assertEqual(self.stock(), 8)
        self.call("PUT", f"/food/{food_id}", self.donor, {
            "name": "Rice", "category": "Grains", "quantity": 8, "unit": "kg",
            "expiry_date": day(-1), "pickup_location": "Main Road"})
        self.assertEqual(self.ask(food_id, 1).status_code, 400)
        self.assertEqual(self.call("GET", "/food/available", self.receiver).json["items"], [])
        self.assertEqual(self.call("POST", path, self.donor,
                                   {"action": "used", "quantity": 1}).status_code, 400)

    def test_csv_formula_protection(self):
        self.food(name="=1+1")
        self.assertIn("'=1+1", self.call("GET", "/export/inventory.csv", self.donor).text)


if __name__ == "__main__":
    unittest.main()
