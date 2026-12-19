import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf
from docx import Document
from openpyxl import load_workbook
from PIL import Image
from pptx import Presentation
from pptx.util import Inches

_ROOT = Path(__file__).resolve().parents[1]
for _folder in ("main", "pdf", "word", "powerpoint", "convert"):
    sys.path.insert(0, str(_ROOT / _folder))
import catalog
import docx_operations
import downloads
import extraction
import operations
import pptx_operations


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.root = Path(self._temp.name)
        self.out = self.root / "Downloads"
        patcher = patch.object(downloads, "downloads_dir", return_value=self.out)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._temp.cleanup)
        self.picture = self.root / "figura.png"
        Image.new("RGBA", (40, 30), (255, 0, 0, 128)).save(self.picture)  # half transparent

    def _pdf(self) -> Path:
        document = pymupdf.open()
        page = document.new_page(width=300, height=300)
        for row in range(2):
            for column in range(2):
                cell = pymupdf.Rect(40 + column * 100, 40 + row * 30, 140 + column * 100, 70 + row * 30)
                page.draw_rect(cell)
                page.insert_text((cell.x0 + 5, cell.y0 + 20), f"r{row}c{column}")
        page.insert_image(pymupdf.Rect(40, 150, 140, 220), filename=str(self.picture))
        document.new_page(width=300, height=300).insert_image(pymupdf.Rect(0, 0, 100, 75), filename=str(self.picture))
        path = self.root / "entrada.pdf"
        document.save(str(path))
        document.close()
        return path

    def _docx(self) -> Path:
        document = Document()
        table = document.add_table(rows=2, cols=2)
        table.cell(0, 0).merge(table.cell(0, 1)).text = "Título"
        table.cell(1, 0).text = "a"
        table.cell(1, 1).text = "b"
        document.add_picture(str(self.picture))
        document.add_picture(str(self.picture))
        path = self.root / "entrada.docx"
        document.save(path)
        return path

    def _pptx(self) -> Path:
        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        table = slide.shapes.add_table(2, 2, Inches(1), Inches(1), Inches(4), Inches(1)).table
        table.cell(0, 0).merge(table.cell(0, 1))
        table.cell(0, 0).text = "Título"
        table.cell(1, 0).text = "a"
        table.cell(1, 1).text = "b"
        slide.shapes.add_picture(str(self.picture), 0, Inches(4))
        slide.shapes.add_picture(str(self.picture), Inches(3), Inches(4))  # the same picture twice
        path = self.root / "entrada.pptx"
        presentation.save(path)
        return path

    def test_pdf_tables_in_every_format(self):
        pdf = self._pdf()
        sheet = load_workbook(operations.extract_tables(pdf, "t", "xlsx")).worksheets[0]
        self.assertEqual(sheet.title, "Pág 1 Tab 1")
        self.assertEqual([[c.value for c in row] for row in sheet.iter_rows()], [["r0c0", "r0c1"], ["r1c0", "r1c1"]])

        folder = operations.extract_tables(pdf, "csvs", "csv")
        self.assertEqual((folder / "tabela_001.csv").read_text(encoding="utf-8-sig").split(), ["r0c0,r0c1", "r1c0,r1c1"])

        data = json.loads(operations.extract_tables(pdf, "dados", "json").read_text(encoding="utf-8"))
        self.assertEqual(data, [{"tabela": "Pág 1 Tab 1", "linhas": [["r0c0", "r0c1"], ["r1c0", "r1c1"]]}])

        md = operations.extract_tables(pdf, "tabelas_md", "md").read_text(encoding="utf-8")
        self.assertIn("## Pág 1 Tab 1", md)
        self.assertIn("| r0c0 | r0c1 |\n| --- | --- |\n| r1c0 | r1c1 |", md)

        html = operations.extract_tables(pdf, "tabelas_html", "html").read_text(encoding="utf-8")
        self.assertIn("<td>r1c1</td>", html)

        txt = operations.extract_tables(pdf, "tabelas_txt", "txt").read_text(encoding="utf-8")
        self.assertIn("r1c0\tr1c1", txt)

    def test_xlsx_sanitizes_control_characters(self):
        out = extraction.save_tables(
            [("Tab\x01 1", [["Texto\x01 ok\nlinha", "Fim\x0b\x1f"]])],
            "limpo",
            "xlsx",
        )
        wb = load_workbook(out)
        self.assertEqual(wb.sheetnames, ["Tab 1"])
        rows = [[c.value for c in row] for row in wb.worksheets[0].iter_rows()]
        self.assertEqual(rows, [["Texto ok\nlinha", "Fim"]])

    def test_rotated_vertical_pdf_tables_are_reoriented_and_spacer_cols_dropped(self):
        pdf_path = self.root / "tabela_vertical.pdf"
        document = pymupdf.open()
        # 90-deg CCW vertical table (e.g., wide landscape table placed sideways on a portrait page)
        p1 = document.new_page(width=400, height=600)
        cells = [
            (100, 100, 150, 200), (100, 200, 150, 300),
            (150, 100, 200, 200), (150, 200, 200, 300),
        ]
        for x0, y0, x1, y1 in cells:
            p1.draw_rect(pymupdf.Rect(x0, y0, x1, y1))
        # Spacer empty column strip on the bottom (y=300..312)
        p1.draw_rect(pymupdf.Rect(100, 300, 200, 312))
        p1.insert_text((130, 270), "Seal", fontsize=11, rotate=90)
        p1.insert_text((130, 170), "Trip", fontsize=11, rotate=90)
        p1.insert_text((180, 270), "1545", fontsize=11, rotate=90)
        p1.insert_text((180, 170), "11", fontsize=11, rotate=90)

        # 90-deg CW vertical table (top-to-bottom text)
        p2 = document.new_page(width=400, height=600)
        for x0, y0, x1, y1 in cells:
            p2.draw_rect(pymupdf.Rect(x0, y0, x1, y1))
        p2.insert_text((180, 130), "ColA", fontsize=11, rotate=270)
        p2.insert_text((180, 230), "ColB", fontsize=11, rotate=270)
        p2.insert_text((130, 130), "V1", fontsize=11, rotate=270)
        p2.insert_text((130, 230), "V2", fontsize=11, rotate=270)

        document.save(str(pdf_path))
        document.close()

        data = json.loads(operations.extract_tables(pdf_path, "rotacionadas", "json").read_text(encoding="utf-8"))
        self.assertEqual(data[0]["linhas"], [["Seal", "Trip"], ["1545", "11"]])
        self.assertEqual(data[1]["linhas"], [["ColA", "ColB"], ["V1", "V2"]])

    def test_tables_report_unknown_formats_and_missing_tables(self):
        with self.assertRaisesRegex(ValueError, "formato inválido"):
            operations.extract_tables(self._pdf(), "x", "pdf")
        with self.assertRaisesRegex(ValueError, "nenhuma tabela"):
            docx_operations.extract_tables(self.root_docx_without_tables(), "x", "json")
        self.assertFalse(self.out.exists())

    def root_docx_without_tables(self) -> Path:
        path = self.root / "sem_tabelas.docx"
        document = Document()
        document.add_paragraph("só texto")
        document.save(path)
        return path

    def test_word_and_powerpoint_tables_blank_out_merged_cells(self):
        expected = [{"tabela": "", "linhas": [["Título", ""], ["a", "b"]]}]
        for result, label in (
            (docx_operations.extract_tables(self._docx(), "w", "json"), "Tabela 1"),
            (pptx_operations.extract_tables(self._pptx(), "p", "json"), "Slide 1 Tab 1"),
        ):
            data = json.loads(result.read_text(encoding="utf-8"))
            expected[0]["tabela"] = label
            self.assertEqual(data, expected)

    def test_pdf_images_keep_transparency_in_png_and_are_flattened_for_jpg(self):
        pdf = self._pdf()
        folder = operations.extract_images(pdf, "pngs", "png")
        self.assertEqual([p.name for p in sorted(folder.iterdir())], ["imagem_001.png"])  # same picture on 2 pages
        with Image.open(folder / "imagem_001.png") as image:
            self.assertEqual(image.size, (40, 30))
            self.assertEqual(image.mode, "RGBA")
            self.assertLess(image.getpixel((5, 5))[3], 255)
        jpgs = operations.extract_images(pdf, "jpgs", "jpg")
        with Image.open(jpgs / "imagem_001.jpg") as image:
            self.assertEqual(image.format, "JPEG")
        icos = operations.extract_images(pdf, "icos", "ico")
        with Image.open(icos / "imagem_001.ico") as image:
            self.assertEqual(image.format, "ICO")
        with self.assertRaisesRegex(ValueError, "nenhuma imagem"):
            operations.extract_images(self._pdf_without_images(), "nada", "png")

    def _pdf_without_images(self) -> Path:
        path = self.root / "texto.pdf"
        document = pymupdf.open()
        document.new_page().insert_text((40, 40), "só texto")
        document.save(str(path))
        document.close()
        return path

    def test_word_and_powerpoint_images(self):
        word = docx_operations.extract_images(self._docx(), "w", "webp")
        self.assertEqual(len(list(word.glob("*.webp"))), 1)  # python-docx reuses one part for the same file
        slides = pptx_operations.extract_images(self._pptx(), "p", "bmp")
        self.assertEqual([p.name for p in slides.iterdir()], ["imagem_001.bmp"])
        with Image.open(slides / "imagem_001.bmp") as image:
            self.assertEqual(image.mode, "RGB")

    def test_catalog_operations_pass_format_and_names_through(self):
        cases = {
            "pdf_tables": (self._pdf(), {"format": "json", "pages": "1", "name": "a"}, "a.json"),
            "word_tables": (self._docx(), {"format": "xlsx", "name": "b"}, "b.xlsx"),
            "powerpoint_tables": (self._pptx(), {"format": "csv", "name": "c"}, "c"),
            "pdf_images": (self._pdf(), {"format": "tiff", "pages": "", "folder": "d"}, "d"),
            "word_images": (self._docx(), {"format": "png", "folder": "e"}, "e"),
            "powerpoint_images": (self._pptx(), {"format": "jpg", "folder": "f"}, "f"),
        }
        for operation_id, (source, values, expected) in cases.items():
            with self.subTest(operation=operation_id):
                result = catalog.OPERATIONS[operation_id].run([source], values)
                self.assertEqual(result.name, expected)

    def test_image_text_and_table_extraction(self):
        from PIL import ImageDraw, ImageFont
        import extraction

        img_path = self.root / "tabela.png"
        img = Image.new("RGB", (700, 300), "white")
        draw = ImageDraw.Draw(img)
        font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 20)
        xs = [30, 210, 420, 520]
        draw.line([(20, 30), (660, 30)], fill="black", width=2)
        for col, text in zip(xs, ["Produto", "Categoria", "Qtd", "Valor"]):
            draw.text((col, 40), text, fill="black", font=font)
        draw.line([(20, 72), (660, 72)], fill="black", width=2)
        for r_idx, row in enumerate([
            ["Notebook", "Eletronicos", "3", "4500"],
            ["Mouse", "Perifericos", "12", "120"],
        ]):
            y = 90 + r_idx * 45
            for col, text in zip(xs, row):
                draw.text((col, y), text, fill="black", font=font)
        img.save(img_path)

        txt_out = catalog.OPERATIONS["image_extract_text"].run([img_path], {"name": "img_texto"})
        self.assertEqual(txt_out.name, "img_texto.txt")
        text_content = txt_out.read_text(encoding="utf-8")
        self.assertIn("Produto", text_content)
        self.assertIn("Notebook", text_content)
        self.assertIn("4500", text_content)

        json_out = catalog.OPERATIONS["image_tables"].run([img_path], {"format": "json", "name": "img_tab"})
        self.assertEqual(json_out.name, "img_tab.json")
        payload = json.loads(json_out.read_text(encoding="utf-8"))
        rows = payload[0]["linhas"]
        self.assertEqual(len(rows), 3)
        self.assertEqual(len(rows[0]), 4)
        self.assertEqual(rows[0][0], "Produto")
        self.assertEqual(rows[1][0], "Notebook")
        self.assertEqual(rows[2][3], "120")

        csv_dir = catalog.OPERATIONS["image_tables"].run([img_path], {"format": "csv", "name": "img_csv"})
        self.assertTrue((csv_dir / "tabela_001.csv").is_file())

        blank_path = self.root / "vazia.png"
        Image.new("RGB", (200, 120), "white").save(blank_path)
        with self.assertRaisesRegex(ValueError, "nenhum texto"):
            extraction.extract_image_text(blank_path, "vazio")
        with self.assertRaisesRegex(ValueError, "nenhuma tabela"):
            extraction.extract_image_tables(blank_path, "vazio_tab", "xlsx")
        with self.assertRaisesRegex(ValueError, "formato inválido"):
            extraction.extract_image_tables(img_path, "bad", "xml")


    def test_extraction_commands_save_results_to_downloads(self):
        import importlib
        import io
        from contextlib import redirect_stdout

        pdf, docx, pptx = str(self._pdf()), str(self._docx()), str(self._pptx())
        commands = [
            ("extract_tables", [pdf, "a", "--format", "csv"]),
            ("extract_images", [pdf, "b", "--format", "jpg"]),
            ("word_extract_tables", [docx, "c", "--format", "json"]),
            ("word_extract_images", [docx, "d"]),
            ("powerpoint_extract_tables", [pptx, "e"]),
            ("powerpoint_extract_images", [pptx, "f", "--format", "webp"]),
        ]
        for module_name, arguments in commands:
            module = importlib.import_module(module_name)
            with self.subTest(module=module_name), patch.object(
                sys, "argv", [module_name, *arguments]
            ), redirect_stdout(io.StringIO()) as output:
                module.main()
                self.assertIn(str(self.out), output.getvalue())
        self.assertTrue((self.out / "a" / "tabela_001.csv").is_file())
        self.assertTrue((self.out / "c.json").is_file())
        self.assertTrue((self.out / "e.xlsx").is_file())


if __name__ == "__main__":
    unittest.main()
