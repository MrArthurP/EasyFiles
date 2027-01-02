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
            app_settings.save({"viewer_mode": "Personalizado", "custom_viewers": {"pdf": "EasyFiles", "html": "EasyFiles", "xlsx": "EasyFiles", "txt": "EasyFiles", "invalido": "EasyFiles"}})
            loaded = app_settings.load()
            self.assertEqual(loaded["viewer_mode"], "Personalizado")
            self.assertEqual(loaded["custom_viewers"]["pdf"], "EasyFiles")
            self.assertEqual(loaded["custom_viewers"]["html"], "EasyFiles")
            self.assertEqual(loaded["custom_viewers"]["xlsx"], "EasyFiles")
            self.assertEqual(loaded["custom_viewers"]["txt"], "EasyFiles")
            self.assertEqual(loaded["custom_viewers"]["docx"], "Apps locais")
            self.assertNotIn("invalido", loaded["custom_viewers"])
            app_settings.save({"viewer_mode": "invalido"})
            self.assertEqual(app_settings.load()["viewer_mode"], "Personalizado")

    def test_home_mode_order_and_usage_tracking(self):
        self.assertEqual(
            app_settings.DEFAULT_HOME_ORDER,
            ["organize", "optimize", "edit", "security", "extract", "conversor", "pipeline", "visualizar"],
        )
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"APPDATA": temp}):
            initial = app_settings.load()
            self.assertEqual(initial["home_mode"], "Fixo")
            self.assertEqual(initial["home_order"], app_settings.DEFAULT_HOME_ORDER)
            self.assertEqual(initial["home_hidden"], [])

            app_settings.save({
                "home_mode": "Personalizado",
                "home_order": ["visualizar", "security", "desconhecido", "visualizar"],
                "home_hidden": ["optimize", "edit", "desconhecido", "optimize"],
            })
            loaded = app_settings.load()
            self.assertEqual(loaded["home_mode"], "Personalizado")
            self.assertEqual(
                loaded["home_order"],
                ["visualizar", "security", "organize", "optimize", "edit", "extract", "conversor", "pipeline"],
            )
            self.assertEqual(loaded["home_hidden"], ["optimize", "edit"])

            # Attempting to hide all home icons falls back to none hidden
            app_settings.save({"home_hidden": list(app_settings.DEFAULT_HOME_ORDER)})
            self.assertEqual(app_settings.load()["home_hidden"], [])

            app_settings.save({"home_mode": "invalido"})
            self.assertEqual(app_settings.load()["home_mode"], "Personalizado")

            app_settings.record_home_usage("pipeline")
            app_settings.record_home_usage("pipeline")
            app_settings.record_home_usage("extract")
            app_settings.record_home_usage("security")
            app_settings.record_home_usage("desconhecido")
            usage = app_settings.load()["home_usage"]
            self.assertEqual(usage["pipeline"], 2)
            self.assertEqual(usage["extract"], 1)
            self.assertEqual(usage["security"], 1)
            self.assertEqual(usage["organize"], 0)

    def test_language_setting_is_validated(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"APPDATA": temp}):
            self.assertEqual(app_settings.load()["language"], "pt-BR")
            app_settings.save({"language": "en"})
            self.assertEqual(app_settings.load()["language"], "en")
            app_settings.save({"language": "es"})
            self.assertEqual(app_settings.load()["language"], "es")
            app_settings.save({"language": "de"})
            self.assertEqual(app_settings.load()["language"], "es")

    def test_theme_setting_is_validated(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"APPDATA": temp}):
            self.assertEqual(app_settings.load()["theme"], "dark")
            self.assertGreaterEqual(len(app_settings.THEMES), 5)
            for theme_id in app_settings.THEMES:
                app_settings.save({"theme": theme_id})
                self.assertEqual(app_settings.load()["theme"], theme_id)
            app_settings.save({"theme": "invalido"})
            self.assertEqual(app_settings.load()["theme"], app_settings.THEMES[-1])

    def test_corrupt_file_falls_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"APPDATA": temp}):
            path = app_settings.settings_path()
            path.parent.mkdir(parents=True)
            path.write_text("{não é json", encoding="utf-8")
            self.assertEqual(app_settings.load(), app_settings.DEFAULTS)


if __name__ == "__main__":
    unittest.main()
