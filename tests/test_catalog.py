import sys
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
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
        for category in CATEGORIES:
            for group in category.groups:
                self.assertLessEqual(len(group.operations), 6, f"{category.id}/{group.id}")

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

    def test_conversor_is_grouped_by_source_format(self):
        conversor = next(c for c in CATEGORIES if c.id == "conversor")
        labels = [group.label for group in conversor.groups]
        self.assertEqual(
            labels,
            ["PDF", "Word", "PowerPoint", "Excel", "Imagens", "TXT", "Markdown", "HTML"],
        )


if __name__ == "__main__":
    unittest.main()
