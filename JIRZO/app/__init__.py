
from werkzeug.middleware.proxy_fix import ProxyFix
from authlib.integrations.flask_client import OAuth
from flask import Flask, has_request_context, request
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

from app.services.request_info import client_ip
from config import Config

# Created at module level so other files can import them.
db = SQLAlchemy()
oauth = OAuth()
migrate = Migrate()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)


    db.init_app(app)
    migrate.init_app(app, db)
    oauth.init_app(app)

    # Google login: only registered when the keys are in .env.
    # Without them, oauth.google does not exist and the Google routes will fail.
    if app.config.get("GOOGLE_CLIENT_ID") and app.config.get("GOOGLE_CLIENT_SECRET"):
        oauth.register(
            name="google",
            client_id=app.config["GOOGLE_CLIENT_ID"],
            client_secret=app.config["GOOGLE_CLIENT_SECRET"],
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile"},
        )

        
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)   
    
    # Import the models so db knows about every table.
    with app.app_context():
        from app import models  # noqa: F401

    # Import and register all route blueprints.
    from app.routes.auth.auth import auth_bp
    from app.routes.auth.google_auth import google_auth_bp
    from app.routes.auth.verify import verify_bp
    from app.routes.auth.login_form import login_form_bp
    from app.routes.auth.reg_form import reg_form_bp
    from app.routes.auth.set_pass import set_pass_bp
    from app.routes.user.profile import profile_bp
    from app.routes.user.settings import settings_bp
    from app.routes.user.avatar import avatar_bp
    from app.routes.user.notification import notification_bp
    from app.routes.user.dash import dash_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(google_auth_bp)
    app.register_blueprint(verify_bp)
    app.register_blueprint(login_form_bp)
    app.register_blueprint(reg_form_bp)
    app.register_blueprint(set_pass_bp)
    app.register_blueprint(dash_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(avatar_bp)
    app.register_blueprint(notification_bp)

    return app