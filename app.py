# ============================================================
#  HEXA GYM - Gym Management System
#  Flask (Python) + SQLite | Run:  python app.py
# ============================================================
from flask import Flask

import config
from database import init_db, close_db
from helpers import method_badge, gym_time, fmt_date
from routes.public import public_bp
from routes.admin import admin_bp
from routes.member import member_bp


def create_app():
    app = Flask(__name__)
    app.secret_key = config.SECRET_KEY

    # Create database + demo data automatically on first run
    init_db()
    app.teardown_appcontext(close_db)

    # Template filters (used inside HTML templates)
    app.add_template_filter(method_badge, "method_badge")
    app.add_template_filter(gym_time, "gym_time")
    app.add_template_filter(fmt_date, "fmt_date")

    # Make gym info available in every template ({{ GYM_NAME }} etc.)
    @app.context_processor
    def inject_config():
        return dict(
            GYM_NAME=config.GYM_NAME,
            GYM_TAGLINE=config.GYM_TAGLINE,
            GYM_ADDRESS=config.GYM_ADDRESS,
            GYM_PHONE=config.GYM_PHONE,
            GYM_EMAIL=config.GYM_EMAIL,
            ONLINE_METHODS=config.ONLINE_METHODS,
            ADMIN_METHODS=config.ADMIN_METHODS,
        )

    # Register all routes (Blueprints)
    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(member_bp)

    return app


app = create_app()

if __name__ == "__main__":
    print("=" * 60)
    print(f"  {config.GYM_NAME.upper()} - Gym Management System (Flask + SQLite)")
    print("=" * 60)
    print("  Public Website : http://127.0.0.1:5000")
    print("  Register       : http://127.0.0.1:5000/register")
    print("  Admin Panel    : http://127.0.0.1:5000/admin/login   (admin / admin123)")
    print("  Member Login   : http://127.0.0.1:5000/member/login  (0301-1111111 / member123)")
    print("  Database file  : gym.db (created automatically with demo data)")
    print("  Stop server    : Press CTRL + C")
    print("=" * 60)
    app.run(host="0.0.0.0", port=5000, debug=True)
