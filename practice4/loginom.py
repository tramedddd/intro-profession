"""Client for the two published Loginom REST methods."""

from urllib.parse import urlsplit

import requests


class LoginomError(Exception):
    pass


def call_method(base_url, method, user_id):
    parts = urlsplit(base_url)
    if parts.scheme not in {"https", "http"} or not parts.hostname or parts.query or parts.fragment:
        raise LoginomError("Некорректный адрес проекта Loginom")
    if parts.username or parts.password:
        raise LoginomError("Адрес Loginom не должен содержать учётные данные")
    try:
        response = requests.post(
            f"{base_url.rstrip('/')}/{method}",
            json={"Variables": {"user_id": user_id}},
            timeout=(5, 25),
        )
        response.raise_for_status()
        payload = response.json()
        rows = payload["DataSet"]["Rows"]
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ValueError("Invalid rows")
    except (requests.RequestException, KeyError, TypeError, ValueError) as error:
        raise LoginomError(f"Ошибка вызова Loginom: {method}") from error
    return rows


def user_exists(base_url, user_id):
    rows = call_method(base_url, "CheckUserId", user_id)
    if len(rows) != 1 or rows[0].get("user_exists") not in (0, 1, "0", "1"):
        raise LoginomError("CheckUserId вернул некорректный результат")
    return rows[0]["user_exists"] in (1, "1")


def user_history(base_url, user_id):
    rows = call_method(base_url, "GetUserHistory", user_id)
    fields = {"product_name", "aisle", "department", "department_rus", "order_count"}
    if len(rows) > 10 or not all(fields <= row.keys() for row in rows):
        raise LoginomError("GetUserHistory вернул некорректный результат")
    return rows
