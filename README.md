# OrderDesk

[![Tests](https://github.com/ongwrk812-a11y/orderdesk/actions/workflows/tests.yml/badge.svg)](https://github.com/ongwrk812-a11y/orderdesk/actions/workflows/tests.yml)

A small REST API for managing products and orders, with stock that is checked and deducted inside a single database transaction. Built with Flask, SQLAlchemy and MySQL.

## Features

- Register and log in; JWT bearer tokens expire after one hour
- Product CRUD: anyone can read, only logged-in users can create, update or delete
- Placing an order checks stock, deducts it and records the order in one transaction. If any item is short, nothing changes
- Cancelling an order puts the stock back, and only once
- Orders keep the unit price from the moment they were placed
- Each user can only see and cancel their own orders

## Tech stack

Python, Flask, Flask-SQLAlchemy, MySQL (PyMySQL), PyJWT, pytest, GitHub Actions

## API

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| GET | `/health` | no | Liveness check |
| POST | `/auth/register` | no | `username`, `password` (min 8 chars) |
| POST | `/auth/login` | no | Returns `access_token` |
| GET | `/auth/me` | yes | Current user |
| GET | `/products`, `/products/<id>` | no | |
| POST | `/products` | yes | `name`, `sku`, `price_cents`, `stock` |
| PUT | `/products/<id>` | yes | Replaces all four fields |
| DELETE | `/products/<id>` | yes | 409 if the product is in an order |
| POST | `/orders` | yes | `{"items": [{"product_id": 1, "quantity": 2}]}` |
| GET | `/orders`, `/orders/<id>` | yes | Own orders only |
| PATCH | `/orders/<id>/status` | yes | Only `{"status": "cancelled"}` |

Errors: `400` invalid input, `401` missing or bad token, `404` not found, `409` conflict (duplicate SKU or username, not enough stock, already cancelled).

Money is stored as integer cents.

## Run locally

```bash
git clone https://github.com/ongwrk812-a11y/orderdesk.git
cd orderdesk
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows PowerShell
# source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
```

Create the database and a user in MySQL:

```sql
CREATE DATABASE orderdesk CHARACTER SET utf8mb4;
CREATE USER 'orderdesk_user'@'localhost' IDENTIFIED BY 'choose-a-password';
GRANT ALL PRIVILEGES ON orderdesk.* TO 'orderdesk_user'@'localhost';
```

Copy `.env.example` to `.env`, fill in `DATABASE_URL` and `SECRET_KEY`, then:

```bash
flask --app app run --debug
```

Tables are created on startup.

## Tests

Tests need a separate database whose name ends in `_test`; the suite wipes it and refuses to run otherwise.

```sql
CREATE DATABASE orderdesk_test CHARACTER SET utf8mb4;
GRANT ALL PRIVILEGES ON orderdesk_test.* TO 'orderdesk_user'@'localhost';
```

Set `TEST_DATABASE_URL` in `.env`, then run `python -m pytest -v`. The suite covers auth, validation, stock handling and a concurrent-ordering test: ten simultaneous orders for five items must give exactly five successes and five conflicts. The same test fails if the row lock is removed. CI runs everything against MySQL 8.4 on every push.

## Design notes

- **No overselling.** `POST /orders` locks the product rows with `SELECT ... FOR UPDATE`, in id order to avoid deadlocks, checks every item, then deducts.
- **Price history.** `order_items.unit_price_cents` stores the price at order time, so later price changes do not alter old orders.
- **Passwords** are hashed with Werkzeug (scrypt, random salt) and never returned by the API. Wrong password and unknown user give the same error.
- **Other users' orders** return 404, not 403, so order ids cannot be probed.

## Known limitations

- Any logged-in user can create, update or delete products; there are no roles
- No pagination on list endpoints
- Tables come from `db.create_all()`; there are no migrations
- Tokens expire after an hour with no refresh or revocation
- No rate limiting or login throttling
- Runs on the Flask development server and is not set up for production
- Orders only go from `placed` to `cancelled`

## License

MIT