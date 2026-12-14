import argparse
import importlib
import io
import sys
import tempfile
import tkinter
import unittest
from contextlib import redirect_stdout
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pdf"))
import downloads
import file_picker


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


if __name__ == "__main__":
    unittest.main()
