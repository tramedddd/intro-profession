"""Instacart purchase history and GigaChat recommendations."""

import os
from pathlib import Path
import sqlite3

from dotenv import load_dotenv
from flask import Flask, current_app, jsonify, render_template, request

from recommendations import recommend
from storage import check_user, connection, top_products

ROOT = Path(__file__).resolve().parent
CERTIFICATE = ROOT.parent / "certs" / "russian_trusted_root_ca_pem.crt"
load_dotenv(ROOT / ".env")
load_dotenv(ROOT.parent / ".env")


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        INSTACART_DB=os.getenv("INSTACART_DB", str(ROOT / "instacart_db.sqlite")),
        GIGA_KEY=os.getenv("GIGA_KEY"),
        GIGA_SCOPE=os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS"),
        GIGA_CA_BUNDLE=os.getenv("GIGACHAT_CA_BUNDLE") or (str(CERTIFICATE) if CERTIFICATE.is_file() else None),
    )
    if config:
        app.config.update(config)

    def history(user_id):
        with connection(app.config["INSTACART_DB"]) as database:
            if check_user(database, user_id):
                return top_products(database, user_id)
        return None

    @app.errorhandler(sqlite3.Error)
    def database_error(exc):
        app.logger.error("Instacart SQLite unavailable: %s", exc)
        message = "База Instacart недоступна. Проверьте настройку INSTACART_DB."
        if request.path.startswith("/api/"):
            return jsonify(error=message), 503
        return render_template("index.html", error=message, user_id=request.form.get("user_id", "")), 503

    @app.get("/")
    def index():
        return render_template("index.html", user_id="")

    @app.post("/history")
    def history_page():
        raw_id = request.form.get("user_id", "").strip()
        if not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 10 or int(raw_id) == 0:
            return render_template("index.html", user_id=raw_id,
                                   error="Введите положительный целый ID клиента."), 400
        user_id = int(raw_id)
        products = history(user_id)
        if products is None:
            return render_template("index.html", user_id=raw_id, error="Такого клиента нет."), 404

        recommendation = None
        status = None
        if not products:
            status = "У клиента нет покупок в исторической выборке."
        elif not app.config["GIGA_KEY"]:
            status = "История загружена. Для рекомендаций нужен ключ GigaChat."
        else:
            try:
                recommendation = recommend(
                    products, app.config["GIGA_KEY"], app.config["GIGA_SCOPE"],
                    app.config["GIGA_CA_BUNDLE"],
                )
            except Exception:
                current_app.logger.warning("GigaChat request failed")
                status = "История загружена. GigaChat сейчас недоступен."
        return render_template("index.html", user_id=raw_id, products=products,
                               recommendation=recommendation, status=status)

    @app.get("/api/users/<int:user_id>")
    def api_check_user(user_id):
        if not 0 < user_id <= 9_999_999_999:
            return jsonify(error="Некорректный ID клиента."), 400
        with connection(app.config["INSTACART_DB"]) as database:
            exists = check_user(database, user_id)
        return jsonify(user_id=user_id, exists=exists)

    @app.get("/api/users/<int:user_id>/history")
    def api_history(user_id):
        if not 0 < user_id <= 9_999_999_999:
            return jsonify(error="Некорректный ID клиента."), 400
        products = history(user_id)
        if products is None:
            return jsonify(error="Такого клиента нет."), 404
        return jsonify(user_id=user_id, products=products)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(port=int(os.getenv("PORT", "8000")))
