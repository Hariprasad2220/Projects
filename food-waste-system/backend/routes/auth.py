"""Registration, login, profile and notifications."""
import re
import sqlite3
import time

from flask import Blueprint, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import get_db, query, query_one
from ..utils import CATEGORIES, UNITS, ApiError, body, login_required, make_token, phone, text

bp = Blueprint("auth", __name__)

# Simple in-memory brute-force protection: 5 failures per 5 minutes.
_failures = {}
WINDOW, LIMIT = 300, 5


def public_user(user):
    return {k: user[k] for k in ("id", "name", "email", "phone", "address", "role")}


def hash_password(password):
    return generate_password_hash(password, method="pbkdf2:sha256")


def password_field(data, key="password"):
    value = data.get(key)
    if not isinstance(value, str) or not 8 <= len(value) <= 128:
        raise ApiError("Password must be 8 to 128 characters.")
    return value


@bp.get("/meta")
def meta():
    return jsonify(categories=CATEGORIES, units=UNITS)


@bp.post("/auth/register")
def register():
    data = body()
    name = text(data, "name", "Name", max_len=80)
    email = text(data, "email", "Email", max_len=120).lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ApiError("Enter a valid email address.")
    role = data.get("role")
    if role not in ("donor", "receiver"):  # admins cannot self-register
        raise ApiError("Role must be donor or receiver.")
    values = (name, email, phone(data), text(data, "address", "Address", required=False),
              role, hash_password(password_field(data)))
    try:
        cur = get_db().execute(
            "INSERT INTO users (name,email,phone,address,role,password_hash) VALUES (?,?,?,?,?,?)",
            values)
    except sqlite3.IntegrityError:
        raise ApiError("An account with this email already exists.", 409)
    user = query_one("SELECT * FROM users WHERE id = ?", (cur.lastrowid,))
    return jsonify(token=make_token(user["id"]), user=public_user(user)), 201


@bp.post("/auth/login")
def login():
    data = body()
    email = text(data, "email", "Email", max_len=120).lower()
    password = data.get("password") if isinstance(data.get("password"), str) else ""
    key = (request.remote_addr, email)
    now = time.time()
    recent = [t for t in _failures.get(key, []) if now - t < WINDOW]
    if len(recent) >= LIMIT:
        raise ApiError("Too many failed attempts. Try again in a few minutes.", 429)
    user = query_one("SELECT * FROM users WHERE email = ?", (email,))
    if not user or not check_password_hash(user["password_hash"], password):
        _failures[key] = recent + [now]
        raise ApiError("Wrong email or password.", 401)
    if not user["is_active"]:
        raise ApiError("This account has been blocked by an admin.", 403)
    _failures.pop(key, None)
    return jsonify(token=make_token(user["id"]), user=public_user(user))


@bp.get("/auth/me")
@login_required()
def me():
    return jsonify(user=public_user(g.user))


@bp.put("/auth/profile")
@login_required()
def update_profile():
    data = body()
    get_db().execute(
        "UPDATE users SET name=?, phone=?, address=? WHERE id=?",
        (text(data, "name", "Name", max_len=80), phone(data),
         text(data, "address", "Address", required=False), g.user["id"]))
    return jsonify(user=public_user(query_one("SELECT * FROM users WHERE id=?", (g.user["id"],))))


@bp.put("/auth/password")
@login_required()
def change_password():
    data = body()
    current = data.get("current_password")
    if not isinstance(current, str) or not check_password_hash(g.user["password_hash"], current):
        raise ApiError("Current password is wrong.")
    get_db().execute("UPDATE users SET password_hash=? WHERE id=?",
                     (hash_password(password_field(data, "new_password")), g.user["id"]))
    return jsonify(message="Password changed.")


@bp.get("/notifications")
@login_required()
def notifications():
    rows = query("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 50",
                 (g.user["id"],))
    unread = query_one("SELECT COUNT(*) AS n FROM notifications WHERE user_id=? AND is_read=0",
                       (g.user["id"],))["n"]
    return jsonify(notifications=rows, unread=unread)


@bp.post("/notifications/read")
@login_required()
def mark_read():
    get_db().execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (g.user["id"],))
    return jsonify(message="Marked as read.")
