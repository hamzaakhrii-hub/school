"""User management (admin only)."""
from flask import Blueprint, g, request

from .. import db
from ..security import (EMAIL_RE, PHONE_RE, ROLES, ApiError, audit, auth_required, body,
                        hash_password, page_args, password_problems, validate)
from .auth import PUBLIC_USER_FIELDS

bp = Blueprint("users", __name__)


@bp.get("/users")
@auth_required("admin", "manager")
def list_users():
    page, per_page = page_args()
    sql, args = f"SELECT {PUBLIC_USER_FIELDS} FROM users WHERE 1=1", []
    if request.args.get("role") in ROLES:
        sql += " AND role = ?"
        args.append(request.args["role"])
    if q := request.args.get("q", "").strip():
        sql += " AND (name LIKE ? OR email LIKE ?)"
        args += [f"%{q}%", f"%{q}%"]
    sql += " ORDER BY created_at DESC, id DESC"
    items, total = db.paginate(sql, args, page, per_page)
    return {"items": items, "total": total, "page": page, "per_page": per_page}


@bp.post("/users")
@auth_required("admin")
def create_user():
    data = validate(body(), {
        "name": {"type": str, "required": True, "minlen": 2, "maxlen": 80},
        "email": {"type": str, "required": True, "maxlen": 120, "pattern": EMAIL_RE,
                  "pattern_msg": "Enter a valid email address"},
        "phone": {"type": str, "maxlen": 20, "pattern": PHONE_RE, "pattern_msg": "Enter a valid phone number"},
        "role": {"type": str, "required": True, "choices": ROLES},
        "password": {"type": str, "required": True, "maxlen": 128},
    })
    if problems := password_problems(data["password"]):
        raise ApiError(422, "Please correct the highlighted fields",
                       {"password": "Password needs " + ", ".join(problems)})
    if db.scalar("SELECT 1 FROM users WHERE email = ?", (data["email"],)):
        raise ApiError(409, "An account with this email already exists", {"email": "Already registered"})
    uid = db.execute(
        "INSERT INTO users (name, email, phone, role, password_hash) VALUES (?,?,?,?,?)",
        (data["name"], data["email"].lower(), data.get("phone"), data["role"], hash_password(data["password"])),
    )
    audit("create", "user", uid, {"role": data["role"]})
    db.commit()
    return db.row(f"SELECT {PUBLIC_USER_FIELDS} FROM users WHERE id = ?", (uid,)), 201


@bp.patch("/users/<int:uid>")
@auth_required("admin")
def update_user(uid):
    target = db.row("SELECT * FROM users WHERE id = ?", (uid,))
    if not target:
        raise ApiError(404, "User not found")
    data = validate(body(), {
        "name": {"type": str, "minlen": 2, "maxlen": 80},
        "phone": {"type": str, "maxlen": 20, "pattern": PHONE_RE, "pattern_msg": "Enter a valid phone number"},
        "role": {"type": str, "choices": ROLES},
        "is_active": {"type": bool},
        "password": {"type": str, "maxlen": 128},
    }, partial=True)
    if uid == g.user["id"] and (data.get("role", "admin") != "admin" or data.get("is_active") is False):
        raise ApiError(409, "You cannot remove your own admin access")
    if "password" in data:
        if problems := password_problems(data["password"]):
            raise ApiError(422, "Please correct the highlighted fields",
                           {"password": "Password needs " + ", ".join(problems)})
        data["password_hash"] = hash_password(data.pop("password"))
    if "is_active" in data:
        data["is_active"] = int(data["is_active"])
    if not data:
        raise ApiError(400, "Nothing to update")
    sets = ", ".join(f"{k} = ?" for k in data)
    db.execute(f"UPDATE users SET {sets} WHERE id = ?", (*data.values(), uid))
    audit("update", "user", uid, {k: v for k, v in data.items() if k != "password_hash"})
    db.commit()
    return db.row(f"SELECT {PUBLIC_USER_FIELDS} FROM users WHERE id = ?", (uid,))


@bp.delete("/users/<int:uid>")
@auth_required("admin")
def delete_user(uid):
    if uid == g.user["id"]:
        raise ApiError(409, "You cannot delete your own account")
    if not db.scalar("SELECT 1 FROM users WHERE id = ?", (uid,)):
        raise ApiError(404, "User not found")
    # Users with history are deactivated rather than deleted to keep records intact.
    has_history = db.scalar(
        "SELECT EXISTS(SELECT 1 FROM orders WHERE customer_id = ? OR waiter_id = ?)", (uid, uid))
    if has_history:
        db.execute("UPDATE users SET is_active = 0 WHERE id = ?", (uid,))
        audit("deactivate", "user", uid)
        db.commit()
        return {"message": "User has order history, so the account was deactivated instead of deleted"}
    db.execute("DELETE FROM users WHERE id = ?", (uid,))
    audit("delete", "user", uid)
    db.commit()
    return {"message": "User deleted"}
