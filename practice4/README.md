# Практическая работа 4. MVP на Flask

## Запуск

Скачайте [базу Instacart](https://cloud.mail.ru/public/CSk2/HHGMfHsyj) и положите `instacart_db.sqlite` рядом с `app.py` или задайте путь через `INSTACART_DB`.

```bash
python -m pip install -r requirements.txt
python app.py
```

Откройте [приложение](http://127.0.0.1:8000) и введите ID клиента. В `rest_api_demo.ipynb` есть примеры запросов к локальному API. Для рекомендаций создайте `.env` по `.env.example` и укажите `GIGA_KEY`.

## Amvera

Загрузите содержимое `practice4` как корень проекта. Укажите `INSTACART_DB=/data/instacart_db.sqlite` и сохраните базу в постоянном хранилище. Добавьте ключ GigaChat в секреты проекта. Порт приложения — 8000, команда запуска указана в `amvera.yml`.
