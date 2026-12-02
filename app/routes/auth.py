from flask import Blueprint, g, jsonify, request
from sqlalchemy.exc import IntegrityError

from .. import db
from ..models import User
from ..security import create_token, login_required

bp = Blueprint("auth", __name__, url_prefix="/auth")


def parse_credentials(data):
    username = data.get("username")
    password = data.get("password")

    if not isinstance(username, str) or not username.strip():
        return None, "username is required"
    username = username.strip()
    if not 3 <= len(username) <= 40:
        return None, "username must be 3 to 40 characters"
    if not isinstance(password, str) or len(password) < 8:
        return None, "password must be at least 8 characters"
    if len(password) > 128:
        return None, "password must be at most 128 characters"

    return {"username": username, "password": password}, None


@bp.post("/register")
def register():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="request body must be a JSON object"), 400

    creds, error = parse_credentials(data)
    if error:
        return jsonify(error=error), 400

    user = User(username=creds["username"])
    user.set_password(creds["password"])
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="username already exists"), 409
    return jsonify(user.to_dict()), 201

@bp.post("/login")
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="request body must be a JSON object"), 400

    username = data.get("username")
    password = data.get("password")
    if not isinstance(username, str) or not isinstance(password, str):
        return jsonify(error="username and password are required"), 400

    user = User.query.filter_by(username=username.strip()).first()
    if user is None or not user.check_password(password):
        return jsonify(error="invalid username or password"), 401

    return jsonify(access_token=create_token(user.id), token_type="Bearer")


@bp.get("/me")
@login_required
def me():
    return jsonify(g.current_user.to_dict())