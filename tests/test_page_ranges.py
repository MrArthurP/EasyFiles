import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfReader, PdfWriter

_ROOT = Path(__file__).resolve().parents[1]
for _folder in ("main", "pdf", "word", "powerpoint", "convert"):
    sys.path.insert(0, str(_ROOT / _folder))
import downloads
import operations
from page_ranges import parse_pages


class PageRangeTests(unittest.TestCase):
    def test_parses_pages_ranges_and_empty_means_all(self):
        self.assertEqual(parse_pages("1, 2-3, 6", 6), [1, 2, 3, 6])
        self.assertEqual(parse_pages("", 3), [1, 2, 3])
        self.assertEqual(parse_pages("2, 2-3", 4), [2, 3])

    def test_rejects_invalid_or_out_of_range_pages(self):
        for spec in ("0", "4", "2-9", "3-2", "1,,2", "a", "1-"):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                parse_pages(spec, 3)

    def test_rotate_only_changes_selected_pages(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            source = directory / "origem.pdf"
            writer = PdfWriter()
            for _ in range(3):
                writer.add_blank_page(200, 100)
            with source.open("wb") as file:
                writer.write(file)
            with patch.object(downloads, "downloads_dir", return_value=directory):
                output = operations.rotate_pdf(source, "girado", 90, "2")
            pages = PdfReader(output).pages
            self.assertEqual([page.rotation for page in pages], [0, 90, 0])
            self.assertEqual(len(pages), 3)


if __name__ == "__main__":
    unittest.main()
