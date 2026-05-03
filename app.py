"""
app.py — Application factory and entry point for the Qatar Foundation Admin Portal.

Run with:
    python app.py

Or with Flask CLI:
    flask --app app run --debug
"""

import logging
from flask import Flask
from flask_login import LoginManager
from flask_cors import CORS

from config import Config
from models import db, Admin
from routes import bp


def create_app(config_class=Config) -> Flask:
    """Create and configure the Flask application."""

    app = Flask(__name__, static_folder='sky', static_url_path='')

    # Load configuration
    app.config.from_object(config_class)

    # ------------------------------------------------------------------ #
    # Extensions                                                          #
    # ------------------------------------------------------------------ #

    # SQLAlchemy
    db.init_app(app)

    # CORS – allow the frontend (served from the same origin in production)
    # If you run the frontend separately during development, adjust origins.
    CORS(app, supports_credentials=True)

    # Flask-Login
    login_manager = LoginManager()
    login_manager.init_app(app)
    # Return JSON 401 instead of redirecting to a login page for API calls
    login_manager.login_view = None

    @login_manager.user_loader
    def load_user(user_id: str) -> Admin | None:
        """Reload the admin object from the database using the stored ID."""
        return Admin.query.get(int(user_id))

    @login_manager.unauthorized_handler
    def unauthorized():
        from flask import jsonify
        return jsonify({'status': 'error', 'message': 'Authentication required. Please log in.'}), 401

    # ------------------------------------------------------------------ #
    # Blueprints                                                           #
    # ------------------------------------------------------------------ #

    app.register_blueprint(bp)

    # ------------------------------------------------------------------ #
    # Database initialisation                                              #
    # ------------------------------------------------------------------ #

    with app.app_context():
        db.create_all()
        logging.info('Database tables created / verified.')

    return app


# ------------------------------------------------------------------ #
# Logging setup                                                        #
# ------------------------------------------------------------------ #

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
)


# ------------------------------------------------------------------ #
# Entry point                                                          #
# ------------------------------------------------------------------ #

if __name__ == '__main__':
    application = create_app()
    application.run(debug=True, host='0.0.0.0', port=5000)
