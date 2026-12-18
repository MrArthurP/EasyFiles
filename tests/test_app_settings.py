import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "main"))
import app_settings


class AppSettingsTests(unittest.TestCase):
    def test_saved_settings_are_loaded_back(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"APPDATA": temp}):
            app_settings.save({**app_settings.DEFAULTS, "window_animation": False, "icon_size": 64})
            loaded = app_settings.load()
            self.assertFalse(loaded["window_animation"])
            self.assertTrue(loaded["icon_hover_animation"])
            self.assertEqual(loaded["icon_size"], 64)

    def test_icon_size_is_clamped_to_bounds_and_ignores_booleans(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"APPDATA": temp}):
            app_settings.save({"icon_size": 10})
            self.assertEqual(app_settings.load()["icon_size"], app_settings.MIN_ICON_SIZE)
            app_settings.save({"icon_size": 999})
            self.assertEqual(app_settings.load()["icon_size"], app_settings.MAX_ICON_SIZE)
            app_settings.save({"icon_size": True})
            self.assertEqual(app_settings.load()["icon_size"], app_settings.DEFAULT_ICON_SIZE)

    def test_text_size_is_clamped_to_bounds_and_ignores_booleans(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"APPDATA": temp}):
            app_settings.save({"text_size": 5})
            self.assertEqual(app_settings.load()["text_size"], app_settings.MIN_TEXT_SIZE)
            app_settings.save({"text_size": 99})
            self.assertEqual(app_settings.load()["text_size"], app_settings.MAX_TEXT_SIZE)
            app_settings.save({"text_size": True})
            self.assertEqual(app_settings.load()["text_size"], app_settings.DEFAULT_TEXT_SIZE)

    def test_viewer_mode_is_validated(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"APPDATA": temp}):
            self.assertEqual(app_settings.load()["viewer_mode"], "Apps locais")
            app_settings.save({"viewer_mode": "EasyFiles"})
            self.assertEqual(app_settings.load()["viewer_mode"], "EasyFiles")
            app_settings.save({"viewer_mode": "invalido"})
            self.assertEqual(app_settings.load()["viewer_mode"], "EasyFiles")

    def test_corrupt_file_falls_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"APPDATA": temp}):
            path = app_settings.settings_path()
            path.parent.mkdir(parents=True)
            path.write_text("{não é json", encoding="utf-8")
            self.assertEqual(app_settings.load(), app_settings.DEFAULTS)


if __name__ == "__main__":
    unittest.main()
