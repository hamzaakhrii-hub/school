"""Authentication, authorization, validation, rate limiting and audit helpers."""
import json
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import current_app, g, request
from werkzeug.security import check_password_hash, generate_password_hash

from . import db

ROLES = ("admin", "manager", "waiter", "chef", "customer")
STAFF = ("admin", "manager", "waiter", "chef")
MANAGEMENT = ("admin", "manager")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^[0-9+\-\s]{7,20}$")


class ApiError(Exception):
    def __init__(self, status, message, details=None, code=None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.details = details
        self.code = code or {400: "bad_request", 401: "unauthorized", 403: "forbidden",
                             404: "not_found", 409: "conflict", 422: "validation_error",
                             429: "too_many_requests"}.get(status, "error")


# ---------------------------------------------------------------- passwords
def hash_password(password):
    return generate_password_hash(password, method="pbkdf2:sha256:600000", salt_length=16)


def verify_password(hash_, password):
    return check_password_hash(hash_, password)


def password_problems(password):
    problems = []
    if len(password) < 8:
        problems.append("at least 8 characters")
    if not re.search(r"[A-Za-z]", password):
        problems.append("a letter")
    if not re.search(r"\d", password):
        problems.append("a number")
    return problems


# ---------------------------------------------------------------- tokens
def issue_token(user):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user["id"]),
        "role": user["role"],
        "iat": now,
        "exp": now + timedelta(minutes=current_app.config["JWT_EXPIRES_MINUTES"]),
    }
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


def _current_user():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise ApiError(401, "Authentication required")
    token = header[7:].strip()
    try:
        payload = jwt.decode(token, current_app.config["SECRET_KEY"], algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise ApiError(401, "Session expired, please sign in again")
    except jwt.InvalidTokenError:
        raise ApiError(401, "Invalid authentication token")
    user = db.row("SELECT id, name, email, phone, role, is_active FROM users WHERE id = ?",
                  (int(payload["sub"]),))
    # Role and active flag come from the database, so changes apply immediately.
    if not user or not user["is_active"]:
        raise ApiError(401, "Account is not active")
    return user


def auth_required(*roles):
    """Require a valid token; optionally restrict to the given roles."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            g.user = _current_user()
            if roles and g.user["role"] not in roles:
                raise ApiError(403, "You do not have permission to perform this action")
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def optional_user():
    try:
        return _current_user()
    except ApiError:
        return None


# ---------------------------------------------------------------- rate limiting
class LoginThrottle:
    """In-memory sliding window of failed logins keyed by email+IP."""

    def __init__(self):
        self._lock = threading.Lock()
        self._fails = {}

    def _key(self, email):
        return f"{email.lower()}|{request.remote_addr}"

    def check(self, email):
        window = current_app.config["LOGIN_WINDOW_SECONDS"]
        limit = current_app.config["LOGIN_MAX_ATTEMPTS"]
        now = time.time()
        with self._lock:
            hits = [t for t in self._fails.get(self._key(email), []) if now - t < window]
            self._fails[self._key(email)] = hits
            if len(hits) >= limit:
                retry = int(window - (now - hits[0])) + 1
                raise ApiError(429, f"Too many failed attempts. Try again in {retry // 60 + 1} minutes.")

    def fail(self, email):
        with self._lock:
            self._fails.setdefault(self._key(email), []).append(time.time())

    def reset(self, email):
        with self._lock:
            self._fails.pop(self._key(email), None)


throttle = LoginThrottle()


# ---------------------------------------------------------------- validation
def validate(data, schema, partial=False):
    """Validate a JSON body against a simple schema.

    schema = {field: {"type": str|int|float|bool, "required": bool, "min": n, "max": n,
                      "maxlen": n, "choices": [...], "pattern": re, "nullable": bool}}
    Returns a cleaned dict containing only known fields.
    """
    if not isinstance(data, dict):
        raise ApiError(400, "Request body must be a JSON object")
    errors, clean = {}, {}
    for field, rules in schema.items():
        present = field in data and data[field] is not None and data[field] != ""
        if not present:
            if field in data and rules.get("nullable"):
                clean[field] = None
            elif rules.get("required") and not partial:
                errors[field] = "This field is required"
            elif "default" in rules and not partial:
                clean[field] = rules["default"]
            continue
        value, typ = data[field], rules.get("type", str)
        try:
            if typ is bool:
                if isinstance(value, bool):
                    pass
                elif str(value).lower() in {"1", "true", "yes", "on"}:
                    value = True
                elif str(value).lower() in {"0", "false", "no", "off"}:
                    value = False
                else:
                    raise ValueError
            elif typ is int:
                if isinstance(value, bool) or (isinstance(value, float) and not value.is_integer()):
                    raise ValueError
                value = int(value)
            elif typ is float:
                if isinstance(value, bool):
                    raise ValueError
                value = float(value)
                if value != value or value in (float("inf"), float("-inf")):
                    raise ValueError
            elif typ is str:
                if not isinstance(value, str):
                    raise ValueError
                value = value.strip()
            elif typ is list:
                if not isinstance(value, list):
                    raise ValueError
        except (ValueError, TypeError):
            errors[field] = f"Must be a valid {typ.__name__}"
            continue
        if typ in (int, float):
            if "min" in rules and value < rules["min"]:
                errors[field] = f"Must be at least {rules['min']}"
                continue
            if "max" in rules and value > rules["max"]:
                errors[field] = f"Must be at most {rules['max']}"
                continue
        if typ is str:
            if rules.get("required") and not value:
                errors[field] = "This field is required"
                continue
            if "maxlen" in rules and len(value) > rules["maxlen"]:
                errors[field] = f"Must be at most {rules['maxlen']} characters"
                continue
            if "minlen" in rules and len(value) < rules["minlen"]:
                errors[field] = f"Must be at least {rules['minlen']} characters"
                continue
            if "pattern" in rules and not rules["pattern"].match(value):
                errors[field] = rules.get("pattern_msg", "Invalid format")
                continue
        if "choices" in rules and value not in rules["choices"]:
            errors[field] = f"Must be one of: {', '.join(map(str, rules['choices']))}"
            continue
        clean[field] = value
    if errors:
        raise ApiError(422, "Please correct the highlighted fields", errors)
    return clean


def body():
    data = request.get_json(silent=True)
    if data is None:
        raise ApiError(400, "Request body must be valid JSON")
    return data


def page_args(default_per_page=20, max_per_page=200):
    try:
        page = max(1, int(request.args.get("page", 1)))
        per_page = min(max_per_page, max(1, int(request.args.get("per_page", default_per_page))))
    except ValueError:
        raise ApiError(400, "page and per_page must be integers")
    return page, per_page


def parse_iso(value, field):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
    except (ValueError, AttributeError):
        raise ApiError(422, "Please correct the highlighted fields", {field: "Must be a valid date/time"})


# ---------------------------------------------------------------- audit
def audit(action, entity, entity_id=None, details=None):
    user = getattr(g, "user", None)
    db.execute(
        "INSERT INTO audit_logs (user_id, action, entity, entity_id, details, ip) VALUES (?,?,?,?,?,?)",
        (user["id"] if user else None, action, entity, entity_id,
         json.dumps(details, default=str) if details else None, request.remote_addr),
    )
