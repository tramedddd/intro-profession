"""Generate a recommendation only when GigaChat credentials are configured."""

from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole


def recommend(products, key, scope, ca_bundle):
    product_lines = [
        f"- {row['product_name']} — {row['department_rus'] or row['department']}: "
        f"{row['order_count']} заказов"
        for row in products
    ]
    system = (
        "Ты помощник покупателя. Ответь по-русски в 3–5 предложениях. "
        "Обращайся на «вы». Начни с подтверждённых наблюдений по списку покупок "
        "и предложи 1–2 идеи. Отделяй идеи от истории и не выдумывай покупки "
        "или свойства клиента."
    )
    chat = Chat(
        messages=[
            Messages(role=MessagesRole.SYSTEM, content=system),
            Messages(role=MessagesRole.USER, content="Частые покупки:\n" + "\n".join(product_lines)),
        ],
        temperature=0.3,
        max_tokens=350,
    )
    with GigaChat(credentials=key, scope=scope, ca_bundle_file=ca_bundle, timeout=15) as client:
        return client.chat(chat).choices[0].message.content
