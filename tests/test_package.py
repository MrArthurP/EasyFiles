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

    def test_paths_and_cli_registry_point_to_existing_files(self):
        from easyfiles import cli
        from easyfiles.core import paths

        self.assertEqual(paths.PROJECT_ROOT.resolve(), _ROOT.resolve())
        self.assertTrue(paths.ASSETS_DIR.is_dir())
        self.assertTrue(paths.UI_DIR.is_dir())
        self.assertTrue(paths.PYPROJECT_PATH.is_file())
        self.assertGreaterEqual(len(cli.CLI_SCRIPTS), 30)
        for cmd, script_path in cli.CLI_SCRIPTS.items():
            self.assertTrue(script_path.is_file(), f"{cmd}: missing {script_path}")

    def test_webapp_extracted_helpers_remain_reexported(self):
        import pdf_repair
        import picker_helpers
        import webapp

        self.assertIs(webapp._is_repairable_pdf_error, pdf_repair._is_repairable_pdf_error)
        self.assertIs(webapp._repair_pdf_to_temp, pdf_repair._repair_pdf_to_temp)
        self.assertIs(webapp._format_file_size, picker_helpers._format_file_size)
        self.assertIs(webapp._pdf_cache_get, picker_helpers._pdf_cache_get)
        self.assertIs(webapp._pdf_cache_put, picker_helpers._pdf_cache_put)
        self.assertEqual(picker_helpers._format_file_size(1536), "2 KB")


if __name__ == "__main__":
    unittest.main()
