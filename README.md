# Библиотека: контейнеризация (Docker + PostgreSQL)

Веб-приложение на Django для учёта книг с возможностью хранения данных как в **PostgreSQL**, так и в **JSON-файлах**, упакованное в Docker-контейнеры.

## Архитектура и основные возможности
- **Многоконтейнерная сборка (`docker-compose.yml`)**:
  - `web` — Django-приложение под управлением `gunicorn` и `WhiteNoise` (раздача статики).
  - `db` — СУБД `PostgreSQL 16` (`postgres:16-alpine`) с проверкой состояния (`healthcheck`).
- **Постоянное хранение данных (Volumes)**:
  - `postgres_data` — файлы базы данных PostgreSQL (`/var/lib/postgresql/data`).
  - `books_data` — загруженные и созданные JSON-файлы книг (`/app/data/books`).
  - `static_volume` — собранные статические файлы (`/app/staticfiles`).
- **Функционал приложения**:
  - Добавление книги с валидацией ISBN-10 / ISBN-13 (проверка контрольной суммы), года издания и количества страниц с выбором хранилища (**PostgreSQL** или **JSON-файл**).
  - Защита от дубликатов в БД (по нормализованному ISBN либо по комбинации «название + автор + год» без учёта регистра).
  - Загрузка JSON-файлов с валидацией структуры и автоматическим удалением некорректных файлов.
  - Переключение источника просмотра («База данных» / «JSON-файлы»), экспорт и скачивание JSON.
  - AJAX-поиск по названию, автору, ISBN, жанру и описанию (с корректным регистронезависимым поиском для кириллицы), редактирование и AJAX-удаление записей.

---

## Структура проекта
```text
.
├── config/                     # Настройки Django (settings.py, urls.py, wsgi.py)
├── library/                    # Основное приложение
│   ├── migrations/             # Миграции базы данных
│   ├── static/library/         # Статические файлы (CSS)
│   ├── templates/library/      # HTML-шаблоны (Bootstrap 5 + static)
│   ├── forms.py                # Формы и валидация ISBN
│   ├── models.py               # Модель Book
│   ├── services.py             # Поиск дубликатов
│   ├── storage.py              # Работа с JSON-файлами
│   ├── tests.py                # Автотесты
│   └── views.py                # Представления и AJAX-эндпоинты
├── scripts/
│   └── migrate_sqlite_to_postgres.py  # Скрипт переноса данных из SQLite в PostgreSQL
├── examples/
│   └── books.json              # Пример JSON-файла для проверки загрузки
├── Dockerfile                  # Сборка образа Django-приложения
├── docker-entrypoint.sh        # Ожидание БД, миграции и collectstatic при старте
├── docker-compose.yml          # Оркестрация сервисов (production-конфигурация)
├── docker-compose.dev.yml      # Переопределение для режима разработки (hot-reload)
├── .env.example                # Шаблон переменных окружения
├── .dockerignore               # Исключения при сборке Docker-образа
├── .gitignore                  # Исключения для Git (включая .env, data/, db.sqlite3)
└── requirements.txt            # Зависимости Python
```

---

## Подготовка конфигурации (`.env`)

Все конфиденциальные данные (пароли БД, `DJANGO_SECRET_KEY`) передаются через файл `.env`, который добавлен в `.gitignore` и не попадает в репозиторий.

1. Создайте `.env` на основе шаблона:
   ```bash
   cp .env.example .env
   ```
