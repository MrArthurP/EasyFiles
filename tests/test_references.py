import json
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

import pymupdf
from docx import Document
from pptx import Presentation

_ROOT = Path(__file__).resolve().parents[1]
for _folder in ("main", "pdf", "word", "powerpoint", "excel", "convert", "pipeline"):
    sys.path.insert(0, str(_ROOT / _folder))

import conversions
import references


class NewConversionsTests(unittest.TestCase):
    def test_txt_to_markdown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "notas.txt"
            src.write_text(
                "Titulo Principal\n================\n\nSubtitulo\n---------\n\n• Primeiro item\n• Segundo item\n\nParagrafo normal.\n",
                encoding="utf-8",
            )
            with patch.dict(os.environ, {"USERPROFILE": tmp}), patch("downloads.downloads_dir", return_value=root):
                out = conversions.txt_to_markdown(src, "notas.md")
            md = out.read_text(encoding="utf-8")
            self.assertIn("# Titulo Principal", md)
            self.assertIn("## Subtitulo", md)
            self.assertIn("- Primeiro item", md)
            self.assertIn("Paragrafo normal.", md)

    def test_csv_conversions_all_formats(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "dados.csv"
            src.write_text("Nome;Idade;Cidade\nAna;30;São Paulo\nBruno;25;Recife\n", encoding="utf-8")
            with patch("downloads.downloads_dir", return_value=root):
                js_out = conversions.csv_to_json(src, "dados.json")
                md_out = conversions.csv_to_markdown(src, "dados.md")
                html_out = conversions.csv_to_html(src, "dados.html")
                txt_out = conversions.csv_to_txt(src, "dados.txt")
                pdf_out = conversions.csv_to_pdf(src, "dados.pdf")

            payload = json.loads(js_out.read_text(encoding="utf-8"))
            self.assertTrue(payload)
            self.assertIn("Ana", js_out.read_text(encoding="utf-8"))
            self.assertIn("| Nome | Idade | Cidade |", md_out.read_text(encoding="utf-8"))
            self.assertIn("<table>", html_out.read_text(encoding="utf-8"))
            self.assertIn("Ana\t30\tSão Paulo", txt_out.read_text(encoding="utf-8"))
            with pymupdf.open(pdf_out) as doc:
                self.assertGreaterEqual(doc.page_count, 1)
                self.assertIn("Bruno", doc[0].get_text())

    def test_html_to_word_and_powerpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "relatorio.html"
            src.write_text(
                "<!doctype html><html><head><title>Relatório</title><style>.x{color:red}</style></head>"
                "<body><h1>Título Principal</h1>"
                "<p>Texto em <strong>negrito</strong> e <em>itálico</em>.</p>"
                "<ul><li>Item A</li><li>Item B</li></ul>"
                "<table><thead><tr><th>Col 1</th><th>Col 2</th></tr></thead>"
                "<tbody><tr><td>Val 1</td><td>Val 2</td></tr></tbody></table>"
                "</body></html>",
                encoding="utf-8",
            )
            with patch("downloads.downloads_dir", return_value=root):
                docx_out = conversions.html_to_word(src, "relatorio.docx")
                pptx_out = conversions.html_to_powerpoint(src, "relatorio.pptx")

            doc = Document(docx_out)
            full_text = "\n".join(p.text for p in doc.paragraphs)
            self.assertIn("Título Principal", full_text)
            self.assertIn("negrito", full_text)
            self.assertIn("Item A", full_text)
            self.assertEqual(len(doc.tables), 1)
            self.assertEqual(doc.tables[0].cell(0, 0).text.strip(), "Col 1")
            self.assertEqual(doc.tables[0].cell(1, 1).text.strip(), "Val 2")

            prs = Presentation(pptx_out)
            self.assertGreaterEqual(len(prs.slides), 1)
            self.assertGreater(len(prs.slides[0].shapes), 0)


class ReferencesExtractionTests(unittest.TestCase):
    def test_abnt_extraction_and_all_eight_export_formats(self):
        sample = (
            "1 Introdução\n"
            "Texto de exemplo com citação.\n\n"
            "Referências ............ 5\n\n"
            "REFERÊNCIAS\n\n"
            "SILVA, João A.; SOUZA, Maria B. Inteligência artificial na educação. "
            "Revista Brasileira de Informática, v. 12, n. 3, p. 45-60, 2022. "
            "DOI: 10.1000/j.rbie.2022.001.\n\n"
            "_____. Aprendizado de máquina aplicado. São Paulo: Editora Atlas, 2023. "
            "Disponível em: https://example.org/livro. Acesso em: 10 jan. 2024.\n\n"
            "APÊNDICE A\n"
            "Conteúdo adicional fora das referências.\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "artigo.txt"
            src.write_text(sample, encoding="utf-8")

            detected, entries = references.parse_references(src, style="Automático", layout="Automático")
            self.assertEqual(detected, "ABNT")
            self.assertEqual(len(entries), 2)
            self.assertEqual(entries[0].year, "2022")
            self.assertEqual(entries[0].doi, "10.1000/j.rbie.2022.001")
            self.assertEqual(entries[0].volume, "12")
            self.assertEqual(entries[0].issue, "3")
            self.assertEqual(entries[0].pages, "45-60")
            # Repeated author dash inherits previous authors.
            self.assertEqual(entries[1].authors, entries[0].authors)
            self.assertEqual(entries[1].url, "https://example.org/livro")
            self.assertIn("10 jan", entries[1].accessed)

            with patch("downloads.downloads_dir", return_value=root):
                outs = {
                    fmt: references.extract_references(src, f"refs_{fmt}", fmt=fmt, style="ABNT")
                    for fmt in references.REFERENCE_FORMATS
                }

            self.assertIn("@article{", outs["bib"].read_text(encoding="utf-8"))
            self.assertIn("10.1000/j.rbie.2022.001", outs["bib"].read_text(encoding="utf-8"))
            self.assertIn("SILVA, João A.", outs["txt"].read_text(encoding="utf-8"))
            self.assertIn("TY  - JOUR", outs["ris"].read_text(encoding="utf-8"))
            self.assertIn("ER  - ", outs["ris"].read_text(encoding="utf-8"))
            self.assertIn("PMID-", outs["nbib"].read_text(encoding="utf-8"))
            self.assertIn("%0 Journal Article", outs["enw"].read_text(encoding="utf-8"))

            xml_root = ET.fromstring(outs["xml"].read_text(encoding="utf-8"))
            self.assertTrue(xml_root.tag.endswith("modsCollection"))
            rdf_root = ET.fromstring(outs["rdf"].read_text(encoding="utf-8"))
            self.assertTrue(rdf_root.tag.endswith("RDF"))

            docx = Document(outs["docx"])
            self.assertEqual(docx.paragraphs[0].text, "REFERÊNCIAS")
            self.assertGreaterEqual(len(docx.paragraphs), 3)
            self.assertEqual(docx.paragraphs[1].paragraph_format.line_spacing, 1.0)
            self.assertTrue(any(r.bold for r in docx.paragraphs[1].runs))

    def test_apa_docx_with_italic_journal_and_hanging_indent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "apa.docx"
            doc = Document()
            doc.add_heading("Introduction", level=1)
            doc.add_paragraph("Body paragraph.")
            doc.add_heading("References", level=1)
            p1 = doc.add_paragraph()
            p1.add_run("Smith, J. A., & Doe, R. B. (2021). Deep learning for climate models. ")
            r_it = p1.add_run("Journal of Climate Science")
            r_it.italic = True
            p1.add_run(", 15(2), 100-120. https://doi.org/10.5555/jcs.2021.15")
            p2 = doc.add_paragraph("Brown, L. (2019). Statistical foundations. Academic Press.")
            doc.save(src)

            detected, entries = references.parse_references(src, style="Automático")
            self.assertEqual(detected, "APA")
            self.assertEqual(len(entries), 2)
            self.assertEqual(entries[0].year, "2021")
            self.assertIn("Journal of Climate Science", entries[0].container)
            self.assertEqual(entries[0].volume, "15")
            self.assertEqual(entries[0].issue, "2")
            self.assertEqual(entries[0].pages, "100-120")

            with patch("downloads.downloads_dir", return_value=root):
                out_docx = references.extract_references(src, "apa_refs", fmt="docx", style="APA")
            out_doc = Document(out_docx)
            self.assertEqual(out_doc.paragraphs[0].text, "References")
            # Hanging indent: negative first_line_indent.
            self.assertLess(out_doc.paragraphs[1].paragraph_format.first_line_indent, 0)
            self.assertTrue(any(r.italic for r in out_doc.paragraphs[1].runs))

    def test_ieee_and_vancouver_styles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ieee = root / "ieee.txt"
            ieee.write_text(
                "REFERENCES\n"
                '[1] A. B. Silva and C. D. Lima, "Neural networks for OCR," IEEE Trans. Pattern Anal., vol. 40, no. 2, pp. 10-20, 2020.\n'
                '[2] E. F. Costa, "Local document engines," Proc. Soft. Eng. Conf., pp. 50-55, 2023.\n',
                encoding="utf-8",
            )
            style_i, entries_i = references.parse_references(ieee)
            self.assertEqual(style_i, "IEEE")
            self.assertEqual(len(entries_i), 2)
            self.assertEqual(entries_i[0].title, "Neural networks for OCR")
            self.assertEqual(entries_i[0].volume, "40")
            self.assertEqual(entries_i[1].entry_type, "inproceedings")

            vanc = root / "vanc.txt"
            vanc.write_text(
                "References\n"
                "1. Silva AB, Souza CD. Clinical outcomes in telemetry. Med J. 2021;18(4):200-210.\n"
                "2. Oliveira EF. Diagnostic imaging standards. Lancet. 2022;19(1):12-19.\n",
                encoding="utf-8",
            )
            style_v, entries_v = references.parse_references(vanc)
            self.assertEqual(style_v, "Vancouver")
            self.assertEqual(len(entries_v), 2)

    def test_two_column_pdf_reading_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf_path = root / "two_col.pdf"
            doc = pymupdf.open()
            page = doc.new_page(width=595, height=842)
            page.insert_text((45, 70), "REFERENCES", fontsize=12)
            # Left column: [1] complete, [2] starts at bottom
            page.insert_textbox(
                pymupdf.Rect(45, 100, 280, 170),
                "[1] A. Silva, \"First paper on Bayesian models,\" Journal Alpha, vol. 1, pp. 1-10, 2020.",
                fontsize=9,
            )
            page.insert_textbox(
                pymupdf.Rect(45, 185, 280, 250),
                "[2] B. Souza, \"Second paper wrapping to",
                fontsize=9,
            )
            # Right column: continuation of [2], then [3]
            page.insert_textbox(
                pymupdf.Rect(315, 100, 550, 160),
                "right column,\" Journal Beta, vol. 2, pp. 11-20, 2021.",
                fontsize=9,
            )
            page.insert_textbox(
                pymupdf.Rect(315, 180, 550, 250),
                "[3] C. Lima, \"Third paper in right column,\" Journal Gamma, vol. 3, pp. 21-30, 2022.",
                fontsize=9,
            )
            doc.save(pdf_path)
            doc.close()

            style, entries = references.parse_references(pdf_path, style="Automático", layout="Automático")
            self.assertEqual(style, "IEEE")
            self.assertEqual(len(entries), 3)
            self.assertIn("First paper", entries[0].raw)
            self.assertIn("Second paper wrapping to right column", entries[1].raw)
            self.assertIn("Third paper", entries[2].raw)

    def test_missing_references_raises_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "sem_refs.txt"
            src.write_text("Apenas um texto qualquer sem lista bibliográfica.", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "nenhuma seção de referências"):
                references.parse_references(src)


if __name__ == "__main__":
    unittest.main()
