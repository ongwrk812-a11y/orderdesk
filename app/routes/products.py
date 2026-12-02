from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError

from .. import db
from ..models import Product
from ..security import login_required

bp = Blueprint("products", __name__, url_prefix="/products")


def _is_int(value):
    # Python 里 bool 是 int 的子类，True 会被当成 1，所以要单独排除
    return isinstance(value, int) and not isinstance(value, bool)


def parse_product(data):
    """校验请求内容。成功返回 (字段字典, None)，失败返回 (None, 错误信息)。"""
    name = data.get("name")
    sku = data.get("sku")
    price_cents = data.get("price_cents")
    stock = data.get("stock")

    if not isinstance(name, str) or not name.strip():
        return None, "name is required"
    if len(name.strip()) > 120:
        return None, "name must be at most 120 characters"
    if not isinstance(sku, str) or not sku.strip():
        return None, "sku is required"
    if len(sku.strip()) > 40:
        return None, "sku must be at most 40 characters"
    if not _is_int(price_cents) or price_cents < 0:
        return None, "price_cents must be a non-negative integer"
    if not _is_int(stock) or stock < 0:
        return None, "stock must be a non-negative integer"

    return {
        "name": name.strip(),
        "sku": sku.strip(),
        "price_cents": price_cents,
        "stock": stock,
    }, None


@bp.get("")
def list_products():
    products = Product.query.order_by(Product.id).all()
    return jsonify([p.to_dict() for p in products])


@bp.post("")
@login_required
def create_product():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="request body must be a JSON object"), 400

    fields, error = parse_product(data)
    if error:
        return jsonify(error=error), 400

    product = Product(**fields)
    db.session.add(product)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="sku already exists"), 409
    return jsonify(product.to_dict()), 201

@bp.get("/<int:product_id>")
def get_product(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        return jsonify(error="product not found"), 404
    return jsonify(product.to_dict())


@bp.put("/<int:product_id>")
@login_required
def update_product(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        return jsonify(error="product not found"), 404

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="request body must be a JSON object"), 400

    fields, error = parse_product(data)
    if error:
        return jsonify(error=error), 400

    for key, value in fields.items():
        setattr(product, key, value)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="sku already exists"), 409
    return jsonify(product.to_dict())


@bp.delete("/<int:product_id>")
@login_required
def delete_product(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        return jsonify(error="product not found"), 404
    db.session.delete(product)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="product is referenced by existing orders"), 409
    return "", 204