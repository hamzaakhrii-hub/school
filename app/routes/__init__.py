def register_blueprints(app):
    from .auth import bp as auth_bp
    from .users import bp as users_bp
    from .menu import bp as menu_bp
    from .inventory import bp as inventory_bp
    from .tables import bp as tables_bp
    from .reservations import bp as reservations_bp
    from .orders import bp as orders_bp
    from .reviews import bp as reviews_bp
    from .analytics import bp as analytics_bp
    from .ai import bp as ai_bp
    from .admin import bp as admin_bp

    for bp in (auth_bp, users_bp, menu_bp, inventory_bp, tables_bp, reservations_bp,
               orders_bp, reviews_bp, analytics_bp, ai_bp, admin_bp):
        app.register_blueprint(bp, url_prefix="/api")

    from .uploads import bp as uploads_bp  # serves /uploads/* and /api/... photo endpoints
    app.register_blueprint(uploads_bp)

    from .photos import bp as photos_bp  # serves /photos/* (self-hosted copies of free photos)
    app.register_blueprint(photos_bp)
