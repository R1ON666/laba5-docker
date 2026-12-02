#!/usr/bin/env python
"""Скрипт переноса книг из SQLite-базы (db.sqlite3) в PostgreSQL.

Запуск внутри контейнера или локально с настроенными переменными PostgreSQL:
    python scripts/migrate_sqlite_to_postgres.py --sqlite ./db.sqlite3
"""
import argparse
import os
import sqlite3
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection, transaction  # noqa: E402
from library.models import Book  # noqa: E402
from library.services import find_duplicate  # noqa: E402


def migrate(sqlite_path: Path, skip_duplicates: bool = True) -> None:
    if not sqlite_path.is_file():
        raise FileNotFoundError(f"Файл SQLite не найден: {sqlite_path}")

    if connection.vendor != "postgresql":
        raise RuntimeError(
            f"Текущая БД Django — {connection.vendor}, а ожидается postgresql. "
            "Проверьте переменные окружения DB_ENGINE и POSTGRES_*."
        )

    conn = sqlite3.connect(str(sqlite_path))
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.execute(
            "SELECT id, title, author, year, isbn, genre, pages, description, created_at "
            "FROM library_book ORDER BY id ASC"
        )
        rows = cur.fetchall()
    finally:
        conn.close()

    migrated = 0
    skipped = 0

    with transaction.atomic():
        for row in rows:
            data = {
                "title": row["title"],
                "author": row["author"],
                "year": row["year"],
                "isbn": row["isbn"],
                "genre": row["genre"],
                "pages": row["pages"],
                "description": row["description"] or "",
            }
            if skip_duplicates and find_duplicate(data):
                skipped += 1
                continue

            book = Book(**data)
            book.save()
            if row["created_at"]:
                Book.objects.filter(pk=book.pk).update(created_at=row["created_at"])
            migrated += 1

    print(f"Миграция завершена. Всего в SQLite: {len(rows)}, перенесено: {migrated}, пропущено (дубликаты): {skipped}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Миграция данных книг из SQLite в PostgreSQL")
    parser.add_argument(
        "--sqlite",
        type=Path,
        default=BASE_DIR / "db.sqlite3",
        help="Путь к исходному файлу db.sqlite3 (по умолчанию ./db.sqlite3)",
    )
    args = parser.parse_args()
    migrate(args.sqlite)
