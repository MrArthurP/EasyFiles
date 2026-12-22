import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf
from docx import Document

_ROOT = Path(__file__).resolve().parents[1]
for _folder in ("main", "pdf", "word", "powerpoint", "excel", "convert", "pipeline"):
    sys.path.insert(0, str(_ROOT / _folder))

import catalog
import downloads
import pipeline_engine as pipeline


class PipelineTests(unittest.TestCase):
    def test_every_catalog_operation_has_pipeline_spec(self):
        self.assertEqual(set(pipeline._OPERATION_SPECS), set(catalog.OPERATIONS))
        cat_data = pipeline.get_pipeline_catalog()
        op_ids = {item["id"] for item in cat_data["operations"]}
        self.assertEqual(op_ids, set(catalog.OPERATIONS))

    def test_validates_compatible_and_incompatible_transitions(self):
        valid = pipeline.validate_pipeline([
            {"op_id": "word_to_pdf", "values": {}},
            {"op_id": "crop", "values": {"mode": "Automático", "margins": "10, 10, 10, 10"}},
            {"op_id": "rotate", "values": {"degrees": "90"}},
            {"op_id": "protect", "values": {"password": "abc", "confirm": "abc"}},
        ])
        self.assertTrue(valid["valid"])
        self.assertEqual(valid["final_output_type"], "pdf")
        self.assertEqual(len(valid["transitions"]), 3)
        self.assertTrue(all(t["compatible"] for t in valid["transitions"]))

        # Dynamic table format: pdf_tables(md) -> markdown_to_html -> html_to_pdf
        dyn_valid = pipeline.validate_pipeline([
            {"op_id": "pdf_tables", "values": {"format": "md"}},
            {"op_id": "markdown_to_html", "values": {}},
            {"op_id": "html_to_pdf", "values": {}},
        ])
        self.assertTrue(dyn_valid["valid"])
        self.assertEqual(dyn_valid["final_output_type"], "pdf")

        # Invalid: extract_text (.txt) -> rotate (requires .pdf)
        invalid = pipeline.validate_pipeline([
            {"op_id": "extract_text", "values": {}},
            {"op_id": "rotate", "values": {"degrees": "90"}},
        ])
        self.assertFalse(invalid["valid"])
        self.assertEqual(invalid["issues"][0]["step_index"], 1)
        self.assertFalse(invalid["transitions"][0]["compatible"])

    def test_executes_multi_step_pdf_pipeline_keeping_only_final_output_in_downloads(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src_path = Path(src_dir) / "documento.pdf"
            doc = pymupdf.open()
            page = doc.new_page(width=595, height=842)
            page.insert_text((72, 100), "Contrato confidencial EasyFiles")
            doc.save(src_path)
            doc.close()

            dl_dir = Path(out_dir)
            progress_events: list[tuple[str, int | None]] = []

            with patch.object(downloads.app_settings, "download_dir", return_value=dl_dir):
                final_path = pipeline.execute_pipeline(
                    [str(src_path)],
                    [
                        {"op_id": "crop", "values": {"mode": "Automático", "margins": "10, 10, 10, 10"}},
                        {"op_id": "rotate", "values": {"degrees": "90", "pages": "1"}},
                        {"op_id": "watermark", "values": {"text": "RASCUNHO", "pattern": "Diagonal (centro)"}},
                        {"op_id": "page_numbers", "values": {"position": "Inferior centro", "size": "12"}},
                    ],
                    output_name="contrato_processado",
                    progress_callback=lambda msg, pct=None: progress_events.append((msg, pct)),
                )

            self.assertEqual(final_path.parent, dl_dir)
            self.assertEqual(final_path.name, "contrato_processado.pdf")
            self.assertTrue(final_path.is_file())
            # Intermediate step files must NOT leak into Downloads
            self.assertEqual([p.name for p in dl_dir.iterdir()], ["contrato_processado.pdf"])
            self.assertGreaterEqual(len(progress_events), 4)
            self.assertEqual(progress_events[-1][1], 100)

            with pymupdf.open(final_path) as result_doc:
                self.assertEqual(result_doc.page_count, 1)
                # Page was cropped then rotated 90deg clockwise -> wider than tall
                rect = result_doc[0].rect
                self.assertGreater(rect.width, rect.height)
                text = result_doc[0].get_text()
                self.assertIn("Contrato confidencial EasyFiles", text)
                self.assertIn("1", text)

    def test_executes_word_to_markdown_to_html_pipeline(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            docx_path = Path(src_dir) / "nota.docx"
            doc = Document()
            doc.add_heading("Título Pipeline", level=1)
            doc.add_paragraph("Conteúdo convertido em cadeia.")
            doc.save(docx_path)

            dl_dir = Path(out_dir)
            with patch.object(downloads.app_settings, "download_dir", return_value=dl_dir):
                final_path = pipeline.execute_pipeline(
                    [str(docx_path)],
                    [
                        {"op_id": "word_replace", "values": {"find": "cadeia", "replace": "pipeline"}},
                        {"op_id": "word_to_markdown", "values": {}},
                        {"op_id": "markdown_to_html", "values": {}},
                    ],
                    output_name="nota_final",
                )

            self.assertTrue(final_path.is_file())
            self.assertEqual(final_path.name, "nota_final.html")
            html_content = final_path.read_text(encoding="utf-8")
            self.assertIn("Título Pipeline", html_content)
            self.assertIn("pipeline", html_content)
            self.assertEqual([p.name for p in dl_dir.iterdir()], ["nota_final.html"])

    def test_executes_split_then_merge_folder_pipeline(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            pdf_path = Path(src_dir) / "duas_paginas.pdf"
            doc = pymupdf.open()
            doc.new_page().insert_text((60, 80), "Pagina Um")
            doc.new_page().insert_text((60, 80), "Pagina Dois")
            doc.save(pdf_path)
            doc.close()

            dl_dir = Path(out_dir)
            with patch.object(downloads.app_settings, "download_dir", return_value=dl_dir):
                final_path = pipeline.execute_pipeline(
                    [str(pdf_path)],
                    [
                        {"op_id": "split", "values": {"pages": ""}},
                        {"op_id": "merge", "values": {}},
                    ],
                    output_name="reunido",
                )

            self.assertEqual(final_path.name, "reunido.pdf")
            with pymupdf.open(final_path) as out_doc:
                self.assertEqual(out_doc.page_count, 2)

    def test_save_list_update_and_delete_pipelines(self):
        import os

        with tempfile.TemporaryDirectory() as appdata_dir:
            with patch.dict(os.environ, {"APPDATA": appdata_dir}):
                self.assertEqual(pipeline.list_saved_pipelines(), [])

                with self.assertRaisesRegex(ValueError, "nome"):
                    pipeline.save_pipeline_record({"name": "  ", "steps": [{"op_id": "rotate", "values": {}}]})

                created = pipeline.save_pipeline_record({
                    "name": "Contrato PDF",
                    "icon": "rocket",
                    "steps": [
                        {"op_id": "crop", "values": {"mode": "Automático", "margins": "10, 10, 10, 10"}},
                        {"op_id": "rotate", "values": {"degrees": "90"}},
                    ],
                    "output_name": "contrato_ok",
                })
                self.assertTrue(created["id"])
                self.assertEqual(created["icon"], "rocket")
                self.assertEqual(created["color"], "pdf")
                self.assertEqual(len(pipeline.list_saved_pipelines()), 1)

                updated = pipeline.save_pipeline_record({
                    "id": created["id"],
                    "name": "Contrato Editado",
                    "icon": "bolt",
                    "steps": [
                        {"op_id": "crop", "values": {"mode": "Automático", "margins": "5, 5, 5, 5"}},
                    ],
                    "output_name": "contrato_v2",
                })
                self.assertEqual(updated["id"], created["id"])
                listed = pipeline.list_saved_pipelines()
                self.assertEqual(len(listed), 1)
                self.assertEqual(listed[0]["name"], "Contrato Editado")
                self.assertEqual(listed[0]["icon"], "bolt")
                self.assertEqual(listed[0]["steps"][0]["values"]["margins"], "5, 5, 5, 5")

                # Duplicate name + exact same icon must be rejected
                with self.assertRaisesRegex(ValueError, "mesmo ícone"):
                    pipeline.save_pipeline_record({
                        "name": "Contrato Editado",
                        "icon": "bolt",
                        "steps": [{"op_id": "rotate", "values": {"degrees": "90"}}],
                    })

                # Same name with a different icon IS allowed
                second = pipeline.save_pipeline_record({
                    "name": "Contrato Editado",
                    "icon": "star",
                    "steps": [{"op_id": "rotate", "values": {"degrees": "90"}}],
                })
                self.assertEqual(len(pipeline.list_saved_pipelines()), 2)

                # Updating the record keeping its own name + icon works
                same_self = pipeline.save_pipeline_record({
                    "id": created["id"],
                    "name": "Contrato Editado",
                    "icon": "bolt",
                    "steps": [{"op_id": "rotate", "values": {"degrees": "180"}}],
                })
                self.assertEqual(same_self["id"], created["id"])

                pipeline.delete_pipeline_record(second["id"])
                remaining = pipeline.delete_pipeline_record(created["id"])
                self.assertEqual(remaining, [])
                self.assertEqual(pipeline.list_saved_pipelines(), [])

    def test_executes_csv_to_excel_redact_pipeline(self):
        import openpyxl

        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            csv_path = Path(src_dir) / "clientes.csv"
            csv_path.write_text("Nome;CPF;Email\nAna;529.982.247-25;ana@empresa.com\n", encoding="utf-8")
            dl_dir = Path(out_dir)
            with patch.object(downloads.app_settings, "download_dir", return_value=dl_dir):
                final_path = pipeline.execute_pipeline(
                    [str(csv_path)],
                    [
                        {"op_id": "csv_to_excel", "values": {}},
                        {"op_id": "excel_redact", "values": {"entities": "cpf,email"}},
                    ],
                    output_name="clientes_anon",
                )
            self.assertEqual(final_path.name, "clientes_anon.xlsx")
            self.assertEqual([p.name for p in dl_dir.iterdir()], ["clientes_anon.xlsx"])
            wb = openpyxl.load_workbook(final_path)
            ws = wb.active
            self.assertNotIn("529.982.247-25", str(ws["B2"].value))
            self.assertNotIn("ana@empresa.com", str(ws["C2"].value))
            wb.close()

    def test_interactive_ops_and_pause_resume_segments(self):
        expected_interactive = {
            "crop",
            "redact",
            "sign",
            "organize_pages",
            "word_redact",
            "excel_redact",
            "image_crop",
            "image_resize",
            "image_rotate",
        }
        self.assertEqual(pipeline.INTERACTIVE_OPS, expected_interactive)
        cat_ops = {op["id"]: op for op in pipeline.get_pipeline_catalog()["operations"]}
        for op_id in expected_interactive:
            self.assertTrue(cat_ops[op_id]["interactive"], op_id)
        self.assertFalse(cat_ops["rotate"]["interactive"])

        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir, tempfile.TemporaryDirectory() as tmp_session:
            pdf_path = Path(src_dir) / "fluxo.pdf"
            doc_src = pymupdf.open()
            doc_src.new_page().insert_text((72, 72), "Pagina 1")
            doc_src.new_page().insert_text((72, 72), "Pagina 2")
            doc_src.save(pdf_path)
            doc_src.close()
            dl_dir = Path(out_dir)
            session_dir = Path(tmp_session)
            with patch.object(downloads.app_settings, "download_dir", return_value=dl_dir):
                # Segment 1 (auto rotate before manual sign) stays in session temp dir
                mid_path = pipeline.execute_pipeline(
                    [str(pdf_path)],
                    [{"op_id": "rotate", "values": {"degrees": "90"}}],
                    final_output=False,
                    temp_dir=session_dir,
                )
                self.assertTrue(mid_path.is_file())
                self.assertTrue(str(mid_path).startswith(str(session_dir)))
                self.assertEqual(list(dl_dir.iterdir()), [])

                # Segment 2 (confirmed manual organize_pages) saves only the final output to Downloads
                final_path = pipeline.execute_pipeline(
                    [str(mid_path)],
                    [{"op_id": "organize_pages", "values": {"mode": "Manual", "order": "2, 1"}}],
                    output_name="fluxo_interativo",
                    final_output=True,
                    temp_dir=session_dir,
                )
                self.assertEqual(final_path.name, "fluxo_interativo.pdf")
                self.assertEqual([p.name for p in dl_dir.iterdir()], ["fluxo_interativo.pdf"])
                with pymupdf.open(final_path) as doc:
                    self.assertEqual(doc.page_count, 2)

    def test_multifile_fan_in_fan_out_and_file_progress(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src = Path(src_dir)
            dl_dir = Path(out_dir)

            def _make(name: str, pages: int) -> Path:
                p = src / name
                d = pymupdf.open()
                for i in range(pages):
                    d.new_page().insert_text((72, 72), f"{name} p{i + 1}")
                d.save(p)
                d.close()
                return p

            p1 = _make("a.pdf", 1)
            p2 = _make("b.pdf", 1)
            p3 = _make("c.pdf", 1)
            multi = _make("multi.pdf", 3)

            # Single-input step validates cleanly with multiple files (except pair ops)
            self.assertTrue(
                pipeline.validate_pipeline([{"op_id": "rotate", "values": {"degrees": "90"}}], [str(p1), str(p2)])["valid"]
            )
            self.assertFalse(
                pipeline.validate_pipeline([{"op_id": "compare", "values": {}}], [str(p1), str(p2), str(p3)])["valid"]
            )
            self.assertTrue(
                pipeline.validate_pipeline([{"op_id": "split", "values": {}}, {"op_id": "rotate", "values": {}}, {"op_id": "merge", "values": {}}])["valid"]
            )

            with patch.object(downloads.app_settings, "download_dir", return_value=dl_dir):
                # 1) N -> N -> 1 (rotate 3 PDFs individually, then merge into 1 PDF)
                file_events_1: list[tuple[int, int, str]] = []
                out_1 = pipeline.execute_pipeline(
                    [str(p1), str(p2), str(p3)],
                    [
                        {"op_id": "rotate", "values": {"degrees": "90"}},
                        {"op_id": "merge", "values": {}},
                    ],
                    output_name="junto_3",
                    file_progress_callback=lambda d, t, lbl: file_events_1.append((d, t, lbl)),
                )
                self.assertTrue(out_1.is_file())
                self.assertEqual(out_1.name, "junto_3.pdf")
                with pymupdf.open(out_1) as doc:
                    self.assertEqual(doc.page_count, 3)
                self.assertTrue(any(d == 3 and t == 3 for d, t, _ in file_events_1))
                self.assertTrue(any("1 arquivo gerado" in lbl for _, _, lbl in file_events_1))

                # 2) N -> N -> N (rotate + compress 2 PDFs into a single batch subfolder)
                file_events_2: list[tuple[int, int, str]] = []
                out_2 = pipeline.execute_pipeline(
                    [str(p1), str(p2)],
                    [
                        {"op_id": "rotate", "values": {"degrees": "180"}},
                        {"op_id": "compress", "values": {"level": "Recomendada"}},
                    ],
                    output_name="lote_pdf",
                    file_progress_callback=lambda d, t, lbl: file_events_2.append((d, t, lbl)),
                )
                self.assertTrue(out_2.is_dir())
                self.assertEqual(len(list(out_2.glob("*.pdf"))), 2)
                self.assertTrue(any("2 de 2" in lbl for _, _, lbl in file_events_2))

                # 3) 1 -> N -> N -> 1 (split 3-page PDF, rotate each page, merge back into 1 PDF)
                out_3 = pipeline.execute_pipeline(
                    [str(multi)],
                    [
                        {"op_id": "split", "values": {}},
                        {"op_id": "rotate", "values": {"degrees": "90"}},
                        {"op_id": "merge", "values": {}},
                    ],
                    output_name="roundtrip",
                )
                self.assertTrue(out_3.is_file())
                with pymupdf.open(out_3) as doc:
                    self.assertEqual(doc.page_count, 3)

                # 4) N -> 1 -> N (merge 2 PDFs, then split into folder of pages)
                out_4 = pipeline.execute_pipeline(
                    [str(p1), str(p2)],
                    [
                        {"op_id": "merge", "values": {}},
                        {"op_id": "split", "values": {}},
                    ],
                    output_name="paginas_finais",
                )
                self.assertTrue(out_4.is_dir())
                self.assertEqual(len(list(out_4.glob("*.pdf"))), 2)


if __name__ == "__main__":
    unittest.main()
