import sys
import tempfile
import unittest
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for _folder in ("main", "pdf", "word", "powerpoint", "excel", "convert", "pipeline"):
    sys.path.insert(0, str(ROOT / _folder))

import downloads
import eml_operations
import webapp


def _make_sample_eml(dest: Path) -> Path:
    msg = EmailMessage()
    msg["From"] = "alice@example.com"
    msg["To"] = "bob@example.com"
    msg["Cc"] = "carol@example.com"
    msg["Subject"] = "Proposta Comercial"
    msg["Date"] = "Wed, 23 Dec 2026 10:00:00 -0300"
    msg.set_content("Olá Bob,\n\nSegue a proposta em anexo.\n")
    msg.add_alternative(
        "<html><body><p>Olá <b>Bob</b>,</p><p><img src='cid:logo1'></p><script>alert(1)</script></body></html>",
        subtype="html",
    )
    # Minimal 1x1 PNG inline image
    png_bytes = bytes.fromhex(
        "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
        "0000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082"
    )
    msg.get_payload()[1].add_related(png_bytes, maintype="image", subtype="png", cid="<logo1>")
    msg.add_attachment(b"conteudo-anexo", maintype="application", subtype="octet-stream", filename="proposta.txt")
    dest.write_bytes(msg.as_bytes(policy=policy.default))
    return dest


