"""Load demo accounts and sample food:  python seed.py
Demo passwords are public. Use them only on your own computer."""
from datetime import date, timedelta

from backend import create_app
from backend.db import get_db, query_one, transaction
from backend.routes.auth import hash_password

PASSWORD = "Demo@1234"
USERS = [
    ("Admin User", "admin@demo.com", "+91 90000 00001", "Head Office", "admin"),
    ("Green Mart Store", "donor@demo.com", "+91 90000 00002", "12 Market Road", "donor"),
    ("Community Kitchen", "receiver@demo.com", "+91 90000 00003", "45 Lake Street", "receiver"),
]
FOOD = [  # name, category, quantity, unit, expires in N days
    ("Fresh Milk", "Dairy", 15, "litres", 1),
    ("Brown Bread", "Bakery", 8, "packets", 2),
    ("Chicken Breast", "Meat", 5, "kg", 0),
    ("Red Apples", "Fruits", 25, "kg", 5),
    ("Tomatoes", "Vegetables", 12, "kg", 1),
    ("Basmati Rice", "Grains", 40, "kg", 90),
]


def seed():
    app = create_app()
    with app.app_context():
        if query_one("SELECT id FROM users WHERE email=?", ("donor@demo.com",)):
            print("Demo data already exists. Nothing changed.")
            return
        with transaction() as conn:
            for name, email, phone, address, role in USERS:
                conn.execute(
                    "INSERT INTO users (name,email,phone,address,role,password_hash) VALUES (?,?,?,?,?,?)",
                    (name, email, phone, address, role, hash_password(PASSWORD)))
            donor = conn.execute("SELECT id FROM users WHERE email='donor@demo.com'").fetchone()[0]
            for name, category, qty, unit, days in FOOD:
                conn.execute(
                    """INSERT INTO food_items
                       (donor_id,name,category,quantity,unit,expiry_date,pickup_location)
                       VALUES (?,?,?,?,?,?,?)""",
                    (donor, name, category, qty, unit,
                     (date.today() + timedelta(days=days)).isoformat(), "12 Market Road"))
        print("Demo data created. Password for all demo accounts:", PASSWORD)


if __name__ == "__main__":
    seed()
