import argparse
import importlib
import io
import subprocess
import sys
import tempfile
import tkinter
import unittest
from contextlib import redirect_stdout
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from docx import Document
from pypdf import PdfReader
from reportlab.pdfgen import canvas

_ROOT = Path(__file__).resolve().parents[1]
for _folder in ("main", "pdf", "word", "powerpoint", "convert"):
    sys.path.insert(0, str(_ROOT / _folder))
import downloads
import file_picker
import conversions
import operations


class DownloadTests(unittest.TestCase):
    def test_invalid_output_names(self):
        for value in ("", ".", "..", "pasta/arquivo.pdf", r"pasta\arquivo.pdf", "C:arquivo.pdf"):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                downloads.output_name(value)

    def test_files_and_directories_do_not_overwrite_existing_results(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            (directory / "arquivo.pdf").write_bytes(b"original")
            (directory / "paginas").mkdir()
            with patch.object(downloads, "downloads_dir", return_value=directory):
                with downloads.output_file("arquivo.pdf") as (path, file):
                    file.write(b"novo")
                folder = downloads.output_directory("paginas")
            self.assertEqual(path.name, "arquivo (1).pdf")
            self.assertEqual((directory / "arquivo.pdf").read_bytes(), b"original")
            self.assertEqual(folder.name, "paginas (1)")

    def test_extensions_are_added_by_result_type_before_collision_check(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "entrada.pdf"
            document = canvas.Canvas(str(source))
            document.drawString(50, 700, "Texto de teste")
            document.save()
            image = root / "imagem.png"
            Image.new("RGB", (10, 10), "red").save(image)
            with patch.object(downloads, "downloads_dir", return_value=root / "Downloads"):
                first = operations.merge_pdfs([source], "resultado")
                second = operations.rotate_pdf(source, "resultado", 90)
                upper = conversions.images_to_pdf([image], "foto.PDF")
                other = operations.protect_pdf(source, "protegido.txt", "senha")
                text = operations.extract_text(source, "texto")
            self.assertEqual(first.name, "resultado.pdf")
            self.assertEqual(second.name, "resultado (1).pdf")
            self.assertEqual(upper.name, "foto.PDF")
            self.assertEqual(other.name, "protegido.txt.pdf")
            self.assertEqual(text.name, "texto.txt")
            self.assertTrue(PdfReader(other).is_encrypted)

    def test_pdf_conversions_preserve_pages_and_text(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "entrada.pdf"
            document = canvas.Canvas(str(source), pagesize=(200, 200))
            for text in ("Primeira pagina", "Segunda pagina"):
                document.drawString(20, 100, text)
                document.showPage()
            document.save()
            with patch.object(downloads, "downloads_dir", return_value=root / "Downloads"):
                images = conversions.pdf_to_png(source, "imagens")
                second_images = conversions.pdf_to_png(source, "imagens")
                word = conversions.pdf_to_word(source, "documento")
            self.assertEqual(second_images.name, "imagens (1)")
            self.assertEqual(sorted(p.name for p in images.iterdir()), ["pagina_001.png", "pagina_002.png"])
            with Image.open(images / "pagina_001.png") as page:
                self.assertEqual(page.format, "PNG")
                self.assertEqual(page.size, (417, 417))
            self.assertEqual(word.name, "documento.docx")
            text = "\n".join(paragraph.text for paragraph in Document(word).paragraphs)
            self.assertIn("Primeira pagina", text)
            self.assertIn("Segunda pagina", text)

    def test_pdf_to_word_keeps_spaces_between_separate_words(self):
        import pymupdf

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "palavras.pdf"
            pdf = pymupdf.open()
            page = pdf.new_page(width=300, height=200)
            x = 20
            for word in ("Resolving", "issues", "of", "imprecise"):
                page.insert_text((x, 100), word, fontsize=12, fontname="helv")
                x += pymupdf.get_text_length(word, fontname="helv", fontsize=12) + 6
            pdf.save(str(source))
            pdf.close()
            with patch.object(downloads, "downloads_dir", return_value=root / "Downloads"):
                word = conversions.pdf_to_word(source, "palavras")
            text = "\n".join(paragraph.text for paragraph in Document(word).paragraphs)
            self.assertIn("Resolving issues of imprecise", text)

    def test_office_conversion_handles_success_and_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "entrada.docx"
            source.write_bytes(b"documento")

            def convert(command, **kwargs):
                output_dir = Path(command[command.index("--outdir") + 1])
                (output_dir / "entrada.pdf").write_bytes(b"pdf convertido")
                return subprocess.CompletedProcess(command, 0, "", "")

            with patch.object(downloads, "downloads_dir", return_value=root / "Downloads"), \
                    patch.object(conversions, "_libreoffice", return_value="soffice"), \
                    patch.object(conversions.subprocess, "run", side_effect=convert):
                output = conversions.office_to_pdf(source, "saida")
            self.assertEqual(output.name, "saida.pdf")
            self.assertEqual(output.read_bytes(), b"pdf convertido")

            with patch.object(conversions, "_libreoffice", return_value="soffice"), \
                    patch.object(conversions.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", "erro")):
                with self.assertRaisesRegex(RuntimeError, "erro"):
                    conversions.office_to_pdf(source, "falha")
            self.assertFalse((root / "Downloads" / "falha.pdf").exists())

    def test_office_conversion_reports_missing_libreoffice(self):
        with patch.object(conversions.shutil, "which", return_value=None), \
                patch.dict(conversions.os.environ, {"ProgramFiles": "", "ProgramFiles(x86)": ""}):
            with self.assertRaisesRegex(RuntimeError, "LibreOffice"):
                conversions.office_to_pdf(Path("arquivo.docx"), "saida")

    def test_commands_save_results_to_downloads(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            destination = root / "Downloads"
            source = root / "entrada.pdf"
            document = canvas.Canvas(str(source))
            document.drawString(50, 700, "Texto de teste")
            document.showPage()
            document.save()
            image = root / "imagem.png"
            Image.new("RGB", (10, 10), "red").save(image)

            commands = [
                ("merge", ["unido.pdf", str(source)]),
                ("split", [str(source), "paginas"]),
                ("rotate", [str(source), "girado.pdf"]),
                ("extract_text", [str(source), "texto.txt"]),
                ("protect", [str(source), "protegido.pdf"]),
                ("convert_images", ["imagem.pdf", str(image)]),
                ("add_watermark", [str(source), "marca.pdf", "--text", "TESTE"]),
                ("add_page_numbers", [str(source), "numerado.pdf"]),
            ]
            with patch.object(downloads, "downloads_dir", return_value=destination):
                for module_name, arguments in commands:
                    module = importlib.import_module(module_name)
                    with self.subTest(module=module_name), patch.object(
                        sys, "argv", [module_name, *arguments]
                    ), redirect_stdout(io.StringIO()) as output:
                        if module_name == "protect":
                            with patch.object(module, "getpass", side_effect=["senha", "senha"]):
                                module.main()
                        else:
                            module.main()
                        self.assertIn(str(destination), output.getvalue())

            self.assertEqual(len(PdfReader(destination / "unido.pdf").pages), 1)
            self.assertTrue((destination / "paginas" / "pagina_001.pdf").is_file())
            self.assertEqual(PdfReader(destination / "girado.pdf").pages[0].rotation, 90)
            self.assertIn("Texto de teste", (destination / "texto.txt").read_text(encoding="utf-8"))
            self.assertTrue(PdfReader(destination / "protegido.pdf").is_encrypted)
            self.assertEqual(len(PdfReader(destination / "imagem.pdf").pages), 1)
            self.assertIn("TESTE", PdfReader(destination / "marca.pdf").pages[0].extract_text())
            self.assertIn("1", PdfReader(destination / "numerado.pdf").pages[0].extract_text())

    def test_commands_open_picker_when_input_is_omitted(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "entrada.pdf"
            document = canvas.Canvas(str(source))
            document.drawString(50, 700, "Texto de teste")
            document.save()
            image = root / "imagem.png"
            Image.new("RGB", (10, 10), "red").save(image)
            commands = [
                ("merge", ["unido.pdf"], source, {"multiple": True}),
                ("split", ["paginas"], source, {}),
                ("rotate", ["girado.pdf"], source, {}),
                ("extract_text", ["texto.txt"], source, {}),
                ("protect", ["protegido.pdf"], source, {}),
                ("convert_images", ["imagem.pdf"], image, {"images": True, "multiple": True}),
                ("add_watermark", ["marca.pdf", "--text", "TESTE"], source, {}),
                ("add_page_numbers", ["numerado.pdf"], source, {}),
            ]
            with patch.object(downloads, "downloads_dir", return_value=root / "Downloads"):
                for module_name, arguments, selected, options in commands:
                    module = importlib.import_module(module_name)
                    with self.subTest(module=module_name), patch.object(
                        sys, "argv", [module_name, *arguments]
                    ), patch.object(
                        module, "select_files", return_value=[selected]
                    ) as picker, redirect_stdout(io.StringIO()):
                        if module_name == "protect":
                            with patch.object(module, "getpass", side_effect=["senha", "senha"]):
                                module.main()
                        else:
                            module.main()
                        picker.assert_called_once()
                        self.assertEqual(picker.call_args.kwargs, options)

            self.assertTrue((root / "Downloads" / "paginas" / "pagina_001.pdf").is_file())
            self.assertTrue((root / "Downloads" / "imagem.pdf").is_file())

    def test_file_picker_selection_and_cancellation(self):
        parser = argparse.ArgumentParser()
        with patch.object(tkinter, "Tk") as root, patch(
            "tkinter.filedialog.askopenfilename", return_value="entrada.pdf"
        ):
            self.assertEqual(file_picker.select_files(parser), [Path("entrada.pdf")])
            root.return_value.destroy.assert_called_once()

        with patch.object(tkinter, "Tk"), patch(
            "tkinter.filedialog.askopenfilenames", return_value=("um.pdf", "dois.pdf")
        ):
            self.assertEqual(
                file_picker.select_files(parser, multiple=True),
                [Path("um.pdf"), Path("dois.pdf")],
            )

        with patch.object(tkinter, "Tk") as root, patch(
            "tkinter.filedialog.askopenfilename", return_value=""
        ), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as result:
            file_picker.select_files(parser)
        self.assertEqual(result.exception.code, 1)
        root.return_value.destroy.assert_called_once()

    def test_file_picker_supports_office_filters(self):
        types = [("Documentos Word", "*.docx *.doc")]
        with patch.object(tkinter, "Tk"), patch(
            "tkinter.filedialog.askopenfilename", return_value="entrada.docx"
        ) as dialog:
            self.assertEqual(file_picker.choose_files(filetypes=types), [Path("entrada.docx")])
        self.assertEqual(dialog.call_args.kwargs["filetypes"], types)

    def test_chosen_download_folder_is_used_and_kept_when_saving_settings(self):
        import app_settings

        with tempfile.TemporaryDirectory() as appdata, tempfile.TemporaryDirectory() as chosen:
            with patch.dict("os.environ", {"APPDATA": appdata}):
                app_settings.set_download_dir(Path(chosen))
                app_settings.save({"window_animation": False})
                self.assertEqual(downloads.downloads_dir(), Path(chosen))
                self.assertEqual(app_settings.load()["window_animation"], False)
                self.assertEqual(app_settings.download_dir(), Path(chosen))


if __name__ == "__main__":
    unittest.main()
