"""Statistics, recommendations and CSV export."""
import csv
import io

from flask import Blueprint, Response, g, jsonify

from ..db import query
from ..utils import food_status, login_required

bp = Blueprint("dashboard", __name__)


def scope(column):
    """Donors see their own data; admins see everything."""
    if g.user["role"] == "donor":
        return f" AND {column}=?", [g.user["id"]]
    return "", []


def recommendations(items, pending):
    tips = []
    by_status = lambda *s: [i for i in items if i["status"] in s]
    expired, today, soon = by_status("expired"), by_status("today"), by_status("expiring")
    if expired:
        tips.append({"level": "danger", "text": f"{len(expired)} item(s) have expired. "
                     "Do not donate them. Record them as wasted."})
    for item in today[:3]:
        tips.append({"level": "danger", "text": f"{item['name']} expires today. "
                     "Use it now or approve a pickup."})
    for item in soon[:3]:
        tips.append({"level": "warning", "text": f"{item['name']} expires soon. Plan to use or donate it."})
    if pending:
        tips.append({"level": "info", "text": f"{pending} request(s) are waiting for a decision."})
    if not tips:
        tips.append({"level": "success", "text": "Nothing urgent. Your inventory is in good shape."})
    return tips


@bp.get("/dashboard")
@login_required()
def dashboard():
    if g.user["role"] == "receiver":
        rows = query("""SELECT status, COUNT(*) AS n FROM donation_requests
                        WHERE receiver_id=? GROUP BY status""", (g.user["id"],))
        counts = {r["status"]: r["n"] for r in rows}
        received = query("""SELECT f.unit, ROUND(SUM(r.quantity),2) AS total
                            FROM donation_requests r JOIN food_items f ON f.id=r.food_id
                            WHERE r.receiver_id=? AND r.status='completed' GROUP BY f.unit""",
                         (g.user["id"],))
        return jsonify(role="receiver", requests=counts, received=received)

    clause, args = scope("donor_id")
    items = query("SELECT * FROM food_items WHERE is_deleted=0 AND quantity>0" + clause, args)
    for item in items:
        item["status"] = food_status(item)
    # Quantities are grouped by unit: kilograms and litres must not be added together.
    outcomes = query(f"""SELECT action, unit, ROUND(SUM(quantity),2) AS total FROM food_log
                         WHERE 1=1 {clause} GROUP BY action, unit ORDER BY action, unit""", args)
    categories = query(f"""SELECT category, COUNT(*) AS total FROM food_items
                           WHERE is_deleted=0 AND quantity>0 {clause}
                           GROUP BY category ORDER BY total DESC""", args)
    events = query(f"""SELECT action, COUNT(*) AS total FROM food_log
                       WHERE 1=1 {clause} GROUP BY action""", args)
    r_clause, r_args = scope("f.donor_id")
    pending = query(f"""SELECT COUNT(*) AS n FROM donation_requests r
                        JOIN food_items f ON f.id=r.food_id
                        WHERE r.status='pending' {r_clause}""", r_args)[0]["n"]
    return jsonify(
        role=g.user["role"],
        stats={"items": len(items),
               "expiring": sum(i["status"] in ("today", "expiring") for i in items),
               "expired": sum(i["status"] == "expired" for i in items),
               "pending": pending},
        outcomes=outcomes, categories=categories,
        events={e["action"]: e["total"] for e in events},
        recommendations=recommendations(items, pending))


def safe_cell(value):
    """Stop spreadsheet programs from running text as a formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


@bp.get("/export/inventory.csv")
@login_required("donor", "admin")
def export_inventory():
    clause, args = scope("donor_id")
    rows = query("""SELECT name,category,quantity,unit,expiry_date,pickup_location,notes
                    FROM food_items WHERE is_deleted=0""" + clause + " ORDER BY expiry_date", args)
    out = io.StringIO()
    header = ["name", "category", "quantity", "unit", "expiry_date", "pickup_location", "notes"]
    writer = csv.writer(out)
    writer.writerow(header)
    for row in rows:
        writer.writerow([safe_cell(row[k]) for k in header])
    return Response("﻿" + out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=inventory.csv"})
