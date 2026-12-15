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


if __name__ == "__main__":
    unittest.main()
