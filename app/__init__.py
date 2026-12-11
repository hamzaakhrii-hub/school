"""RestoLux — Smart Restaurant Management Platform (Flask application factory)."""
import logging
import gzip
import os as _os

# The container may report the host's many CPU cores; numerical libraries would then start
# dozens of threads on 2 real cores and slow every request (K-Means took minutes). Keep them at 1.
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "LOKY_MAX_CPU_COUNT"):
    _os.environ.setdefault(_v, "1")
import threading
import os
import time
from pathlib import Path

from flask import Flask, g, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from . import db
from .config import Config
from .security import ApiError

log = logging.getLogger("restolux")


def warm_models(app):
    """Train the forecast and recommendation models once in the background after start-up,
    so the first dashboard visit does not wait for them."""
    def run():
        try:
            with app.app_context():
                from .ml.forecast import inventory_plan
                from .ml.recommender import popular
                from .ml.segmentation import segment_customers
                inventory_plan()
                popular(5)
                segment_customers()
                log.info("ML models warmed")
        except Exception:
            log.exception("model warm-up failed")
    threading.Thread(target=run, name="warm-models", daemon=True).start()


def create_app(config_object=Config, **overrides):
    app = Flask(__name__, static_folder=None)
    app.config.from_object(config_object)
    app.config.update(overrides)
    if app.config["ENV"] == "production" and not app.testing:
        if not os.environ.get("SECRET_KEY") or len(os.environ["SECRET_KEY"]) < 32:
            raise RuntimeError("Set a SECRET_KEY environment variable of at least 32 characters in production.")
        if app.config["ADMIN_PASSWORD"] == "Admin@123":
            log.warning("ADMIN_PASSWORD is the public demo password. Change it after first sign-in.")
    # Store and report times in the restaurant's local time zone.
    os.environ["TZ"] = app.config["TIMEZONE"]
    time.tzset()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    Path(app.config["DATABASE_PATH"]).parent.mkdir(parents=True, exist_ok=True)
    with app.app_context():
        conn = db.connect(app.config["DATABASE_PATH"])
        db.init_schema(conn)
        from .seed import ensure_base_data
        ensure_base_data(conn, app.config)
        conn.close()

    app.teardown_appcontext(db.close_db)

    from .routes import register_blueprints
    register_blueprints(app)
    if app.config.get("PHOTO_PREWARM"):
        from .routes.photos import prewarm
        prewarm(app)
        warm_models(app)

    # ------------------------------------------------------------ errors
    @app.errorhandler(ApiError)
    def handle_api_error(err):
        db_conn = g.get("db")
        if db_conn is not None:
            db_conn.rollback()
        payload = {"error": {"code": err.code, "message": err.message}}
        if err.details:
            payload["error"]["details"] = err.details
        return jsonify(payload), err.status

    @app.errorhandler(HTTPException)
    def handle_http(err):
        return jsonify({"error": {"code": err.name.lower().replace(" ", "_"),
                                  "message": err.description}}), err.code

    @app.errorhandler(Exception)
    def handle_unexpected(err):
        log.exception("Unhandled error")
        return jsonify({"error": {"code": "server_error",
                                  "message": "Something went wrong on our side."}}), 500

    # ------------------------------------------------------------ security headers
    @app.after_request
    def security_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob: https:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'"
        )
        if app.config["ENV"] == "production":
            resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return resp

    # ------------------------------------------------------------ speed: caching + gzip
    COMPRESSIBLE = ("text/", "application/json", "application/javascript", "image/svg+xml")

    @app.before_request
    def _t0():
        g._t0 = time.perf_counter()

    @app.after_request
    def speed(resp):
        took = time.perf_counter() - g.get("_t0", time.perf_counter())
        if took > 1.5:
            log.warning("slow request %s %s took %.1fs", request.method, request.path, took)
        path = request.path
        if request.method == "GET" and resp.status_code == 200 and not path.startswith(("/api/", "/photos/", "/uploads/")):
            if path.startswith(("/js/", "/css/")):
                # short freshness, then serve from cache while checking for a new version in the background
                resp.headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=604800"
            elif path.startswith("/fonts/"):
                resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            elif path.startswith("/img/"):
                resp.headers["Cache-Control"] = "public, max-age=86400, stale-while-revalidate=604800"
            else:
                resp.headers["Cache-Control"] = "no-cache"
        if ("gzip" in request.headers.get("Accept-Encoding", "") and resp.status_code == 200
                and resp.mimetype and resp.mimetype.startswith(COMPRESSIBLE)
                and "Content-Encoding" not in resp.headers):
            resp.direct_passthrough = False
            data = resp.get_data()
            if len(data) > 1024:
                resp.set_data(gzip.compress(data, compresslevel=6))
                resp.headers["Content-Encoding"] = "gzip"
                resp.headers["Content-Length"] = str(len(resp.get_data()))
                resp.headers.add("Vary", "Accept-Encoding")
                if resp.headers.get("ETag"):  # a compressed body needs its own validator
                    resp.set_etag(resp.headers["ETag"].strip('"') + "-gz")
        return resp

    # ------------------------------------------------------------ health + frontend
    @app.get("/api/health")
    def health():
        db.scalar("SELECT 1")
        return {"status": "ok", "app": "RestoLux"}

    frontend = app.config["FRONTEND_DIR"]

    @app.get("/")
    def index():
        return send_from_directory(frontend, "index.html")

    @app.get("/<path:path>")
    def static_files(path):
        if path.startswith("api/"):
            raise ApiError(404, "Endpoint not found")
        if os.path.isfile(os.path.join(frontend, path)):
            return send_from_directory(frontend, path)
        return send_from_directory(frontend, "index.html")

    return app
