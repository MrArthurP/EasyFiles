import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for _folder in ("main", "pdf", "word", "powerpoint", "excel", "convert", "pipeline"):
    sys.path.insert(0, str(ROOT / _folder))

import docx_operations
import downloads
import pptx_operations
from docx import Document
from pptx import Presentation


def _make_docx(path: Path, sections: list[tuple[str, str]]) -> Path:
    doc = Document()
    for heading, body in sections:
        doc.add_heading(heading, level=1)
        doc.add_paragraph(body)
    doc.save(path)
    return path


def _make_pptx(path: Path, titles: list[str]) -> Path:
    prs = Presentation()
    for title in titles:
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        tb = slide.shapes.add_textbox(100000, 100000, 5000000, 800000)
        tb.text_frame.text = title
    prs.save(path)
    return path


class OfficeOrganizeTests(unittest.TestCase):
    def test_word_organize_operations(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            sd = Path(src_dir)
            od = Path(out_dir)
            doc_a = _make_docx(sd / "a.docx", [("Sec 1", "Texto 1"), ("Sec 2", "Texto 2"), ("Sec 3", "Texto 3")])
            doc_b = _make_docx(sd / "b.docx", [("Sec B", "Texto B")])

            with patch.object(downloads.app_settings, "download_dir", return_value=od):
                merged = docx_operations.merge_documents([doc_a, doc_b], "merged")
                merged_text = "\n".join(p.text for p in Document(merged).paragraphs)
                self.assertIn("Texto 1", merged_text)
                self.assertIn("Texto B", merged_text)

                split_dir = docx_operations.split_document(doc_a, "partes", split_mode="Título 1")
                parts = sorted(split_dir.glob("*.docx"))
                self.assertEqual(len(parts), 3)
                self.assertIn("Texto 2", "\n".join(p.text for p in Document(parts[1]).paragraphs))

                removed = docx_operations.remove_sections(doc_a, "sem_2", "2", split_mode="Título 1")
                rem_text = "\n".join(p.text for p in Document(removed).paragraphs)
                self.assertIn("Texto 1", rem_text)
                self.assertNotIn("Texto 2", rem_text)
                self.assertIn("Texto 3", rem_text)
                with self.assertRaisesRegex(ValueError, "todas"):
                    docx_operations.remove_sections(doc_a, "vazio", "1-3", split_mode="Título 1")

                extracted = docx_operations.extract_sections(doc_a, "so_2_3", "2-3", split_mode="Título 1")
                ext_text = "\n".join(p.text for p in Document(extracted).paragraphs)
                self.assertNotIn("Texto 1", ext_text)
                self.assertIn("Texto 2", ext_text)
                self.assertIn("Texto 3", ext_text)

                reordered = docx_operations.organize_sections(doc_a, "inv", "3, 1", split_mode="Título 1")
                re_text = "\n".join(p.text for p in Document(reordered).paragraphs)
                self.assertLess(re_text.index("Texto 3"), re_text.index("Texto 1"))
                self.assertNotIn("Texto 2", re_text)

    def test_powerpoint_organize_operations(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            sd = Path(src_dir)
            od = Path(out_dir)
            deck_a = _make_pptx(sd / "a.pptx", ["Slide 1", "Slide 2", "Slide 3"])
            deck_b = _make_pptx(sd / "b.pptx", ["Slide B"])

            def _titles(p: Path) -> list[str]:
                return [s.shapes[0].text_frame.text for s in Presentation(p).slides]

            with patch.object(downloads.app_settings, "download_dir", return_value=od):
                merged = pptx_operations.merge_presentations([deck_a, deck_b], "merged")
                self.assertEqual(_titles(merged), ["Slide 1", "Slide 2", "Slide 3", "Slide B"])

                split_dir = pptx_operations.split_slides(deck_a, "slides_split", chunk_size="1")
                parts = sorted(split_dir.glob("*.pptx"))
                self.assertEqual(len(parts), 3)
                self.assertEqual(_titles(parts[1]), ["Slide 2"])

                removed = pptx_operations.remove_slides(deck_a, "sem_2", "2")
                self.assertEqual(_titles(removed), ["Slide 1", "Slide 3"])
                with self.assertRaisesRegex(ValueError, "todos"):
                    pptx_operations.remove_slides(deck_a, "vazio", "1-3")

                extracted = pptx_operations.extract_slides(deck_a, "so_1_3", "1, 3")
                self.assertEqual(_titles(extracted), ["Slide 1", "Slide 3"])

                reordered = pptx_operations.organize_slides(deck_a, "reord", "3, 1, 1")
                self.assertEqual(_titles(reordered), ["Slide 3", "Slide 1", "Slide 1"])

    def test_organize_preview_apis_for_office_files(self):
        import webapp
        from openpyxl import Workbook

        api = webapp.WebApi()
        with tempfile.TemporaryDirectory() as src_dir:
            sd = Path(src_dir)
            doc_path = _make_docx(sd / "sec.docx", [("Intro", "Texto A"), ("Fim", "Texto B")])
            deck_path = _make_pptx(sd / "deck.pptx", ["Capa", "Corpo"])
            xlsx_path = sd / "plan.xlsx"
            wb = Workbook()
            ws1 = wb.active
            ws1.title = "Resumo"
            ws1.append(["Item", "Qtd"])
            ws1.append(["A", 1])
            ws2 = wb.create_sheet("Detalhes")
            ws2.append(["Nota", "OK"])
            wb.save(xlsx_path)

            docx_prev = api.docx_sections_preview(str(doc_path), "Título 1")
            self.assertEqual(docx_prev["section_count"], 2)
            self.assertEqual(docx_prev["sections"][0]["title"], "Intro")
            self.assertIn("Texto B", docx_prev["sections"][1]["html"])

            pptx_prev = api.pptx_slides_preview(str(deck_path))
            self.assertEqual(pptx_prev["slide_count"], 2)
            self.assertEqual(pptx_prev["slides"][0]["title"], "Capa")
            self.assertIn("Corpo", pptx_prev["slides"][1]["html"])

            xlsx_prev = api.xlsx_sheets_preview(str(xlsx_path))
            self.assertEqual(xlsx_prev["sheet_count"], 2)
            self.assertEqual([s["title"] for s in xlsx_prev["sheets"]], ["Resumo", "Detalhes"])

    def test_word_extended_split_modes(self):
        from docx.oxml import OxmlElement

        with tempfile.TemporaryDirectory() as src_dir:
            sd = Path(src_dir)
            doc = Document()
            doc.add_heading("Cap 1", level=1)
            doc.add_heading("Sub 1.1", level=2)
            p_break = doc.add_paragraph()
            r1 = p_break.add_run("Antes da quebra. ")
            r2 = p_break.add_run()
            r2._r.append(OxmlElement("w:lastRenderedPageBreak"))
            p_break.add_run("Depois da quebra.")
            doc.add_heading("Sub 1.2", level=2)
            doc.add_paragraph("")
            tbl = doc.add_table(rows=1, cols=2)
            tbl.cell(0, 0).text = "A"
            tbl.cell(0, 1).text = "B"
            doc.add_heading("Detalhe", level=3)
            doc.add_paragraph("Texto final.")
            path = sd / "modos.docx"
            doc.save(path)

            loaded = Document(path)
            self.assertGreaterEqual(len(docx_operations._docx_sections(loaded, "Páginas do Word")), 2)
            self.assertEqual(len(docx_operations._docx_sections(loaded, "Título 2")), 3)
            self.assertEqual(len(docx_operations._docx_sections(loaded, "Título 3")), 2)
            self.assertGreaterEqual(len(docx_operations._docx_sections(loaded, "Qualquer título (1-3)")), 4)
            self.assertGreaterEqual(len(docx_operations._docx_sections(loaded, "Por tabela")), 3)
            self.assertGreaterEqual(len(docx_operations._docx_sections(loaded, "Por parágrafo")), 6)
            self.assertGreaterEqual(len(docx_operations._docx_sections(loaded, "Linha em branco")), 2)


if __name__ == "__main__":
    unittest.main()
