"""Donation request workflow.

pending -> approved -> completed
pending -> rejected | cancelled
approved -> cancelled        (reserved stock is returned)
"""
import sqlite3

from flask import Blueprint, g, jsonify

from ..db import get_db, notify, query, query_one, transaction
from ..utils import ApiError, body, days_left, login_required, quantity, text

bp = Blueprint("requests", __name__)

SELECT = """
SELECT r.*, f.name AS food_name, f.unit, f.expiry_date, f.pickup_location, f.donor_id,
       d.name AS donor_name, d.phone AS donor_phone,
       c.name AS receiver_name, c.phone AS receiver_phone
FROM donation_requests r
JOIN food_items f ON f.id=r.food_id
JOIN users d ON d.id=f.donor_id
JOIN users c ON c.id=r.receiver_id
"""


def protect_phones(row):
    """Phone numbers are shared only after the donor approves the request."""
    if g.user["role"] != "admin" and row["status"] not in ("approved", "completed"):
        row["donor_phone"] = row["receiver_phone"] = None
    return row


def load(request_id):
    row = query_one(SELECT + " WHERE r.id=?", (request_id,))
    if not row or (g.user["role"] != "admin"
                   and g.user["id"] not in (row["donor_id"], row["receiver_id"])):
        raise ApiError("Request not found.", 404)
    return row


def set_status(conn, request_id, status):
    conn.execute("UPDATE donation_requests SET status=?, updated_at=datetime('now') WHERE id=?",
                 (status, request_id))


@bp.get("/requests")
@login_required()
def list_requests():
    column = {"donor": "f.donor_id", "receiver": "r.receiver_id"}.get(g.user["role"])
    if column:
        rows = query(SELECT + f" WHERE {column}=? ORDER BY r.id DESC", (g.user["id"],))
    else:
        rows = query(SELECT + " ORDER BY r.id DESC")
    return jsonify(requests=[protect_phones(r) for r in rows])


@bp.post("/requests")
@login_required("receiver")
def create_request():
    data = body()
    food_id = data.get("food_id")
    if type(food_id) is not int or not 0 < food_id < 2**31:
        raise ApiError("food_id must be a valid item number.")
    qty = quantity(data)
    message = text(data, "message", "Message", required=False, max_len=300)
    try:
        with transaction() as conn:
            item = query_one("""SELECT f.* FROM food_items f JOIN users u ON u.id=f.donor_id
                                WHERE f.id=? AND f.is_deleted=0 AND u.is_active=1""", (food_id,))
            if not item:
                raise ApiError("Food item not found.", 404)
            if days_left(item["expiry_date"]) < 0:
                raise ApiError("This food has expired and cannot be requested.")
            if qty > item["quantity"]:
                raise ApiError(f"Only {item['quantity']:g} {item['unit']} available.")
            cur = conn.execute(
                "INSERT INTO donation_requests (food_id,receiver_id,quantity,message) VALUES (?,?,?,?)",
                (food_id, g.user["id"], qty, message))
            notify(conn, item["donor_id"],
                   f"{g.user['name']} requested {qty:g} {item['unit']} of {item['name']}.")
    except sqlite3.IntegrityError:
        raise ApiError("You already have an open request for this item.", 409)
    return jsonify(request=protect_phones(load(cur.lastrowid))), 201


@bp.post("/requests/<int:request_id>/<action>")
@login_required()
def act(request_id, action):
    rules = {  # action: (statuses allowed before, new status)
        "approve": (("pending",), "approved"),
        "reject": (("pending",), "rejected"),
        "cancel": (("pending", "approved"), "cancelled"),
        "complete": (("approved",), "completed"),
    }
    if action not in rules:
        raise ApiError("Unknown action.", 404)
    allowed, new_status = rules[action]

    with transaction() as conn:
        row = load(request_id)
        is_admin = g.user["role"] == "admin"
        is_donor = g.user["id"] == row["donor_id"]
        is_receiver = g.user["id"] == row["receiver_id"]
        # Donors approve, reject and confirm pickup. Either side may cancel an
        # approved pickup; only the receiver may withdraw a pending request.
        if action == "cancel":
            permitted = is_receiver or (is_donor and row["status"] == "approved")
        else:
            permitted = is_donor
        if not (permitted or is_admin):
            raise ApiError("You do not have permission to do this.", 403)
        if row["status"] not in allowed:
            raise ApiError(f"This request is already {row['status']}.", 409)

        if action in ("approve", "complete") and days_left(row["expiry_date"]) < 0:
            raise ApiError("This food has expired. Reject or cancel the request.", 409)

        if action == "approve":
            # Reserve the stock. The WHERE clause prevents over-booking.
            cur = conn.execute(
                """UPDATE food_items SET quantity=ROUND(quantity-?,2)
                   WHERE id=? AND quantity>=? AND is_deleted=0""",
                (row["quantity"], row["food_id"], row["quantity"]))
            if cur.rowcount != 1:
                raise ApiError("Not enough stock left to approve this request.", 409)
        elif action == "cancel" and row["status"] == "approved":
            conn.execute("UPDATE food_items SET quantity=ROUND(quantity+?,2) WHERE id=?",
                         (row["quantity"], row["food_id"]))
        elif action == "complete":
            conn.execute(
                """INSERT INTO food_log (food_id,donor_id,action,quantity,unit,category)
                   SELECT id,donor_id,'donated',?,unit,category FROM food_items WHERE id=?""",
                (row["quantity"], row["food_id"]))

        set_status(conn, request_id, new_status)
        for user_id in (row["donor_id"], row["receiver_id"]):
            if user_id != g.user["id"]:
                notify(conn, user_id, f"Request for {row['food_name']} was {new_status}.")

    return jsonify(request=protect_phones(load(request_id)))


@bp.post("/requests/<int:request_id>/rate")
@login_required("receiver")
def rate(request_id):
    rating = body().get("rating")
    if type(rating) is not int or not 1 <= rating <= 5:
        raise ApiError("Rating must be a whole number from 1 to 5.")
    row = load(request_id)
    if row["status"] != "completed" or row["rating"] is not None:
        raise ApiError("Only completed, unrated pickups can be rated.", 409)
    get_db().execute("UPDATE donation_requests SET rating=? WHERE id=? AND rating IS NULL",
                     (rating, request_id))
    return jsonify(message="Thanks for your rating.")
