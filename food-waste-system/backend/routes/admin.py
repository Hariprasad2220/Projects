"""Admin: manage user accounts."""
from flask import Blueprint, g, jsonify

from ..db import get_db, query, query_one
from ..utils import ApiError, body, login_required

bp = Blueprint("admin", __name__)


@bp.get("/admin/users")
@login_required("admin")
def users():
    return jsonify(users=query(
        "SELECT id,name,email,phone,role,is_active,created_at FROM users ORDER BY id"))


@bp.put("/admin/users/<int:user_id>")
@login_required("admin")
def set_active(user_id):
    active = body().get("is_active")
    if not isinstance(active, bool):
        raise ApiError("is_active must be true or false.")
    if user_id == g.user["id"]:
        raise ApiError("You cannot block your own account.")
    if not query_one("SELECT id FROM users WHERE id=?", (user_id,)):
        raise ApiError("User not found.", 404)
    get_db().execute("UPDATE users SET is_active=? WHERE id=?", (int(active), user_id))
    return jsonify(message="User updated.")
