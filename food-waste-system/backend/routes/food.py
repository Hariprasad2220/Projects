"""Food inventory (donors) and the public food marketplace (receivers)."""
from datetime import date

from flask import Blueprint, g, jsonify, request

from ..db import get_db, query, query_one, transaction
from ..utils import (CATEGORIES, UNITS, ApiError, body, days_left, expiry, food_status,
                     login_required, quantity, text)

bp = Blueprint("food", __name__)


def decorate(item):
    item["status"] = food_status(item)
    item["days_left"] = days_left(item["expiry_date"])
    return item


def read_item(data):
    category, unit = data.get("category"), data.get("unit")
    if category not in CATEGORIES:
        raise ApiError("Choose a valid category.")
    if unit not in UNITS:
        raise ApiError("Choose a valid unit.")
    return {
        "name": text(data, "name", "Food name", max_len=80),
        "category": category,
        "unit": unit,
        "expiry_date": expiry(data),
        "pickup_location": text(data, "pickup_location", "Pickup location"),
        "notes": text(data, "notes", "Notes", required=False, max_len=500),
    }


def owned_item(item_id):
    item = query_one("SELECT * FROM food_items WHERE id=? AND is_deleted=0", (item_id,))
    if not item or (g.user["role"] != "admin" and item["donor_id"] != g.user["id"]):
        raise ApiError("Food item not found.", 404)
    return item


def open_requests(conn, item_id):
    return conn.execute(
        "SELECT COUNT(*) FROM donation_requests WHERE food_id=? AND status IN ('pending','approved')",
        (item_id,)).fetchone()[0]


@bp.get("/food/mine")
@login_required("donor", "admin")
def my_food():
    where, args = ["f.is_deleted=0"], []
    if g.user["role"] == "donor":
        where.append("f.donor_id=?")
        args.append(g.user["id"])
    rows = query(f"""SELECT f.*, u.name AS donor_name FROM food_items f
                     JOIN users u ON u.id=f.donor_id
                     WHERE {' AND '.join(where)} ORDER BY f.expiry_date, f.id""", args)
    return jsonify(items=[decorate(r) for r in rows])


@bp.get("/food/available")
@login_required()
def available_food():
    """Unexpired food with stock. Donor phone numbers are deliberately NOT included."""
    where = ["f.is_deleted=0", "f.quantity>0", "f.expiry_date>=?", "u.is_active=1"]
    args = [date.today().isoformat()]
    search = request.args.get("search", "").strip()
    if search:
        where.append("(instr(lower(f.name), lower(?)) > 0 "
                     "OR instr(lower(f.pickup_location), lower(?)) > 0)")
        args += [search, search]
    if request.args.get("category"):
        where.append("f.category=?")
        args.append(request.args["category"])
    rows = query(f"""SELECT f.*, u.name AS donor_name,
                       (SELECT ROUND(AVG(rating),1) FROM donation_requests r
                          JOIN food_items x ON x.id=r.food_id
                         WHERE x.donor_id=u.id AND r.rating IS NOT NULL) AS donor_rating
                     FROM food_items f JOIN users u ON u.id=f.donor_id
                     WHERE {' AND '.join(where)} ORDER BY f.expiry_date, f.id""", args)
    return jsonify(items=[decorate(r) for r in rows])


@bp.post("/food")
@login_required("donor")
def add_food():
    data = body()
    item = read_item(data)
    qty = quantity(data)
    if days_left(item["expiry_date"]) < 0:
        raise ApiError("You cannot add food that has already expired.")
    cur = get_db().execute(
        """INSERT INTO food_items
           (donor_id,name,category,quantity,unit,expiry_date,pickup_location,notes)
           VALUES (?,?,?,?,?,?,?,?)""",
        (g.user["id"], item["name"], item["category"], qty, item["unit"],
         item["expiry_date"], item["pickup_location"], item["notes"]))
    return jsonify(item=decorate(query_one("SELECT * FROM food_items WHERE id=?",
                                           (cur.lastrowid,)))), 201


@bp.put("/food/<int:item_id>")
@login_required("donor", "admin")
def edit_food(item_id):
    data = body()
    item = read_item(data)
    qty = quantity(data)
    with transaction() as conn:
        old = owned_item(item_id)
        if open_requests(conn, item_id) and any(
                item[k] != old[k] for k in ("name", "category", "unit")):
            raise ApiError("Name, category and unit cannot change while requests are open.", 409)
        conn.execute(
            """UPDATE food_items SET name=?,category=?,quantity=?,unit=?,expiry_date=?,
               pickup_location=?,notes=? WHERE id=?""",
            (item["name"], item["category"], qty, item["unit"], item["expiry_date"],
             item["pickup_location"], item["notes"], item_id))
    return jsonify(item=decorate(query_one("SELECT * FROM food_items WHERE id=?", (item_id,))))


@bp.post("/food/<int:item_id>/consume")
@login_required("donor", "admin")
def consume(item_id):
    """Record that some stock was used (eaten/sold) or wasted (thrown away)."""
    data = body()
    action = data.get("action")
    if action not in ("used", "wasted"):
        raise ApiError("Action must be 'used' or 'wasted'.")
    qty = quantity(data)
    with transaction() as conn:
        item = owned_item(item_id)
        if qty > item["quantity"]:
            raise ApiError(f"Only {item['quantity']:g} {item['unit']} available.")
        if action == "used" and days_left(item["expiry_date"]) < 0:
            raise ApiError("Expired food should be recorded as wasted.")
        conn.execute("UPDATE food_items SET quantity=ROUND(quantity-?,2) WHERE id=?", (qty, item_id))
        conn.execute(
            """INSERT INTO food_log (food_id,donor_id,action,quantity,unit,category)
               VALUES (?,?,?,?,?,?)""",
            (item_id, item["donor_id"], action, qty, item["unit"], item["category"]))
    return jsonify(message=f"Recorded {qty:g} {item['unit']} as {action}.")


@bp.delete("/food/<int:item_id>")
@login_required("donor", "admin")
def delete_food(item_id):
    """Remove an entry added by mistake. It does not count in any statistics."""
    with transaction() as conn:
        owned_item(item_id)
        if open_requests(conn, item_id):
            raise ApiError("Reject or complete the open requests first.", 409)
        conn.execute("UPDATE food_items SET is_deleted=1 WHERE id=?", (item_id,))
    return jsonify(message="Item deleted.")
