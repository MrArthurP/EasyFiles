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
            app_settings.save({**app_settings.DEFAULTS, "window_animation": False})
            self.assertFalse(app_settings.load()["window_animation"])
            self.assertTrue(app_settings.load()["icon_hover_animation"])

    def test_corrupt_file_falls_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"APPDATA": temp}):
            path = app_settings.settings_path()
            path.parent.mkdir(parents=True)
            path.write_text("{não é json", encoding="utf-8")
            self.assertEqual(app_settings.load(), app_settings.DEFAULTS)


if __name__ == "__main__":
    unittest.main()