class EmlOperationsTests(unittest.TestCase):
    def test_read_preview_edit_and_convert_eml(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src = _make_sample_eml(Path(src_dir) / "mensagem.eml")
            dl_dir = Path(out_dir)

            meta = eml_operations.read_eml_meta(src)
            self.assertEqual(meta["from"], "alice@example.com")
            self.assertEqual(meta["to"], "bob@example.com")
            self.assertEqual(meta["cc"], "carol@example.com")
            self.assertEqual(meta["subject"], "Proposta Comercial")
            self.assertTrue(meta["has_html"])
            self.assertIn("data:image/png;base64,", meta["html_body"])
            self.assertNotIn("<script>", meta["html_body"].lower())
            self.assertEqual([a["name"] for a in meta["attachments"]], ["proposta.txt"])

            preview = eml_operations.render_eml_preview(src)
            self.assertIn("Proposta Comercial", preview["html"])
            self.assertIn("data:image/png;base64,", preview["html"])
            self.assertNotIn("<script>", preview["html"].lower())
            self.assertIn("From: alice@example.com", preview["code_html"])

            with patch.object(downloads.app_settings, "download_dir", return_value=dl_dir):
                edited = eml_operations.edit_eml(
                    src,
                    "mensagem_editada",
                    from_addr="novo@example.com",
                    to_addr="destino@example.com",
                    cc_addr="copia@example.com",
                    bcc_addr="oculta@example.com",
                    subject="Assunto Atualizado",
                    body_text="Corpo atualizado.",
                )
                self.assertTrue(edited.is_file())
                edited_msg = BytesParser(policy=policy.default).parsebytes(edited.read_bytes())
                self.assertEqual(str(edited_msg["From"]), "novo@example.com")
                self.assertEqual(str(edited_msg["To"]), "destino@example.com")
                self.assertEqual(str(edited_msg["Cc"]), "copia@example.com")
                self.assertEqual(str(edited_msg["Bcc"]), "oculta@example.com")
                self.assertEqual(str(edited_msg["Subject"]), "Assunto Atualizado")
                edited_meta = eml_operations.read_eml_meta(edited)
                self.assertIn("Corpo atualizado.", edited_meta["body"])
                # Attachment must remain preserved after header/body edits
                self.assertEqual([a["name"] for a in edited_meta["attachments"]], ["proposta.txt"])

                html_out = eml_operations.eml_to_html(src, "mail_html")
                self.assertEqual(html_out.suffix.lower(), ".html")
                self.assertIn("Proposta Comercial", html_out.read_text(encoding="utf-8"))

                txt_out = eml_operations.eml_to_txt(src, "mail_txt")
                self.assertEqual(txt_out.suffix.lower(), ".txt")
                self.assertIn("De: alice@example.com", txt_out.read_text(encoding="utf-8"))

                md_out = eml_operations.eml_to_markdown(src, "mail_md")
                self.assertEqual(md_out.suffix.lower(), ".md")
                self.assertIn("# Proposta Comercial", md_out.read_text(encoding="utf-8"))

                import conversions
                with patch.object(conversions, "_html_to_pdf_via_chromium", return_value=None):
                    pdf_out = eml_operations.eml_to_pdf(src, "mail_pdf")
                self.assertEqual(pdf_out.suffix.lower(), ".pdf")
                self.assertGreater(pdf_out.stat().st_size, 0)

                docx_out = eml_operations.eml_to_word(src, "mail_word")
                self.assertEqual(docx_out.suffix.lower(), ".docx")
                self.assertGreater(docx_out.stat().st_size, 0)

                api = webapp.WebApi()
                api._viewed_paths.add(str(src))
                self.assertEqual(api.read_eml_meta(str(src))["subject"], "Proposta Comercial")
                self.assertIn("Proposta Comercial", api.read_eml_html(str(src))["html"])

    def test_complex_email_html_unwrapping_offline_sanitization_and_pdf_fallback(self):
        import conversions
        import pymupdf

        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as out_dir:
            src = Path(src_dir) / "linkedin.eml"
            msg = EmailMessage()
            msg["From"] = "LinkedIn <jobs-noreply@linkedin.com>"
            msg["To"] = "Arthur <arthur@example.com>"
            msg["Subject"] = "Vaga de Docente Superior"
            msg["Date"] = "Tue, 22 Dec 2026 18:14:07 +0000"
            msg.set_content("Resumo da vaga")
            msg.add_alternative(
                "<!doctype html><html><head>"
                "<style>@import url(https://evil.example/a.css); .cta { background: #0a66c2; color: #fff; padding: 8px 16px; }</style>"
                "</head><body bgcolor='#f3f2ef'>"
                "<table role='presentation' width='100%'><tr><td onclick='alert(1)'>"
                "<img src='https://tracker.example/pixel.gif' width='1' height='1' alt=''>"
                "<img src='https://cdn.example/generic.png' width='24' height='24' alt='image'>"
                "<img src='https://cdn.example/logo.png' width='80' height='24' alt='Senai Goiás'>"
                "<a class='cta' href='javascript:alert(2)'>Candidatar-se</a>"
                "<p>Vaga disponível em Goiânia.</p>"
                "<script>alert(3)</script>"
                "</td></tr></table></body></html>",
                subtype="html",
            )
            src.write_bytes(msg.as_bytes(policy=policy.default))

            rich_html = eml_operations._build_eml_html(
                src, dark=False, for_pdf=True, keep_styles=True, offline_images=True
            )
            self.assertIn('class="eml-head-table"', rich_html)
            self.assertEqual(rich_html.lower().count("<html"), 1)
            self.assertEqual(rich_html.lower().count("<body"), 1)
            self.assertIn(".cta { background: #0a66c2;", rich_html)
            self.assertNotIn("@import", rich_html)
            self.assertNotIn("<script", rich_html.lower())
            self.assertNotIn("onclick=", rich_html.lower())
            self.assertNotIn("javascript:", rich_html.lower())
            self.assertNotIn("tracker.example/pixel.gif", rich_html)
            self.assertNotIn("cdn.example/generic.png", rich_html)
            self.assertIn("[Senai Goiás]", rich_html)
            self.assertIn("background-color: #f3f2ef", rich_html)

            csp_html = conversions._inject_offline_csp(rich_html)
            self.assertIn("Content-Security-Policy", csp_html)
            self.assertIn("default-src 'none'", csp_html)

            with patch.object(downloads.app_settings, "download_dir", return_value=Path(out_dir)):
                # Force fallback path to verify Story rendering stays clean when Chromium is absent
                with patch.object(conversions, "_html_to_pdf_via_chromium", return_value=None):
                    fb_pdf = eml_operations.eml_to_pdf(src, "linkedin_fb")
                self.assertTrue(fb_pdf.is_file())
                with pymupdf.open(fb_pdf) as doc:
                    txt = "\n".join(p.get_text() for p in doc)
                self.assertIn("Vaga de Docente Superior", txt)
                self.assertIn("jobs-noreply@linkedin.com", txt)
                self.assertIn("Candidatar-se", txt)
                self.assertNotIn("[image]", txt.lower())

                # Verify Chromium path is preferred when available
                fake_pdf = b"%PDF-1.4\n%%EOF\n"
                with patch.object(conversions, "_html_to_pdf_via_chromium", return_value=fake_pdf) as mock_chr:
                    chr_pdf = eml_operations.eml_to_pdf(src, "linkedin_chr")
                mock_chr.assert_called_once()
                self.assertEqual(chr_pdf.read_bytes(), fake_pdf)


if __name__ == "__main__":
    unittest.main()