2. Сгенерируйте секретный ключ Django и впишите его в `.env`:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(50))"
   ```
3. Задайте надёжный пароль для базы данных в переменной `POSTGRES_PASSWORD`.

### Описание переменных окружения

| Переменная | Назначение | Пример / По умолчанию |
|---|---|---|
| `DJANGO_DEBUG` | Режим отладки (`1` — dev, `0` — production) | `0` |
| `DJANGO_SECRET_KEY` | Секретный ключ Django (обязателен при `DJANGO_DEBUG=0`) | — |
| `DJANGO_ALLOWED_HOSTS` | Разрешённые хосты/домены через запятую | `localhost,127.0.0.1` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Доверенные домены с протоколом через запятую | `http://localhost:8000` |
| `POSTGRES_DB` | Имя базы данных PostgreSQL | `library_db` |
| `POSTGRES_USER` | Пользователь PostgreSQL | `library_user` |
| `POSTGRES_PASSWORD` | Пароль пользователя PostgreSQL | — |
| `POSTGRES_HOST` | Хост СУБД (внутри Docker-сети — `db`) | `db` |
| `POSTGRES_PORT` | Порт PostgreSQL | `5432` |
| `WEB_PORT` | Порт на хост-машине для доступа к приложению | `8000` |

---

## Запуск проекта через Docker Compose

### 1. Запуск в режиме разработки (Development)
Используется `docker-compose.dev.yml`: включается `DJANGO_DEBUG=1`, исходный код монтируется в контейнер для автоматической перезагрузки при изменениях (`runserver`).

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```
Приложение будет доступно по адресу: `http://127.0.0.1:8000/`

### 2. Запуск в режиме эксплуатации (Production)
В `docker-compose.yml` приложение запускается через WSGI-сервер `gunicorn` (3 воркера), статика собирается командой `collectstatic` в том `static_volume` и отдаётся через `WhiteNoise`.

1. Убедитесь, что в `.env` установлено `DJANGO_DEBUG=0`, заданы `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `DJANGO_ALLOWED_HOSTS` и `DJANGO_CSRF_TRUSTED_ORIGINS`.
2. Соберите и запустите контейнеры в фоновом режиме:
   ```bash
   docker compose up -d --build
   ```
3. Проверка состояния контейнеров и логов:
   ```bash
   docker compose ps
   docker compose logs -f web
   ```
4. Остановка контейнеров (данные в volumes сохраняются):
   ```bash
   docker compose down
   ```
   *(Для полной очистки вместе с томами БД и файлов: `docker compose down -v`)*

---

## Миграция данных из SQLite в PostgreSQL

Если у вас осталась база `db.sqlite3` от предыдущей версии проекта, перенести записи в PostgreSQL можно двумя способами.

### Способ 1. Штатный Python-скрипт проекта (рекомендуемый)
Скрипт `scripts/migrate_sqlite_to_postgres.py` читает таблицу `library_book` из `db.sqlite3`, проверяет дубликаты через бизнес-логику приложения (`find_duplicate`) и сохраняет записи в PostgreSQL с сохранением даты добавления (`created_at`).

1. Запустите контейнеры, чтобы база PostgreSQL поднялась и применились миграции:
   ```bash
   docker compose up -d --build
   ```
2. Скопируйте ваш файл `db.sqlite3` в контейнер `web` и запустите скрипт миграции:
   ```bash
   docker cp ./db.sqlite3 $(docker compose ps -q web):/tmp/db.sqlite3
   docker compose exec web python scripts/migrate_sqlite_to_postgres.py --sqlite /tmp/db.sqlite3
   docker compose exec web rm /tmp/db.sqlite3
   ```

### Способ 2. Стандартные команды Django (`dumpdata` / `loaddata`)
1. Выгрузите данные из локальной SQLite-базы:
   ```bash
   DB_ENGINE=sqlite3 DJANGO_DB_PATH=./db.sqlite3 python manage.py dumpdata library.Book --indent 2 -o books_dump.json
   ```
2. Загрузите дамп в работающий контейнер с PostgreSQL:
   ```bash
   docker cp ./books_dump.json $(docker compose ps -q web):/tmp/books_dump.json
   docker compose exec web python manage.py loaddata /tmp/books_dump.json
   docker compose exec web rm /tmp/books_dump.json
   ```

---

## Запуск тестов в контейнере
Для проверки работы всех функций приложения (CRUD, валидация, дубликаты, AJAX-поиск, работа с JSON) непосредственно на PostgreSQL выполните:
```bash
docker compose exec web python manage.py test
```
