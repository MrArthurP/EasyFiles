import json
import sys
import tempfile
import unittest
from datetime import date, time
from pathlib import Path
from unittest.mock import patch

from docx import Document
from openpyxl import Workbook, load_workbook
from openpyxl.drawing.image import Image as XLImage
from PIL import Image

_ROOT = Path(__file__).resolve().parents[1]
for _folder in ("main", "pdf", "word", "powerpoint", "excel", "convert", "pipeline"):
    sys.path.insert(0, str(_ROOT / _folder))

import catalog
import conversions
import docx_operations
import downloads
import excel_operations


def _make_workbook(path: Path, sheets: dict[str, list[list[object]]]) -> Path:
    wb = Workbook()
    wb.remove(wb.active)
    for title, rows in sheets.items():
        ws = wb.create_sheet(title=title)
        for r in rows:
            ws.append(r)
    wb.save(path)
    wb.close()
    return path


class ExcelAndImagesTests(unittest.TestCase):
    def test_catalog_includes_approved_categories_and_excludes_forbidden_excel_ops(self):
        top_ids = [cat.id for cat in catalog.CATEGORIES]
        self.assertEqual(top_ids, ["organize", "optimize", "edit", "security", "extract", "conversor"])
        self.assertIn("excel_merge", catalog.OPERATIONS)
        self.assertIn("image_compress", catalog.OPERATIONS)
        self.assertIn("word_strip_metadata", catalog.OPERATIONS)
        self.assertIn("csv_to_excel", catalog.OPERATIONS)
        self.assertIn("json_to_excel", catalog.OPERATIONS)
        self.assertIn("json_format", catalog.OPERATIONS)
        for forbidden in ("excel_replace", "excel_clean", "excel_deduplicate", "excel_dedupe"):
            self.assertNotIn(forbidden, catalog.OPERATIONS)

    def test_merge_workbooks_separate_sheets_and_stack_rows(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src1 = _make_workbook(Path(src_dir) / "jan.xlsx", {"Vendas": [["Item", "Qtd"], ["Caneta", 3]]})
            src2 = _make_workbook(Path(src_dir) / "fev.xlsx", {"Vendas": [["Item", "Qtd"], ["Caderno", 5]]})

            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                merged_tabs = excel_operations.merge_workbooks([src1, src2], "abas.xlsx", "Abas separadas")
                merged_rows = excel_operations.merge_workbooks([src1, src2], "linhas.xlsx", "Empilhar linhas")

            wb_tabs = load_workbook(merged_tabs)
            self.assertEqual(len(wb_tabs.sheetnames), 2)
            self.assertEqual(wb_tabs.sheetnames[0], "Vendas")
            self.assertIn("Vendas (2)", wb_tabs.sheetnames[1])
            wb_tabs.close()

            wb_rows = load_workbook(merged_rows)
            ws = wb_rows["Consolidado"]
            values = list(ws.iter_rows(values_only=True))
            self.assertEqual(values, [("Item", "Qtd"), ("Caneta", 3), ("Caderno", 5)])
            wb_rows.close()

    def test_split_remove_and_extract_sheets(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src = _make_workbook(
                Path(src_dir) / "livro.xlsx",
                {
                    "Resumo": [["Total", 10]],
                    "Vendas": [["Item", "Qtd"], ["A", 1]],
                    "Notas": [["Obs", "ok"]],
                },
            )
            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                folder = excel_operations.split_workbook(src, "abas_separadas")
                removed = excel_operations.remove_sheets(src, "2", "sem_vendas.xlsx")
                extracted = excel_operations.extract_sheets(src, "Notas, 1", "selecionadas.xlsx")

            self.assertEqual(sorted(p.name for p in folder.iterdir()), ["01_Resumo.xlsx", "02_Vendas.xlsx", "03_Notas.xlsx"])
            wb_rem = load_workbook(removed)
            self.assertEqual(wb_rem.sheetnames, ["Resumo", "Notas"])
            wb_rem.close()

            wb_ext = load_workbook(extracted)
            self.assertEqual(wb_ext.sheetnames, ["Notas", "Resumo"])
            wb_ext.close()

            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                with self.assertRaisesRegex(ValueError, "remover todas"):
                    excel_operations.remove_sheets(src, "1-3", "erro.xlsx")

    def test_compare_redact_and_extract_images(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src1 = _make_workbook(
                Path(src_dir) / "v1.xlsx",
                {"Dados": [["Nome", "Valor"], ["Ana", 100]]},
            )
            src2 = _make_workbook(
                Path(src_dir) / "v2.xlsx",
                {"Dados": [["Nome", "Valor"], ["Ana", 250]]},
            )

            sensitive = _make_workbook(
                Path(src_dir) / "sigiloso.xlsx",
                {
                    "Clientes": [
                        ["Info", "Formula"],
                        ["CPF 529.982.247-25 e contato@empresa.com", "=SUM(B2:B2)"],
                    ],
                },
            )

            img_file = Path(src_dir) / "logo.png"
            Image.new("RGB", (40, 20), color=(220, 40, 40)).save(img_file)
            img_wb = Workbook()
            ws = img_wb.active
            ws.add_image(XLImage(str(img_file)), "A1")
            with_img = Path(src_dir) / "com_imagem.xlsx"
            img_wb.save(with_img)
            img_wb.close()

            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                diff_html = excel_operations.compare_workbooks(src1, src2, "diff.html")
                redacted = excel_operations.redact_workbook(sensitive, "cpf,email", "anon.xlsx")
                img_folder = excel_operations.extract_images(with_img, "imgs_excel", "webp")

            diff_text = diff_html.read_text(encoding="utf-8")
            self.assertIn("Dados", diff_text)
            self.assertIn("diff_chg", diff_text)
            self.assertIn(">25<", diff_text)

            wb_red = load_workbook(redacted, data_only=False)
            ws_red = wb_red["Clientes"]
            self.assertNotIn("529.982.247-25", str(ws_red["A2"].value))
            self.assertNotIn("contato@empresa.com", str(ws_red["A2"].value))
            self.assertEqual(ws_red["B2"].value, "=SUM(B2:B2)")
            wb_red.close()

            extracted_imgs = list(img_folder.iterdir())
            self.assertEqual(len(extracted_imgs), 1)
            self.assertEqual(extracted_imgs[0].suffix.lower(), ".webp")

    def test_word_strip_metadata_and_csv_json_conversions(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            doc_path = Path(src_dir) / "relatorio.docx"
            doc = Document()
            doc.core_properties.author = "Autor Secreto"
            doc.core_properties.title = "Titulo Confidencial"
            doc.core_properties.keywords = "interno, rh"
            doc.add_paragraph("Conteúdo preservado")
            doc.save(doc_path)

            csv_path = Path(src_dir) / "dados.csv"
            csv_path.write_text("Produto;Preço\nCafé;19.90\n", encoding="utf-8")

            json_path = Path(src_dir) / "lista.json"
            json_path.write_text('[{"nome": "Bia", "idade": 30}]', encoding="utf-8")

            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                clean_doc = docx_operations.strip_metadata(doc_path, "limpo.docx")
                from_csv = conversions.csv_to_excel(csv_path, "csv_convertido.xlsx")
                from_json = conversions.json_to_excel(json_path, "json_convertido.xlsx")
                pretty = conversions.format_json(json_path, "bonito.json", "Formatar (identado)")
                mini = conversions.format_json(pretty, "compacto.json", "Minificar (compacto)")

            opened = Document(clean_doc)
            self.assertEqual(opened.core_properties.author, "")
            self.assertEqual(opened.core_properties.title, "")
            self.assertEqual(opened.core_properties.keywords, "")
            self.assertEqual([p.text for p in opened.paragraphs], ["Conteúdo preservado"])

            wb_csv = load_workbook(from_csv)
            self.assertEqual(list(wb_csv.active.iter_rows(values_only=True)), [("Produto", "Preço"), ("Café", "19.90")])
            wb_csv.close()

            wb_json = load_workbook(from_json)
            self.assertEqual(list(wb_json.active.iter_rows(values_only=True)), [("nome", "idade"), ("Bia", "30")])
            wb_json.close()

            pretty_text = pretty.read_text(encoding="utf-8")
            self.assertIn("\n  ", pretty_text)
            self.assertEqual(json.loads(pretty_text), [{"nome": "Bia", "idade": 30}])
            mini_text = mini.read_text(encoding="utf-8").strip()
            self.assertNotIn("\n", mini_text)
            self.assertEqual(mini_text, '[{"nome":"Bia","idade":30}]')

    def test_image_compress_resize_rotate_and_strip_metadata(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src_jpg = Path(src_dir) / "foto.jpg"
            img = Image.new("RGB", (400, 200), color=(30, 120, 200))
            exif = img.getexif()
            exif[0x010E] = "Descricao secreta EXIF"
            img.save(src_jpg, format="JPEG", exif=exif, quality=95)

            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                compressed = conversions.image_compress([src_jpg], "comprimida", quality="60", max_width="200")
                resized = conversions.image_resize([src_jpg], "redimensionada", width="100", height="", keep_aspect="Sim")
                resized_ratio = conversions.image_resize([src_jpg], "redim_4_3", width="120", height="", keep_aspect="Sim", aspect_ratio="4:3")
                resized_square = conversions.image_resize([src_jpg], "redim_1_1", width="", height="", keep_aspect="Sim", aspect_ratio="1:1")
                rotated = conversions.image_rotate([src_jpg], "girada", "90° horário")
                cropped = conversions.image_crop(
                    [src_jpg],
                    "cortada",
                    crop_box=json.dumps({"x": 0.25, "y": 0.0, "width": 0.5, "height": 0.5}),
                    rotate_deg="90",
                    flip_h="Sim",
                )
                cropped_pct = conversions.image_crop([src_jpg], "cortada_pct", margins="10, 25, 10, 25")
                cleaned = conversions.image_strip_metadata([src_jpg], "sem_exif")

            with Image.open(compressed) as c_img:
                self.assertEqual(c_img.size, (200, 100))
            with Image.open(resized) as r_img:
                self.assertEqual(r_img.size, (100, 50))
            with Image.open(resized_ratio) as rr_img:
                self.assertEqual(rr_img.size, (120, 90))
            with Image.open(resized_square) as rs_img:
                self.assertEqual(rs_img.size, (200, 200))
            with Image.open(rotated) as rot_img:
                self.assertEqual(rot_img.size, (200, 400))
            with Image.open(cropped) as cr_img:
                # 400x200 rotated 90 deg -> 200x400, cropped to 50%x50% -> 100x200
                self.assertEqual(cr_img.size, (100, 200))
            with Image.open(cropped_pct) as cp_img:
                self.assertEqual(cp_img.size, (320, 100))
            with Image.open(cleaned) as cl_img:
                self.assertEqual(len(cl_img.getexif()), 0)

    def test_excel_redact_handles_headers_dates_times_numeric_cpfs_and_errors(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src = _make_workbook(
                Path(src_dir) / "cadastros.xlsx",
                {
                    "Pessoas": [
                        ["Nome", "CPF", "Data de Nascimento", "Horário", "Telefone", "Valor", "Fórmula"],
                        ["Maria Silva", 52998224725, date(1992, 8, 15), time(14, 30), 11987654321, 1500, "=SUM(F2:F2)"],
                        ["Ana", "123.456.789-00", "01/02/1988", "09:15", "11 91234-5678", 250, "ok"],
                    ],
                    "SnakeCase": [
                        ["nome_completo", "cpf_titular", "data_nascimento", "email_contato"],
                        ["João Pereira", 123456789, date(1985, 5, 10), "joao@exemplo.com.br"],
                    ],
                },
            )
            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                redacted = excel_operations.redact_workbook(
                    src, "person,cpf,birth_date,time,phone", "cadastros_anon.xlsx",
                )
                with self.assertRaisesRegex(ValueError, "ao menos um tipo"):
                    excel_operations.redact_workbook(src, "", "vazio.xlsx")
                with self.assertRaisesRegex(ValueError, "nenhum dado sensível"):
                    excel_operations.redact_workbook(src, "cnpj", "sem_cnpj.xlsx")

            wb = load_workbook(redacted, data_only=False)
            ws = wb["Pessoas"]
            # Header row preserved
            self.assertEqual(ws["A1"].value, "Nome")
            self.assertEqual(ws["B1"].value, "CPF")
            # Strings, numbers, dates and times under sensitive columns redacted
            self.assertNotIn("Maria Silva", str(ws["A2"].value))
            self.assertNotIn("52998224725", str(ws["B2"].value))
            self.assertNotIn("1992", str(ws["C2"].value))
            self.assertNotIn("14:30", str(ws["D2"].value))
            self.assertNotIn("11987654321", str(ws["E2"].value))
            self.assertEqual(ws["F2"].value, 1500)  # numbers entity wasn't selected
            self.assertEqual(ws["G2"].value, "=SUM(F2:F2)")
            self.assertNotIn("Ana", str(ws["A3"].value))
            self.assertNotIn("123.456.789-00", str(ws["B3"].value))

            ws_snake = wb["SnakeCase"]
            self.assertEqual(ws_snake["A1"].value, "nome_completo")
            self.assertNotIn("João", str(ws_snake["A2"].value))
            self.assertNotIn("123456789", str(ws_snake["B2"].value))
            self.assertNotIn("1985", str(ws_snake["C2"].value))
            wb.close()

    def test_word_redact_automatic_and_manual_preserves_formatting(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src = Path(src_dir) / "contrato.docx"
            doc = Document()
            p = doc.add_paragraph()
            r1 = p.add_run("Cliente: ")
            r1.bold = True
            r2 = p.add_run("Maria Aparecida, CPF 529.")
            r2.italic = True
            p.add_run("982.247-25, email maria@empresa.com")
            tbl = doc.add_table(rows=1, cols=2)
            tbl.cell(0, 0).text = "Projeto"
            tbl.cell(0, 1).text = "Confidencial ABC"
            doc.save(src)

            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                auto_out = docx_operations.redact_docx(
                    src, "contrato_auto.docx", mode="Automático", entities="cpf,email,person",
                )
                man_out = docx_operations.redact_docx(
                    src, "contrato_manual.docx", mode="Manual", terms=["Confidencial ABC", "529.982.247-25"],
                )
                with self.assertRaisesRegex(ValueError, "ao menos um trecho"):
                    docx_operations.redact_docx(src, "err1.docx", mode="Manual", terms=[])
                with self.assertRaisesRegex(ValueError, "nenhum trecho"):
                    docx_operations.redact_docx(src, "err2.docx", mode="Manual", terms=["Inexistente"])

            opened_auto = Document(auto_out)
            auto_text = opened_auto.paragraphs[0].text
            self.assertTrue(opened_auto.paragraphs[0].runs[0].bold)
            self.assertNotIn("529.982.247-25", auto_text)
            self.assertNotIn("maria@empresa.com", auto_text)
            self.assertNotIn("Maria Aparecida", auto_text)

            opened_man = Document(man_out)
            self.assertNotIn("529.982.247-25", opened_man.paragraphs[0].text)
            self.assertIn("maria@empresa.com", opened_man.paragraphs[0].text)
            self.assertNotIn("Confidencial ABC", opened_man.tables[0].cell(0, 1).text)
            self.assertEqual(opened_man.tables[0].cell(0, 0).text, "Projeto")

    def test_excel_redact_manual_cells_and_text_terms(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src = _make_workbook(
                Path(src_dir) / "manual.xlsx",
                {
                    "Aba1": [
                        ["Cliente", "Documento", "Observação"],
                        ["Maria Silva", 52998224725, "Contrato sigiloso XYZ"],
                        ["Pedro", "999", "Renovação ok"],
                    ],
                    "Aba2": [
                        ["Nota"],
                        ["Contato: Maria Silva"],
                    ],
                },
            )
            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                out = excel_operations.redact_workbook(
                    src,
                    "",
                    "manual_anon.xlsx",
                    mode="Manual",
                    terms=[
                        {"kind": "cell", "sheet": "Aba1", "cell": "B2"},
                        {"kind": "text", "text": "Maria Silva"},
                        {"kind": "text", "text": "sigiloso XYZ"},
                    ],
                )
                with self.assertRaisesRegex(ValueError, "ao menos uma célula"):
                    excel_operations.redact_workbook(src, "", "err1.xlsx", mode="Manual", terms=[])
                with self.assertRaisesRegex(ValueError, "nenhuma célula"):
                    excel_operations.redact_workbook(
                        src, "", "err2.xlsx", mode="Manual", terms=[{"kind": "text", "text": "INEXISTENTE"}],
                    )

            wb = load_workbook(out, data_only=False)
            self.assertNotIn("Maria Silva", str(wb["Aba1"]["A2"].value))
            self.assertNotIn("52998224725", str(wb["Aba1"]["B2"].value))
            self.assertIn("Contrato", str(wb["Aba1"]["C2"].value))
            self.assertNotIn("sigiloso XYZ", str(wb["Aba1"]["C2"].value))
            self.assertEqual(wb["Aba1"]["A3"].value, "Pedro")
            self.assertNotIn("Maria Silva", str(wb["Aba2"]["A2"].value))
            wb.close()


if __name__ == "__main__":
    unittest.main()
