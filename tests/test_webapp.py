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
        self.assertIn('id="back-result"', html)
        self.assertIn('id="open-result"', html)
        self.assertIn('id="icon-size-slider"', html)
        self.assertIn('id="icon-size-preview"', html)
        self.assertIn('id="text-size-slider"', html)
        self.assertIn('id="text-size-preview"', html)
        self.assertIn('id="settings-warning"', html)
        self.assertIn('id="settings-discard"', html)
        self.assertIn('id="settings-apply"', html)
        self.assertNotIn('id="icon-size-toggle"', html)
        self.assertIn('src="../assets/EF.ico"', html)
        self.assertIn('id="view-sign-viewer"', html)
        self.assertIn('id="view-redact-viewer"', html)
        self.assertIn('id="redact-tool-text"', html)
        self.assertIn('id="redact-tool-rect"', html)
        self.assertIn('id="redact-tool-circle"', html)
        self.assertIn('id="viewer-zoom-in"', html)
        self.assertIn('id="redact-zoom-in"', html)
        self.assertIn('id="compare-zoom-in"', html)
        self.assertIn('id="view-crop-viewer"', html)
        self.assertIn('id="crop-zoom-in"', html)
        self.assertIn('id="crop-all-pages"', html)
        self.assertIn('id="viewer-page"', html)
        self.assertIn('id="viewer-close"', html)
        self.assertIn('id="minimize"', html)
        self.assertIn('id="view-compare-viewer"', html)
        self.assertIn('id="compare-frame"', html)
        self.assertIn('id="history-btn"', html)
        self.assertIn('id="view-history"', html)
        self.assertIn('class="legend-add"', html)
        self.assertIn("width: var(--card-width, 260px);", css)
        self.assertIn("height: var(--card-height, 388px);", css)
        self.assertIn(".navigation-depth span.active", css)
        self.assertIn("#view-main,\n#view-category {\n  overflow: visible;\n}", css)
        self.assertIn(".text-preview-slot", css)
        self.assertIn(".settings-warning", css)
        self.assertIn("--font-size", css)
        self.assertIn("--tile-size", css)
        self.assertIn(".help-collapse", css)
        self.assertIn(".help-collapse.open", css)
        self.assertIn(".help-btn.active", css)
        self.assertIn(".progress-fill.determinate", css)
        self.assertIn("help-collapse", js)
        self.assertIn("setProgressState(", js)
        self.assertIn(".card.viewer-mode", css)
        self.assertIn("border: 1px solid var(--line);", css)
        self.assertIn("@keyframes sink", css)
        self.assertIn('.field input:not([type="checkbox"])', css)
        self.assertIn(".legend-sub", css)
        self.assertIn(".mini-page", css)
        self.assertIn("api.open_result()", js)
        self.assertIn('"back-result"', js)
        self.assertIn("minimizeWindow(", js)
        self.assertIn("openCompareViewer(", js)
        self.assertIn("openHistory(", js)
        self.assertIn("renderPageNumbersForm(", js)
        self.assertIn("renderWatermarkForm(", js)
        self.assertIn("renderRedactForm(", js)
        self.assertIn("openRedactViewer(", js)
        self.assertIn("bindZoomControls(", js)
        self.assertIn("applyCompareZoom(", js)
        self.assertIn("bindStagePan(", js)
        self.assertIn("renderCropForm(", js)
        self.assertIn("openCropViewer(", js)
        self.assertIn("openTrail(", js)
        self.assertIn("format-chip", js)
        self.assertIn("#view-category.scrollable", css)
        self.assertIn(".viewer-stage.panning", css)
        self.assertIn(".crop-box", css)
        self.assertIn(".tile-badge", css)
        self.assertIn(".tile-card", css)
        self.assertIn(".tile-hit:hover .tile-card", css)
        self.assertIn("pointer-events: none;", css)
        self.assertIn("tile-card", js)
        self.assertIn(".format-chips", css)
        self.assertIn("operationDepth()", js)
        self.assertIn("applyIconSize(", js)
        self.assertIn("applyTextSize(", js)
        self.assertIn("warnUnsavedSettings(", js)
        self.assertIn("applyDraftSettings(", js)
        self.assertIn("discardDraftSettings(", js)
        self.assertIn("cardDimensions(", js)
        self.assertNotIn("api.on_blur()", js)
        self.assertIn("renderSignForm(", js)
        self.assertIn("openSignViewer(", js)

    def test_on_blur_does_not_hide_window(self):
        api = webapp.WebApi()
        window = Mock()
        api.attach(window)
        api.on_blur()
        window.hide.assert_not_called()

    def test_fit_viewer_centers_square_window_and_renders_pdf_pages(self):
        import pymupdf
        from PIL import Image

        api = webapp.WebApi()
        window = Mock()
        api.attach(window)
        with patch.object(webapp, "_work_area", return_value=(0.0, 0.0, 1920.0, 1040.0)):
            size = api.fit_viewer()
        self.assertEqual(size["width"], size["height"])
        self.assertGreaterEqual(size["width"], 460)
        window.resize.assert_called_once_with(size["width"], size["height"])
        expected_x = int((1920.0 - size["width"]) / 2)
        expected_y = int((1040.0 - size["height"]) / 2)
        window.move.assert_called_once_with(expected_x, expected_y)

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pdf_path = root / "doc.pdf"
            doc = pymupdf.open()
            p1 = doc.new_page(width=400, height=600)
            p1.insert_text((40, 80), "PalavraTeste", fontsize=12)
            doc.new_page(width=600, height=400)
            doc.save(str(pdf_path))
            doc.close()

            info = api.pdf_info(str(pdf_path))
            self.assertEqual(info["page_count"], 2)
            page_img = api.pdf_page_image(str(pdf_path), 1)
            self.assertTrue(page_img["src"].startswith("data:image/png;base64,"))
            self.assertEqual(page_img["width"], 400.0)
            self.assertEqual(page_img["height"], 600.0)
            words = api.pdf_page_words(str(pdf_path), 1)
            self.assertTrue(any(word["text"] == "PalavraTeste" for word in words))
            self.assertTrue(any(item["key"] == "cpf" for item in api.get_anonymize_entities()))

            png_path = root / "sig.png"
            Image.new("RGBA", (80, 30), (0, 0, 0, 255)).save(png_path)
            window.create_file_dialog.return_value = [str(png_path)]
            picked = api.pick_signature_image()
            self.assertEqual(picked["name"], "sig.png")
            self.assertTrue(picked["preview"].startswith("data:image/png;base64,"))
            self.assertIn("Manuscrita (Segoe Script)", api.get_signature_fonts())
            self.assertIn("Arial", api.get_text_fonts())

    def test_get_and_set_icon_size_setting(self):
        import os
        import app_settings

        api = webapp.WebApi()
        window = Mock()
        api.attach(window)
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"APPDATA": temp}):
            api.set_setting("icon_size", 20)
            data = api.get_settings()
            self.assertEqual(data["settings"]["icon_size"], app_settings.MIN_ICON_SIZE)
            self.assertEqual(data["icon_size_bounds"]["min"], app_settings.MIN_ICON_SIZE)
            self.assertEqual(data["icon_size_bounds"]["max"], app_settings.MAX_ICON_SIZE)
            self.assertEqual(data["text_size_bounds"]["min"], app_settings.MIN_TEXT_SIZE)
            self.assertEqual(data["text_size_bounds"]["max"], app_settings.MAX_TEXT_SIZE)
            with self.assertRaisesRegex(ValueError, "tamanho de ícone"):
                api.set_setting("icon_size", True)
            with self.assertRaisesRegex(ValueError, "tamanho de texto"):
                api.set_setting("text_size", False)

            chosen_dir = Path(temp) / "meus_downloads"
            chosen_dir.mkdir()
            updated = api.set_settings({
                "window_animation": False,
                "icon_size": 72,
                "text_size": 15,
                "download_dir": str(chosen_dir),
            })
            self.assertFalse(updated["settings"]["window_animation"])
            self.assertEqual(updated["settings"]["icon_size"], 72)
            self.assertEqual(updated["settings"]["text_size"], 15)
            self.assertEqual(updated["download_dir"], str(chosen_dir))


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

    def test_reads_compare_html_result_for_internal_viewer(self):
        api = webapp.WebApi()
        with self.assertRaisesRegex(ValueError, "Não há resultado"):
            api.read_result_html()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            html_file = root / "comparacao.html"
            html_file.write_text("<html><body>diff</body></html>", encoding="utf-8")
            api._job = {"state": "done", "path": str(html_file)}
            self.assertEqual(api.read_result_html(), "<html><body>diff</body></html>")

            pdf_file = root / "outro.pdf"
            pdf_file.touch()
            api._job = {"state": "done", "path": str(pdf_file)}
            with self.assertRaisesRegex(ValueError, "HTML"):
                api.read_result_html()

    def test_session_history_records_generated_files_and_clears_on_quit(self):
        from catalog import OPERATIONS

        api = webapp.WebApi()
        window = Mock()
        api.attach(window)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out1 = root / "primeiro.pdf"
            out2 = root / "comparacao.html"
            out1.write_bytes(b"pdf")
            out2.write_text("<html>diff</html>", encoding="utf-8")

            from dataclasses import replace

            op_pdf = replace(OPERATIONS["repair"], run=lambda paths, values: out1)
            op_cmp = replace(OPERATIONS["compare"], run=lambda paths, values: out2)
            api._work(op_pdf, [str(out1)], {"name": "primeiro.pdf"})
            api._work(op_cmp, [str(out1), str(out1)], {"name": "comparacao.html"})

            history = api.get_history()
            self.assertEqual([item["name"] for item in history], ["comparacao.html", "primeiro.pdf"])
            self.assertEqual(api.read_result_html(str(out2)), "<html>diff</html>")
            with patch.object(webapp.os, "startfile") as startfile:
                api.open_history_item(str(out1))
                startfile.assert_called_once_with(out1)

            api.quit()
            self.assertEqual(api.get_history(), [])
            window.destroy.assert_called_once()

    def test_job_progress_updates_during_office_operation(self):
        import conversions
        from catalog import OPERATIONS
        from dataclasses import replace

        api = webapp.WebApi()
        seen = []

        def fake_run(_paths, _values):
            conversions._report_progress("Baixando LibreOffice… 40%", 40)
            seen.append(api.job_status())
            return Path("resultado.pdf")

        api._job = {"state": "running"}
        api._work(replace(OPERATIONS["word_to_pdf"], run=fake_run), ["a.docx"], {"name": "a.pdf"})
        self.assertEqual(seen, [{"state": "running", "message": "Baixando LibreOffice… 40%", "percent": 40}])
        self.assertEqual(api.job_status(), {"state": "done", "path": "resultado.pdf"})


if __name__ == "__main__":
    unittest.main()
