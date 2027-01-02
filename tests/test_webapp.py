import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

_ROOT = Path(__file__).resolve().parents[1]


def _read_ui_css(base: Path | None = None) -> str:
    ui_dir = (base or _ROOT) / "ui"
    entry = (ui_dir / "styles.css").read_text(encoding="utf-8")
    parts = [entry]
    for match in re.finditer(r'@import\s+url\(["\']?\.?/([^"\')]+)["\']?\);', entry):
        target = ui_dir / match.group(1)
        if target.is_file():
            parts.append(target.read_text(encoding="utf-8"))
    return "\n".join(parts)


def _read_ui_js(base: Path | None = None) -> str:
    ui_dir = (base or _ROOT) / "ui"
    index_html = (ui_dir / "index.html").read_text(encoding="utf-8")
    srcs = re.findall(r'<script\s+src=["\'](js/[^"\']+)["\']></script>', index_html)
    if srcs:
        return "\n".join((ui_dir / rel).read_text(encoding="utf-8") for rel in srcs)
    return (ui_dir / "app.js").read_text(encoding="utf-8")
for _folder in ("main", "pdf", "word", "powerpoint", "convert", "pipeline"):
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
        css = _read_ui_css()
        js = _read_ui_js()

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
        self.assertIn('src="../assets/poppings.ico"', html)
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
        self.assertIn('id="view-image-editor"', html)
        self.assertIn('id="img-edit-canvas"', html)
        self.assertIn('id="img-edit-preview-toggle"', html)
        self.assertIn('class="img-editor-top-size"', html)
        self.assertIn('class="img-editor-sidebar"', html)
        self.assertIn('min="0" max="360"', html)
        self.assertIn('id="view-word-redact-viewer"', html)
        self.assertIn('id="word-redact-frame"', html)
        self.assertIn("openImageEditor(", js)
        self.assertIn("openWordRedactViewer(", js)
        self.assertNotIn('"Visualizador"', js)
        self.assertIn("#img-edit-overlays {\n  --accent: var(--red);\n}", css)
        self.assertIn('id="img-edit-aspect-icon"', html)
        self.assertIn('class="img-dim-stepper"', html)
        self.assertIn('class="img-step-btn"', html)
        self.assertIn('"link": "f0c1"', js)
        self.assertIn('"unlink": "f127"', js)
        self.assertIn('"caret-up": "f0d8"', js)
        self.assertIn('"caret-down": "f0d7"', js)
        self.assertIn('.img-step-btn', css)
        self.assertIn("image_crop", webapp.OPERATIONS)
        self.assertIn("word_redact", webapp.OPERATIONS)
        self.assertIn('id="viewer-page"', html)
        self.assertIn('id="viewer-close"', html)
        self.assertIn('id="minimize"', html)
        self.assertIn('id="minimize-menu"', html)
        self.assertNotIn('id="menu-about-btn"', html)
        self.assertIn('id="menu-quit-btn"', html)
        self.assertIn('id="view-settings-hub"', html)
        self.assertIn('id="settings-design-section"', html)
        self.assertIn('id="settings-general-section"', html)
        self.assertIn('id="language-segmented"', html)
        self.assertIn('id="pipeline-hide-invalid"', html)
        self.assertIn('id="pipeline-filter-btn"', html)
        self.assertIn('id="pipeline-filter-popover"', html)
        self.assertIn('id="pipeline-splitter-filters"', html)
        self.assertLess(html.index('id="pipeline-filter-popover"'), html.index('id="pipeline-palette-col"'))
        self.assertIn('id="pipeline-filter-cats"', html)
        self.assertIn('id="pipeline-filter-files"', html)
        self.assertIn('id="pipeline-search-clear"', html)
        self.assertIn("openPipelineFilterPopover", js)
        self.assertIn('bindPipelineSplitter("pipeline-splitter-filters", "filters")', js)
        self.assertIn("PIPELINE_FILE_FILTER_GROUPS", js)
        self.assertIn('setIcon(upBtn, "caret-up")', js)
        self.assertIn('setIcon(downBtn, "caret-down")', js)
        self.assertIn('setIcon(delBtn, "trash-can")', js)
        self.assertIn("item.draggable = true;", js)
        self.assertNotIn("if (!ok) return;\n      insertPipelineStep(op.id);", js)
        self.assertNotIn("if (tailOut && !isNextStepCompatibleClient(tailOut, meta.input_type)) return;", js)
        self.assertIn(".pipeline-filter-popover.open", css)
        self.assertIn(".pipeline-splitter-filters", css)
        self.assertIn(".pipe-connector.drag-over", css)
        self.assertIn("--text-scale", css)
        self.assertIn("injectViewerTextScale", js)
        self.assertIn("openSettingsHub", js)
        self.assertIn('id="view-about"', html)
        self.assertIn('id="view-compare-viewer"', html)
        self.assertIn('id="compare-frame"', html)
        self.assertIn('id="view-word-viewer"', html)
        self.assertIn('id="word-frame"', html)
        self.assertIn('id="word-zoom-in"', html)
        self.assertIn('id="view-pdf-viewer"', html)
        self.assertIn('id="pdf-img"', html)
        self.assertIn('id="md-mode-tabs"', html)
        self.assertIn('id="md-tab-preview"', html)
        self.assertIn('id="md-tab-code"', html)
        self.assertIn('id="viewer-mode-segmented"', html)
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
        self.assertIn(".min-menu", css)
        self.assertIn(".about-hero", css)
        self.assertIn("openAbout(", js)
        self.assertIn("quitApplication(", js)
        self.assertIn("get_app_info()", js)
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
        self.assertIn("openWordViewer(", js)
        self.assertIn("openMarkdownViewer(", js)
        self.assertIn("setMarkdownTab(", js)
        self.assertIn("openPdfViewer(", js)
        self.assertIn("openOutputFile(", js)
        self.assertIn("has_external_word_app()", js)
        self.assertIn("has_external_markdown_app()", js)
        self.assertIn("has_external_pdf_app()", js)
        self.assertIn("presentWordFrame(", js)
        self.assertIn("viewerWidth: preview.viewer_width", js)
        self.assertIn("api.fit_viewer(viewerWidth || null)", js)
        self.assertIn("applyWordZoom(", js)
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

        with patch.object(webapp, "_work_area", return_value=(0.0, 0.0, 1366.0, 728.0)):
            wide = api.fit_viewer(900)
            self.assertEqual(wide["width"], 900)
            self.assertEqual(wide["height"], 524)
            capped = api.fit_viewer(3000)
            self.assertEqual(capped["width"], 1366 - 2 * webapp.MARGIN)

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
        from dataclasses import replace

        with tempfile.TemporaryDirectory() as temp, patch.dict(webapp.os.environ, {"APPDATA": temp}):
            api = webapp.WebApi()
            window = Mock()
            api.attach(window)
            root = Path(temp)
            out1 = root / "primeiro.pdf"
            out2 = root / "comparacao.html"
            out1.write_bytes(b"pdf")
            out2.write_text("<html>diff</html>", encoding="utf-8")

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

            # History persists across quit() and new WebApi instances
            api.quit()
            window.destroy.assert_called_once()
            self.assertEqual([item["name"] for item in api.get_history()], ["comparacao.html", "primeiro.pdf"])

            restarted = webapp.WebApi()
            self.assertEqual([item["name"] for item in restarted.get_history()], ["comparacao.html", "primeiro.pdf"])
            # Explicit clear_history removes records only, leaving files intact on disk
            restarted.clear_history()
            self.assertEqual(restarted.get_history(), [])
            self.assertTrue(out1.is_file())
            self.assertTrue(out2.is_file())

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

    def test_reads_word_docx_preview_for_internal_viewer(self):
        from docx import Document
        from docx.shared import Inches
        from PIL import Image
        import docx_operations

        import downloads

        api = webapp.WebApi()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            img = root / "foto.png"
            Image.new("RGB", (40, 20), (30, 90, 200)).save(img)

            docx_path = root / "relatorio.docx"
            doc = Document()
            doc.add_heading("Título Teste", level=1)
            p = doc.add_paragraph()
            run = p.add_run("Negrito e <seguro>")
            run.bold = True
            doc.add_paragraph("Item lista", style="List Bullet")
            table = doc.add_table(rows=2, cols=2)
            table.cell(0, 0).merge(table.cell(0, 1))
            table.cell(0, 0).text = "Cabeçalho Mesclado"
            table.cell(1, 0).text = "C1"
            table.cell(1, 1).text = "C2"
            doc.add_picture(str(img), width=Inches(1.0))
            doc.add_page_break()
            doc.add_paragraph("Segunda página")
            doc.save(str(docx_path))

            with patch.object(downloads, "downloads_dir", return_value=root):
                numbered = docx_operations.add_page_numbers(docx_path, "relatorio_num")

            api._job = {"state": "done", "path": str(numbered)}
            preview = api.read_word_html()
            self.assertEqual(preview["page_count"], 2)
            self.assertEqual(preview["name"], "relatorio_num.docx")
            self.assertGreaterEqual(preview["viewer_width"], 700)
            self.assertIn("<h1>Título Teste</h1>", preview["html"])
            self.assertIn("Negrito e &lt;seguro&gt;", preview["html"])
            self.assertIn('colspan="2"', preview["html"])
            self.assertIn("data:image/png;base64,", preview["html"])
            self.assertIn("Segunda página", preview["html"])
            self.assertIn('<footer class="word-footer">', preview["html"])

            other = root / "nao_registrado.docx"
            other.write_bytes(docx_path.read_bytes())
            with self.assertRaisesRegex(ValueError, "histórico"):
                api.read_word_html(str(other))

            txt = root / "nota.txt"
            txt.write_text("oi", encoding="utf-8")
            api._job = {"state": "done", "path": str(txt)}
            with self.assertRaisesRegex(ValueError, r"\.docx"):
                api.read_word_html()

    def test_external_word_app_detection(self):
        import conversions

        api = webapp.WebApi()
        with patch.object(conversions, "_has_com_progid", return_value=False), \
                patch.object(conversions, "_has_app_path", return_value=False), \
                patch.object(conversions.shutil, "which", return_value=None), \
                patch.dict(conversions.os.environ, {"ProgramFiles": "", "ProgramFiles(x86)": "", "LOCALAPPDATA": ""}):
            self.assertFalse(api.has_external_word_app())

        for progid in ("Word.Application", "KWPS.Application", "ONLYOFFICE.Document"):
            with patch.object(conversions, "_has_com_progid", side_effect=lambda p, target=progid: p == target):
                self.assertTrue(api.has_external_word_app())

        with patch.object(conversions, "_has_com_progid", return_value=False), \
                patch.object(conversions, "_has_app_path", return_value=False), \
                patch.object(conversions.shutil, "which", side_effect=lambda b: "C:\\WPS\\wps.exe" if b == "wps" else None):
            self.assertTrue(api.has_external_word_app())

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            onlyoffice = root / "ONLYOFFICE" / "DesktopEditors" / "DesktopEditors.exe"
            onlyoffice.parent.mkdir(parents=True)
            onlyoffice.write_bytes(b"exe")
            with patch.object(conversions, "_has_com_progid", return_value=False), \
                    patch.object(conversions, "_has_app_path", return_value=False), \
                    patch.object(conversions.shutil, "which", return_value=None), \
                    patch.dict(conversions.os.environ, {"ProgramFiles": str(root), "ProgramFiles(x86)": "", "LOCALAPPDATA": ""}):
                self.assertTrue(api.has_external_word_app())

    def test_markdown_preview_viewer_setting_and_detection(self):
        import app_settings
        import conversions
        from PIL import Image

        api = webapp.WebApi()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            img = root / "grafico.png"
            Image.new("RGB", (30, 20), (10, 120, 210)).save(img)
            md = root / "resumo.md"
            md.write_text(
                "# Cabeçalho **destaque**\n\n"
                "Texto **forte**, *itálico*, ~~risco~~ e `codigo`.\n\n"
                "> Citação com [link](https://example.com)\n\n"
                "- Item de lista\n\n"
                "| A | B |\n| --- | --- |\n| 1 | 2 |\n\n"
                '<div class="caixa">Conteúdo <script>alert(1)</script></div>\n'
                "<!-- comentario html -->\n\n"
                "```html\n<span id=\"x\">ok</span>\n```\n\n"
                "![G](grafico.png)\n",
                encoding="utf-8",
            )

            api._job = {"state": "done", "path": str(md)}
            preview = api.read_markdown_html()
            self.assertEqual(preview["name"], "resumo.md")
            self.assertIn("<h1>Cabeçalho <strong>destaque</strong></h1>", preview["html"])
            self.assertIn("<strong>forte</strong>", preview["html"])
            self.assertIn("data:image/png;base64,", preview["html"])
            self.assertGreaterEqual(preview["viewer_width"], 700)

            code_html = preview["code_html"]
            self.assertIn("tok-h-mark", code_html)
            self.assertIn("tok-h-text", code_html)
            self.assertIn("tok-bold", code_html)
            self.assertIn("tok-italic", code_html)
            self.assertIn("tok-strike", code_html)
            self.assertIn("tok-code", code_html)
            self.assertIn("tok-quote-mark", code_html)
            self.assertIn("tok-list-mark", code_html)
            self.assertIn("tok-table-sep", code_html)
            self.assertIn("tok-html-tag", code_html)
            self.assertIn("tok-html-attr", code_html)
            self.assertIn("tok-html-val", code_html)
            self.assertIn("tok-comment", code_html)
            self.assertIn("tok-fence", code_html)
            self.assertNotIn("<script>alert(1)</script>", code_html)
            self.assertNotIn("<script>", code_html)
            self.assertIn('<span class="tok-html-tag">script</span>', code_html)

            with patch.dict(webapp.os.environ, {"APPDATA": temp}):
                updated = api.set_settings({"viewer_mode": "EasyFiles"})
                self.assertEqual(updated["settings"]["viewer_mode"], "EasyFiles")
                self.assertEqual(app_settings.load()["viewer_mode"], "EasyFiles")
                custom = api.set_settings({
                    "viewer_mode": "Personalizado",
                    "custom_viewers": {"pdf": "EasyFiles", "md": "EasyFiles"},
                })
                self.assertEqual(custom["settings"]["viewer_mode"], "Personalizado")
                self.assertEqual(custom["settings"]["custom_viewers"]["pdf"], "EasyFiles")
                self.assertEqual(custom["settings"]["custom_viewers"]["docx"], "Apps locais")
                with self.assertRaisesRegex(ValueError, "visualizador"):
                    api.set_setting("viewer_mode", "Outro")
                with self.assertRaisesRegex(ValueError, "personalizada"):
                    api.set_setting("custom_viewers", {"pdf": "Outro"})

        with patch.object(conversions, "_has_desktop_app", return_value=False), \
                patch.object(conversions, "_windows_extension_progid", return_value=""):
            self.assertFalse(api.has_external_markdown_app())
            self.assertFalse(api.has_external_pdf_app())

        with patch.object(conversions, "_has_desktop_app", return_value=False), \
                patch.object(conversions, "_windows_extension_progid", return_value="MSEdgeHTM"):
            self.assertFalse(api.has_external_markdown_app())

        with patch.object(conversions, "_has_desktop_app", return_value=False), \
                patch.object(conversions, "_windows_extension_progid", return_value="VSCode.md"):
            self.assertTrue(api.has_external_markdown_app())

        with patch.object(conversions, "_windows_extension_progid", return_value="MSEdgePDF"):
            self.assertTrue(api.has_external_pdf_app())

    def test_get_app_info_and_quit_callback(self):
        from catalog import CATEGORIES, OPERATIONS

        stopped = []
        api = webapp.WebApi()
        api.set_quit_callback(lambda: stopped.append(True))
        window = Mock()
        api.attach(window)

        info = api.get_app_info()
        self.assertEqual(info["name"], "Poppings")
        self.assertTrue(info["version"])
        self.assertTrue(info["last_updated"])
        self.assertEqual(info["operations_count"], len(OPERATIONS))
        self.assertEqual(info["categories_count"], len(CATEGORIES))

        api.quit()
        self.assertEqual(stopped, [True])
        window.destroy.assert_called_once()

    def test_rounded_window_region_and_minimize_animation(self):
        import types

        css = _read_ui_css()
        js = _read_ui_js()
        self.assertIn(".card.sink > :not(.accent)", css)
        min_start = js.index("async function minimizeWindow(")
        min_block = js[min_start : min_start + 700]
        self.assertLess(min_block.index("await api.hide_window("), min_block.index('card.classList.remove("sink")'))

        fake_handle = types.SimpleNamespace(ToInt32=lambda: 12345)
        opacities = []
        tops = []
        native = types.SimpleNamespace(
            Handle=fake_handle,
            InvokeRequired=False,
            _scale=1.25,
            Visible=True,
            _opacity=1.0,
            _top=500,
        )

        class _Native:
            Handle = fake_handle
            InvokeRequired = False
            _scale = 1.25
            Visible = True

            @property
            def Opacity(self):
                return native._opacity

            @Opacity.setter
            def Opacity(self, value):
                native._opacity = value
                opacities.append(value)

            @property
            def Top(self):
                return native._top

            @Top.setter
            def Top(self, value):
                native._top = value
                tops.append(value)

        win_obj = Mock()
        win_obj.native = _Native()
        win_obj.hide.side_effect = lambda: opacities.append("HIDDEN")

        gdi32 = Mock()
        gdi32.CreateRoundRectRgn.return_value = 999
        user32 = Mock()
        user32.SetWindowRgn.return_value = 1
        fake_windll = types.SimpleNamespace(gdi32=gdi32, user32=user32)

        with patch.object(webapp.ctypes, "windll", fake_windll):
            webapp._apply_rounded_corners(win_obj, 260, 388)
        gdi32.CreateRoundRectRgn.assert_called_once_with(0, 0, 326, 486, 30, 30)
        user32.SetWindowRgn.assert_called_once_with(12345, 999, True)

        dwmapi = Mock()
        dwmapi.DwmSetWindowAttribute.return_value = 0
        user32.SetWindowRgn.reset_mock()
        fake_win11_windll = types.SimpleNamespace(gdi32=gdi32, user32=user32, dwmapi=dwmapi)
        with patch.object(webapp.ctypes, "windll", fake_win11_windll):
            webapp._apply_rounded_corners(win_obj, 260, 388)
        self.assertGreaterEqual(dwmapi.DwmSetWindowAttribute.call_count, 2)
        user32.SetWindowRgn.assert_called_once_with(12345, 0, True)

        api = webapp.WebApi()
        api.attach(win_obj)
        with patch.object(webapp.time, "sleep"), \
                patch.object(webapp.app_settings, "load", return_value={"window_animation": True}):
            api.hide_window(True)

        self.assertIn("HIDDEN", opacities)
        hide_idx = opacities.index("HIDDEN")
        self.assertEqual(opacities[hide_idx - 1], 0.0)
        self.assertEqual(opacities[-1], 1.0)
        self.assertGreater(max(tops), 500)
        self.assertEqual(tops[-1], 500)

        # Even if Visible=True while Opacity=0.0 or _fit_event times out, show() must restore Opacity=1.0
        native._opacity = 0.0
        with patch.object(webapp.app_settings, "load", return_value={"window_animation": False}):
            api.show(None)
        self.assertEqual(native._opacity, 1.0)

        win_hidden = Mock()
        native_hidden = _Native()
        native_hidden.Visible = False
        native._opacity = 0.0
        win_hidden.native = native_hidden
        api2 = webapp.WebApi()
        api2.attach(win_hidden)
        with patch.object(webapp.app_settings, "load", return_value={"window_animation": True}), \
                patch.object(api2._fit_event, "wait", return_value=False):
            api2.show(None)
        self.assertEqual(native._opacity, 1.0)

    def test_quick_viewer_eye_tile_and_powerpoint_viewer(self):
        import io
        from PIL import Image
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.util import Inches, Pt

        js = _read_ui_js()
        css = _read_ui_css()
        self.assertIn('"eye": "f06e"', js)
        self.assertIn('label: "Visualizar"', js)
        self.assertIn("action: openQuickViewer", js)
        self.assertIn("openQuickViewer", js)
        self.assertIn("openPowerPointViewer", js)
        self.assertIn("styledPlainHtml", js)
        self.assertIn(".compare-frame.html-mode", css)
        self.assertIn("api.has_external_powerpoint_app()", js)
        self.assertNotIn("api.fit_viewer(preview.viewer_width", js)

        api = webapp.WebApi()
        window = Mock()
        api.attach(window)

        with tempfile.TemporaryDirectory() as temp:
            prs = Presentation()
            prs.slide_width = Inches(10)
            prs.slide_height = Inches(5.625)

            slide1 = prs.slides.add_slide(prs.slide_layouts[6])
            bg_fill = slide1.background.fill
            bg_fill.solid()
            bg_fill.fore_color.rgb = RGBColor(0x1E, 0x29, 0x3B)

            box = slide1.shapes.add_textbox(Inches(1), Inches(0.8), Inches(8), Inches(1.5))
            p = box.text_frame.paragraphs[0]
            run = p.add_run()
            run.text = "Apresentação EasyFiles"
            run.font.bold = True
            run.font.size = Pt(28)

            tbl_shape = slide1.shapes.add_table(2, 2, Inches(1), Inches(2.5), Inches(5), Inches(1.5))
            tbl_shape.table.cell(0, 0).text = "Coluna"
            tbl_shape.table.cell(0, 1).text = "Valor"
            tbl_shape.table.cell(1, 0).text = "Slides"
            tbl_shape.table.cell(1, 1).text = "2"

            img_buf = io.BytesIO()
            Image.new("RGBA", (32, 32), (249, 115, 22, 255)).save(img_buf, format="PNG")
            img_buf.seek(0)
            slide1.shapes.add_picture(img_buf, Inches(6.5), Inches(2.5), Inches(1.5), Inches(1.5))
            slide1.notes_slide.notes_text_frame.text = "Nota do apresentador"

            slide2 = prs.slides.add_slide(prs.slide_layouts[6])
            box2 = slide2.shapes.add_textbox(Inches(1), Inches(1), Inches(6), Inches(1))
            box2.text_frame.text = "Segundo slide"

            deck_path = Path(temp) / "apresentacao.pptx"
            prs.save(deck_path)

            legacy_path = Path(temp) / "antigo.ppt"
            legacy_path.write_bytes(b"ppt")

            window.create_file_dialog.return_value = [str(deck_path)]
            with patch.dict(webapp.os.environ, {"APPDATA": temp}):
                picked = api.pick_viewer_file()
            self.assertEqual(picked, str(deck_path))

            preview = api.read_powerpoint_html(picked)
            self.assertEqual(preview["name"], "apresentacao.pptx")
            self.assertEqual(preview["page_count"], 2)
            self.assertGreaterEqual(preview["viewer_width"], 700)
            self.assertIn("Apresentação EasyFiles", preview["html"])
            self.assertIn("Segundo slide", preview["html"])
            self.assertIn("<table class=\"ppt-table\">", preview["html"])
            self.assertIn("data:image/png;base64,", preview["html"])
            self.assertIn("Nota do apresentador", preview["html"])
            self.assertIn("#1E293B", preview["html"])
            self.assertIn("Slide 1 de 2", preview["html"])

            window.create_file_dialog.return_value = [str(legacy_path)]
            with patch.dict(webapp.os.environ, {"APPDATA": temp}):
                picked_legacy = api.pick_viewer_file()
            with self.assertRaisesRegex(ValueError, r"\.pptx"):
                api.read_powerpoint_html(picked_legacy)

        with patch.object(webapp.conversions, "_has_desktop_app", return_value=False):
            self.assertFalse(api.has_external_powerpoint_app())
        with patch.object(webapp.conversions, "_has_desktop_app", return_value=True):
            self.assertTrue(api.has_external_powerpoint_app())

    def test_pipeline_studio_api_and_ui(self):
        import time

        html = (_ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        css = _read_ui_css()
        js = _read_ui_js()

        self.assertIn('id="view-pipeline-hub"', html)
        self.assertIn('id="view-pipeline-list"', html)
        self.assertIn('id="view-pipeline-use"', html)
        self.assertIn('id="view-pipeline"', html)
        self.assertIn('id="pipeline-icon-btn"', html)
        self.assertIn('id="pipeline-icon-popover"', html)
        self.assertIn('id="pipeline-icon-random"', html)
        self.assertIn('id="pipeline-name-input"', html)
        self.assertIn('id="pipeline-save"', html)
        self.assertIn('id="pipeline-palette"', html)
        self.assertIn('id="pipeline-splitter-left"', html)
        self.assertIn('id="pipeline-splitter-right"', html)
        self.assertIn('id="pipeline-flow"', html)
        self.assertIn('id="pipeline-editor-col"', html)
        self.assertIn('id="pipeline-editor-close"', html)
        self.assertIn('id="pipeline-editor-body"', html)
        self.assertIn('id="pipeline-use-add"', html)
        self.assertIn('id="pipeline-use-files"', html)
        self.assertIn('id="pipeline-use-run"', html)
        self.assertIn('id="pipeline-delete-confirm"', html)
        self.assertIn('id="pipeline-delete-cancel"', html)
        self.assertIn('id="pipeline-delete-ok"', html)
        self.assertNotIn('id="pipeline-run"', html)
        self.assertNotIn('id="pipeline-pick-inputs"', html)
        self.assertIn(".pipeline-workspace", css)
        self.assertIn(".pipeline-splitter", css)
        self.assertNotIn(".pipe-item-add", css)
        self.assertIn(".pipeline-editor-col.open", css)
        self.assertIn(".pipeline-edit-badge", css)
        self.assertIn(".pipeline-confirm-dialog", css)
        self.assertIn("--pink: #EC4899;", css)
        self.assertIn(".pipeline-use-summary", css)
        self.assertIn(".pipe-node", css)
        self.assertIn(".pipe-connector", css)
        self.assertIn(".pipeline-icon-popover", css)
        self.assertIn('label: "Pipeline"', js)
        self.assertIn('icon: "pipe"', js)
        self.assertIn('color: "pink"', js)
        self.assertIn("action: openPipelineHub", js)
        self.assertIn('pink: "#EC4899"', js)
        self.assertIn('"pencil": "f303"', js)
        self.assertIn("pipeline-edit-badge", js)
        self.assertIn('id="pipeline-delete"', html)
        self.assertIn("btn danger hidden", html)
        list_start = js.index("async function openPipelineList(")
        list_end = js.index("function defaultStepValues(", list_start)
        self.assertNotIn("askPipelineDeleteConfirm", js[list_start:list_end])
        self.assertIn('deleteBtn.classList.toggle("hidden", !pipelineState.editingId)', js)
        self.assertIn("PIPELINE_MINI_FLOW_LIMIT", js)
        self.assertIn("buildPipelineMiniFlow", js)
        self.assertIn(".pipeline-mini-flow", css)
        self.assertIn(".pipeline-mini-step", css)
        self.assertIn("askPipelineDeleteConfirm", js)
        self.assertIn("closePipelineDeleteConfirm", js)
        self.assertIn("hasDuplicatePipelineIdentity", js)
        self.assertIn("exitPipeline();", js)
        self.assertNotIn('editBtn.textContent = "Editar"', js)
        self.assertIn("openPipelineHub", js)
        self.assertIn("openPipelineList", js)
        self.assertIn("openPipelineUse", js)
        self.assertIn("processPipelineUse", js)
        self.assertIn("returnFromPipelineViewer", js)
        self.assertNotIn("returnToPipelineStudio", js)
        self.assertIn("pickRandomPipelineIcon", js)
        self.assertIn("openPipeline", js)
        self.assertIn("renderPipelineCropEditor", js)
        self.assertIn("renderPipelineManualModeEditor", js)
        self.assertIn("INTERACTIVE_PIPELINE_OPS", js)
        self.assertIn("PIPELINE_MANUAL_NOTICE", js)
        self.assertIn("pipeline-use-manual-notice", html)
        self.assertIn("openManualViewerForPipelineStep", js)
        self.assertIn("resumePipelineFromManualStep", js)
        self.assertIn("api.start_pipeline_segment(", js)
        self.assertIn("api.cancel_pipeline_session", js)
        self.assertIn('id="progress-files"', html)
        self.assertIn("pipelineAllowsMultipleInputs", js)
        self.assertIn("job.files_label", js)
        self.assertNotIn("esta etapa deve ser a 1ª do pipeline", js)
        self.assertIn("if (card.classList.contains(\"viewer-mode\")) return;", js)
        self.assertIn(".pipeline-run-bar .actions", css)
        self.assertIn("bindPipelineSplitter", js)
        self.assertIn("bindViewerWindowDrag", js)
        self.assertNotIn("pipe-item-add", js)

        api = webapp.WebApi()
        window = Mock()
        api.attach(window)

        cat = api.get_pipeline_catalog()
        self.assertGreaterEqual(len(cat["operations"]), 50)
        icons = api.get_pipeline_icons()
        self.assertIn("pipe", icons)
        self.assertGreaterEqual(len(icons), 10)
        for icon_name in icons:
            if icon_name != "pipe":
                self.assertIn(f'"{icon_name}":', js)

        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            import pymupdf
            import downloads

            src_pdf = Path(src_dir) / "entrada.pdf"
            doc = pymupdf.open()
            doc.new_page(width=595, height=842).insert_text((72, 100), "Teste API Pipeline")
            doc.save(src_pdf)
            doc.close()

            window.create_file_dialog.return_value = [str(src_pdf)]
            picked = api.pick_pipeline_inputs("crop")
            self.assertEqual(picked, [str(src_pdf)])

            with patch.dict(webapp.os.environ, {"APPDATA": out_dir}), \
                    patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                started = api.start_pipeline(
                    picked,
                    [
                        {"op_id": "crop", "values": {"mode": "Automático", "margins": "10, 10, 10, 10"}},
                        {"op_id": "rotate", "values": {"degrees": "90"}},
                    ],
                    "pipeline_api",
                )
                self.assertTrue(started)
                deadline = time.time() + 10
                status = api.job_status()
                while status.get("state") == "running" and time.time() < deadline:
                    time.sleep(0.05)
                    status = api.job_status()

            self.assertEqual(status.get("state"), "done")
            self.assertTrue(Path(status["path"]).is_file())
            history = api.get_history()
            self.assertEqual(history[0]["op_label"], "Pipeline (2 etapas)")
            self.assertEqual(history[0]["icon"], "pipe")
            self.assertEqual(history[0]["color"], "pink")

            import os
            with patch.dict(os.environ, {"APPDATA": out_dir}):
                saved = api.save_pipeline({
                    "name": "Fluxo Recorte",
                    "icon": "rocket",
                    "steps": [{"op_id": "crop", "values": {"mode": "Automático", "margins": "10, 10, 10, 10"}}],
                })
                self.assertEqual(api.list_pipelines()[0]["name"], "Fluxo Recorte")
                self.assertEqual(api.delete_pipeline(saved["id"]), [])

    def test_tray_show_flag_and_installer_scripts(self):
        tray_src = (_ROOT / "tray_app.py").read_text(encoding="utf-8")
        iss_src = (_ROOT / "tools" / "easyfiles.iss").read_text(encoding="utf-8")
        self.assertIn("--tray", tray_src)
        self.assertIn("window.events.loaded", tray_src)
        self.assertIn("SplashScreen", tray_src)
        self.assertIn("Poppings-Setup-", iss_src)

        import splash

        sp = splash.SplashScreen(logo_path=_ROOT / "assets" / "poppings.png", version="1.6.3", enabled=False)
        sp.start(10, "Iniciando…")
        sp.update(150, "Pronto!")
        self.assertEqual(sp._target_pct, 100.0)
        sp.update(20, "Voltou?")
        self.assertEqual(sp._target_pct, 100.0)  # monotonic progress clamp
        sp.close(wait=True)
        self.assertIn('Parameters: "--show"', iss_src)
        self.assertIn("--tray", iss_src)
        self.assertIn("BrazilianPortuguese.isl", iss_src)

        sys.path.insert(0, str(_ROOT / "tools"))
        import build_installer

        with tempfile.TemporaryDirectory() as tmp:
            fake_iscc = Path(tmp) / "ISCC.exe"
            fake_iscc.write_bytes(b"iscc")
            with (
                patch.object(build_installer, "ROOT", Path(tmp)),
                patch.object(build_installer, "find_iscc", return_value=fake_iscc),
                patch.object(build_installer.subprocess, "run") as run_mock,
            ):
                dist_dir = Path(tmp) / "dist"
                dist_dir.mkdir()
                (dist_dir / "easyfiles.exe").write_bytes(b"exe")
                setup_file = dist_dir / f"Poppings-Setup-{build_installer.APP_VERSION}.exe"
                setup_file.write_bytes(b"setup")
                out = build_installer.build_installer(rebuild_exe=False)
                self.assertEqual(out, setup_file)
                self.assertEqual(run_mock.call_count, 1)

    def test_update_checker_and_ui_notification_dots(self):
        import io
        import json
        import urllib.error
        import app_updater

        html = (_ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        css = _read_ui_css()
        js = _read_ui_js()

        self.assertIn('id="gear-dot"', html)
        self.assertIn('infoDot.id = "settings-about-dot"', js)
        self.assertNotIn('id="minimize-dot"', html)
        self.assertNotIn('id="menu-about-dot"', html)
        self.assertIn('id="about-update-card"', html)
        self.assertIn('id="about-update-btn"', html)
        self.assertIn('id="about-update-link"', html)
        self.assertIn(".notif-dot", css)
        self.assertIn(".tile-notif-dot", css)
        self.assertIn(".about-update", css)
        self.assertIn("applyUpdateUi", js)
        self.assertIn("refreshUpdateUi", js)
        # Ensure `let control;` precedes the `entities` branch in buildFieldElement (prevents TDZ crash on excel_redact).
        fn_start = js.index("function buildFieldElement(field)")
        fn_body = js[fn_start : fn_start + 3000]
        self.assertLess(fn_body.index("let control;"), fn_body.index('if (field.key === "entities")'))
        # Ensure DocumentFragment child is saved before replaceChild (prevents disappearing marks on multi-selection).
        self.assertNotIn("seg.node = frag.firstChild", js)
        self.assertIn("const leadNode = localStart > 0", js)

        self.assertTrue(app_updater.is_newer_version("v1.7.0", "1.6.0"))
        self.assertTrue(app_updater.is_newer_version("1.6.1", "1.6.0"))
        self.assertFalse(app_updater.is_newer_version("v1.6.0", "1.6.0"))
        self.assertFalse(app_updater.is_newer_version("v1.5.9", "1.6.0"))

        payload = {
            "tag_name": "v1.7.0",
            "html_url": "https://github.com/MrArthurP/EasyFiles/releases/tag/v1.7.0",
            "assets": [
                {
                    "name": "easyfiles.exe",
                    "browser_download_url": "https://github.com/MrArthurP/EasyFiles/releases/download/v1.7.0/easyfiles.exe",
                },
                {
                    "name": "EasyFiles-Setup-1.7.0.exe",
                    "browser_download_url": "https://github.com/MrArthurP/EasyFiles/releases/download/v1.7.0/EasyFiles-Setup-1.7.0.exe",
                },
            ],
        }

        class _Resp(io.BytesIO):
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with patch.object(
            app_updater.urllib.request,
            "urlopen",
            return_value=_Resp(json.dumps(payload).encode("utf-8")),
        ):
            res = app_updater.check_for_update("1.6.0")
        self.assertTrue(res["available"])
        self.assertTrue(res["checked"])
        self.assertEqual(res["latest_version"], "1.7.0")
        self.assertEqual(res["installer_name"], "EasyFiles-Setup-1.7.0.exe")

        with patch.object(
            app_updater.urllib.request,
            "urlopen",
            side_effect=urllib.error.URLError("offline"),
        ):
            offline = app_updater.check_for_update("1.6.0")
        self.assertFalse(offline["available"])
        self.assertFalse(offline["checked"])

        api = webapp.WebApi()
        window = Mock()
        api.attach(window)
        with patch.object(webapp.app_updater, "check_for_update", return_value=res):
            status = api.check_for_updates()
        self.assertTrue(status["available"])
        self.assertEqual(api.get_update_status()["latest_version"], "1.7.0")
        window.evaluate_js.assert_called()

    def test_excel_viewer_tabs_and_text_file_viewers(self):
        import conversions
        from openpyxl import Workbook

        html_src = (_ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        css_src = _read_ui_css()
        js_src = _read_ui_js()
        self.assertIn('id="xlsx-sheet-bar"', html_src)
        self.assertIn(".xlsx-sheet-bar", css_src)
        self.assertIn("openExcelViewer", js_src)
        self.assertIn("selectExcelSheet", js_src)
        self.assertIn("openTextViewer", js_src)

        api = webapp.WebApi()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)

            wb = Workbook()
            ws1 = wb.active
            ws1.title = "Resumo"
            ws1["A1"] = "Produto"
            ws1["B1"] = "Total"
            ws1["A2"] = "Item <Seguro>"
            ws1["B2"] = 42.5
            ws1.merge_cells("A3:B3")
            ws1["A3"] = "Rodapé Mesclado"
            ws2 = wb.create_sheet("Vendas 2026")
            ws2["A1"] = "Mês"
            ws2["B1"] = "Valor"
            ws2["A2"] = "Janeiro"
            ws2["B2"] = 100
            _ws3 = wb.create_sheet("Vazia")
            xlsx_path = root / "relatorio.xlsx"
            wb.save(xlsx_path)

            api._job = {"state": "done", "path": str(xlsx_path)}
            xl_preview = api.read_excel_html()
            self.assertEqual(xl_preview["name"], "relatorio.xlsx")
            self.assertEqual(xl_preview["sheet_count"], 3)
            self.assertEqual([s["title"] for s in xl_preview["sheets"]], ["Resumo", "Vendas 2026", "Vazia"])
            self.assertIn("Item &lt;Seguro&gt;", xl_preview["sheets"][0]["html"])
            self.assertIn('colspan="2"', xl_preview["sheets"][0]["html"])
            self.assertIn("Janeiro", xl_preview["sheets"][1]["html"])
            self.assertIn("Esta aba está vazia.", xl_preview["sheets"][2]["html"])

            json_path = root / "dados.json"
            json_path.write_text('{"chave":"<ok>","qtd":3,"ativo":true}', encoding="utf-8")
            api._job = {"state": "done", "path": str(json_path)}
            json_preview = api.read_text_html()
            self.assertTrue(json_preview["has_tabs"])
            self.assertEqual(json_preview["tab_labels"], ["Formatado", "Original"])
            self.assertIn("tok-json-key", json_preview["html"])
            self.assertIn("&lt;ok&gt;", json_preview["html"])
            self.assertIn("tok-json-num", json_preview["html"])
            self.assertIn("tok-json-bool", json_preview["html"])

            bad_json = root / "quebrado.json"
            bad_json.write_text("{invalido", encoding="utf-8")
            api._job = {"state": "done", "path": str(bad_json)}
            bad_preview = api.read_text_html()
            self.assertFalse(bad_preview["has_tabs"])
            self.assertIn("JSON inválido", bad_preview["html"])

            csv_path = root / "tabela.csv"
            csv_path.write_text("Nome;Nota\nAna;9.5\n<b>Bia</b>;10\n", encoding="utf-8-sig")
            api._job = {"state": "done", "path": str(csv_path)}
            csv_preview = api.read_text_html()
            self.assertTrue(csv_preview["has_tabs"])
            self.assertEqual(csv_preview["tab_labels"], ["Tabela", "Texto"])
            self.assertIn("Delimitador: ;", csv_preview["html"])
            self.assertIn("&lt;b&gt;Bia&lt;/b&gt;", csv_preview["html"])

            generic_path = root / "LEIAME"
            generic_path.write_text("Linha 1\nLinha <2>", encoding="utf-8")
            api._job = {"state": "done", "path": str(generic_path)}
            generic_preview = api.read_text_html()
            self.assertFalse(generic_preview["has_tabs"])
            self.assertEqual(generic_preview["line_count"], 2)
            self.assertIn("Linha &lt;2&gt;", generic_preview["html"])

            ini_utf16 = root / "config.ini"
            ini_utf16.write_bytes("[app]\nmodo=local\n".encode("utf-16"))
            api._job = {"state": "done", "path": str(ini_utf16)}
            ini_preview = api.read_text_html()
            self.assertEqual(ini_preview["encoding"], "UTF-16")
            self.assertIn("tok-ini-section", ini_preview["html"])
            self.assertIn("tok-ini-key", ini_preview["html"])

            bin_path = root / "binario.dat"
            bin_path.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00IHDR")
            api._job = {"state": "done", "path": str(bin_path)}
            with self.assertRaisesRegex(ValueError, "binário"):
                api.read_text_html()

            api._job = {"state": "done", "path": str(generic_path)}
            with self.assertRaisesRegex(ValueError, r"\.xlsx"):
                api.read_excel_html()

        with patch.object(conversions, "_has_desktop_app", return_value=False), \
                patch.object(conversions, "_windows_extension_progid", return_value=""):
            self.assertFalse(api.has_external_excel_app())
            self.assertFalse(api.has_external_text_app())

        with patch.object(conversions, "_windows_extension_progid", return_value="txtfile"):
            self.assertTrue(api.has_external_text_app())

    def test_viewer_and_catalog_file_filters_are_valid_for_pywebview(self):
        from webview.util import parse_file_type
        from catalog import OPERATIONS

        api = webapp.WebApi()
        window = Mock()
        captured_filters = []

        def fake_dialog(*_args, **kwargs):
            captured_filters.append(kwargs.get("file_types", ()))
            return ()

        window.create_file_dialog.side_effect = fake_dialog
        api.attach(window)
        self.assertEqual(api.pick_viewer_file(), "")
        api.pick_pipeline_inputs(None)
        self.assertEqual(len(captured_filters), 2)
        for filters in captured_filters:
            for item in filters:
                parse_file_type(item)
        for op in OPERATIONS.values():
            for item in op.pick.file_types:
                parse_file_type(item)

    def test_home_screen_modes_and_usage_tracking(self):
        import time

        html = (_ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        css = _read_ui_css()
        js = _read_ui_js()
        for marker in (
            'id="home-mode-segmented"',
            'id="custom-home-panel"',
            'id="home-edit-btn"',
            'id="home-edit-bar"',
            'id="home-edit-workspace"',
            'id="home-hidden-section"',
            'id="home-hidden-list"',
            'id="home-hidden-tooltip"',
        ):
            self.assertIn(marker, html)
        self.assertIn(".home-edit-bar", css)
        self.assertIn(".home-drag-ghost", css)
        self.assertIn(".home-tile-remove", css)
        self.assertIn(".home-hidden-chip", css)
        self.assertIn(".card.home-edit-wide", css)
        self.assertIn(".home-hidden-tooltip", css)
        self.assertIn("bindHomeTileDrag", js)
        self.assertIn("showHomeHiddenTooltip", js)
        self.assertIn('"trash-can"', js)
        self.assertIn("excel_compare", js)
        self.assertIn(
            '["organize", "optimize", "edit", "security", "extract", "conversor", "pipeline", "visualizar"]',
            js,
        )

        api = webapp.WebApi()
        window = Mock()
        api.attach(window)
        with tempfile.TemporaryDirectory() as temp, patch.dict(webapp.os.environ, {"APPDATA": temp}):
            initial = api.get_settings()
            self.assertEqual(initial["settings"]["home_mode"], "Fixo")
            self.assertEqual(initial["settings"]["home_hidden"], [])
            self.assertEqual(
                initial["default_home_order"],
                ["organize", "optimize", "edit", "security", "extract", "conversor", "pipeline", "visualizar"],
            )

            updated = api.set_settings({
                "home_mode": "Personalizado",
                "home_order": ["extract", "pipeline", "security"],
                "home_hidden": ["optimize", "edit"],
            })
            self.assertEqual(updated["settings"]["home_mode"], "Personalizado")
            self.assertEqual(
                updated["settings"]["home_order"],
                ["extract", "pipeline", "security", "organize", "optimize", "edit", "conversor", "visualizar"],
            )
            self.assertEqual(updated["settings"]["home_hidden"], ["optimize", "edit"])

            with self.assertRaisesRegex(ValueError, "tela de início"):
                api.set_setting("home_mode", "Outro")
            with self.assertRaisesRegex(ValueError, "tela de início"):
                api.set_setting("home_order", ["invalido"])
            with self.assertRaisesRegex(ValueError, "1 ícone na tela"):
                api.set_setting("home_hidden", list(initial["default_home_order"]))

            sample_pdf = Path(temp) / "doc.pdf"
            import pymupdf
            doc = pymupdf.open()
            doc.new_page()
            doc.save(sample_pdf)
            doc.close()

            with patch.object(webapp.operations, "rotate_pdf", return_value=sample_pdf), \
                    patch("downloads.app_settings.download_dir", return_value=Path(temp)):
                self.assertTrue(api.start("rotate", [str(sample_pdf)], {"degrees": "90", "name": "out.pdf"}))
                deadline = time.time() + 5
                while api.job_status().get("state") == "running" and time.time() < deadline:
                    time.sleep(0.05)

            window.create_file_dialog.return_value = [str(sample_pdf)]
            self.assertEqual(api.pick_viewer_file(), str(sample_pdf))

            usage = api.get_settings()["settings"]["home_usage"]
            self.assertEqual(usage["edit"], 1)
            self.assertEqual(usage["visualizar"], 1)

    def test_language_setting_i18n_and_multilingual_anonymizer(self):
        import anonymizer

        api = webapp.WebApi()
        window = Mock()
        api.attach(window)
        with tempfile.TemporaryDirectory() as temp, patch.dict(webapp.os.environ, {"APPDATA": temp}):
            self.assertEqual(api.get_settings()["settings"]["language"], "pt-BR")
            updated = api.set_settings({"language": "en"})
            self.assertEqual(updated["settings"]["language"], "en")
            en_cat = api.get_catalog()
            en_names = {item["id"]: item["label"] for item in en_cat}
            self.assertEqual(en_names["organize"], "Organize")
            self.assertEqual(en_names["optimize"], "Optimize")
            self.assertEqual(en_names["edit"], "Edit")
            self.assertEqual(en_names["security"], "Security")
            self.assertEqual(en_names["extract"], "Extract")
            self.assertEqual(en_names["conversor"], "Convert")
            self.assertTrue(any("SSN" in item["label"] for item in api.get_anonymize_entities()))

            api.set_setting("language", "es")
            es_cat = {item["id"]: item["label"] for item in api.get_catalog()}
            self.assertEqual(es_cat["security"], "Seguridad")
            self.assertEqual(es_cat["conversor"], "Convertir")
            self.assertTrue(any("DNI" in item["label"] for item in api.get_anonymize_entities()))

            with self.assertRaisesRegex(ValueError, "idioma inválido"):
                api.set_setting("language", "fr")

        # Verify native spaCy models load for en and es and detect SSN/DNI + names
        en_spans = anonymizer.detect_sensitive_spans(
            "Name: John Smith, SSN 123-45-6789, Address: 742 Evergreen Street",
            ["person", "cpf", "address"],
            use_nlp=True,
            language="en",
        )
        self.assertTrue(any("123-45-6789" in "Name: John Smith, SSN 123-45-6789, Address: 742 Evergreen Street"[s:e] for s, e, _ in en_spans))
        self.assertTrue(any(cat == "person" for _, _, cat in en_spans))

        es_spans = anonymizer.detect_sensitive_spans(
            "Nombre: Carlos García, DNI 12345678A, Dirección: Calle Mayor 10",
            ["person", "cpf", "address"],
            use_nlp=True,
            language="es",
        )
        self.assertTrue(any("12345678A" in "Nombre: Carlos García, DNI 12345678A, Dirección: Calle Mayor 10"[s:e] for s, e, _ in es_spans))
        self.assertTrue(any(cat == "person" for _, _, cat in es_spans))

    def test_cross_folder_file_apis_batch_execution_and_organize_viewer(self):
        import pymupdf
        import catalog

        html = (_ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        css = _read_ui_css()
        js = _read_ui_js()

        # UI wiring checks
        self.assertIn('id="view-organize-viewer"', html)
        self.assertIn('id="organize-list"', html)
        self.assertIn('id="organize-all"', html)
        self.assertIn('id="organize-none"', html)
        self.assertIn('id="organize-invert"', html)
        self.assertIn(".file-manager", css)
        self.assertIn(".organize-page-check", css)
        self.assertIn("function buildFileManager(", js)
        self.assertIn("function openOrganizeViewer(", js)
        self.assertIn("ensureSingleFileForManualViewer", js)
        self.assertIn("api.get_picker_places(", js)
        self.assertIn("api.pdf_thumbnails(", js)
        # Checkboxes live in the in-app file explorer (#view-file-picker), NOT inside the form list.
        self.assertIn('id="view-file-picker"', html)
        self.assertIn('id="picker-check-all"', html)
        self.assertIn('id="picker-types-popover"', html)
        self.assertIn('id="picker-preview-splitter"', html)
        self.assertIn('id="picker-preview"', html)
        self.assertIn('data-sort="created"', html)
        self.assertIn('data-sort="size"', html)
        self.assertIn('data-sort="type"', html)
        self.assertIn("function openFilePicker(", js)
        self.assertIn("function openPickerPreview(", js)
        self.assertIn("api.list_picker_dir(", js)
        self.assertIn("api.preview_picker_file(", js)
        self.assertIn("api.load_png_image(", js)
        self.assertIn("function pickSinglePngWithAppPicker(", js)
        self.assertNotIn("picker-native", html)
        self.assertNotIn("picker-native", js)
        for native_call in (
            "api.pick(",
            "api.add_files(",
            "api.pick_viewer_file(",
            "api.pick_png_image(",
            "api.pick_signature_image(",
            "api.pick_pipeline_inputs(",
        ):
            self.assertNotIn(native_call, js)
        self.assertIn("const BACK_ON_MINIMIZE_VIEWS = new Set([", js)
        self.assertIn("if (BACK_ON_MINIMIZE_VIEWS.has(state.view)) {", js)
        self.assertNotIn("() => minimizeWindow({ viewer: true })", js)
        self.assertIn('id="picker-col-menu"', html)
        self.assertNotIn("picker-col-resizer", html)
        self.assertIn("applyPickerColumnLayout", js)
        self.assertIn("organize-thumb-sheet", css)
        self.assertNotIn("file-manager-check", js)

        api = webapp.WebApi()
        api._window = Mock()
        api._window.create_file_dialog.return_value = ["C:/a/doc1.pdf", "C:/a/doc2.pdf"]

        # Catalog metadata flags
        cat = api.get_catalog()
        op_meta = {}
        def _collect(node):
            for op in node.get("operations", []):
                op_meta[op["id"]] = op
            for g in node.get("groups", []):
                _collect(g)
        for c in cat:
            _collect(c)
        self.assertTrue(op_meta["merge"]["reorderable"])
        self.assertTrue(op_meta["excel_merge"]["reorderable"])
        self.assertTrue(op_meta["images_to_pdf"]["reorderable"])
        self.assertTrue(op_meta["compare"]["pair_only"])
        self.assertFalse(op_meta["compare"]["batch_capable"])
        self.assertTrue(op_meta["rotate"]["batch_capable"])
        self.assertTrue(op_meta["word_to_pdf"]["batch_capable"])

        # pick() and add_files() both allow multiple selection and authorize viewer paths
        picked = api.pick("rotate")
        self.assertEqual(picked, ["C:/a/doc1.pdf", "C:/a/doc2.pdf"])
        api._window.create_file_dialog.assert_called_with(
            webapp.webview.OPEN_DIALOG, allow_multiple=True, file_types=catalog.OPERATIONS["rotate"].pick.file_types,
        )
        added = api.add_files("rotate")
        self.assertEqual(added, ["C:/a/doc1.pdf", "C:/a/doc2.pdf"])

        # Batch execution across two different folders (including duplicate filenames) + partial warning
        with tempfile.TemporaryDirectory() as tmp:
            dir_a = Path(tmp) / "pasta_a"
            dir_b = Path(tmp) / "pasta_b"
            out_root = Path(tmp) / "downloads"
            dir_a.mkdir()
            dir_b.mkdir()
            out_root.mkdir()
            pdf_a = dir_a / "relatorio.pdf"
            pdf_b = dir_b / "relatorio.pdf"
            for label, target in (("A", pdf_a), ("B", pdf_b)):
                d = pymupdf.open()
                p = d.new_page()
                p.insert_text((72, 72), f"Doc {label} Page 1")
                p2 = d.new_page()
                p2.insert_text((72, 72), f"Doc {label} Page 2")
                p3 = d.new_page()
                p3.insert_text((72, 72), f"Doc {label} Page 3")
                d.save(target)
                d.close()

            # pdf_thumbnails renders all pages in one call
            thumbs = api.pdf_thumbnails(str(pdf_a), max_width=140)
            self.assertEqual(thumbs["page_count"], 3)
            self.assertEqual(len(thumbs["pages"]), 3)
            self.assertTrue(thumbs["pages"][0]["src"].startswith("data:image/png;base64,"))

            # File explorer APIs: places, filtered listing, show_all, and authorize_paths
            places = api.get_picker_places()
            self.assertTrue(len(places) >= 1)
            (dir_a / "subpasta").mkdir()
            (dir_a / "notas.txt").write_text("ignorar no filtro pdf", encoding="utf-8")
            (dir_a / ".oculto.pdf").write_bytes(b"hidden")

            listing = api.list_picker_dir(str(dir_a), "merge", False)
            self.assertEqual([f["name"] for f in listing["folders"]], ["subpasta"])
            self.assertEqual([f["name"] for f in listing["files"]], ["relatorio.pdf"])
            self.assertTrue(listing["breadcrumbs"])

            listing_all = api.list_picker_dir(str(dir_a), "merge", True)
            self.assertEqual(sorted(f["name"] for f in listing_all["files"]), ["notas.txt", "relatorio.pdf"])
            self.assertIn("size_bytes", listing["files"][0])
            self.assertIn("created_ts", listing["files"][0])
            self.assertIn("created", listing["files"][0])

            listing_txt = api.list_picker_dir(str(dir_a), "merge", False, [".txt"])
            self.assertEqual([f["name"] for f in listing_txt["files"]], ["notas.txt"])

            # Wildcard custom_exts (used when opening processed folders) must list every file inside target folder
            for wildcard in (["*"], [".*"], ["*.*"]):
                listing_wc = api.list_picker_dir(str(dir_a), "__result__", False, wildcard)
                self.assertEqual(sorted(f["name"] for f in listing_wc["files"]), ["notas.txt", "relatorio.pdf"])
                self.assertEqual(Path(listing_wc["current"]).resolve(), dir_a.resolve())
            pinfo_dir = api.path_info(str(dir_a))
            self.assertTrue(pinfo_dir["exists"])
            self.assertTrue(pinfo_dir["is_dir"])
            p_payload = api._build_picker_payload({"op_id": "__result__", "initial_dir": str(dir_a), "auto_preview": True})
            self.assertEqual(p_payload["initial_dir"], str(dir_a))
            self.assertTrue(p_payload["auto_preview"])

            # Virtual picker IDs (viewer / png / pipeline) work cleanly with custom_exts
            listing_viewer = api.list_picker_dir(str(dir_a), "__viewer__", False, [".pdf", ".txt"])
            self.assertEqual(sorted(f["name"] for f in listing_viewer["files"]), ["notas.txt", "relatorio.pdf"])

            png_file = dir_a / "assinatura.png"
            from PIL import Image
            Image.new("RGBA", (32, 16), (255, 0, 0, 255)).save(png_file)
            listing_png = api.list_picker_dir(str(dir_a), "__png__", False, [".png"])
            self.assertEqual([f["name"] for f in listing_png["files"]], ["assinatura.png"])
            loaded_png = api.load_png_image(str(png_file))
            self.assertEqual(loaded_png["name"], "assinatura.png")
            self.assertTrue(loaded_png["preview"].startswith("data:image/png;base64,"))
            self.assertEqual(api.load_png_image(str(dir_a / "nao_existe.png"))["path"], "")

            with patch.object(webapp.app_settings, "record_home_usage") as mock_usage:
                api.record_viewer_usage()
                mock_usage.assert_called_once_with("visualizar")

            file_types = api.get_picker_file_types()
            type_ids = {t["id"] for t in file_types}
            self.assertTrue({"pdf", "word", "powerpoint", "excel", "images", "csv", "json", "txt", "markdown", "html", "references"}.issubset(type_ids))

            pdf_prev = api.preview_picker_file(str(pdf_a))
            self.assertEqual(pdf_prev["kind"], "image")
            self.assertTrue(pdf_prev["src"].startswith("data:image/png;base64,"))
            self.assertIn("3", pdf_prev["meta"])

            txt_prev = api.preview_picker_file(str(dir_a / "notas.txt"))
            self.assertEqual(txt_prev["kind"], "html")

            md_file = dir_a / "guia.md"
            md_file.write_text("# Título\n\nTexto **forte**.\n", encoding="utf-8")
            md_prev = api.preview_picker_file(str(md_file))
            self.assertEqual(md_prev["kind"], "html")
            self.assertIn("<h1>Título</h1>", md_prev["html"])

            from email.message import EmailMessage
            eml_file = dir_a / "aviso.eml"
            em = EmailMessage()
            em["From"] = "a@example.com"
            em["To"] = "b@example.com"
            em["Subject"] = "Teste Picker"
            em.set_content("Olá")
            eml_file.write_bytes(em.as_bytes())
            eml_prev = api.preview_picker_file(str(eml_file))
            self.assertEqual(eml_prev["kind"], "html")
            self.assertIn("Teste Picker", eml_prev["html"])

            picker_js_text = (_ROOT / "ui" / "picker.js").read_text(encoding="utf-8")
            self.assertIn(".code-sheet,.code-banner,.md-page,.word-page,.eml-card", picker_js_text)
            self.assertIn("scrollbar-color:${thumb} transparent", picker_js_text)

            bin_path = dir_a / "dados.bin"
            bin_path.write_bytes(b"\x00\x01\x02")
            bin_prev = api.preview_picker_file(str(bin_path))
            self.assertEqual(bin_prev["kind"], "info")

            auth = api.authorize_paths([str(pdf_a), str(pdf_a), str(dir_b / "inexistente.pdf")])
            self.assertEqual(auth, [str(pdf_a)])
            self.assertIn(str(pdf_a), api._viewed_paths)

            # Batch rotate: 2 valid PDFs + 1 missing file -> succeeds with folder + warning
            missing = dir_b / "faltando.pdf"
            with patch.object(webapp.app_settings, "download_dir", return_value=out_root):
                api._job = {"state": "running", "message": "", "percent": 0}
                api._work(
                    catalog.OPERATIONS["rotate"],
                    [str(pdf_a), str(pdf_b), str(missing)],
                    {"degrees": "90", "pages": "", "name": "lote_girado.pdf"},
                )
            job = api.job_status()
            self.assertEqual(job["state"], "done")
            batch_dir = Path(job["path"])
            self.assertTrue(batch_dir.is_dir())
            saved_pdfs = sorted(batch_dir.glob("*.pdf"))
            self.assertEqual(len(saved_pdfs), 2)
            self.assertIn("warnings", job)
            self.assertTrue(any("faltando.pdf" in w for w in job["warnings"]))

            # compare rejects > 2 files in batch branch
            api._job = {"state": "running", "message": "", "percent": 0}
            api._work(
                catalog.OPERATIONS["compare"],
                [str(pdf_a), str(pdf_b), str(pdf_a)],
                {"name": "diff.html"},
            )
            self.assertEqual(api.job_status()["state"], "error")

    def test_viewer_window_drag_helpers(self):
        import types

        api = webapp.WebApi()
        window = Mock()
        window.native = None
        window.x = 300
        window.y = 200
        api.attach(window)
        self.assertEqual(api.start_window_drag(), [300, 200])
        api.drag_window(45, -30)
        window.move.assert_called_once_with(345, 170)

        fake_handle = types.SimpleNamespace(ToInt32=lambda: 54321)
        native = types.SimpleNamespace(Handle=fake_handle, InvokeRequired=False, Opacity=1.0, _scale=1.25)
        win_native = Mock()
        win_native.native = native
        user32 = Mock()
        user32.GetWindowRect.side_effect = lambda _hwnd, rect_ptr: setattr(
            rect_ptr._obj, "left", 400
        ) or setattr(rect_ptr._obj, "top", 120) or 1
        fake_windll = types.SimpleNamespace(user32=user32)
        api_native = webapp.WebApi()
        api_native.attach(win_native)
        with patch.object(webapp.ctypes, "windll", fake_windll):
            self.assertEqual(api_native.start_window_drag(), [400, 120])
            api_native.drag_window(40, 20)
        user32.SetWindowPos.assert_called_once_with(54321, 0, 450, 145, 0, 0, 0x0001 | 0x0004 | 0x0010)

        # Edge/corner resize math with DPI scaling and clamping
        origin_se = (100, 100, 900, 600, 1.0, "se")
        self.assertEqual(
            webapp._compute_resized_rect(origin_se, 120, 80, min_w=540, min_h=380, max_w=1200, max_h=800),
            (100, 100, 920, 580),
        )
        # Shrinking past min_size clamps safely
        self.assertEqual(
            webapp._compute_resized_rect(origin_se, -600, -400, min_w=540, min_h=380, max_w=1200, max_h=800),
            (100, 100, 540, 380),
        )
        # Dragging left/top edge keeps opposite right/bottom edge anchored
        origin_nw = (200, 200, 1000, 700, 1.25, "nw")
        nx, ny, nw, nh = webapp._compute_resized_rect(
            origin_nw, -80, -40, min_w=540, min_h=380, max_w=1400, max_h=900,
        )
        self.assertEqual((nx + nw, ny + nh), (1000, 700))
        self.assertEqual((nw, nh), (900, 550))

        # Mock non-native main & picker resize calls
        window.width = 800
        window.height = 500
        window.move.reset_mock()
        window.resize.reset_mock()
        with patch.object(webapp, "_work_area", return_value=(0, 0, 1920, 1080)):
            self.assertEqual(api.fit_viewer(1060, 620), {"width": 1060, "height": 620})
            window.move.reset_mock()
            window.resize.reset_mock()
            self.assertEqual(api.start_window_resize("se"), [300, 200, 800, 500])
            api.resize_window(100, 60)
            window.move.assert_called_once_with(300, 200)
            window.resize.assert_called_once_with(900, 560)

            picker_win = Mock()
            picker_win.native = None
            picker_win.x = 120
            picker_win.y = 80
            picker_win.width = 880
            picker_win.height = 520
            api._picker_window = picker_win
            bridge = webapp._PickerBridge(api)
            self.assertEqual(bridge.start_window_resize("e"), [120, 80, 880, 520])
            bridge.resize_window(50, 0)
            picker_win.resize.assert_called_once_with(930, 520)

        index_html = (webapp.BASE / "ui" / "index.html").read_text(encoding="utf-8")
        picker_html = (webapp.BASE / "ui" / "picker.html").read_text(encoding="utf-8")
        app_js = _read_ui_js(webapp.BASE)
        picker_js = (webapp.BASE / "ui" / "picker.js").read_text(encoding="utf-8")
        styles_css = _read_ui_css(webapp.BASE)
        self.assertIn('class="win-resize-handles"', index_html)
        self.assertIn('class="win-resize-handles"', picker_html)
        self.assertIn("bindViewerWindowResize", app_js)
        self.assertIn("bindPickerResize", picker_js)
        self.assertIn("api.fit_viewer(1060, 620)", app_js)
        self.assertIn(".win-resize-se", styles_css)
        self.assertIn("flex-wrap: wrap;", styles_css)
        self.assertIn("overflow: hidden;", styles_css[styles_css.index(".pipeline-filter-trigger"):styles_css.index(".pipeline-filter-trigger .fa")])
        self.assertIn('id="viewer-sign-editor"', index_html)
        self.assertIn('id="viewer-sig-text"', index_html)
        self.assertIn('id="viewer-sig-font"', index_html)
        self.assertIn('id="viewer-sig-pick-png"', index_html)
        self.assertIn("syncSignViewerEditor", app_js)
        self.assertIn('source: useImg ? "Imagem PNG" : "Texto"', app_js)
        self.assertIn("state.paths = [...session.currentPaths];", app_js)
        self.assertIn("PER_FILE_MANUAL_OPS", app_js)
        self.assertIn("manualQueue", app_js)
        self.assertIn("lastSignPrefs", app_js)
        self.assertIn('id="pipeline-error-dialog"', index_html)
        self.assertIn('id="pipeline-err-repair"', index_html)
        self.assertIn('id="pipeline-err-skip"', index_html)
        self.assertIn('id="pipeline-err-cancel"', index_html)
        self.assertIn("openPipelineErrorDialog", app_js)
        self.assertIn("handlePipelineErrorRepair", app_js)
        self.assertIn("handlePipelineErrorSkip", app_js)
        self.assertNotIn('upBtn.textContent = "↑";', app_js)
        self.assertNotIn('downBtn.textContent = "↓";', app_js)
        self.assertIn("file-manager-arrow-btn", styles_css)
        self.assertIn("function minSignatureSize(", app_js)
        self.assertIn('Próximo arquivo (${fileIdx + 1}/${totalFiles})', app_js)
        self.assertIn('Concluir pipeline (${fileIdx + 1}/${totalFiles})', app_js)
        self.assertIn('id="pipeline-use"', index_html)
        self.assertIn('id="pipeline-unsaved-confirm"', index_html)
        self.assertIn('id="pipeline-unsaved-cancel"', index_html)
        self.assertIn('id="pipeline-unsaved-ok"', index_html)
        self.assertIn("isPipelineDirty", app_js)
        self.assertIn("askPipelineUnsavedConfirm", app_js)
        self.assertIn('id: "__quick__"', app_js)
        hub_block = app_js[app_js.index("function openPipelineHub()"):app_js.index("function closePipelineDeleteConfirm()")]
        self.assertNotIn("pipe_quick", hub_block)
        self.assertIn("def _disable_webview_zoom(", (webapp.BASE / "main" / "webapp.py").read_text(encoding="utf-8"))
        self.assertIn("IsZoomControlEnabled", (webapp.BASE / "main" / "webapp.py").read_text(encoding="utf-8"))
        self.assertIn("activeViewerZoomSpec", app_js)
        self.assertIn("ctrl-zoom-active", styles_css)
        self.assertIn('window.addEventListener("wheel"', picker_js)
        self.assertIn("frame.style.zoom = String(wordZoom);", app_js)
        self.assertIn("frame.style.zoom = String(compareZoom);", app_js)
        self.assertNotIn("frame.style.transform = `scale(${wordZoom})`;", app_js)
        self.assertIn('id="view-eml-editor"', index_html)
        self.assertIn('id="eml-preview-frame"', index_html)
        self.assertIn('id="eml-editor-splitter"', index_html)
        self.assertIn('id="organize-frame"', index_html)
        self.assertIn('id="organize-split-mode"', index_html)
        self.assertIn('id="settings-clear-history"', index_html)
        self.assertIn('id="history-clear-confirm"', index_html)
        self.assertIn("openProcessedInPicker", app_js)
        hist_block = app_js[app_js.index("async function openHistory()"):app_js.index("function setProgressState(")]
        self.assertIn("if (info && info.is_dir)", hist_block)
        self.assertIn("await openOutputFile(item.path", hist_block)
        self.assertIn("organize-mini-frame", app_js)
        self.assertIn("ORGANIZE_VIEWER_OPS", app_js)
        self.assertIn("initial_dir", picker_js)
        self.assertIn("auto_preview", picker_js)
        self.assertIn("function enhanceSelect(", app_js)
        self.assertIn(".ef-select-menu", styles_css)
        self.assertIn("scrollbar-color: var(--scrollbar-thumb) transparent;", styles_css)

        # Updater extracts version from installer filename when GitHub tag is non-numeric (e.g. "update")
        import io
        import json
        import app_updater

        fake_payload = json.dumps({
            "tag_name": "update",
            "name": "EasyFiles",
            "draft": False,
            "prerelease": False,
            "html_url": "https://github.com/MrArthurP/EasyFiles/releases/tag/update",
            "assets": [{
                "name": "EasyFiles-Setup-1.6.2.exe",
                "browser_download_url": "https://github.com/MrArthurP/EasyFiles/releases/download/update/EasyFiles-Setup-1.6.2.exe",
            }],
        }).encode("utf-8")

        class _FakeResp(io.BytesIO):
            status = 200
            def __enter__(self): return self
            def __exit__(self, *args): return False

        with patch.object(app_updater.urllib.request, "urlopen", return_value=_FakeResp(fake_payload)):
            upd = app_updater.check_for_update("1.5.0")
        self.assertTrue(upd["checked"])
        self.assertTrue(upd["available"])
        self.assertEqual(upd["latest_version"], "1.6.2")
        self.assertEqual(upd["installer_name"], "EasyFiles-Setup-1.6.2.exe")
        self.assertIn("frame.style.zoom = String(organizeState.zoom);", app_js)
        self.assertIn("pptx_slides_preview", app_js)
        self.assertIn("docx_sections_preview", app_js)
        self.assertIn("xlsx_sheets_preview", app_js)
        self.assertIn("openEmlEditor", app_js)
        self.assertIn("applyEmlEditorZoom", app_js)
        self.assertIn("frame.style.zoom = String(emlEditorState.zoom);", app_js)
        back_block = app_js[app_js.index("const BACK_ON_MINIMIZE_VIEWS"):app_js.index("]);", app_js.index("const BACK_ON_MINIMIZE_VIEWS"))]
        self.assertIn('"eml-editor"', back_block)
        show_block = app_js[app_js.index("function showView(view)"):app_js.index("state.view = view;")]
        self.assertIn('view !== "eml-editor"', show_block)
        self.assertIn('"eml-editor"', show_block[show_block.index("for (const name of"):])
        self.assertIn(': state.view === "eml-editor" ? applyEmlEditorZoom', app_js)

    def test_pdf_error_offers_repair_and_retry(self):
        import time
        import pymupdf
        import catalog

        html = (_ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        js = _read_ui_js()
        css = _read_ui_css()
        self.assertIn('id="repair-retry-result"', html)
        self.assertIn('id="repair-retry-icon"', html)
        self.assertIn(".btn-repair", css)
        self.assertIn("function repairAndRetryLastOperation(", js)
        self.assertIn("api.start_repair_and_retry(", js)
        self.assertIn("api.start_repair_and_retry_pipeline(", js)
        self.assertIn('"screwdriver-wrench"', js)

        api = webapp.WebApi()
        api.attach(Mock())

        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = Path(tmp) / "quebrado.pdf"
            out_dir = Path(tmp) / "out"
            out_dir.mkdir()
            doc = pymupdf.open()
            doc.new_page().insert_text((72, 72), "Pagina valida")
            doc.save(pdf_path)
            doc.close()

            # Password / validation / repair-itself errors do NOT offer auto-repair
            self.assertFalse(webapp._is_repairable_pdf_error("repair", [str(pdf_path)], ValueError("corrupt xref")))
            self.assertFalse(webapp._is_repairable_pdf_error("unlock", [str(pdf_path)], ValueError("senha incorreta")))
            self.assertFalse(webapp._is_repairable_pdf_error("rotate", [str(pdf_path)], ValueError("selecione ao menos um arquivo")))
            self.assertFalse(webapp._is_repairable_pdf_error("rotate", [str(Path(tmp) / "a.docx")], RuntimeError("boom")))
            # Real PDF failure DOES offer auto-repair
            self.assertTrue(webapp._is_repairable_pdf_error("rotate", [str(pdf_path)], RuntimeError("xref broken")))

            # _work sets can_repair_pdf on repairable error
            with patch.object(webapp.operations, "rotate_pdf", side_effect=RuntimeError("xref broken")):
                api._job = {"state": "running", "message": "", "percent": 0}
                api._work(catalog.OPERATIONS["rotate"], [str(pdf_path)], {"degrees": "90", "name": "girado.pdf"})
                job = api.job_status()
                self.assertEqual(job["state"], "error")
                self.assertTrue(job.get("can_repair_pdf"))

            # start_repair_and_retry repairs to a temp file and retries successfully
            repaired_seen = {}
            out_file = out_dir / "girado.pdf"
            def _fake_rotate(src, name, degrees, pages):
                repaired_seen["path"] = Path(src)
                self.assertNotEqual(Path(src).resolve(), pdf_path.resolve())
                self.assertTrue(Path(src).is_file())
                out_file.write_bytes(b"%PDF-1.4")
                return out_file

            with patch.object(webapp.operations, "rotate_pdf", side_effect=_fake_rotate):
                self.assertTrue(api.start_repair_and_retry("rotate", [str(pdf_path)], {"degrees": "90", "pages": "", "name": "girado.pdf"}))
                deadline = time.time() + 5
                while api.job_status().get("state") == "running" and time.time() < deadline:
                    time.sleep(0.05)
                job = api.job_status()
                self.assertEqual(job["state"], "done", job.get("message"))
                self.assertTrue(job.get("repaired"))
                self.assertEqual(job["path"], str(out_file))
                # Temp repaired copy was cleaned up automatically
                self.assertFalse(repaired_seen["path"].exists())

            # If retry still fails, button is hidden (can_repair_pdf=False, repair_attempted=True)
            with patch.object(webapp.operations, "rotate_pdf", side_effect=RuntimeError("ainda danificado")):
                self.assertTrue(api.start_repair_and_retry("rotate", [str(pdf_path)], {"degrees": "90", "pages": "", "name": "girado.pdf"}))
                deadline = time.time() + 5
                while api.job_status().get("state") == "running" and time.time() < deadline:
                    time.sleep(0.05)
                job = api.job_status()
                self.assertEqual(job["state"], "error")
                self.assertFalse(job.get("can_repair_pdf"))
                self.assertTrue(job.get("repair_attempted"))

    def test_external_file_drag_and_drop_binding_and_filtering(self):
        import types

        html = (_ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        css = _read_ui_css()
        js = _read_ui_js()

        self.assertIn('id="drop-overlay"', html)
        self.assertIn(".drop-overlay", css)
        self.assertIn("pointer-events: none;", css[css.index(".drop-overlay") : css.index(".drop-overlay-box")])
        self.assertIn("function bindExternalFileDrop(", js)
        self.assertIn("window.onExternalFilesDropped", js)
        self.assertIn("partitionDroppedPaths", js)
        self.assertIn("state.refreshFormFiles", js)
        self.assertIn("open_picker_window", js)
        self.assertIn("window.onPickerWindowResult", js)
        self.assertIn("easyfiles-paths:", js)
        self.assertIn("togglePickerFileSelection(file.path, nextChecked);", js)

        picker_html = (_ROOT / "ui" / "picker.html").read_text(encoding="utf-8")
        picker_js = (_ROOT / "ui" / "picker.js").read_text(encoding="utf-8")
        self.assertIn('id="view-file-picker"', picker_html)
        self.assertIn('class="bar-side end"', picker_html)
        self.assertIn("picker.js", picker_html)
        self.assertIn("toggleFileSelection(file.path, nextChecked);", picker_js)
        self.assertIn("easyfiles-paths:", picker_js)
        self.assertIn("api.set_drag_paths", picker_js)
        self.assertIn(".picker-window-card", css)
        self.assertNotIn(".card.picker-docked-form", css)

        class _EventList:
            def __init__(self):
                self.handlers = []
            def __iadd__(self, h):
                self.handlers.append(h)
                return self

        # Standalone picker window API: opens separate window without touching the main window
        main_win = Mock()
        main_win.width = 260
        picker_win = Mock()
        picker_win.native = None
        picker_win.events = types.SimpleNamespace(
            shown=_EventList(),
            loaded=_EventList(),
            closing=_EventList(),
        )
        p_api = webapp.WebApi()
        p_api._window = main_win
        p_api._ui_base_url = "http://127.0.0.1:5000/ui"
        with patch.object(webapp.webview, "create_window", return_value=picker_win) as mock_cw:
            self.assertTrue(p_api.open_picker_window({
                "request_id": "picker-1",
                "op_id": "merge",
                "title": "Juntar PDFs",
                "color": "pdf",
                "single_select": False,
                "initial_paths": [],
            }))
            mock_cw.assert_called_once()
            self.assertTrue(mock_cw.call_args.kwargs["url"].endswith("/picker.html"))
            self.assertFalse(mock_cw.call_args.kwargs["hidden"])
            # Main corner window was never hidden or resized
            main_win.hide.assert_not_called()
            main_win.resize.assert_not_called()
            # Drag path handoff works cleanly
            p_api.set_drag_paths(["C:/a/doc.pdf"])
            self.assertEqual(p_api.take_drag_paths(), ["C:/a/doc.pdf"])
            self.assertEqual(p_api.take_drag_paths(), [])
            # Reusing existing picker window moves/shows/resets instead of creating a second one
            self.assertTrue(p_api.open_picker_window({"request_id": "picker-2", "op_id": "rotate"}))
            self.assertEqual(mock_cw.call_count, 1)
            picker_win.show.assert_called_once()
            picker_win.evaluate_js.assert_called_once()
            # Confirm hides picker and notifies main window
            p_api._picker_api.confirm([])
            picker_win.hide.assert_called()
            main_win.evaluate_js.assert_called()
            self.assertIn("window.onPickerWindowResult", main_win.evaluate_js.call_args[0][0])

        # Catalog operations expose allowed_exts for exact drop validation
        api = webapp.WebApi()
        cat = api.get_catalog()
        op_map = {}
        def _walk(node):
            for op in node.get("operations", []):
                op_map[op["id"]] = op
            for child in node.get("groups", []):
                _walk(child)
        for c in cat:
            _walk(c)
        self.assertEqual(op_map["rotate"]["allowed_exts"], [".pdf"])
        self.assertIn(".docx", op_map["word_redact"]["allowed_exts"])
        self.assertIn(".xlsx", op_map["excel_redact"]["allowed_exts"])

        # _bind_drop_handlers registers DOMEventHandler on document.events.drop and dispatches authorized paths
        drop_event = _EventList()
        fake_window = Mock()
        fake_window.native = None
        fake_window.dom = types.SimpleNamespace(
            document=types.SimpleNamespace(events=types.SimpleNamespace(drop=drop_event))
        )
        api.attach(fake_window)
        api._bind_drop_handlers(fake_window)
        self.assertEqual(len(drop_event.handlers), 1)
        # Re-binding does not duplicate listeners
        api._bind_drop_handlers(fake_window)
        self.assertEqual(len(drop_event.handlers), 1)

        with tempfile.TemporaryDirectory() as tmp:
            dropped = Path(tmp) / "arrastado.pdf"
            dropped.write_bytes(b"%PDF-1.4")
            handler = drop_event.handlers[0]
            self.assertTrue(handler.prevent_default)
            self.assertFalse(handler.stop_propagation)

            # Empty internal drag is ignored completely
            handler.callback({"dataTransfer": {"files": []}})
            fake_window.evaluate_js.assert_not_called()

            # Real external file drop authorizes path and dispatches payload to JS
            handler.callback({"dataTransfer": {"files": [{"name": "arrastado.pdf", "pywebviewFullPath": str(dropped)}]}})
            self.assertIn(str(dropped), api._viewed_paths)
            fake_window.evaluate_js.assert_called_once()
            js_call = fake_window.evaluate_js.call_args[0][0]
            self.assertIn("window.onExternalFilesDropped", js_call)
            self.assertIn("arrastado.pdf", js_call)


class ThemeAndMainResizeTests(unittest.TestCase):
    def test_theme_setting_roundtrip_and_picker_sync(self):
        import os
        import app_settings

        api = webapp.WebApi()
        fake_picker = Mock()
        api._picker_window = fake_picker
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"APPDATA": temp}):
            data = api.get_settings()
            self.assertIn("themes", data)
            self.assertGreaterEqual(len(data["themes"]), 5)
            self.assertEqual(data["settings"]["theme"], "dark")

            updated = api.set_settings({"theme": "cyber"})
            self.assertEqual(updated["settings"]["theme"], "cyber")
            fake_picker.evaluate_js.assert_called_once()
            self.assertIn('"cyber"', fake_picker.evaluate_js.call_args[0][0])

            with self.assertRaisesRegex(ValueError, "tema"):
                api.set_setting("theme", "neon-inexistente")

    def test_main_compact_resize_and_viewer_reset(self):
        api = webapp.WebApi()
        win = Mock()
        win.native = None
        win.x = 100
        win.y = 100
        win.width = 260
        win.height = 388
        api.attach(win)

        with patch.object(webapp, "_work_area", return_value=(0, 0, 1920, 1040)):
            api.start_window_resize("se", compact=True)
            api.resize_window(-200, -300)
            # Compact min bounds allow shrinking below viewer 540x380 while protecting layout
            self.assertEqual(win.resize.call_args[0], (192, 220))

            api.fit_viewer(1020, 660)
            win.resize.reset_mock()
            win.move.reset_mock()
            restored = api.reset_viewer_size()
            self.assertEqual(restored, {"width": 1020, "height": 660})
            win.resize.assert_called_once_with(1020, 660)

            picker = webapp._PickerBridge(api)
            picker_win = Mock()
            api._picker_window = picker_win
            reset_picker = picker.reset_window_size()
            self.assertIsNotNone(reset_picker)
            picker_win.resize.assert_called_once_with(reset_picker["width"], reset_picker["height"])

    def test_ui_exposes_themes_and_corner_double_click_reset(self):
        base_css = (Path(__file__).resolve().parents[1] / "ui" / "css" / "base.css").read_text(encoding="utf-8")
        org_css = (Path(__file__).resolve().parents[1] / "ui" / "css" / "organize_picker.css").read_text(encoding="utf-8")
        bootstrap_js = (Path(__file__).resolve().parents[1] / "ui" / "js" / "bootstrap.js").read_text(encoding="utf-8")
        settings_js = (Path(__file__).resolve().parents[1] / "ui" / "js" / "settings.js").read_text(encoding="utf-8")
        for theme in ("light", "cyber", "ocean", "forest", "sunset"):
            self.assertIn(f':root[data-theme="{theme}"]', base_css)
            self.assertIn(f'id: "{theme}"', settings_js)
        self.assertIn("repeat(auto-fit, var(--tile-size", base_css)
        self.assertIn(".card.user-resized", base_css)
        self.assertIn("display: contents;", org_css)
        self.assertIn('handle.addEventListener("dblclick"', bootstrap_js)
        self.assertIn("reset_viewer_size", bootstrap_js)


if __name__ == "__main__":
    unittest.main()
