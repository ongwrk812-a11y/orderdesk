import os

from dotenv import load_dotenv
from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy

load_dotenv()
db = SQLAlchemy()


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL"),
        SECRET_KEY=os.environ.get("SECRET_KEY"),
    )
    if config:
        app.config.update(config)
    if not app.config["SQLALCHEMY_DATABASE_URI"] or not app.config["SECRET_KEY"]:
        raise RuntimeError("DATABASE_URL and SECRET_KEY must be set (see .env.example)")
    db.init_app(app)

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    from . import models  # noqa: F401  让 SQLAlchemy 知道有哪些表
    from .routes.auth import bp as auth_bp
    from .routes.orders import bp as orders_bp
    from .routes.products import bp as products_bp

    app.register_blueprint(products_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(orders_bp)

    with app.app_context():
        db.create_all()

    return app