"""Instacart purchase history and GigaChat recommendations."""

from importlib import import_module
import os
from pathlib import Path
import sqlite3

from dotenv import load_dotenv
from flask import Flask, current_app, jsonify, render_template, request

from loginom import LoginomError, user_exists
from storage import check_user, connection, top_products

ROOT = Path(__file__).resolve().parent
CERTIFICATE = ROOT.parent / "certs" / "russian_trusted_root_ca_pem.crt"
load_dotenv(ROOT / ".env")
load_dotenv(ROOT.parent / ".env")
business_rules = import_module("business-rules")


def create_app(config=None):
    template_dir = ROOT / "templates"
    app = Flask(__name__, template_folder=str(template_dir if template_dir.is_dir() else ROOT))
    app.config.from_mapping(
        LOGINOM_URL=os.getenv("LOGINOM_URL", "").strip(),
        INSTACART_DB=os.getenv("INSTACART_DB", str(ROOT / "instacart_db.sqlite")),
        GIGA_KEY=os.getenv("GIGA_KEY"),
        GIGA_SCOPE=os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS"),
        GIGA_CA_BUNDLE=os.getenv("GIGACHAT_CA_BUNDLE") or (str(CERTIFICATE) if CERTIFICATE.is_file() else None),
    )
    if config:
        app.config.update(config)

    def history(user_id):
        loginom_url = app.config["LOGINOM_URL"]
        if loginom_url:
            if user_exists(loginom_url, user_id):
                return business_rules.get_user_history(user_id, base_url=loginom_url)
            return None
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

    @app.errorhandler(LoginomError)
    def loginom_error(exc):
        app.logger.warning("%s", exc)
        message = "Веб-сервис Loginom недоступен."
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
                recommendation = business_rules.ask_gigachat(
                    user_id, business_rules.build_products_text(products),
                    key=app.config["GIGA_KEY"], scope=app.config["GIGA_SCOPE"],
                    ca_bundle=app.config["GIGA_CA_BUNDLE"],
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
        loginom_url = app.config["LOGINOM_URL"]
        if loginom_url:
            exists = user_exists(loginom_url, user_id)
        else:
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
