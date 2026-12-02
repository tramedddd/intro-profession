# Практическая работа 4. MVP на Flask

## Запуск

Скачайте [базу Instacart](https://cloud.mail.ru/public/CSk2/HHGMfHsyj) и положите `instacart_db.sqlite` рядом с `app.py` или задайте путь через `INSTACART_DB`.

```bash
python -m pip install -r requirements.txt
python app.py
```

Откройте [приложение](http://127.0.0.1:8000) и введите ID клиента. В `rest_api_demo.ipynb` есть примеры запросов к локальному API. Для рекомендаций создайте `.env` по `.env.example` и укажите `GIGA_KEY`.

## Amvera

Загрузите содержимое `practice4` как корень проекта. Для SQLite можно использовать компактную копию. Соберите её командой `python prepare_db.py instacart_db.sqlite instacart_compact.sqlite`, загрузите в постоянное хранилище и задайте `INSTACART_DB=/data/instacart_compact.sqlite`. Добавьте ключ GigaChat в секреты проекта. Порт приложения — 8000, команда запуска указана в `amvera.yml`.

## Loginom

Запросы для двух подмоделей находятся в `sql/`. На вход каждой подмодели передаётся целая переменная `user_id`, на выходе используется порт таблицы с именем `DataSet`. Укажите в `LOGINOM_URL` адрес опубликованного пакета до имени метода. Flask будет вызывать `CheckUserId` и `GetUserHistory` через этот адрес. Для локального запуска с SQLite оставьте `LOGINOM_URL` пустым. При настройке Loginom отдельная копия SQLite на Amvera не нужна.
