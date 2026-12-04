"""Архивариус: переносит давно не менявшиеся файлы в подпапку «Архив».

Скрипт запускается планировщиком каждые 5 минут:
    python archivist.py Входящие

Файлы, которые не изменялись дольше 15 минут, переносятся в подпапку «Архив»
внутри проверяемой папки; в «Отчёт.txt» (рядом со скриптом) дописывается
понятное описание того, что произошло.

Скрипт ПЕРЕМЕЩАЕТ файлы — запускайте его только на учебной папке.

Коды возврата: 0 — проверка выполнена, 3 — папка не найдена.
"""

import argparse
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent   # папка, где лежит скрипт (не зависит от места запуска)
REPORT = HERE / "Отчёт.txt"              # путь к отчёту — переменная, тест её подменит
ARCHIVE_NAME = "Архив"                   # имя подпапки для старых файлов
MAX_AGE_MINUTES = 15                     # файл «старый», если не менялся дольше этого срока


def write_report(folder_name, text):
    """Дописать запись в конец отчёта (не перезаписывая прежние)."""
    with REPORT.open("a", encoding="utf-8") as report:
        report.write(f"{datetime.now():%d.%m.%Y %H:%M} — папка «{folder_name}»\n{text}\n\n")


def find_old_files(folder):
    """Файлы прямо в папке (без скрытых и без подпапок), не менявшиеся дольше срока."""
    limit = time.time() - MAX_AGE_MINUTES * 60
    return sorted(
        p for p in folder.iterdir()
        if p.is_file() and not p.name.startswith(".") and p.stat().st_mtime < limit
    )


def free_name(archive, name):
    """Если в архиве уже есть файл с таким именем — добавить к имени « (1)», « (2)»…"""
    target = archive / name
    number = 1
    while target.exists():
        target = archive / f"{Path(name).stem} ({number}){Path(name).suffix}"
        number += 1
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description="Переносит старые файлы папки в «Архив».")
    parser.add_argument("folder", help="папка, за которой следим")
    args = parser.parse_args(argv)
    folder = HERE / args.folder   # абсолютный путь остаётся как есть, относительный — от папки скрипта

    if not folder.is_dir():
        write_report(folder.name, "Проверка не удалась: папка не найдена.")
        return 3

    old_files = find_old_files(folder)
    if not old_files:
        write_report(folder.name, "Старых файлов нет, ничего не перенесено.")
        return 0

    archive = folder / ARCHIVE_NAME
    moved, failed = [], []
    for path in old_files:
        try:
            archive.mkdir(exist_ok=True)
            shutil.move(str(path), str(free_name(archive, path.name)))
            moved.append(path.name)
        except OSError:
            failed.append(path.name)   # например, файл открыт в другой программе

    lines = []
    if moved:
        lines.append(f"Перенесено в архив (не менялись больше {MAX_AGE_MINUTES} мин): {', '.join(moved)}")
    if failed:
        lines.append(f"Не удалось перенести (возможно, файл открыт в другой программе): {', '.join(failed)}")
    write_report(folder.name, "\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
