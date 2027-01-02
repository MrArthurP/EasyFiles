import sys
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]


def _read_ui_js() -> str:
    js_dir = _ROOT / "ui" / "js"
    if js_dir.is_dir():
        return "\n".join(p.read_text(encoding="utf-8") for p in sorted(js_dir.glob("*.js")))
    return (_ROOT / "ui" / "app.js").read_text(encoding="utf-8")
for _folder in ("main", "pdf", "word", "powerpoint", "convert"):
    sys.path.insert(0, str(_ROOT / _folder))
import catalog
from catalog import CATEGORIES, OPERATIONS, form_fields


class CatalogTests(unittest.TestCase):
    def test_every_category_operation_exists(self):
        for category in CATEGORIES:
            for operation_id in category.operations:
                self.assertIn(operation_id, OPERATIONS)

    def test_every_operation_is_reachable_and_not_repeated_inside_a_category(self):
        reachable = {operation_id for category in CATEGORIES for operation_id in category.operations}
        self.assertEqual(reachable, set(OPERATIONS))
        for category in CATEGORIES:
            self.assertEqual(len(category.operations), len(set(category.operations)), category.id)

    def test_groups_keep_the_screens_small(self):
        def check_group(group, prefix):
            self.assertLessEqual(len(group.groups) + len(group.operations), 6, prefix)
            for child in group.groups:
                check_group(child, f"{prefix}/{child.id}")

        for category in CATEGORIES:
            for group in category.groups:
                check_group(group, f"{category.id}/{group.id}")

    def test_compare_needs_exactly_two_pdfs(self):
        with self.assertRaisesRegex(ValueError, "exatamente 2"):
            OPERATIONS["compare"].run([Path("a.pdf")], {"name": "x"})

    def test_crop_margins_accept_one_or_four_numbers(self):
        self.assertEqual(catalog._margins("5"), (5.0, 5.0, 5.0, 5.0))
        self.assertEqual(catalog._margins("1, 2, 3.5, 4"), (1.0, 2.0, 3.5, 4.0))
        for value in ("", "1, 2", "a, b, c, d"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                catalog._margins(value)

    def test_default_names_use_the_first_file_stem(self):
        fields = {field["key"]: field for field in form_fields(OPERATIONS["rotate"], [Path("C:/a/relatorio.pdf")])}
        self.assertEqual(fields["name"]["value"], "relatorio_girado.pdf")
        self.assertEqual(fields["degrees"]["value"], "90")

    def test_name_rejects_empty_and_paths(self):
        with self.assertRaises(ValueError):
            catalog._name("   ")
        with self.assertRaises(ValueError):
            catalog._name("pasta/arquivo.pdf")

    def test_protect_rejects_mismatched_passwords_before_touching_files(self):
        values = {"password": "a", "confirm": "b", "name": "saida.pdf"}
        with self.assertRaisesRegex(ValueError, "não coincidem"):
            OPERATIONS["protect"].run([Path("inexistente.pdf")], values)

    def test_main_categories_are_tool_first(self):
        self.assertEqual(
            [category.id for category in CATEGORIES],
            ["organize", "optimize", "edit", "security", "extract", "conversor"],
        )
        self.assertEqual(
            [category.label for category in CATEGORIES],
            ["Organizar", "Otimizar", "Editar", "Segurança", "Extrair", "Converter"],
        )
        file_colors = {"pdf", "word", "powerpoint", "excel", "image", "data", "html", "email", "text", "multi"}
        cat_colors = [category.color for category in CATEGORIES]
        self.assertEqual(len(cat_colors), len(set(cat_colors)))
        for color in cat_colors:
            self.assertNotIn(color, file_colors)
        js = _read_ui_js()
        picker_js = (_ROOT / "ui" / "picker.js").read_text(encoding="utf-8")
        for color in (*cat_colors, "pink", "silver", "image", "data", "html", "email", "text"):
            self.assertIn(f"{color}:", js)
        for color in ("pdf", "word", "powerpoint", "excel", "image", "data", "html", "email", "text"):
            self.assertIn(f"{color}:", picker_js)
        for op in OPERATIONS.values():
            if op.icon in ("file-pdf", "file-word", "file-powerpoint", "file-excel", "file-image"):
                self.assertNotEqual(op.color, "multi", op.id)
        # Related families share unified colors
        self.assertEqual(OPERATIONS["image_crop"].color, "image")
        self.assertEqual(OPERATIONS["png_to_jpg"].color, "image")
        self.assertEqual(OPERATIONS["csv_to_json"].color, "data")
        self.assertEqual(OPERATIONS["json_format"].color, "data")
        self.assertEqual(OPERATIONS["txt_to_markdown"].color, "text")
        self.assertEqual(OPERATIONS["csv_to_txt"].color, "text")
        security = next(c for c in CATEGORIES if c.id == "security")
        redact = next(g for g in security.groups if g.id == "sec_redact")
        self.assertEqual(redact.operations, ("redact", "word_redact", "excel_redact"))
        self.assertEqual(
            dict(redact.op_icons),
            {"redact": "file-pdf", "word_redact": "file-word", "excel_redact": "file-excel"},
        )
        self.assertEqual(
            dict(redact.op_colors),
            {"redact": "pdf", "word_redact": "word", "excel_redact": "excel"},
        )
        organize = next(c for c in CATEGORIES if c.id == "organize")
        merge_group = next(g for g in organize.groups if g.id == "org_merge")
        self.assertEqual(merge_group.operations, ("merge", "word_merge", "powerpoint_merge", "excel_merge"))
        self.assertEqual(
            dict(merge_group.op_colors),
            {"merge": "pdf", "word_merge": "word", "powerpoint_merge": "powerpoint", "excel_merge": "excel"},
        )
        for gid, expected in (
            ("org_split", ("split", "word_split", "powerpoint_split", "excel_split")),
            ("org_remove", ("remove_pages", "word_remove_sections", "powerpoint_remove_slides", "excel_remove_sheets")),
            ("org_extract", ("extract_pages", "word_extract_sections", "powerpoint_extract_slides", "excel_extract_sheets")),
            ("org_reorder", ("organize_pages", "word_organize_sections", "powerpoint_organize_slides")),
        ):
            grp = next(g for g in organize.groups if g.id == gid)
            self.assertEqual(grp.operations, expected)
        edit = next(c for c in CATEGORIES if c.id == "edit")
        mark = next(g for g in edit.groups if g.id == "edit_mark")
        self.assertEqual([g.id for g in mark.groups], ["edit_page_numbers", "edit_watermark"])
        fmt = next(g for g in edit.groups if g.id == "edit_format")
        self.assertEqual(
            fmt.operations,
            ("json_format", "xml_format", "html_format", "csv_format", "markdown_format", "txt_format"),
        )
        self.assertEqual(
            dict(fmt.op_colors),
            {
                "json_format": "data",
                "xml_format": "data",
                "html_format": "html",
                "csv_format": "data",
                "markdown_format": "text",
                "txt_format": "text",
            },
        )

    def test_conversor_is_grouped_by_source_format(self):
        conversor = next(c for c in CATEGORIES if c.id == "conversor")
        labels = [group.label for group in conversor.groups]
        self.assertEqual(
            labels,
            ["PDF", "Word", "PowerPoint", "Excel", "Imagens", "CSV", "JSON", "XML", "TXT", "Markdown", "HTML", "E-mail (.eml)"],
        )
        conv_pdf = next(g for g in conversor.groups if g.id == "conv_pdf")
        self.assertEqual(
            conv_pdf.operations,
            ("pdf_to_word", "pdf_to_powerpoint", "pdf_to_excel", "pdf_to_markdown", "pdf_to_html"),
        )
        pdf_imgs = next(sub for sub in conv_pdf.groups if sub.id == "conv_pdf_images")
        self.assertEqual(
            pdf_imgs.operations,
            ("pdf_to_png", "pdf_to_jpg", "pdf_to_webp", "pdf_to_tiff", "pdf_to_bmp", "pdf_to_ico"),
        )
        imagens = next(g for g in conversor.groups if g.id == "conv_images")
        self.assertEqual([sub.label for sub in imagens.groups], ["PNG", "JPG", "WEBP", "TIFF", "BMP"])
        self.assertIn("images_to_pdf", imagens.operations)
        self.assertEqual(OPERATIONS["images_to_pdf"].icon, "file-pdf")
        png_group = next(sub for sub in imagens.groups if sub.id == "img_png")
        self.assertEqual(
            png_group.operations,
            ("png_to_pdf", "png_to_jpg", "png_to_webp", "png_to_tiff", "png_to_bmp", "png_to_ico"),
        )
        excel_group = next(g for g in conversor.groups if g.id == "conv_excel")
        self.assertEqual(
            excel_group.operations,
            ("excel_to_pdf", "excel_to_csv", "excel_to_json", "excel_to_markdown", "excel_to_html", "excel_to_txt"),
        )
        csv_group = next(g for g in conversor.groups if g.id == "conv_csv")
        self.assertEqual(
            csv_group.operations,
            ("csv_to_excel", "csv_to_json", "csv_to_markdown", "csv_to_html", "csv_to_txt", "csv_to_pdf"),
        )
        txt_group = next(g for g in conversor.groups if g.id == "conv_txt")
        self.assertEqual(txt_group.operations, ("txt_to_pdf", "txt_to_word", "txt_to_markdown", "txt_to_html"))
        html_group = next(g for g in conversor.groups if g.id == "conv_html")
        self.assertEqual(
            html_group.operations,
            ("html_to_pdf", "html_to_word", "html_to_powerpoint", "html_to_markdown", "html_to_txt"),
        )
        json_group = next(g for g in conversor.groups if g.id == "conv_json")
        self.assertEqual(
            json_group.operations,
            ("json_to_excel", "json_to_csv", "json_to_xml", "json_to_html", "json_to_markdown", "json_to_pdf"),
        )
        xml_group = next(g for g in conversor.groups if g.id == "conv_xml")
        self.assertEqual(
            xml_group.operations,
            ("xml_to_json", "xml_to_csv", "xml_to_excel", "xml_to_html", "xml_to_txt", "xml_to_pdf"),
        )

    def test_single_item_groups_never_auto_skip_in_ui(self):
        js = _read_ui_js()
        self.assertNotIn("if (!subgroups.length && ops.length === 1)", js)
        self.assertIn('"book-open": "f518"', js)

    def test_extract_operations_use_source_file_icons(self):
        extract = next(c for c in CATEGORIES if c.id == "extract")
        self.assertEqual(OPERATIONS["pdf_images"].icon, "file-pdf")
        self.assertEqual(OPERATIONS["word_images"].icon, "file-word")
        self.assertEqual(OPERATIONS["powerpoint_images"].icon, "file-powerpoint")
        self.assertEqual(OPERATIONS["excel_images"].icon, "file-excel")
        self.assertEqual(OPERATIONS["pdf_tables"].icon, "file-pdf")
        self.assertEqual(OPERATIONS["word_tables"].icon, "file-word")
        self.assertEqual(OPERATIONS["powerpoint_tables"].icon, "file-powerpoint")
        self.assertEqual(OPERATIONS["image_tables"].icon, "file-image")
        text_group = next(g for g in extract.groups if g.id == "text")
        self.assertEqual(
            dict(text_group.op_icons),
            {
                "extract_text": "file-pdf",
                "word_extract_text": "file-word",
                "powerpoint_extract_text": "file-powerpoint",
                "image_extract_text": "file-image",
            },
        )


if __name__ == "__main__":
    unittest.main()
