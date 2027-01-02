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

    def test_crop_manual_supports_normalized_boxes_and_rotated_pages(self):
        cropped = operations.crop_pdf(
            self.source,
            "manual_crop",
            crop_boxes={"all": {"x": 0.1, "y": 0.2, "width": 0.7, "height": 0.5}},
        )
        box = PdfReader(cropped).pages[0].cropbox
        self.assertAlmostEqual(float(box.left), 30.0, places=2)
        self.assertAlmostEqual(float(box.right), 240.0, places=2)
        self.assertAlmostEqual(float(box.top), 240.0, places=2)
        self.assertAlmostEqual(float(box.bottom), 90.0, places=2)

        rotated = self.root / "crop_rot.pdf"
        writer = PdfWriter()
        writer.add_page(PdfReader(self.source).pages[0])
        writer.pages[0].rotate(90)
        with rotated.open("wb") as file:
            writer.write(file)
        rot_cropped = operations.crop_pdf(
            rotated,
            "manual_crop_rot",
            crop_boxes={"pages": {"1": {"x": 0.1, "y": 0.0, "width": 0.9, "height": 1.0}}},
        )
        rot_box = PdfReader(rot_cropped).pages[0].cropbox
        self.assertAlmostEqual(float(rot_box.bottom), 30.0, places=2)
        self.assertAlmostEqual(float(rot_box.left), 0.0, places=2)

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

    def test_sign_supports_custom_fonts_png_and_multiple_manual_placements(self):
        placements = [
            {"page": 1, "x": 0.1, "y": 0.2, "width": 0.35, "height": 0.12},
            {"page": 1, "x": 0.5, "y": 0.7, "width": 0.35, "height": 0.12},
            {"page": 3, "x": 0.2, "y": 0.5, "width": 0.35, "height": 0.12},
        ]
        signed_text = operations.sign_pdf(
            self.source, "manual_texto", "João Conceição",
            font_name="Caneta (Ink Free)", placements=placements,
        )
        with pymupdf.open(signed_text) as doc:
            self.assertEqual(doc[0].get_text().count("João Conceição"), 2)
            self.assertEqual(doc[1].get_text().count("João Conceição"), 0)
            self.assertEqual(doc[2].get_text().count("João Conceição"), 1)

        sig_png = self.root / "assinatura.png"
        Image.new("RGBA", (120, 40), (10, 40, 160, 220)).save(sig_png)
        signed_png = operations.sign_pdf(
            self.source, "manual_png", image_path=sig_png,
            placements=[{"page": 2, "x": 0.2, "y": 0.4, "width": 0.4, "height": 0.15}],
        )
        with pymupdf.open(signed_png) as doc:
            self.assertEqual(len(doc[0].get_images()), 0)
            self.assertEqual(len(doc[1].get_images()), 1)

        with self.assertRaisesRegex(ValueError, "ao menos uma"):
            operations.sign_pdf(self.source, "vazio", "Maria", placements=[])
        with self.assertRaisesRegex(ValueError, "fonte"):
            operations.sign_pdf(self.source, "fonte_bad", "Maria", font_name="Inexistente")

    def test_sign_adapts_to_landscape_and_rotated_pages(self):
        landscape_src = self.root / "paisagem.pdf"
        doc = pymupdf.open()
        p_native = doc.new_page(width=842, height=595)
        p_native.insert_text((50, 80), "Paisagem nativa", fontsize=14)
        for rot in (90, 180, 270):
            p_rot = doc.new_page(width=400, height=600)
            p_rot.insert_text((40, 80), f"Rotacionada {rot}", fontsize=14)
            p_rot.set_rotation(rot)
        doc.save(str(landscape_src))
        doc.close()

        signed = operations.sign_pdf(landscape_src, "paisagem_assinada", "Ana Costa", "Inferior direita")
        with pymupdf.open(signed) as out:
            for index, expected_size in enumerate([(842, 595), (600, 400), (400, 600), (600, 400)]):
                page = out[index]
                self.assertEqual((round(page.rect.width), round(page.rect.height)), expected_size)
                spans = [
                    span
                    for block in page.get_text("dict")["blocks"]
                    if block["type"] == 0
                    for line in block["lines"]
                    for span in line["spans"]
                    if "Ana Costa" in span["text"]
                ]
                self.assertEqual(len(spans), 1)
                self.assertGreater(spans[0]["bbox"][0], page.rect.width * 0.5)
                self.assertGreater(spans[0]["bbox"][1], page.rect.height * 0.8)

    def test_page_numbers_support_position_font_and_size(self):
        numbered = operations.add_page_numbers(
            self.source, "numerado_topo", pages="1, 3",
            position="Superior direita", font_name="Times New Roman", font_size=16,
        )
        with pymupdf.open(numbered) as doc:
            spans_p1 = [s for b in doc[0].get_text("dict")["blocks"] if b["type"] == 0 for l in b["lines"] for s in l["spans"]]
            num_p1 = [s for s in spans_p1 if s["text"].strip() == "1"]
            self.assertEqual(len(num_p1), 1)
            self.assertGreater(num_p1[0]["bbox"][0], 200)
            self.assertLess(num_p1[0]["bbox"][1], 60)
            self.assertAlmostEqual(num_p1[0]["size"], 16.0, delta=1.0)
            self.assertNotIn("2", doc[1].get_text())
            self.assertIn("3", doc[2].get_text())

        with self.assertRaisesRegex(ValueError, "posição"):
            operations.add_page_numbers(self.source, "x", position="Meio")

    def test_watermark_supports_patterns_and_png(self):
        grid_pdf = operations.add_watermark(
            self.source, "marca_grade", "RASCUNHO", pages="1",
            pattern="Grade (repetida)", font_name="Courier New", font_size=24, opacity=40,
        )
        with pymupdf.open(grid_pdf) as doc:
            self.assertEqual(doc[0].get_text().count("RASCUNHO"), 12)
            self.assertEqual(doc[1].get_text().count("RASCUNHO"), 0)

        fill_pdf = operations.add_watermark(
            self.source, "marca_cheia", "CONFIDENCIAL", pages="2",
            pattern="Preencher página inteira",
        )
        with pymupdf.open(fill_pdf) as doc:
            self.assertIn("CONFIDENCIAL", doc[1].get_text())

        wm_png = self.root / "logo_wm.png"
        Image.new("RGBA", (100, 50), (30, 60, 200, 200)).save(wm_png)
        png_pdf = operations.add_watermark(
            self.source, "marca_png", pages="1",
            pattern="Posição fixa", position="Superior esquerda", image_path=wm_png, opacity=50,
        )
        with pymupdf.open(png_pdf) as doc:
            self.assertEqual(len(doc[0].get_images()), 1)
            self.assertEqual(len(doc[1].get_images()), 0)

        with self.assertRaisesRegex(ValueError, "padrão"):
            operations.add_watermark(self.source, "x", "A", pattern="Invalido")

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

    def test_redact_automatic_uses_regex_and_nlp_by_selected_entities(self):
        from anonymizer import _valid_cpf

        sample_cpf = "529.982.247-25"
        self.assertTrue(_valid_cpf("52998224725"))

        sensitive = make_pdf(
            self.root / "dados_sensiveis.pdf",
            [
                f"Contrato de Maria Aparecida dos Santos, CPF {sample_cpf},\n"
                "CPF demonstrativo 000.000.000-00, registro 00000, registro profissional,\n"
                "nascida em 14/05/1991 às 8h40, email maria.santos@exemplo.com.br,\n"
                "tel (11) 98765-4321, residente na Avenida Paulista, 1000,\n"
                "CEP 74.000-000, São Paulo, prontuário PA-2026-11-09-00481,\n"
                "funcionária da Empresa Exemplo Ltda, peso 82,4 kg.\n"
                "Cláusula padrão preservada."
            ],
            size=(600, 800),
        )

        only_cpf_person = operations.redact_pdf(
            sensitive, "anon_cpf_nome", mode="Automática", entities=["cpf", "person"]
        )
        text_partial = page_texts(only_cpf_person)[0]
        self.assertNotIn("529.982.247-25", text_partial)
        self.assertNotIn("000.000.000-00", text_partial)
        self.assertNotIn("Maria Aparecida", text_partial)
        self.assertIn("maria.santos@exemplo.com.br", text_partial)
        self.assertIn("Empresa Exemplo Ltda", text_partial)
        self.assertIn("Cláusula padrão preservada", text_partial)

        full = operations.redact_pdf(
            sensitive,
            "anon_completo",
            mode="Automática",
            entities="cpf,person,address,birth_date,time,email,phone,identifier,organization,numbers",
        )
        text_full = page_texts(full)[0]
        for secret in (
            "529.982.247-25",
            "000.000.000-00",
            "14/05/1991",
            "8h40",
            "maria.santos@exemplo.com.br",
            "98765-4321",
            "74.000-000",
            "00000",
            "PA-2026-11-09-00481",
            "82,4",
        ):
            self.assertNotIn(secret, text_full)
        self.assertIn("Cláusula padrão preservada", text_full)

    def test_redact_manual_supports_rects_and_circles(self):
        manual_src = self.root / "manual_redact.pdf"
        doc = pymupdf.open()
        page = doc.new_page(width=400, height=400)
        page.insert_text((40, 80), "TEXTO_RETANGULO", fontsize=14)
        page.insert_text((40, 180), "TEXTO_CIRCULO", fontsize=14)
        page.insert_text((40, 320), "PRESERVADO", fontsize=14)
        doc.save(str(manual_src))
        doc.close()

        placements = [
            {"page": 1, "shape": "rect", "x": 0.05, "y": 0.14, "width": 0.55, "height": 0.12},
            {"page": 1, "shape": "circle", "x": 0.05, "y": 0.38, "width": 0.55, "height": 0.14},
        ]
        out = operations.redact_pdf(manual_src, "manual_anon", mode="Manual", placements=placements)
        with pymupdf.open(out) as result_doc:
            extracted = result_doc[0].get_text()
            self.assertNotIn("TEXTO_RETANGULO", extracted)
            self.assertNotIn("TEXTO_CIRCULO", extracted)
            self.assertIn("PRESERVADO", extracted)
            self.assertGreater(len(result_doc[0].get_drawings()), 0)

    def test_compare_lists_both_versions_of_a_changed_line(self):
        other = make_pdf(self.root / "outra.pdf", ["um", "DOIS alterado", "tres"])
        result = operations.compare_pdfs(self.source, other, "comparacao")
        self.assertEqual(result.name, "comparacao.html")
        html = result.read_text(encoding="utf-8")
        self.assertIn("DOIS&nbsp;alterado", html)  # difflib writes spaces as &nbsp;
        self.assertIn("entrada.pdf", html)

    def test_ocr_pdf_adds_searchable_portuguese_text_and_respects_modes(self):
        import io
        from PIL import Image, ImageDraw, ImageFont

        image = Image.new("RGB", (1240, 1754), "white")
        draw = ImageDraw.Draw(image)
        font_path = Path("C:/Windows/Fonts/arial.ttf")
        font = ImageFont.truetype(str(font_path), 36) if font_path.is_file() else ImageFont.load_default()
        draw.text((100, 140), "Atenção: informação jurídica nº 123", fill="black", font=font)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")

        scanned_path = self.root / "digitalizado.pdf"
        doc = pymupdf.open()
        page_scan = doc.new_page(width=595, height=842)
        page_scan.insert_image(page_scan.rect, stream=buffer.getvalue())
        page_broken = doc.new_page(width=595, height=842)
        page_broken.insert_image(page_broken.rect, stream=buffer.getvalue())
        page_broken.insert_text((80, 120), "Texto quebrado antigo", fontsize=14, render_mode=3)
        doc.save(str(scanned_path))
        doc.close()

        skipped = operations.ocr_pdf(scanned_path, "ocr_pular")
        with pymupdf.open(skipped) as out:
            self.assertIn("Atenção", out[0].get_text())
            self.assertIn("jurídica", out[0].get_text())
            self.assertEqual(len(out[0].get_images()), 1)
            self.assertIn("Texto quebrado antigo", out[1].get_text())

        forced = operations.ocr_pdf(scanned_path, "ocr_forcar", mode="Forçar OCR em todas", pages="2")
        with pymupdf.open(forced) as out:
            self.assertEqual(out[0].get_text().strip(), "")
            self.assertNotIn("Texto quebrado antigo", out[1].get_text())
            self.assertIn("jurídica", out[1].get_text())
            self.assertEqual(len(out[1].get_images()), 1)

        with self.assertRaisesRegex(ValueError, "modo de OCR"):
            operations.ocr_pdf(scanned_path, "erro", mode="invalido")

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
            ("ocr", [source, "ocr.pdf"]),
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
        page = document.new_page(width=400, height=520)
        page.insert_text((40, 50), "Titulo grande", fontsize=28)
        page.insert_text((40, 95), "Texto comum do corpo do documento.", fontsize=11)
        page.insert_text((40, 125), "Outro paragrafo comum com mais texto.", fontsize=11)
        page.insert_text((40, 155), "Negrito", fontsize=11, fontname="hebo")
        page.insert_text((40, 185), "• primeiro item", fontsize=11)
        for row in range(2):
            for column in range(2):
                cell = pymupdf.Rect(40 + column * 120, 220 + row * 30, 160 + column * 120, 250 + row * 30)
                page.draw_rect(cell)
                label = f"Col {column + 1}" if row == 0 else f"Dado {column + 1}"
                page.insert_text((cell.x0 + 6, cell.y0 + 20), label, fontsize=10)
        img_file = self.root / "foto_md.png"
        Image.new("RGB", (60, 40), (40, 120, 220)).save(img_file)
        page.insert_image(pymupdf.Rect(40, 310, 160, 390), filename=str(img_file))
        source = self.root / "md.pdf"
        document.save(str(source))
        document.close()

        out = conversions.pdf_to_markdown(source, "doc")
        text = out.read_text(encoding="utf-8")
        self.assertIn("# Titulo grande", text)
        self.assertIn("**Negrito**", text)
        self.assertIn("- primeiro item", text)
        self.assertIn("| Col 1 | Col 2 |\n| --- | --- |\n| Dado 1 | Dado 2 |", text)
        self.assertIn("![Imagem 1](doc_imagens/imagem_001.png)", text)
        self.assertTrue((self.root / "Downloads" / "doc_imagens" / "imagem_001.png").is_file())
        with self.assertRaisesRegex(ValueError, "não contém texto"):
            blank = pymupdf.open()
            blank.new_page()
            blank_path = self.root / "branco.pdf"
            blank.save(str(blank_path))
            blank.close()
            conversions.pdf_to_markdown(blank_path, "x")

    def test_word_to_markdown_converts_headings_lists_tables_and_images(self):
        from docx import Document
        from docx.shared import Inches

        docx_path = self.root / "documento.docx"
        doc = Document()
        doc.add_heading("Relatório Word", level=1)
        p = doc.add_paragraph("Texto com ")
        r_bold = p.add_run("negrito")
        r_bold.bold = True
        p.add_run(" e ")
        r_italic = p.add_run("itálico")
        r_italic.italic = True
        doc.add_paragraph("Item de lista", style="List Bullet")

        table = doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "Nome"
        table.cell(0, 1).text = "Nota"
        table.cell(1, 0).text = "Ana"
        table.cell(1, 1).text = "10"

        pic = self.root / "word_pic.png"
        Image.new("RGB", (50, 40), (200, 60, 40)).save(pic)
        doc.add_picture(str(pic), width=Inches(1.0))
        doc.save(str(docx_path))

        out = conversions.word_to_markdown(docx_path, "relatorio")
        md = out.read_text(encoding="utf-8")
        self.assertIn("# Relatório Word", md)
        self.assertIn("Texto com **negrito** e *itálico*", md)
        self.assertIn("- Item de lista", md)
        self.assertIn("| Nome | Nota |\n| --- | --- |\n| Ana | 10 |", md)
        self.assertIn("![Imagem 1](relatorio_imagens/imagem_001.png)", md)
        self.assertTrue((self.root / "Downloads" / "relatorio_imagens" / "imagem_001.png").is_file())

        bad_doc = self.root / "antigo.doc"
        bad_doc.write_bytes(b"old")
        with self.assertRaisesRegex(ValueError, r"\.docx"):
            conversions.word_to_markdown(bad_doc, "x")

    def test_html_to_pdf_renders_the_text(self):
        import pymupdf

        html = self.root / "pagina.html"
        html.write_text(
            "<html><head><style>h1{font-size:20pt;color:#cc0000;}</style></head>"
            "<body><h1>Olá mundo</h1><p>Texto da página.</p></body></html>",
            encoding="utf-8",
        )
        result = conversions.html_to_pdf(html, "pagina")
        self.assertEqual(result.name, "pagina.pdf")
        self.assertIn("Olá mundo", page_texts(result)[0])

        first = self.root / "cmp_a.pdf"
        second = self.root / "cmp_b.pdf"
        doc_a = pymupdf.open()
        doc_a.new_page().insert_text((40, 80), "Texto antigo muito longo para testar quebra lado a lado sem cortar")
        doc_a.save(str(first))
        doc_a.close()
        doc_b = pymupdf.open()
        doc_b.new_page().insert_text((40, 80), "Texto atualizado muito longo para validar a coluna da direita visivel")
        doc_b.save(str(second))
        doc_b.close()

        diff_html = operations.compare_pdfs(first, second, "comparacao")
        diff_pdf = conversions.html_to_pdf(diff_html, "comparacao_pdf")
        with pymupdf.open(diff_pdf) as rendered:
            page = rendered[0]
            self.assertGreater(page.rect.width, page.rect.height)
            text = page.get_text()
            self.assertIn("cmp_a.pdf", text)
            self.assertIn("cmp_b.pdf", text)
            self.assertIn("visivel", text)
            self.assertIn("Legenda", text)
            # Right-side content must live cleanly in the right half, not squeezed off-center.
            right_hits = page.search_for("visivel")
            self.assertTrue(right_hits)
            self.assertGreater(right_hits[0].x0, page.rect.width * 0.45)

    def test_txt_and_markdown_conversions(self):
        from docx import Document

        txt = self.root / "notas.txt"
        txt.write_text("Primeira linha\nSegunda linha\n\nSegundo parágrafo.", encoding="utf-8")
        txt_pdf = conversions.txt_to_pdf(txt, "notas_pdf")
        self.assertIn("Primeira linha", page_texts(txt_pdf)[0])
        txt_docx = conversions.txt_to_word(txt, "notas_word")
        self.assertIn("Segundo parágrafo.", "\n".join(p.text for p in Document(txt_docx).paragraphs))

        img = self.root / "ilustracao.png"
        Image.new("RGB", (60, 40), (50, 100, 180)).save(img)
        md = self.root / "guia.md"
        md.write_text(
            "# Título MD\n\nTexto **forte** e *itálico*.\n\n- item A\n- item B\n\n"
            "| Col1 | Col2 |\n| --- | --- |\n| V1 | V2 |\n\n![Foto](ilustracao.png)\n",
            encoding="utf-8",
        )
        md_html = conversions.markdown_to_html(md, "guia_html").read_text(encoding="utf-8")
        self.assertIn("<h1>Título MD</h1>", md_html)
        self.assertIn("<strong>forte</strong>", md_html)
        self.assertIn("<td>V2</td>", md_html)
        self.assertIn('src="ilustracao.png"', md_html)

        md_pdf = conversions.markdown_to_pdf(md, "guia_pdf")
        self.assertIn("Título MD", page_texts(md_pdf)[0])

        md_docx = conversions.markdown_to_word(md, "guia_word")
        word_doc = Document(md_docx)
        self.assertIn("Título MD", "\n".join(p.text for p in word_doc.paragraphs))
        self.assertEqual(word_doc.tables[0].cell(1, 1).text, "V2")
        self.assertGreater(len(word_doc.inline_shapes), 0)

    def test_convert_image_between_all_formats(self):
        src_png = self.root / "logo_rgba.png"
        Image.new("RGBA", (64, 48), (20, 120, 220, 180)).save(src_png)

        out_webp = conversions.convert_image(src_png, "foto_w", "webp")
        self.assertEqual(out_webp.suffix, ".webp")
        with Image.open(out_webp) as im:
            self.assertEqual(im.format, "WEBP")

        out_tiff = conversions.convert_image(out_webp, "foto_t", "tiff")
        self.assertEqual(out_tiff.suffix, ".tiff")
        with Image.open(out_tiff) as im:
            self.assertEqual(im.format, "TIFF")

        out_jpg = conversions.convert_image(src_png, "foto_j", "jpg")
        self.assertEqual(out_jpg.suffix, ".jpg")
        with Image.open(out_jpg) as im:
            self.assertEqual(im.format, "JPEG")
            self.assertEqual(im.mode, "RGB")

        out_bmp = conversions.convert_image(src_png, "foto_b", "bmp")
        self.assertEqual(out_bmp.suffix, ".bmp")
        with Image.open(out_bmp) as im:
            self.assertEqual(im.format, "BMP")

        out_ico = conversions.convert_image(src_png, "foto_i", "ico")
        self.assertEqual(out_ico.suffix, ".ico")
        with Image.open(out_ico) as im:
            self.assertEqual(im.format, "ICO")
            self.assertEqual(im.size[0], im.size[1])

        out_pdf = conversions.convert_image(out_tiff, "foto_p", "pdf")
        self.assertEqual(out_pdf.suffix, ".pdf")
        self.assertEqual(len(PdfReader(out_pdf).pages), 1)

    def test_excel_conversions_to_csv_json_markdown_html_and_txt(self):
        import json
        from datetime import date
        from openpyxl import Workbook

        wb_single = Workbook()
        ws = wb_single.active
        ws.title = "Dados"
        ws.append(["Produto", "Qtd", "Data"])
        ws.append(["Caneta", 12, date(2026, 5, 10)])
        single_xlsx = self.root / "vendas.xlsx"
        wb_single.save(single_xlsx)

        csv_out = conversions.excel_to_csv(single_xlsx, "vendas.csv")
        self.assertTrue(csv_out.is_file())
        self.assertEqual(csv_out.name, "vendas.csv")
        self.assertIn("Caneta,12,2026-05-10", csv_out.read_text(encoding="utf-8-sig"))

        json_out = conversions.excel_to_json(single_xlsx, "vendas")
        parsed = json.loads(json_out.read_text(encoding="utf-8"))
        self.assertEqual(parsed[0]["tabela"], "Dados")
        self.assertEqual(parsed[0]["linhas"][1], ["Caneta", 12, "2026-05-10"])

        md_out = conversions.excel_to_markdown(single_xlsx, "vendas")
        self.assertIn("| Produto | Qtd | Data |\n| --- | --- | --- |\n| Caneta | 12 | 2026-05-10 |", md_out.read_text(encoding="utf-8"))

        html_out = conversions.excel_to_html(single_xlsx, "vendas")
        self.assertIn("<td>Caneta</td><td>12</td><td>2026-05-10</td>", html_out.read_text(encoding="utf-8"))

        txt_out = conversions.excel_to_txt(single_xlsx, "vendas")
        self.assertIn("Caneta\t12\t2026-05-10", txt_out.read_text(encoding="utf-8"))

        wb_multi = Workbook()
        ws1 = wb_multi.active
        ws1.title = "Aba 1"
        ws1.append(["A", 1])
        ws2 = wb_multi.create_sheet("Aba 2")
        ws2.append(["B", 2])
        multi_xlsx = self.root / "multi.xlsx"
        wb_multi.save(multi_xlsx)

        csv_dir = conversions.excel_to_csv(multi_xlsx, "multi.csv")
        self.assertTrue(csv_dir.is_dir())
        self.assertEqual(csv_dir.name, "multi")
        self.assertEqual(sorted(p.name for p in csv_dir.iterdir()), ["01_Aba 1.csv", "02_Aba 2.csv"])

    def test_pdf_to_all_image_formats_and_html_modes(self):
        import pymupdf

        src = self.root / "sample_html.pdf"
        doc = pymupdf.open()
        page = doc.new_page(width=400, height=300)
        page.insert_text((40, 60), "Titulo PDF para HTML", fontsize=18)
        page.insert_text((40, 100), "Conteudo de teste em paragrafo.", fontsize=12)
        doc.save(src)
        doc.close()

        for fmt in ("png", "jpg", "webp", "tiff", "bmp", "ico"):
            fn = getattr(conversions, f"pdf_to_{fmt}")
            out_dir = fn(src, f"imgs_{fmt}")
            self.assertTrue(out_dir.is_dir())
            files = sorted(out_dir.glob(f"*.{fmt}"))
            self.assertEqual(len(files), 1)
            self.assertGreater(files[0].stat().st_size, 0)

        fixed_html = conversions.pdf_to_html(src, "fixo", mode="Layout fiel")
        self.assertTrue(fixed_html.is_file())
        self.assertEqual(fixed_html.suffix.lower(), ".html")
        fixed_text = fixed_html.read_text(encoding="utf-8")
        self.assertIn("ef-pdf-page", fixed_text)
        self.assertIn("Titulo PDF para HTML", fixed_text)

        flow_html = conversions.pdf_to_html(src, "corrido", mode="Texto corrido")
        self.assertTrue(flow_html.is_file())
        self.assertEqual(flow_html.suffix.lower(), ".html")
        flow_text = flow_html.read_text(encoding="utf-8")
        self.assertIn("Titulo PDF para HTML", flow_text)
        self.assertIn("Conteudo de teste em paragrafo.", flow_text)

    def test_pdf_to_word_preserves_alignment_dividers_blanks_and_signature_rule(self):
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH

        w_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        pdf = pymupdf.open()
        page = pdf.new_page(width=595, height=842)
        title = "TITULO CENTRALIZADO"
        tw = pymupdf.get_text_length(title, fontname="hebo", fontsize=14)
        page.insert_text(((595 - tw) / 2, 50), title, fontname="hebo", fontsize=14, color=(0.1, 0.2, 0.5))
        page.draw_line((45, 62), (550, 62), color=(0.1, 0.2, 0.5), width=1.5)
        page.insert_text((45, 110), "CPF:", fontname="hebo", fontsize=10.5)
        page.draw_line((78, 112), (220, 112), color=(0, 0, 0), width=0.8)
        page.insert_text((240, 110), "RG:", fontname="hebo", fontsize=10.5)
        page.draw_line((265, 112), (380, 112), color=(0, 0, 0), width=0.8)
        page.draw_line((45, 150), (550, 150), color=(0.6, 0.6, 0.6), width=0.8)
        page.draw_line((190, 420), (405, 420), color=(0, 0, 0), width=0.9)
        sig = "Assinatura do Responsável"
        sw = pymupdf.get_text_length(sig, fontname="helv", fontsize=9.5)
        page.insert_text(((595 - sw) / 2, 434), sig, fontname="helv", fontsize=9.5)
        src = self.root / "form_audit.pdf"
        pdf.save(str(src))
        pdf.close()

        out_docx = conversions.pdf_to_word(src, "form_audit_out")
        doc = Document(str(out_docx))
        title_ps = [p for p in doc.paragraphs if "TITULO CENTRALIZADO" in p.text]
        self.assertEqual(len(title_ps), 1)
        self.assertEqual(title_ps[0].alignment, WD_ALIGN_PARAGRAPH.CENTER)

        bdr_ps = [p for p in doc.paragraphs if p._p.find(f".//{w_ns}pBdr") is not None]
        self.assertGreaterEqual(len(bdr_ps), 3)

        all_text = "\n".join(p.text for p in doc.paragraphs) + "\n" + "\n".join(
            c.text for t in doc.tables for r in t.rows for c in r.cells
        )
        self.assertIn("CPF:", all_text)
        self.assertIn("RG:", all_text)
        self.assertIn("______", all_text)

        md_out = conversions.pdf_to_markdown(src, "form_audit_md").read_text(encoding="utf-8")
        self.assertIn("---", md_out)
        self.assertIn("CPF: ", md_out)
        self.assertIn("______", md_out)

        html_fix = conversions.pdf_to_html(src, "form_audit_fix", mode="Layout fiel").read_text(encoding="utf-8")
        self.assertIn('class="ef-pdf-vec"', html_fix)

    def test_cross_format_conversions_preserve_structure(self):
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from pptx import Presentation

        w_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

        html_src = self.root / "rich.html"
        html_src.write_text(
            '<html><body><h1 style="text-align:center">Cab</h1>'
            '<p>Ola <b>mundo</b></p><hr><ul><li>A</li><li>B</li></ul>'
            '<table><tr><th>H1</th><th>H2</th></tr><tr><td><b>V1</b></td><td><i>V2</i></td></tr></table>'
            '</body></html>',
            encoding="utf-8",
        )
        h2m = conversions.html_to_markdown(html_src, "rich_h2m").read_text(encoding="utf-8")
        self.assertIn("Ola **mundo**", h2m)
        self.assertIn("| H1 | H2 |\n| --- | --- |", h2m)
        self.assertIn("| **V1** | *V2* |", h2m)

        h2w = Document(str(conversions.html_to_word(html_src, "rich_h2w")))
        self.assertEqual(h2w.paragraphs[0].alignment, WD_ALIGN_PARAGRAPH.CENTER)
        self.assertTrue(any(p._p.find(f".//{w_ns}pBdr") is not None for p in h2w.paragraphs))
        self.assertTrue(any(r.bold for r in h2w.tables[0].cell(1, 0).paragraphs[0].runs))

        md_src = self.root / "rich.md"
        md_src.write_text(
            "# Slide\n\n---\n\n> Citacao\n\n| K | V |\n| --- | --- |\n| **A** | *B* |\n",
            encoding="utf-8",
        )
        m2w = Document(str(conversions.markdown_to_word(md_src, "rich_m2w")))
        self.assertNotIn("---", [p.text.strip() for p in m2w.paragraphs])
        self.assertIn("Citacao", [p.text.strip() for p in m2w.paragraphs])
        self.assertEqual(m2w.tables[0].cell(1, 0).text, "A")
        self.assertTrue(any(r.bold for r in m2w.tables[0].cell(1, 0).paragraphs[0].runs))

        m2p = Presentation(str(conversions.markdown_to_powerpoint(md_src, "rich_m2p")))
        self.assertTrue(any(sh.has_table for sh in m2p.slides[0].shapes))

        w_src = self.root / "rich_src.docx"
        wd = Document()
        wd.add_heading("Secao", level=1)
        t = wd.add_table(rows=2, cols=2)
        t.cell(0, 0).text, t.cell(0, 1).text = "C1", "C2"
        t.cell(1, 0).text, t.cell(1, 1).text = "D1", "D2"
        wd.save(str(w_src))
        w2p = Presentation(str(conversions.word_to_powerpoint(w_src, "rich_w2p")))
        self.assertTrue(any(sh.has_table for sh in w2p.slides[0].shapes))


if __name__ == "__main__":
    unittest.main()
