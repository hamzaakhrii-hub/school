"""Self-hosted copies of the free-licence photos listed in app/images.py.

GET /photos/<width>/<file> returns the photo from a disk cache. On the first request the
server asks the Wikimedia Commons API for a thumbnail of that width, downloads it once,
re-encodes it as an optimised JPEG and keeps it on the data volume. Only files listed in
app/images.py can be fetched, so this is not an open proxy.
"""
import hashlib
import io
import json
import logging
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

from flask import Blueprint, abort, current_app, send_file

from ..images import WIDTHS, SITE_PHOTOS, all_photo_files

bp = Blueprint("photos", __name__)
log = logging.getLogger("restolux.photos")

API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "RestoLuxFYP/1.0 (student restaurant project; https://restolux-production.up.railway.app)"
RETRY_AFTER = 600          # seconds before a failed download is tried again
_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def cache_dir() -> Path:
    d = Path(current_app.config.get("PHOTO_CACHE_DIR") or Path(current_app.config["DATABASE_PATH"]).parent / "photocache")
    d.mkdir(parents=True, exist_ok=True)
    return d


def _paths(d: Path, filename: str, width: int):
    h = hashlib.sha1(filename.encode()).hexdigest()[:20]
    return d / f"{width}_{h}.jpg", d / f"{width}_{h}.fail"


def _http_get(url: str, timeout=25) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - fixed https hosts
        return r.read()


def default_fetch(filename: str, width: int) -> bytes:
    """Download a Commons thumbnail (raw bytes) for `filename` at `width` pixels."""
    q = urllib.parse.urlencode({"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "url",
                                "iiurlwidth": width, "titles": f"File:{filename}"})
    data = json.loads(_http_get(f"{API}?{q}"))
    page = next(iter(data["query"]["pages"].values()))
    if "missing" in page or not page.get("imageinfo"):
        raise FileNotFoundError(f"Not on Commons: {filename}")
    info = page["imageinfo"][0]
    url = info.get("thumburl") or info["url"]
    host = urllib.parse.urlparse(url).hostname or ""
    if not host.endswith("wikimedia.org"):
        raise ValueError(f"Unexpected image host {host}")
    return _http_get(url, timeout=40)


def _encode(raw: bytes, width: int) -> bytes:
    from PIL import Image, ImageOps
    im = Image.open(io.BytesIO(raw))
    im = ImageOps.exif_transpose(im).convert("RGB")
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "JPEG", quality=84, optimize=True, progressive=True)
    return out.getvalue()


def ensure_photo(app, filename: str, width: int) -> Path | None:
    """Return the cached file path, downloading it first if needed. None if unavailable."""
    with app.app_context():
        d = cache_dir()
    path, fail = _paths(d, filename, width)
    if path.exists():
        return path
    if fail.exists() and time.time() - fail.stat().st_mtime < RETRY_AFTER:
        return None
    with _locks_guard:
        lock = _locks.setdefault(str(path), threading.Lock())
    with lock:
        if path.exists():
            return path
        fetch = app.config.get("PHOTO_FETCHER") or default_fetch
        try:
            data = _encode(fetch(filename, width), width)
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(path)
            fail.unlink(missing_ok=True)
            log.info("photo cached %s @%s (%d KB)", filename, width, len(data) // 1024)
            return path
        except Exception as exc:  # network or decode problem: remember it, show a fallback
            fail.write_text(str(exc)[:500])
            log.warning("photo FAILED %s @%s: %s", filename, width, exc)
            return None


@bp.get("/photos/<int:width>/<path:name>")
def photo(width, name):
    filename = urllib.parse.unquote(name).replace("_", " ")
    allowed = {f.replace("_", " "): f for f in all_photo_files()}
    if width not in WIDTHS or filename not in allowed:
        abort(404)
    path = ensure_photo(current_app._get_current_object(), allowed[filename], width)
    if not path:
        abort(404)
    resp = send_file(path, mimetype="image/jpeg", max_age=60 * 60 * 24 * 30, conditional=True)
    resp.headers["Cache-Control"] = "public, max-age=2592000, immutable"
    return resp


def prewarm(app):
    """Download every photo the site shows, in the background, right after start-up."""
    def run():
        time.sleep(3)
        files = sorted(all_photo_files())
        # smallest first, so phones get their pictures soonest after a fresh deploy
        jobs = [(f, w) for w in (500, 960, 1280) for f in files] + [(SITE_PHOTOS["hero"], 1920)]
        ok = sum(1 for f, w in jobs if ensure_photo(app, f, w))
        log.info("photo prewarm finished: %d/%d available", ok, len(jobs))
    threading.Thread(target=run, name="photo-prewarm", daemon=True).start()
