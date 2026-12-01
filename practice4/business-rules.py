"""Loginom history and text for the GigaChat recommendation."""

import os

from dotenv import load_dotenv

from loginom import user_history
from recommendations import recommend

load_dotenv()


def get_user_history(user_id: int, *, base_url=None):
    return user_history(base_url or os.environ["LOGINOM_URL"], user_id)


def build_products_text(rows):
    return "\n".join(
        f"- {row['product_name']} — {row['department_rus'] or row['department']}: "
        f"{row['order_count']} заказов"
        for row in rows
    )


def ask_gigachat(user_id: int, products_text: str, *, key=None, scope=None, ca_bundle=None):
    return recommend(
        products_text,
        key or os.environ["GIGA_KEY"],
        scope or os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS"),
        ca_bundle or os.getenv("GIGACHAT_CA_BUNDLE") or None,
    )
