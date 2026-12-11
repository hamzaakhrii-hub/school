"""Photo uploads from the admin panel (dish photos and website photos).

Images are re-encoded with Pillow: this resizes them for the web, strips EXIF/location
data and guarantees the stored file is a real image whatever was uploaded.
"""
import io
import os
import uuid
from pathlib import Path

from flask import Blueprint, current_app, request, send_from_directory
from PIL import Image, ImageOps, UnidentifiedImageError

from .. import db
from ..security import MANAGEMENT, ApiError, audit, auth_required

bp = Blueprint("uploads", __name__)

MAX_BYTES = 8 * 1024 * 1024
MAX_SIDE = 1600
SITE_SLOTS = ["hero", "story", "chef", "spices", "reserve"] + [f"gallery{i}" for i in range(6)]


def upload_dir():
    d = Path(current_app.config.get("UPLOAD_DIR") or Path(current_app.config["DATABASE_PATH"]).parent / "uploads")
    d.mkdir(parents=True, exist_ok=True)
    return d


def _save_image():
    f = request.files.get("photo")
    if not f or not f.filename:
        raise ApiError(422, "Please choose a photo", {"photo": "Choose an image file"})
    data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ApiError(422, "Photo is too large (max 8 MB)", {"photo": "Max 8 MB"})
    try:
        img = Image.open(io.BytesIO(data))
        img.verify()
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError):
        raise ApiError(422, "That file is not a supported image", {"photo": "Use a JPG, PNG or WebP photo"})
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    name = f"{uuid.uuid4().hex}.jpg"
    img.save(upload_dir() / name, "JPEG", quality=86, optimize=True, progressive=True)
    return f"/uploads/{name}"


def _remove_old(url):
    if url and url.startswith("/uploads/"):
        try:
            os.remove(upload_dir() / Path(url).name)
        except OSError:
            pass


@bp.get("/uploads/<path:name>")
def serve_upload(name):
    resp = send_from_directory(upload_dir(), Path(name).name, max_age=86400)
    return resp


@bp.post("/api/menu/<int:mid>/photo")
@auth_required(*MANAGEMENT)
def upload_dish_photo(mid):
    item = db.row("SELECT image_url FROM menu_items WHERE id = ? AND is_deleted = 0", (mid,))
    if not item:
        raise ApiError(404, "Menu item not found")
    url = _save_image()
    db.execute("UPDATE menu_items SET image_url = ?, updated_at = datetime('now','localtime') WHERE id = ?", (url, mid))
    audit("upload_photo", "menu_item", mid)
    db.commit()
    _remove_old(item["image_url"])
    return {"image_url": url}


@bp.post("/api/site-photos/<slot>")
@auth_required(*MANAGEMENT)
def upload_site_photo(slot):
    if slot not in SITE_SLOTS:
        raise ApiError(404, "Unknown photo slot")
    old = db.get_setting(f"photo_{slot}")
    url = _save_image()
    db.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
               (f"photo_{slot}", url))
    audit("upload_photo", "website", None, {"slot": slot})
    db.commit()
    _remove_old(old)
    return {"slot": slot, "url": url}


@bp.delete("/api/site-photos/<slot>")
@auth_required(*MANAGEMENT)
def reset_site_photo(slot):
    if slot not in SITE_SLOTS:
        raise ApiError(404, "Unknown photo slot")
    old = db.get_setting(f"photo_{slot}")
    db.execute("DELETE FROM settings WHERE key = ?", (f"photo_{slot}",))
    audit("reset_photo", "website", None, {"slot": slot})
    db.commit()
    _remove_old(old)
    return {"slot": slot, "message": "Default photo restored"}
