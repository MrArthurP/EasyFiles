import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

_ROOT = Path(__file__).resolve().parents[1]
for _folder in ("main", "pdf", "word", "powerpoint", "convert"):
    sys.path.insert(0, str(_ROOT / _folder))

import webapp


class WebApiTests(unittest.TestCase):
    def test_fit_resizes_and_positions_window_in_bottom_right_corner(self):
        api = webapp.WebApi()
        window = Mock()
        api.attach(window)
        with patch.object(webapp, "_work_area", return_value=(0.0, 0.0, 1920.0, 1040.0)):
            api.fit(260, 388)
        window.resize.assert_called_once_with(260, 388)
        window.move.assert_called_once_with(1920 - 260 - webapp.MARGIN, 1040 - 388 - webapp.MARGIN)

    def test_ui_has_fixed_card_size_depth_dots_and_open_result_button(self):
        html = (_ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        css = (_ROOT / "ui" / "styles.css").read_text(encoding="utf-8")
        js = (_ROOT / "ui" / "app.js").read_text(encoding="utf-8")

        self.assertIn('id="navigation-depth"', html)
        self.assertIn('id="open-result"', html)
        self.assertIn('id="icon-size-toggle"', html)
        self.assertIn('id="icon-size-panel"', html)
        self.assertIn('id="icon-size-slider"', html)
        self.assertIn('id="icon-size-preview"', html)
        self.assertIn('src="../assets/EF.ico"', html)
        self.assertIn("width: 260px;", css)
        self.assertIn("height: 388px;", css)
        self.assertIn(".navigation-depth span.active", css)
        self.assertIn("#view-main,\n#view-category {\n  overflow: visible;\n}", css)
        self.assertIn(".size-panel.open", css)
        self.assertIn("--tile-size", css)
        self.assertIn("api.open_result()", js)
        self.assertIn("operationDepth()", js)
        self.assertIn("applyIconSize(", js)

    def test_get_and_set_icon_size_setting(self):
        import os
        import app_settings

        api = webapp.WebApi()
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"APPDATA": temp}):
            api.set_setting("icon_size", 20)
            data = api.get_settings()
            self.assertEqual(data["settings"]["icon_size"], app_settings.MIN_ICON_SIZE)
            self.assertEqual(data["icon_size_bounds"]["min"], app_settings.MIN_ICON_SIZE)
            self.assertEqual(data["icon_size_bounds"]["max"], app_settings.MAX_ICON_SIZE)
            with self.assertRaisesRegex(ValueError, "tamanho de ícone"):
                api.set_setting("icon_size", True)


class OpenResultTests(unittest.TestCase):
    def test_opens_saved_file_and_folder(self):
        api = webapp.WebApi()
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            file = folder / "result.pdf"
            file.write_bytes(b"result")
            with patch.object(webapp.os, "startfile") as startfile:
                for path in (file, folder):
                    api._job = {"state": "done", "path": str(path)}
                    api.open_result()
                    startfile.assert_called_with(path)

    def test_reports_unavailable_missing_and_open_errors(self):
        api = webapp.WebApi()
        with self.assertRaisesRegex(ValueError, "Não há resultado"):
            api.open_result()
        with tempfile.TemporaryDirectory() as temp:
            missing = Path(temp) / "missing.pdf"
            api._job = {"state": "done", "path": str(missing)}
            with self.assertRaises(FileNotFoundError):
                api.open_result()
            missing.touch()
            with patch.object(webapp.os, "startfile", side_effect=OSError("sem aplicativo")):
                with self.assertRaisesRegex(OSError, "sem aplicativo"):
                    api.open_result()


if __name__ == "__main__":
    unittest.main()
