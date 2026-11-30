"""Shared validation, authentication and date helpers."""
import math
import re
from datetime import date
from functools import wraps

from flask import current_app, g, request
from itsdangerous import BadSignature, URLSafeTimedSerializer

from .db import query_one

CATEGORIES = ["Dairy", "Vegetables", "Fruits", "Meat", "Bakery", "Grains", "Cooked Food", "Other"]
UNITS = ["units", "kg", "litres", "packets", "plates"]
EXPIRING_DAYS = 2


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message, self.status = message, status


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("Request body must be a JSON object.")
    return data


def text(data, key, label, required=True, max_len=200):
    value = data.get(key, "")
    if not isinstance(value, str):
        raise ApiError(f"{label} must be text.")
    value = value.strip()
    if required and not value:
        raise ApiError(f"{label} is required.")
    if len(value) > max_len:
        raise ApiError(f"{label} must be at most {max_len} characters.")
    return value


def phone(data, key="phone"):
    value = text(data, key, "Phone number", max_len=20)
    digits = re.sub(r"\D", "", value)
    if not re.fullmatch(r"\+?[0-9 ()-]+", value) or not 7 <= len(digits) <= 15:
        raise ApiError("Enter a valid phone number (7 to 15 digits).")
    return value


def quantity(data, key="quantity"):
    try:
        value = float(data.get(key))
    except (TypeError, ValueError):
        raise ApiError("Quantity must be a number.")
    if not math.isfinite(value) or not 0.01 <= value <= 100000:
        raise ApiError("Quantity must be between 0.01 and 100000.")
    return round(value, 2)


def expiry(data, key="expiry_date"):
    value = text(data, key, "Expiry date", max_len=10)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ApiError("Expiry date must be in YYYY-MM-DD format.")
    try:
        date.fromisoformat(value)
    except ValueError:
        raise ApiError("Expiry date is not a real date.")
    return value


def days_left(expiry_date):
    return (date.fromisoformat(expiry_date) - date.today()).days


def food_status(item):
    if item["quantity"] <= 0:
        return "finished"
    left = days_left(item["expiry_date"])
    if left < 0:
        return "expired"
    if left == 0:
        return "today"
    return "expiring" if left <= EXPIRING_DAYS else "fresh"


def make_token(user_id):
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="auth").dumps(user_id)


def login_required(*roles):
    """Require a valid token and, optionally, one of the given roles."""
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            header = request.headers.get("Authorization", "")
            signer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="auth")
            try:
                user_id = signer.loads(header.removeprefix("Bearer "),
                                       max_age=current_app.config["TOKEN_MAX_AGE"])
            except BadSignature:
                raise ApiError("Please log in again.", 401)
            user = query_one("SELECT * FROM users WHERE id = ?", (user_id,))
            if not user or not user["is_active"]:
                raise ApiError("This account is not available.", 401)
            if roles and user["role"] not in roles:
                raise ApiError("You do not have permission to do this.", 403)
            g.user = user
            return view(*args, **kwargs)
        return wrapper
    return decorator
