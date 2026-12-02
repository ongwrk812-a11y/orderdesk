import os
from dotenv import load_dotenv
from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy

load_dotenv()
db = SQLAlchemy()


def create_app():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
    app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
    db.init_app(app)

    from . import models  # noqa: F401  让 SQLAlchemy 知道有哪些表
    from .routes.products import bp as products_bp

    app.register_blueprint(products_bp)

    from .routes.auth import bp as auth_bp

    app.register_blueprint(auth_bp)

    from .routes.orders import bp as orders_bp

    app.register_blueprint(orders_bp)

    with app.app_context():
        db.create_all()

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    return app