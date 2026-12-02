from flask import Blueprint, g, jsonify, request

from .. import db
from ..models import Order, OrderItem, Product
from ..security import login_required

bp = Blueprint("orders", __name__, url_prefix="/orders")

MAX_ITEMS = 50


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def parse_order(data):
    """成功返回 ([(product_id, quantity), ...], None)，失败返回 (None, 错误信息)。"""
    items = data.get("items")
    if not isinstance(items, list) or not items:
        return None, "items must be a non-empty list"
    if len(items) > MAX_ITEMS:
        return None, f"at most {MAX_ITEMS} items per order"

    parsed = []
    seen = set()
    for item in items:
        if not isinstance(item, dict):
            return None, "each item must be an object"
        product_id = item.get("product_id")
        quantity = item.get("quantity")
        if not _is_int(product_id) or product_id < 1:
            return None, "product_id must be a positive integer"
        if not _is_int(quantity) or quantity < 1:
            return None, "quantity must be a positive integer"
        if product_id in seen:
            return None, f"duplicate product_id {product_id}"
        seen.add(product_id)
        parsed.append((product_id, quantity))
    return parsed, None


@bp.post("")
@login_required
def create_order():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="request body must be a JSON object"), 400

    parsed, error = parse_order(data)
    if error:
        return jsonify(error=error), 400

    user_id = g.current_user.id
    product_ids = sorted(pid for pid, _ in parsed)

    try:
        # 锁住这些产品行直到事务结束，防止两个订单同时扣同一件库存。
        # 按 id 排序加锁，是为了避免两个订单以相反顺序加锁造成死锁。
        products = (
            db.session.execute(
                db.select(Product)
                .where(Product.id.in_(product_ids))
                .order_by(Product.id)
                .with_for_update()
            )
            .scalars()
            .all()
        )
        by_id = {p.id: p for p in products}

        # 先全部检查，再统一扣减
        for pid, quantity in parsed:
            product = by_id.get(pid)
            if product is None:
                db.session.rollback()
                return jsonify(error="product not found", product_id=pid), 404
            if product.stock < quantity:
                db.session.rollback()
                return (
                    jsonify(
                        error="insufficient stock",
                        product_id=pid,
                        available=product.stock,
                    ),
                    409,
                )

        order = Order(user_id=user_id, status="placed", total_cents=0)
        total = 0
        for pid, quantity in parsed:
            product = by_id[pid]
            product.stock -= quantity
            total += product.price_cents * quantity
            order.items.append(
                OrderItem(
                    product_id=pid,
                    quantity=quantity,
                    unit_price_cents=product.price_cents,
                )
            )
        order.total_cents = total
        db.session.add(order)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify(order.to_dict()), 201


@bp.get("")
@login_required
def list_orders():
    orders = (
        Order.query.filter_by(user_id=g.current_user.id)
        .order_by(Order.id.desc())
        .all()
    )
    return jsonify([o.to_dict() for o in orders])


@bp.get("/<int:order_id>")
@login_required
def get_order(order_id):
    order = Order.query.filter_by(id=order_id, user_id=g.current_user.id).first()
    if order is None:
        return jsonify(error="order not found"), 404
    return jsonify(order.to_dict())

@bp.patch("/<int:order_id>/status")
@login_required
def update_order_status(order_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or data.get("status") != "cancelled":
        return jsonify(error='status must be "cancelled"'), 400

    try:
        # 先锁订单行：两个取消请求同时到达时，第二个要等第一个提交完，
        # 才会看到状态已经变了，避免库存被加回两次。
        order = db.session.execute(
            db.select(Order)
            .where(Order.id == order_id, Order.user_id == g.current_user.id)
            .with_for_update()
        ).scalar_one_or_none()
        if order is None:
            db.session.rollback()
            return jsonify(error="order not found"), 404
        if order.status != "placed":
            db.session.rollback()
            return jsonify(error=f"order is already {order.status}"), 409

        product_ids = sorted(item.product_id for item in order.items)
        products = (
            db.session.execute(
                db.select(Product)
                .where(Product.id.in_(product_ids))
                .order_by(Product.id)
                .with_for_update()
            )
            .scalars()
            .all()
        )
        by_id = {p.id: p for p in products}
        for item in order.items:
            by_id[item.product_id].stock += item.quantity
        order.status = "cancelled"
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify(order.to_dict())