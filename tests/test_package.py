import re
import sys
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))


class PackageStructureTests(unittest.TestCase):
    def test_pyproject_version_matches_app_info(self):
        pyproject_text = (_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        match = re.search(r'^\s*version\s*=\s*"([^"]+)"', pyproject_text, re.MULTILINE)
        self.assertIsNotNone(match)
        version = match.group(1)

        import easyfiles
        from easyfiles.core import app_info

        self.assertEqual(easyfiles.__version__, version)
        self.assertEqual(app_info.APP_VERSION, version)

    def test_easyfiles_namespace_imports_cleanly(self):
        from easyfiles import app, conversions, core, formats, pipeline

        # Core
        self.assertTrue(hasattr(core.catalog, "CATEGORIES"))
        self.assertTrue(hasattr(core.settings, "load"))
        self.assertTrue(hasattr(core.extraction, "find_manual_term_spans"))
        # Formats
        self.assertTrue(hasattr(formats.pdf, "merge_pdfs"))
        self.assertTrue(hasattr(formats.word, "merge_documents"))
        self.assertTrue(hasattr(formats.powerpoint, "extract_text"))
        self.assertTrue(hasattr(formats.excel, "merge_workbooks"))
        self.assertTrue(hasattr(formats.images, "convert_image"))
        self.assertTrue(hasattr(formats.email, "render_eml_preview"))
        self.assertTrue(hasattr(formats.text_data, "format_json"))
        self.assertTrue(hasattr(formats.references, "extract_references"))
        # Conversions, Pipeline, App
        self.assertTrue(hasattr(conversions.conversions, "pdf_to_word"))
        self.assertTrue(hasattr(conversions.previews, "render_markdown_preview"))
        self.assertTrue(hasattr(pipeline.engine, "execute_pipeline"))
        self.assertTrue(hasattr(app.splash, "SplashScreen"))
        self.assertTrue(hasattr(app.webapp, "WebApi"))


if __name__ == "__main__":
    unittest.main()
