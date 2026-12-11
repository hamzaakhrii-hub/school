"""Authentication: register, login, profile, password change."""
from flask import Blueprint, g

from .. import db
from ..security import (EMAIL_RE, PHONE_RE, ApiError, audit, auth_required, body, hash_password,
                        issue_token, password_problems, throttle, validate, verify_password)

bp = Blueprint("auth", __name__)

PUBLIC_USER_FIELDS = "id, name, email, phone, role, is_active, created_at, last_login"


@bp.post("/auth/register")
def register():
    data = validate(body(), {
        "name": {"type": str, "required": True, "minlen": 2, "maxlen": 80},
        "email": {"type": str, "required": True, "maxlen": 120, "pattern": EMAIL_RE,
                  "pattern_msg": "Enter a valid email address"},
        "phone": {"type": str, "maxlen": 20, "pattern": PHONE_RE, "pattern_msg": "Enter a valid phone number"},
        "password": {"type": str, "required": True, "maxlen": 128},
    })
    problems = password_problems(data["password"])
    if problems:
        raise ApiError(422, "Please correct the highlighted fields",
                       {"password": "Password needs " + ", ".join(problems)})
    if db.scalar("SELECT 1 FROM users WHERE email = ?", (data["email"],)):
        raise ApiError(409, "An account with this email already exists", {"email": "Already registered"})
    # Self-registration always creates a customer; staff accounts are created by an admin.
    uid = db.execute(
        "INSERT INTO users (name, email, phone, password_hash, role) VALUES (?,?,?,?, 'customer')",
        (data["name"], data["email"].lower(), data.get("phone"), hash_password(data["password"])),
    )
    g.user = {"id": uid}
    audit("register", "user", uid)
    db.commit()
    user = db.row(f"SELECT {PUBLIC_USER_FIELDS} FROM users WHERE id = ?", (uid,))
    return {"token": issue_token(user), "user": user}, 201


@bp.post("/auth/login")
def login():
    data = validate(body(), {
        "email": {"type": str, "required": True, "maxlen": 120},
        "password": {"type": str, "required": True, "maxlen": 128},
    })
    throttle.check(data["email"])
    user = db.row("SELECT * FROM users WHERE email = ?", (data["email"],))
    if not user or not verify_password(user["password_hash"], data["password"]):
        throttle.fail(data["email"])
        raise ApiError(401, "Incorrect email or password")
    if not user["is_active"]:
        raise ApiError(403, "This account has been deactivated. Contact the administrator.")
    throttle.reset(data["email"])
    db.execute("UPDATE users SET last_login = datetime('now','localtime') WHERE id = ?", (user["id"],))
    g.user = user
    audit("login", "user", user["id"])
    db.commit()
    public = db.row(f"SELECT {PUBLIC_USER_FIELDS} FROM users WHERE id = ?", (user["id"],))
    return {"token": issue_token(public), "user": public}


@bp.get("/auth/me")
@auth_required()
def me():
    return {"user": db.row(f"SELECT {PUBLIC_USER_FIELDS} FROM users WHERE id = ?", (g.user["id"],))}


@bp.patch("/auth/me")
@auth_required()
def update_me():
    data = validate(body(), {
        "name": {"type": str, "minlen": 2, "maxlen": 80},
        "phone": {"type": str, "maxlen": 20, "pattern": PHONE_RE, "pattern_msg": "Enter a valid phone number"},
    }, partial=True)
    if not data:
        raise ApiError(400, "Nothing to update")
    sets = ", ".join(f"{k} = ?" for k in data)
    db.execute(f"UPDATE users SET {sets} WHERE id = ?", (*data.values(), g.user["id"]))
    audit("update_profile", "user", g.user["id"])
    db.commit()
    return me()


@bp.post("/auth/change-password")
@auth_required()
def change_password():
    data = validate(body(), {
        "current_password": {"type": str, "required": True, "maxlen": 128},
        "new_password": {"type": str, "required": True, "maxlen": 128},
    })
    user = db.row("SELECT password_hash FROM users WHERE id = ?", (g.user["id"],))
    if not verify_password(user["password_hash"], data["current_password"]):
        raise ApiError(422, "Please correct the highlighted fields",
                       {"current_password": "Current password is incorrect"})
    problems = password_problems(data["new_password"])
    if problems:
        raise ApiError(422, "Please correct the highlighted fields",
                       {"new_password": "Password needs " + ", ".join(problems)})
    db.execute("UPDATE users SET password_hash = ? WHERE id = ?",
               (hash_password(data["new_password"]), g.user["id"]))
    audit("change_password", "user", g.user["id"])
    db.commit()
    return {"message": "Password updated"}
