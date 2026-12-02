"""Read-only queries for the supplied Instacart SQLite database."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3

INSTACART_COMPACT_ID = 0x494E5354

COMPACT_TOP_PRODUCTS = """
    SELECT p.product_name, p.aisle, p.department, p.department_rus, h.order_count
    FROM top_history AS h
    JOIN products AS p ON p.product_id = h.product_id
    WHERE h.user_id = ?
    ORDER BY h.rank
"""

TOP_PRODUCTS = """
    SELECT p.product_name, p.aisle, p.department, p.department_rus,
           COUNT(*) AS order_count
    FROM orders AS o
    JOIN orders_prior AS op ON op.order_id = o.order_id
    JOIN products AS p ON p.product_id = op.product_id
    WHERE o.user_id = ? AND o.eval_set = 'prior'
    GROUP BY p.product_id, p.product_name, p.aisle, p.department, p.department_rus
    ORDER BY order_count DESC, p.product_name, p.product_id
    LIMIT 10
"""


@contextmanager
def connection(path):
    uri = Path(path).expanduser().resolve().as_uri() + "?mode=ro"
    database = sqlite3.connect(uri, uri=True)
    database.row_factory = sqlite3.Row
    try:
        yield database
    finally:
        database.close()


def is_compact(database):
    return database.execute("PRAGMA application_id").fetchone()[0] == INSTACART_COMPACT_ID


def check_user(database, user_id):
    sql = "SELECT 1 FROM users WHERE user_id = ?" if is_compact(database) else (
        "SELECT 1 FROM orders WHERE user_id = ? LIMIT 1"
    )
    return database.execute(sql, (user_id,)).fetchone() is not None


def top_products(database, user_id):
    sql = COMPACT_TOP_PRODUCTS if is_compact(database) else TOP_PRODUCTS
    return [dict(row) for row in database.execute(sql, (user_id,))]
