import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document
from pptx import Presentation
from pptx.util import Inches

_ROOT = Path(__file__).resolve().parents[1]
for _folder in ("main", "word", "powerpoint"):
    sys.path.insert(0, str(_ROOT / _folder))
import docx_operations
import downloads
import pptx_operations


class WordOperationsTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.root = Path(self._temp.name)
        patcher = patch.object(downloads, "downloads_dir", return_value=self.root / "Downloads")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._temp.cleanup)

    def _document(self) -> Path:
        document = Document()
        paragraph = document.add_paragraph()
        paragraph.add_run("Olá ").bold = True
        paragraph.add_run("mun")
        paragraph.add_run("do")  # "mundo" is split across two runs
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "mundo na tabela"
        table.cell(0, 1).text = "B"
        document.sections[0].footer.is_linked_to_previous = False
        document.sections[0].footer.paragraphs[0].text = "rodapé mundo"
        path = self.root / "entrada.docx"
        document.save(path)
        return path

    def test_replace_text_reaches_split_runs_tables_and_footers_and_keeps_formatting(self):
        result = docx_operations.replace_text(self._document(), "saida", "mundo", "planeta")
        self.assertEqual(result.name, "saida.docx")
        document = Document(result)
        self.assertEqual(document.paragraphs[0].text, "Olá planeta")
        self.assertTrue(document.paragraphs[0].runs[0].bold)
        self.assertEqual(document.tables[0].cell(0, 0).text, "planeta na tabela")
        self.assertEqual(document.sections[0].footer.paragraphs[0].text, "rodapé planeta")

    def test_replace_text_fails_without_creating_a_file_when_nothing_matches(self):
        with self.assertRaisesRegex(ValueError, "não foi encontrado"):
            docx_operations.replace_text(self._document(), "saida", "inexistente", "x")
        self.assertFalse((self.root / "Downloads").exists())

    def test_extract_text_includes_paragraphs_and_table_rows(self):
        result = docx_operations.extract_text(self._document(), "texto")
        self.assertEqual(result.name, "texto.txt")
        self.assertEqual(result.read_text(encoding="utf-8"), "Olá mundo\nmundo na tabela\tB")

    def test_page_numbers_add_a_page_field_to_the_footer(self):
        result = docx_operations.add_page_numbers(self._document(), "numerado")
        footer = Document(result).sections[0].footer
        self.assertIn("PAGE", footer._element.xml)
        self.assertIn("rodapé mundo", footer.paragraphs[0].text)

        top_right = docx_operations.add_page_numbers(
            self._document(), "numerado_topo",
            position="Superior direita", font_name="Georgia", font_size=14,
        )
        header = Document(top_right).sections[0].header
        self.assertIn("PAGE", header._element.xml)
        self.assertEqual(header.paragraphs[0].runs[0].font.name, "Georgia")

    def test_only_docx_files_are_accepted(self):
        with self.assertRaisesRegex(ValueError, ".docx"):
            docx_operations.extract_text(self.root / "antigo.doc", "texto")


class PowerPointOperationsTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.root = Path(self._temp.name)
        patcher = patch.object(downloads, "downloads_dir", return_value=self.root / "Downloads")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._temp.cleanup)

    def _presentation(self, notes: str = "") -> Path:
        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[5])
        slide.shapes.title.text = "Título velho"
        table = slide.shapes.add_table(1, 1, Inches(1), Inches(2), Inches(4), Inches(1)).table
        table.cell(0, 0).text = "velho na tabela"
        if notes:
            slide.notes_slide.notes_text_frame.text = notes
        path = self.root / "entrada.pptx"
        presentation.save(path)
        return path

    def test_replace_text_reaches_shapes_and_tables(self):
        result = pptx_operations.replace_text(self._presentation(), "saida", "velho", "novo")
        self.assertEqual(result.name, "saida.pptx")
        slide = Presentation(result).slides[0]
        self.assertEqual(slide.shapes.title.text, "Título novo")
        self.assertEqual(slide.shapes[1].table.cell(0, 0).text, "novo na tabela")

    def test_replace_text_fails_when_nothing_matches(self):
        with self.assertRaisesRegex(ValueError, "não foi encontrado"):
            pptx_operations.replace_text(self._presentation(), "saida", "inexistente", "x")

    def test_extract_text_labels_each_slide(self):
        result = pptx_operations.extract_text(self._presentation(), "texto")
        self.assertEqual(result.read_text(encoding="utf-8"), "--- Slide 1 ---\nTítulo velho\nvelho na tabela")

    def test_remove_notes_clears_them_and_reports_when_there_are_none(self):
        result = pptx_operations.remove_notes(self._presentation("falar devagar"), "sem_notas")
        self.assertEqual(Presentation(result).slides[0].notes_slide.notes_text_frame.text, "")
        with self.assertRaisesRegex(ValueError, "não tem notas"):
            pptx_operations.remove_notes(self._presentation(), "outra")


class CommandTests(unittest.TestCase):
    def test_commands_save_results_to_downloads(self):
        import importlib
        import io
        from contextlib import redirect_stdout

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            destination = root / "Downloads"
            document = Document()
            document.add_paragraph("alfa")
            docx_path = root / "entrada.docx"
            document.save(docx_path)
            presentation = Presentation()
            slide = presentation.slides.add_slide(presentation.slide_layouts[5])
            slide.shapes.title.text = "alfa"
            slide.notes_slide.notes_text_frame.text = "nota"
            pptx_path = root / "entrada.pptx"
            presentation.save(pptx_path)

            commands = [
                ("word_replace_text", [str(docx_path), "novo.docx", "--find", "alfa", "--replace", "beta"]),
                ("word_extract_text", [str(docx_path), "docx.txt"]),
                ("word_add_page_numbers", [str(docx_path), "numerado.docx"]),
                ("powerpoint_replace_text", [str(pptx_path), "novo.pptx", "--find", "alfa", "--replace", "beta"]),
                ("powerpoint_extract_text", [str(pptx_path), "pptx.txt"]),
                ("powerpoint_remove_notes", [str(pptx_path), "sem_notas.pptx"]),
            ]
            with patch.object(downloads, "downloads_dir", return_value=destination):
                for module_name, arguments in commands:
                    module = importlib.import_module(module_name)
                    with self.subTest(module=module_name), patch.object(
                        sys, "argv", [module_name, *arguments]
                    ), redirect_stdout(io.StringIO()) as output:
                        module.main()
                        self.assertIn(str(destination), output.getvalue())

            self.assertEqual(Document(destination / "novo.docx").paragraphs[0].text, "beta")
            self.assertIn("alfa", (destination / "docx.txt").read_text(encoding="utf-8"))
            self.assertEqual(Presentation(destination / "novo.pptx").slides[0].shapes.title.text, "beta")


if __name__ == "__main__":
    unittest.main()
