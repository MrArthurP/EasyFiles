import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf
from PIL import Image
from pptx import Presentation
from pypdf import PdfReader, PdfWriter

_ROOT = Path(__file__).resolve().parents[1]
for _folder in ("main", "pdf", "convert"):
    sys.path.insert(0, str(_ROOT / _folder))
import conversions
import downloads
import operations
import page_ranges


def make_pdf(path: Path, pages: list[str], size=(300, 300)) -> Path:
    document = pymupdf.open()
    for text in pages:
        page = document.new_page(width=size[0], height=size[1])
        page.insert_text((40, 100), text, fontsize=14)
    document.save(str(path))
    document.close()
    return path


def page_texts(path: Path) -> list[str]:
    return [(page.extract_text() or "").strip() for page in PdfReader(path).pages]


class PageOrderTests(unittest.TestCase):
    def test_order_keeps_repeats_and_counts_down(self):
        self.assertEqual(page_ranges.parse_page_order("3, 1, 2-3", 5), [3, 1, 2, 3])
        self.assertEqual(page_ranges.parse_page_order("5-3", 5), [5, 4, 3])

    def test_order_requires_pages_inside_the_document(self):
        with self.assertRaises(ValueError):
            page_ranges.parse_page_order("", 5)
        with self.assertRaisesRegex(ValueError, "fora do intervalo"):
            page_ranges.parse_page_order("1, 6", 5)


class PdfToolsTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.root = Path(self._temp.name)
        patcher = patch.object(downloads, "downloads_dir", return_value=self.root / "Downloads")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._temp.cleanup)
        self.source = make_pdf(self.root / "entrada.pdf", ["um", "dois", "tres"])

    def test_remove_extract_and_organize_pages(self):
        self.assertEqual(page_texts(operations.remove_pages(self.source, "a", "2")), ["um", "tres"])
        self.assertEqual(page_texts(operations.extract_pages(self.source, "b", "3, 1")), ["um", "tres"])
        self.assertEqual(page_texts(operations.organize_pages(self.source, "c", "3, 1, 1")), ["tres", "um", "um"])

    def test_remove_and_extract_need_pages_and_cannot_remove_everything(self):
        with self.assertRaises(ValueError):
            operations.remove_pages(self.source, "a", "")
        with self.assertRaises(ValueError):
            operations.extract_pages(self.source, "b", " ")
        with self.assertRaisesRegex(ValueError, "todas as páginas"):
            operations.remove_pages(self.source, "c", "1-3")

    def test_crop_uses_margins_as_seen_on_screen_even_when_the_page_is_rotated(self):
        margin = 10 * operations.MM
        plain = PdfReader(operations.crop_pdf(self.source, "reto", (10, 0, 0, 0), "1")).pages[0]
        self.assertAlmostEqual(float(plain.cropbox.left), margin, places=2)
        self.assertAlmostEqual(float(plain.cropbox.bottom), 0, places=2)

        rotated = self.root / "girado.pdf"
        writer = PdfWriter()
        writer.add_page(PdfReader(self.source).pages[0])
        writer.pages[0].rotate(90)
        with rotated.open("wb") as file:
            writer.write(file)
        # a visual left margin of a page rotated 90 degrees is the unrotated bottom edge
        box = PdfReader(operations.crop_pdf(rotated, "rot", (10, 0, 0, 0))).pages[0].cropbox
        self.assertAlmostEqual(float(box.bottom), margin, places=2)
        self.assertAlmostEqual(float(box.left), 0, places=2)

    def test_crop_rejects_margins_larger_than_the_page(self):
        with self.assertRaisesRegex(ValueError, "maiores que a página"):
            operations.crop_pdf(self.source, "x", (200, 200, 0, 0))

    def test_unlock_needs_the_right_password(self):
        locked = operations.protect_pdf(self.source, "protegido", "segredo")
        with self.assertRaisesRegex(ValueError, "senha incorreta"):
            operations.unlock_pdf(locked, "x", "errada")
        with self.assertRaisesRegex(ValueError, "não está protegido"):
            operations.unlock_pdf(self.source, "y", "qualquer")
        unlocked = operations.unlock_pdf(locked, "livre", "segredo")
        self.assertFalse(PdfReader(unlocked).is_encrypted)
        self.assertEqual(page_texts(unlocked), ["um", "dois", "tres"])

    def test_sign_stamps_the_selected_pages_only(self):
        result = operations.sign_pdf(self.source, "assinado", "Maria Silva", "Inferior esquerda", "2")
        texts = page_texts(result)
        self.assertNotIn("Maria Silva", texts[0])
        self.assertIn("Maria Silva", texts[1])
        with self.assertRaises(ValueError):
            operations.sign_pdf(self.source, "x", "Maria", "Meio")

    def test_compress_shrinks_image_heavy_pdfs_and_repair_opens_damaged_ones(self):
        noisy = self.root / "ruido.png"
        Image.effect_noise((1600, 1600), 80).convert("RGB").save(noisy)
        heavy = self.root / "pesado.pdf"
        document = pymupdf.open()
        document.new_page(width=300, height=300).insert_image(pymupdf.Rect(0, 0, 300, 300), filename=str(noisy))
        document.save(str(heavy))
        document.close()
        smaller = operations.compress_pdf(heavy, "leve", "Extrema")
        self.assertLess(smaller.stat().st_size, heavy.stat().st_size)
        with self.assertRaises(ValueError):
            operations.compress_pdf(heavy, "x", "Nenhum")

        damaged = self.root / "danificado.pdf"
        data = self.source.read_bytes()
        damaged.write_bytes(data[: data.rindex(b"startxref")])  # lost cross-reference table
        self.assertEqual(page_texts(operations.repair_pdf(damaged, "reparado")), ["um", "dois", "tres"])
        garbage = self.root / "lixo.pdf"
        garbage.write_bytes(b"nao e um pdf")
        with self.assertRaisesRegex(ValueError, "não foi possível ler"):
            operations.repair_pdf(garbage, "x")

    def test_redact_removes_the_text_from_the_file(self):
        result = operations.redact_pdf(self.source, "oculto", "dois; tres")
        self.assertEqual(page_texts(result), ["um", "", ""])
        with self.assertRaisesRegex(ValueError, "não foi encontrado"):
            operations.redact_pdf(self.source, "x", "inexistente")

    def test_compare_lists_both_versions_of_a_changed_line(self):
        other = make_pdf(self.root / "outra.pdf", ["um", "DOIS alterado", "tres"])
        result = operations.compare_pdfs(self.source, other, "comparacao")
        self.assertEqual(result.name, "comparacao.html")
        html = result.read_text(encoding="utf-8")
        self.assertIn("DOIS&nbsp;alterado", html)  # difflib writes spaces as &nbsp;
        self.assertIn("entrada.pdf", html)


    def test_new_commands_save_results_to_downloads(self):
        import importlib
        import io
        from contextlib import redirect_stdout

        other = make_pdf(self.root / "outra.pdf", ["um", "outro", "tres"])
        locked = operations.protect_pdf(self.source, "trancado", "senha")
        source = str(self.source)
        commands = [
            ("remove_pages", [source, "a.pdf", "--pages", "1"]),
            ("extract_pages", [source, "b.pdf", "--pages", "2"]),
            ("organize_pages", [source, "c.pdf", "--order", "3-1"]),
            ("compress", [source, "d.pdf", "--level", "Baixa"]),
            ("repair", [source, "e.pdf"]),
            ("crop", [source, "f.pdf", "--margins", "5", "5", "5", "5"]),
            ("unlock", [str(locked), "g.pdf"]),
            ("sign", [source, "h.pdf", "--text", "Ana", "--pages", "1"]),
            ("redact", [source, "i.pdf", "--texts", "dois"]),
            ("compare", ["j.html", source, str(other)]),
        ]
        destination = self.root / "Downloads"
        for module_name, arguments in commands:
            module = importlib.import_module(module_name)
            with self.subTest(module=module_name), patch.object(
                sys, "argv", [module_name, *arguments]
            ), redirect_stdout(io.StringIO()) as output:
                if module_name == "unlock":
                    with patch.object(module, "getpass", return_value="senha"):
                        module.main()
                else:
                    module.main()
                self.assertIn(str(destination), output.getvalue())
        self.assertEqual(page_texts(destination / "c.pdf"), ["tres", "dois", "um"])
        self.assertTrue((destination / "j.html").is_file())


class ConversionTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.root = Path(self._temp.name)
        patcher = patch.object(downloads, "downloads_dir", return_value=self.root / "Downloads")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._temp.cleanup)
        self.source = make_pdf(self.root / "entrada.pdf", ["um", "dois"], size=(400, 200))

    def test_pdf_to_jpg_writes_one_jpeg_per_page(self):
        folder = conversions.pdf_to_jpg(self.source, "fotos")
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ["pagina_001.jpg", "pagina_002.jpg"])
        with Image.open(folder / "pagina_001.jpg") as image:
            self.assertEqual(image.format, "JPEG")

    def test_pdf_to_powerpoint_makes_one_slide_per_page_with_the_page_size(self):
        result = conversions.pdf_to_powerpoint(self.source, "slides")
        presentation = Presentation(result)
        self.assertEqual(len(presentation.slides), 2)
        self.assertEqual(presentation.slide_width, 400 * 12700)
        self.assertEqual(len(presentation.slides[0].shapes), 1)

    def test_pdf_tables_become_sheets_and_report_when_there_are_none(self):
        with self.assertRaisesRegex(ValueError, "nenhuma tabela"):
            operations.extract_tables(self.source, "vazio", "xlsx")
        table_pdf = self.root / "tabela.pdf"
        document = pymupdf.open()
        page = document.new_page(width=300, height=300)
        for row in range(3):
            for column in range(2):
                cell = pymupdf.Rect(40 + column * 100, 40 + row * 30, 140 + column * 100, 70 + row * 30)
                page.draw_rect(cell)
                page.insert_text((cell.x0 + 5, cell.y0 + 20), f"r{row}c{column}")
        document.save(str(table_pdf))
        document.close()
        from openpyxl import load_workbook

        sheet = load_workbook(operations.extract_tables(table_pdf, "tabela", "xlsx")).worksheets[0]
        self.assertEqual([[cell.value for cell in row] for row in sheet.iter_rows()][0], ["r0c0", "r0c1"])
        self.assertEqual(sheet.max_row, 3)

    def test_pdf_to_markdown_marks_headings_bold_lines_and_bullets(self):
        document = pymupdf.open()
        page = document.new_page(width=400, height=400)
        page.insert_text((40, 60), "Titulo grande", fontsize=28)
        page.insert_text((40, 120), "Texto comum do corpo do documento.", fontsize=11)
        page.insert_text((40, 160), "Outro paragrafo comum com mais texto.", fontsize=11)
        page.insert_text((40, 200), "Negrito", fontsize=11, fontname="hebo")
        page.insert_text((40, 240), "• primeiro item", fontsize=11)
        source = self.root / "md.pdf"
        document.save(str(source))
        document.close()
        text = conversions.pdf_to_markdown(source, "doc").read_text(encoding="utf-8")
        self.assertIn("# Titulo grande", text)
        self.assertIn("**Negrito**", text)
        self.assertIn("- primeiro item", text)
        with self.assertRaisesRegex(ValueError, "não contém texto"):
            blank = pymupdf.open()
            blank.new_page()
            blank_path = self.root / "branco.pdf"
            blank.save(str(blank_path))
            blank.close()
            conversions.pdf_to_markdown(blank_path, "x")

    def test_html_to_pdf_renders_the_text(self):
        html = self.root / "pagina.html"
        html.write_text("<html><body><h1>Olá mundo</h1><p>Texto da página.</p></body></html>", encoding="utf-8")
        result = conversions.html_to_pdf(html, "pagina")
        self.assertEqual(result.name, "pagina.pdf")
        self.assertIn("Olá mundo", page_texts(result)[0])


if __name__ == "__main__":
    unittest.main()
