import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for _folder in ("main", "pdf", "word", "powerpoint", "excel", "convert", "pipeline"):
    sys.path.insert(0, str(ROOT / _folder))

import conversions
import downloads


class FileFormattersTests(unittest.TestCase):
    def test_format_xml_pretty_minify_and_validation(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src = Path(src_dir) / "dados.xml"
            src.write_text("<root><item id='1'>  Olá  </item><item id='2'><sub/></item></root>", encoding="utf-8")

            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                pretty = conversions.format_xml(src, "dados_pretty", "Formatar (indentado)")
                pretty_text = pretty.read_text(encoding="utf-8")
                self.assertTrue(pretty_text.startswith("<?xml "))
                self.assertIn("\n  <item", pretty_text)
                self.assertIn("Olá", pretty_text)

                mini = conversions.format_xml(src, "dados_mini", "Minificar (compacto)")
                mini_text = mini.read_text(encoding="utf-8").strip()
                self.assertIn("</item><item", mini_text)
                self.assertNotIn("\n  <item", mini_text)

                bad = Path(src_dir) / "quebrado.xml"
                bad.write_text("<root><unclosed></root>", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "XML inválido"):
                    conversions.format_xml(bad, "bad")

                entity_xml = Path(src_dir) / "entity.xml"
                entity_xml.write_text("<!DOCTYPE x [<!ENTITY a 'boom'>]><r>&a;</r>", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "ENTITY"):
                    conversions.format_xml(entity_xml, "ent")

    def test_format_html_pretty_minify_and_raw_blocks(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src = Path(src_dir) / "pagina.html"
            src.write_text(
                "<!doctype html><html><body><!-- nota --><div><p>Olá &amp; bem-vindo</p>"
                "<pre>linha 1\n  linha 2</pre><img src='a.png' alt='x'></div></body></html>",
                encoding="utf-8",
            )

            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                pretty = conversions.format_html(src, "pagina_fmt", "Formatar (indentado)")
                pretty_text = pretty.read_text(encoding="utf-8")
                self.assertIn("<!doctype html>\n", pretty_text)
                self.assertIn("    <p>\n", pretty_text)
                self.assertIn("linha 1\n  linha 2", pretty_text)
                self.assertIn("&amp;", pretty_text)
                self.assertIn("<!-- nota -->", pretty_text)

                mini = conversions.format_html(src, "pagina_min", "Minificar (compacto)")
                mini_text = mini.read_text(encoding="utf-8")
                self.assertNotIn("<!-- nota -->", mini_text)
                self.assertIn("linha 1\n  linha 2", mini_text)
                self.assertIn("<div><p>Olá &amp; bem-vindo</p>", mini_text)

    def test_format_csv_standardizes_and_validates(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src = Path(src_dir) / "tabela.csv"
            src.write_text("nome,cidade\nAna,Goiânia\nBruno,São Paulo\n", encoding="utf-8")

            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                out_semi = conversions.format_csv(
                    src,
                    "tabela_excel",
                    delimiter="Ponto e vírgula (;)",
                    encoding_mode="UTF-8 com BOM (Excel)",
                    line_ending="CRLF (Windows)",
                    quoting="Todos os campos",
                )
                raw = out_semi.read_bytes()
                self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
                decoded = raw.decode("utf-8-sig")
                self.assertIn("\r\n", decoded)
                self.assertIn('"nome";"cidade"', decoded)
                self.assertIn('"Ana";"Goiânia"', decoded)

                out_tsv = conversions.format_csv(src, "tabela_tsv", delimiter="Tab (\\t)", line_ending="LF (Unix)")
                self.assertEqual(out_tsv.suffix.lower(), ".tsv")
                self.assertIn("nome\tcidade\n", out_tsv.read_text(encoding="utf-8"))

                bad = Path(src_dir) / "ragged.csv"
                bad.write_text("a,b\n1,2,3\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "inconsistente"):
                    conversions.format_csv(bad, "bad")

    def test_format_markdown_preserves_code_and_aligns_tables(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src = Path(src_dir) / "doc.md"
            src.write_text(
                "# Título   \n\n\n"
                "Parágrafo\n"
                "* item 1\n"
                "+ item 2\n"
                "| Nome | Valor |\n"
                "| --- | ---: |\n"
                "| A | 10 |\n"
                "| Comprido | 200 |\n"
                "```python\n"
                "* nao_mudar   \n"
                "```\n",
                encoding="utf-8",
            )

            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                out = conversions.format_markdown(src, "doc_fmt", list_marker="Hífen (-)", align_tables="Sim")
                text = out.read_text(encoding="utf-8")
                self.assertIn("# Título\n\nParágrafo\n", text)
                self.assertIn("- item 1\n- item 2\n", text)
                self.assertIn("| Nome     | Valor |", text)
                self.assertIn("| -------- | ----: |", text)
                self.assertIn("| A        | 10    |", text)
                self.assertIn("* nao_mudar   ", text)

    def test_format_txt_cleans_whitespace_blank_lines_and_encoding(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src = Path(src_dir) / "notas.txt"
            src.write_text("\n\nLinha 1   \n\n\n\nLinha 2\t\n\n", encoding="utf-8")

            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                dedup = conversions.format_txt(
                    src, "notas_dedup", line_ending="CRLF (Windows)", encoding_mode="UTF-8", blank_lines="Reduzir duplicadas"
                )
                self.assertEqual(dedup.read_bytes(), b"Linha 1\r\n\r\nLinha 2\r\n")

                tight = conversions.format_txt(
                    src, "notas_tight", line_ending="LF (Unix)", encoding_mode="UTF-8 com BOM (Excel)", blank_lines="Remover todas"
                )
                raw = tight.read_bytes()
                self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
                self.assertEqual(raw.decode("utf-8-sig"), "Linha 1\nLinha 2\n")

    def test_expanded_document_conversions(self):
        from docx import Document
        from pptx import Presentation

        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            sd = Path(src_dir)
            od = Path(out_dir)

            # Word source
            docx_src = sd / "relatorio.docx"
            d = Document()
            d.add_heading("Introdução", level=1)
            d.add_paragraph("Conteúdo do documento Word.")
            d.save(docx_src)

            # PowerPoint source
            pptx_src = sd / "slides.pptx"
            prs = Presentation()
            s1 = prs.slides.add_slide(prs.slide_layouts[6])
            tb = s1.shapes.add_textbox(100000, 100000, 5000000, 1000000)
            tb.text_frame.text = "Título Slide"
            s1.notes_slide.notes_text_frame.text = "Nota importante"
            prs.save(pptx_src)

            # JSON / XML / TXT / MD / HTML sources
            json_src = sd / "items.json"
            json_src.write_text('[{"nome": "Ana", "idade": 30}, {"nome": "Beto", "idade": 25}]', encoding="utf-8")

            xml_src = sd / "items.xml"
            xml_src.write_text("<lista><item id='1'><nome>Ana</nome></item><item id='2'><nome>Beto</nome></item></lista>", encoding="utf-8")

            txt_src = sd / "texto.txt"
            txt_src.write_text("Primeiro parágrafo.\n\nSegundo parágrafo.", encoding="utf-8")

            md_src = sd / "artigo.md"
            md_src.write_text("# Slide Um\n\n- Ponto A\n- Ponto B\n\n## Slide Dois\n\nTexto **negrito**.", encoding="utf-8")

            html_src = sd / "pag.html"
            html_src.write_text("<html><body><h1>Cabeçalho</h1><p>Olá <b>mundo</b></p><ul><li>Um</li></ul></body></html>", encoding="utf-8")

            with patch.object(downloads.app_settings, "download_dir", return_value=od):
                self.assertIn("Introdução", conversions.word_to_html(docx_src, "w_html").read_text(encoding="utf-8"))
                self.assertIn("Conteúdo do documento Word.", conversions.word_to_txt(docx_src, "w_txt").read_text(encoding="utf-8"))
                w_pptx = conversions.word_to_powerpoint(docx_src, "w_pptx")
                self.assertEqual(len(Presentation(w_pptx).slides), 1)

                self.assertIn("Título Slide", conversions.powerpoint_to_html(pptx_src, "p_html").read_text(encoding="utf-8"))
                self.assertIn("Nota importante", conversions.powerpoint_to_markdown(pptx_src, "p_md").read_text(encoding="utf-8"))
                self.assertIn("=== Slide 1 ===", conversions.powerpoint_to_txt(pptx_src, "p_txt").read_text(encoding="utf-8"))
                self.assertTrue(conversions.powerpoint_to_word(pptx_src, "p_docx").is_file())

                self.assertIn("nome;idade", conversions.json_to_csv(json_src, "j_csv").read_text(encoding="utf-8"))
                self.assertIn("<nome>Ana</nome>", conversions.json_to_xml(json_src, "j_xml").read_text(encoding="utf-8"))
                self.assertIn("<table>", conversions.json_to_html(json_src, "j_html").read_text(encoding="utf-8"))
                self.assertIn("| nome | idade |", conversions.json_to_markdown(json_src, "j_md").read_text(encoding="utf-8"))
                self.assertGreater(conversions.json_to_pdf(json_src, "j_pdf").stat().st_size, 0)

                self.assertIn('"Ana"', conversions.xml_to_json(xml_src, "x_json").read_text(encoding="utf-8"))
                self.assertIn("Ana", conversions.xml_to_csv(xml_src, "x_csv").read_text(encoding="utf-8"))
                self.assertTrue(conversions.xml_to_excel(xml_src, "x_xlsx").is_file())
                self.assertIn("<table>", conversions.xml_to_html(xml_src, "x_html").read_text(encoding="utf-8"))
                self.assertIn("<nome>Ana</nome>", conversions.xml_to_txt(xml_src, "x_txt").read_text(encoding="utf-8"))
                self.assertGreater(conversions.xml_to_pdf(xml_src, "x_pdf").stat().st_size, 0)

                self.assertIn("<p>Primeiro parágrafo.</p>", conversions.txt_to_html(txt_src, "t_html").read_text(encoding="utf-8"))

                md_txt = conversions.markdown_to_txt(md_src, "m_txt").read_text(encoding="utf-8")
                self.assertIn("Slide Um", md_txt)
                self.assertNotIn("**", md_txt)
                self.assertEqual(len(Presentation(conversions.markdown_to_powerpoint(md_src, "m_pptx")).slides), 2)

                h_md = conversions.html_to_markdown(html_src, "h_md").read_text(encoding="utf-8")
                self.assertIn("# Cabeçalho", h_md)
                self.assertIn("**mundo**", h_md)
                self.assertIn("Cabeçalho", conversions.html_to_txt(html_src, "h_txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
