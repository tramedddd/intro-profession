import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from storage import INSTACART_COMPACT_ID

TOP_HISTORY = """
SELECT p.product_id, COUNT(*) AS order_count
FROM orders AS o
JOIN orders_prior AS op ON op.order_id = o.order_id
JOIN products AS p ON p.product_id = op.product_id
WHERE o.user_id = ? AND o.eval_set = 'prior'
GROUP BY p.product_id
ORDER BY order_count DESC, p.product_name, p.product_id
LIMIT 10
"""


def build(source, target):
    if source.resolve() == target.resolve():
        raise ValueError("Для компактной копии укажите другое имя файла")
    with TemporaryDirectory(dir=target.parent) as folder:
        temporary = Path(folder) / "instacart.sqlite"
        with (
            closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as input_db,
            closing(sqlite3.connect(temporary)) as output_db,
        ):
            input_db.execute("PRAGMA cache_size=-160000")
            output_db.execute(f"PRAGMA application_id={INSTACART_COMPACT_ID}")
            output_db.executescript("""
            CREATE TABLE users(user_id INTEGER PRIMARY KEY);
            CREATE TABLE products(product_id INTEGER PRIMARY KEY, product_name TEXT,
                                  aisle TEXT, department TEXT, department_rus TEXT);
            CREATE TABLE top_history(user_id INTEGER, rank INTEGER, product_id INTEGER, order_count INTEGER,
                                     PRIMARY KEY (user_id, rank)) WITHOUT ROWID;
            """)
            output_db.executemany("INSERT INTO products VALUES (?,?,?,?,?)", input_db.execute(
                "SELECT product_id, product_name, aisle, department, department_rus FROM products",
            ))
            with output_db:
                users = input_db.execute("SELECT DISTINCT user_id FROM orders WHERE user_id IS NOT NULL")
                for i, (user_id,) in enumerate(users, 1):
                    output_db.execute("INSERT INTO users VALUES (?)", (user_id,))
                    output_db.executemany("INSERT INTO top_history VALUES (?,?,?,?)", (
                        (user_id, rank, product, count)
                        for rank, (product, count) in enumerate(input_db.execute(TOP_HISTORY, (user_id,)), 1)
                    ))
                    if i % 50000 == 0:
                        print(i, "пользователей", flush=True)
            if output_db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise sqlite3.DatabaseError("Проверка компактной базы завершилась ошибкой")
        temporary.replace(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Собрать компактную SQLite для Flask")
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    build(args.source.resolve(), args.target.resolve())
