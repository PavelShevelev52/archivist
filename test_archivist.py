"""Автоматические тесты для скрипта archivist.py.

Запуск (в папке, где лежат оба файла):
    python -m unittest -v
"""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import archivist  # проверяемый скрипт


class ArchivistTest(unittest.TestCase):

    def setUp(self):
        """Перед КАЖДЫМ тестом: чистая временная папка и подменённый путь отчёта."""
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)

        self.folder = root / "Входящие"
        self.folder.mkdir()
        self.archive = self.folder / "Архив"

        # Отчёт на время теста пишется во временную папку, настоящий не затрагивается.
        self.report = root / "Отчёт.txt"
        patch = mock.patch.object(archivist, "REPORT", self.report)
        patch.start()
        self.addCleanup(patch.stop)

    def make_file(self, name, age_minutes):
        """Создать файл, «последнее изменение» которого было age_minutes минут назад.
        Возраст задаётся относительно текущего времени — тест не зависит от часа запуска."""
        path = self.folder / name
        path.write_text("текст", encoding="utf-8")
        moment = time.time() - age_minutes * 60
        os.utime(path, (moment, moment))
        return path

    def run_script(self, folder):
        """Запуск как `python archivist.py <папка>`: код возврата и весь текст отчёта."""
        code = archivist.main([str(folder)])
        return code, self.report.read_text(encoding="utf-8")

    # --- Обычная работа ---

    def test_empty_folder(self):
        code, text = self.run_script(self.folder)
        self.assertEqual(code, 0)
        self.assertIn("Старых файлов нет, ничего не перенесено.", text)
        self.assertFalse(self.archive.exists())     # зря пустой «Архив» не создаётся

    def test_fresh_file_stays(self):
        self.make_file("свежий.txt", age_minutes=5)
        code, text = self.run_script(self.folder)
        self.assertEqual(code, 0)
        self.assertIn("ничего не перенесено", text)
        self.assertTrue((self.folder / "свежий.txt").exists())

    def test_old_file_is_moved(self):
        self.make_file("Пример.txt", age_minutes=20)
        code, text = self.run_script(self.folder)
        self.assertEqual(code, 0)
        self.assertFalse((self.folder / "Пример.txt").exists())
        self.assertTrue((self.archive / "Пример.txt").exists())
        self.assertIn("Перенесено в архив (не менялись больше 15 мин): Пример.txt", text)

    # --- Изменение содержимого папки ---

    def test_only_old_files_are_moved(self):
        self.make_file("старый.txt", age_minutes=30)
        self.make_file("новый.txt", age_minutes=1)
        _, text = self.run_script(self.folder)
        self.assertTrue((self.archive / "старый.txt").exists())
        self.assertTrue((self.folder / "новый.txt").exists())
        self.assertIn("старый.txt", text)
        self.assertNotIn("новый.txt", text)

    def test_file_ages_between_runs(self):
        # Файл свежий при первом запуске и «состарился» к следующему.
        path = self.make_file("договор.docx", age_minutes=5)
        self.run_script(self.folder)
        self.assertTrue(path.exists())
        moment = time.time() - 20 * 60
        os.utime(path, (moment, moment))
        _, text = self.run_script(self.folder)
        self.assertFalse(path.exists())
        self.assertTrue((self.archive / "договор.docx").exists())
        self.assertIn("Перенесено в архив", text)

    def test_hidden_files_are_ignored(self):
        hidden = self.make_file(".DS_Store", age_minutes=60)
        _, text = self.run_script(self.folder)
        self.assertTrue(hidden.exists())
        self.assertIn("Старых файлов нет", text)

    def test_archived_files_are_not_touched_again(self):
        self.make_file("Пример.txt", age_minutes=20)
        self.run_script(self.folder)
        _, text = self.run_script(self.folder)       # второй запуск: переносить нечего
        self.assertTrue((self.archive / "Пример.txt").exists())
        self.assertIn("Старых файлов нет", text.split("\n\n")[-2])

    def test_same_name_in_archive_is_not_overwritten(self):
        self.make_file("отчёт.txt", age_minutes=20)
        self.run_script(self.folder)
        self.make_file("отчёт.txt", age_minutes=20)  # такое же имя появилось снова
        self.run_script(self.folder)
        self.assertTrue((self.archive / "отчёт.txt").exists())
        self.assertTrue((self.archive / "отчёт (1).txt").exists())

    def test_two_runs_append_report(self):
        self.run_script(self.folder)
        self.run_script(self.folder)
        text = self.report.read_text(encoding="utf-8")
        self.assertEqual(text.count("папка «Входящие»"), 2)

    # --- Отсутствие папки ---

    def test_missing_folder(self):
        code, text = self.run_script(self.folder.parent / "Нет такой папки")
        self.assertEqual(code, 3)
        self.assertIn("папка не найдена", text)
        self.assertNotIn("Перенесено", text)


if __name__ == "__main__":
    unittest.main()
