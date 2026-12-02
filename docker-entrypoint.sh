#!/bin/sh
set -e

if [ "${DB_ENGINE:-postgresql}" = "postgresql" ]; then
  echo "Ожидание готовности PostgreSQL (${POSTGRES_HOST:-db}:${POSTGRES_PORT:-5432})..."
  python - <<'PY'
import os, socket, time

host = os.environ.get("POSTGRES_HOST", "db")
port = int(os.environ.get("POSTGRES_PORT", "5432"))

for attempt in range(30):
    try:
        with socket.create_connection((host, port), timeout=2):
            print("PostgreSQL доступен.")
            break
    except OSError:
        time.sleep(1)
else:
    raise SystemExit("Не удалось дождаться запуска PostgreSQL")
PY
fi

echo "Применение миграций базы данных..."
python manage.py migrate --noinput

echo "Сбор статических файлов..."
python manage.py collectstatic --noinput

exec "$@"
