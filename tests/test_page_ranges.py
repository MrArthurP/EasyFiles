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
from page_ranges import parse_page_order, parse_pages


class PageRangeTests(unittest.TestCase):
    def test_parses_pages_ranges_and_empty_means_all(self):
        self.assertEqual(parse_pages("1, 2-3, 6", 6), [1, 2, 3, 6])
        self.assertEqual(parse_pages("1-5, 6, 9", 10), [1, 2, 3, 4, 5, 6, 9])
        self.assertEqual(parse_pages("1-5; 6; 9", 10), [1, 2, 3, 4, 5, 6, 9])
        self.assertEqual(parse_pages("1–5, 6, 9", 10), [1, 2, 3, 4, 5, 6, 9])
        self.assertEqual(parse_pages("", 3), [1, 2, 3])
        self.assertEqual(parse_pages("2, 2-3", 4), [2, 3])

    def test_supports_first_last_odd_even_and_combined_ranges(self):
        self.assertEqual(parse_pages("f, l", 7), [1, 7])
        self.assertEqual(parse_pages("F-3, 5-L", 7), [1, 2, 3, 5, 6, 7])
        self.assertEqual(parse_pages("o", 6), [1, 3, 5])
        self.assertEqual(parse_pages("e", 6), [2, 4, 6])
        self.assertEqual(parse_pages("1-3o", 6), [1, 3])
        self.assertEqual(parse_pages("1-3e", 6), [2])
        self.assertEqual(parse_pages("2-le", 6), [2, 4, 6])
        self.assertEqual(parse_pages("f-lo", 5), [1, 3, 5])
        self.assertEqual(parse_page_order("l, 1-5o, 1-5e, f", 5), [5, 1, 3, 5, 2, 4, 1])
        self.assertEqual(parse_page_order("l-f", 4), [4, 3, 2, 1])
        self.assertEqual(parse_page_order("5-1o", 5), [5, 3, 1])

    def test_rejects_invalid_or_out_of_range_pages(self):
        for spec in ("0", "4", "2-9", "3-2", "1,,2", "a", "1-", "l-f"):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                parse_pages(spec, 3)
        with self.assertRaises(ValueError):
            parse_pages("e", 1)

    def test_extract_remove_and_crop_support_text_ranges_and_shortcuts(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            source = directory / "origem.pdf"
            writer = PdfWriter()
            for _ in range(10):
                writer.add_blank_page(200, 300)
            with source.open("wb") as file:
                writer.write(file)
            with patch.object(downloads, "downloads_dir", return_value=directory):
                extracted = operations.extract_pages(source, "extraido", "1-5, 6, 9")
                extracted_shortcuts = operations.extract_pages(source, "atalhos", "f, 2-4o, l")
                cropped = operations.crop_pdf(source, "recortado", (10, 10, 10, 10), "1-5, 6, 9")
            self.assertEqual(len(PdfReader(extracted).pages), 7)
            self.assertEqual(len(PdfReader(extracted_shortcuts).pages), 3)
            cropped_pages = PdfReader(cropped).pages
            self.assertEqual(len(cropped_pages), 10)
            for idx, page in enumerate(cropped_pages, start=1):
                if idx in {1, 2, 3, 4, 5, 6, 9}:
                    self.assertLess(float(page.cropbox.width), 200.0)
                else:
                    self.assertEqual(float(page.cropbox.width), 200.0)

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
