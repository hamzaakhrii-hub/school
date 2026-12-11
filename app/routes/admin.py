"""Restaurant settings and audit trail."""
from flask import current_app, Blueprint, request

from .. import db
from ..security import MANAGEMENT, ApiError, audit, auth_required, body, page_args, validate

bp = Blueprint("admin", __name__)

SETTINGS_SCHEMA = {
    "restaurant_name": {"type": str, "minlen": 2, "maxlen": 80},
    "address": {"type": str, "maxlen": 200},
    "phone": {"type": str, "maxlen": 30},
    "ntn": {"type": str, "maxlen": 30},
    "currency": {"type": str, "choices": ["PKR", "USD", "AED", "GBP", "EUR"]},
    "tax_rate": {"type": float, "min": 0, "max": 0.5},
    "open_hour": {"type": int, "min": 0, "max": 23},
    "close_hour": {"type": int, "min": 1, "max": 24},
}


@bp.get("/site")
def site():
    """Public website content: settings, hero/story photos and photo credits."""
    from ..images import GALLERY, SITE_PHOTOS, credits, photo_url
    settings = get_settings()
    photos = {k: settings.get(f"photo_{k}") or photo_url(v, 1920 if k == "hero" else 1280) for k, v in SITE_PHOTOS.items()}
    gallery = [{"slot": f"gallery{i}", "src": settings.get(f"photo_gallery{i}") or photo_url(f, 1280), "title": t, "text": d,
                "custom": bool(settings.get(f"photo_gallery{i}"))} for i, (f, t, d) in enumerate(GALLERY)]
    return {"settings": {k: v for k, v in settings.items() if not k.startswith("photo_")},
            "photos": photos,
            "custom_photos": {k: bool(settings.get(f"photo_{k}")) for k in SITE_PHOTOS},
            "credits": credits(),
            "gallery": gallery,
            "demo_accounts": bool(current_app.config.get("DEMO_ACCOUNTS", True)),
            "stats": {"dishes": db.scalar("SELECT COUNT(*) FROM menu_items WHERE is_deleted = 0 AND is_available = 1"),
                      "tables": db.scalar("SELECT COUNT(*) FROM dining_tables")}}


@bp.get("/settings")
def get_settings():
    return {r["key"]: r["value"] for r in db.rows("SELECT key, value FROM settings")}


@bp.patch("/settings")
@auth_required("admin")
def update_settings():
    data = validate(body(), SETTINGS_SCHEMA, partial=True)
    if not data:
        raise ApiError(400, "Nothing to update")
    open_h = data.get("open_hour", int(db.get_setting("open_hour", "12")))
    close_h = data.get("close_hour", int(db.get_setting("close_hour", "23")))
    if open_h >= close_h:
        raise ApiError(422, "Please correct the highlighted fields", {"close_hour": "Must be after opening hour"})
    for k, v in data.items():
        db.execute("INSERT INTO settings (key, value) VALUES (?, ?) "
                   "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (k, str(v)))
    audit("update", "settings", None, data)
    db.commit()
    return get_settings()


@bp.get("/audit-logs")
@auth_required(*MANAGEMENT)
def audit_logs():
    page, per_page = page_args(30)
    sql = """SELECT a.*, u.name AS user_name, u.role AS user_role FROM audit_logs a
             LEFT JOIN users u ON u.id = a.user_id WHERE 1=1"""
    args = []
    if entity := request.args.get("entity", "").strip():
        sql += " AND a.entity = ?"
        args.append(entity)
    sql += " ORDER BY a.created_at DESC, a.id DESC"
    items, total = db.paginate(sql, args, page, per_page)
    return {"items": items, "total": total, "page": page, "per_page": per_page}
