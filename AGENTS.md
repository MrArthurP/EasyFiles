# AGENTS.md — Guia Técnico e de Orientação do EasyFiles para IA

Este documento orienta agentes de IA e desenvolvedores sobre a arquitetura, convenções, fluxos internos, restrições técnicas e procedimentos de teste do repositório **EasyFiles**.

> **Nota para o usuário final:** instruções de instalação e uso do aplicativo ficam em [`README.md`](README.md).

---

## 1. Visão Geral e Princípios do Projeto

- **Objetivo:** aplicativo Windows desktop (ícone na bandeja do sistema + scripts CLI independentes) para manipulação e conversão **100% local** de PDF, Word (`.docx`), PowerPoint (`.pptx`), Excel (`.xlsx`), Imagens, Markdown (`.md`), TXT e HTML, **sem enviar arquivos para a internet**.
- **Stack principal:**
  - **UI Desktop:** HTML/CSS/JS puro em `ui/` (`index.html`, `styles.css`, `app.js`), sem frameworks/bundlers, exibido via **pywebview** (WinForms + Edge WebView2) e ícone de bandeja **pystray** (`tray_app.py`).
  - **PDF:** `PyMuPDF` (`pymupdf` — renderização de páginas, inserção de texto/imagem, OCR overlay, `find_tables`, redação, recorte, compressão `rewrite_images`), `pypdf` (`PdfReader`/`PdfWriter` para mesclar, dividir, criptografar/desbloquear, girar), `reportlab` (camadas de texto/numeração/marca d'água quando necessário).
  - **Office & Documentos:** `python-docx` (Word `.docx`), `python-pptx` (PowerPoint `.pptx`), `openpyxl` (Excel `.xlsx`), `pdf2docx` (PDF → Word).
  - **OCR & NLP:** `rapidocr` + `onnxruntime` (OCR local em PDFs e imagens), `spacy` (`pt_core_news_md` com fallback gracioso) para anonimização automática.
  - **Imagens:** `Pillow` (`PNG`, `JPG`, `WEBP`, `TIFF`, `BMP`, `ICO`).

---

## 2. Estrutura de Pastas e Convenção de Imports

Todos os scripts assumem que os 6 diretórios de código estão no `sys.path`:

```python
for folder in ("main", "pdf", "word", "powerpoint", "convert", "pipeline"):
    sys.path.insert(0, str(ROOT / folder))
```

Mapeamento dos módulos:
- `tray_app.py`: ponto de entrada da bandeja do sistema (`pystray` + `webview.start()`).
- `main/`:
  - `catalog.py`: registro central de `CATEGORIES` e `OPERATIONS` (usado pela UI e pelos testes).
  - `webapp.py`: classe `WebApi` (ponte `pywebview.api`), criação/redimensionamento/recorte arredondado/animação da janela WinForms e servidor HTTP loopback local (`_serve_ui`).
  - `downloads.py`: seleção e criação segura de arquivos/pastas em Downloads ou pasta customizada (nunca sobrescreve existentes; adiciona sufixo numérico).
  - `extraction.py`: utilitários compartilhados de gravação de tabelas (`xlsx`, `csv`, `json`, `md`, `html`, `txt`), imagens (`png`, `jpg`, `webp`, `bmp`, `tiff`, `ico`), correção de orientação de tabelas PDF rotacionadas (`extract_pdf_page_tables`) e OCR com `RapidOCR` (`get_ocr_engine`, `run_ocr_on_bgr`, `extract_image_text`, `extract_image_tables`).
  - `page_ranges.py`: parser de intervalos e atalhos (`1-5`, `f` primeira, `l` última, `o` ímpares, `e` pares, ordem reversa/customizada).
  - `text_replace.py`: substituição preservando formatação de runs em `.docx` e `.pptx`.
  - `app_settings.py`: leitura/validação/persistência em `%APPDATA%\EasyFiles\settings.json`.
  - `app_info.py`: metadados dinâmicos exibidos na tela **Informações** (versão, último commit, runtime, status do LibreOffice/Office, pasta de downloads).
  - `file_picker.py`: seletor de arquivos Tkinter usado pelos scripts CLI em `pdf/`, `word/`, `powerpoint/`, `convert/`.
- `pdf/`: `operations.py` (lógica principal), `anonymizer.py` (regex + spaCy), além dos CLIs individuais (`merge.py`, `split.py`, `rotate.py`, `compress.py`, `repair.py`, `ocr.py`, `sign.py`, `redact.py`, `crop.py`, `compare.py`, `add_page_numbers.py`, `add_watermark.py`, etc.).
- `word/`: `docx_operations.py`, `docx_viewer.py` (renderizador HTML fiel de `.docx` para o visualizador interno) e CLIs `word_*.py`.
- `powerpoint/`: `pptx_operations.py`, `pptx_viewer.py` (renderizador HTML/CSS/SVG de slides `.pptx` com notas do apresentador) e CLIs `powerpoint_*.py`.
- `convert/`: `conversions.py`, `convert_images.py`, `portable_libreoffice.py` (gerenciamento de LibreOffice portátil em `%LOCALAPPDATA%\EasyFiles\libreoffice`).
- `pipeline/`: `pipeline_engine.py` (catálogo de compatibilidade entrada/saída, validação e executor sequencial com diretório temporário para etapas intermediárias) e `run_pipeline.py` (CLI para especificações JSON).
- `tools/setup_libreoffice_portable.py`: script opcional de preparação prévia do LibreOffice portátil.
- `ui/`: `index.html`, `styles.css`, `app.js`.
- `assets/`: `EF.ico`, `EF.png`, `assets/fonts/fa-solid-900.ttf` (Font Awesome 6 Free Solid), `assets/screenshots/` (prints do `README.md`).
- `tests/`: suíte `unittest` completa (`test_*.py`).

---

## 3. Regras Críticas de Arquitetura e UI

### Janela WinForms / `pywebview` (`main/webapp.py`)
1. **Servidor Loopback (`_serve_ui`):** a UI precisa ser servida por `http://127.0.0.1:<porta>/ui/index.html` e **não** via `file://`, porque o WebView2 bloqueia carregamento da fonte `fa-solid-900.ttf` em outra subpasta sob `file://`.
2. **Nunca usar `transparent=True` em `webview.create_window`:** no `pywebview` (`webview/platforms/edgechromium.py`), `transparent=True` força `form.Show()` e `form.Activate()` durante `on_navigation_start`, fazendo a janela da bandeja piscar aberta na inicialização mesmo com `hidden=True`.
3. **Bordas arredondadas e animação de janela:**
   - `_apply_rounded_corners(window, width, height, radius=12)` recorta o `HWND` via `gdi32.CreateRoundRectRgn` + `user32.SetWindowRgn` (respeitando DPI `_scale`) a cada `fit()` e `fit_viewer()`.
   - `_native_form(window)` exige `Handle` inteiro positivo e `Opacity` numérica para garantir que `Mock()` em `tests/test_webapp.py` nunca dispare chamadas Win32 reais.
   - `WebApi.show()` e `WebApi.hide_window()` animam `Opacity` e `Top` nativamente na thread WinForms (`_invoke_native`), preservando `.card` opaca e full-bleed em CSS (para jamais expor fundo quadrado do `body` durante transições).
   - Em `ui/app.js`, `minimizeWindow()` é `async` e **deve aguardar** `await api.hide_window(animate)` antes de remover `.sink` e `.viewer-mode`, evitando que o card reapareça na posição original antes de ocultar.
4. **Atributos privados em `WebApi`:** o `pywebview` serializa atributos públicos do `js_api` para o JS; mantenha estado interno com prefixo `_` (`_window`, `_lock`, `_viewed_paths`, etc.) para evitar recursão em objetos WinForms.
5. **Foco / Blur:** `on_blur` é intencionalmente no-op; a janela não minimiza ao perder foco.

### Interface e Catálogo (`ui/` + `main/catalog.py`)
- **Grade de ícones:** cada grupo em `CATEGORIES` deve ter no máximo **6 itens** (`len(group.groups) + len(group.operations) <= 6`), validado por `tests/test_catalog.py`.
- **Consistência do catálogo:** toda operação em `OPERATIONS` precisa ser alcançável em `CATEGORIES` sem duplicação dentro da mesma categoria (`test_catalog.py`).
- **Hitbox estável:** os botões de grade usam `.tile-hit` (área fixa de hover) envolvendo `.tile-card` (elemento que sobe na animação de hover), evitando flicker de entrada/saída na borda inferior.
- **Visualizadores internos:**
  - `view-pdf-viewer`: renderização de páginas PDF via `api.pdf_info` + `api.pdf_page_image` com zoom/pan.
  - `view-sign-viewer`, `view-redact-viewer`, `view-crop-viewer`: visualizadores interativos com zoom (`Ctrl+scroll` / botões) e pan (botão do scroll ou `Ctrl+botão esquerdo`).
  - `view-compare-viewer`: diff HTML em `#compare-frame`.
  - `view-word-viewer` (`presentWordFrame`): reutiliza `#word-frame` (`sandbox=""`) para `.docx` (`read_word_html`), `.pptx` (`read_powerpoint_html`), `.md`/`.markdown` com abas Visual/Código (`read_markdown_html`) e `.html`/`.htm` com fundo branco padrão (`styledPlainHtml` + `.html-mode`).
  - **Botão "Visualizar" (ícone `"eye"` `f06e`):** fica na grade principal (`renderMain()`), chama `api.pick_viewer_file()` (que autoriza o caminho em `WebApi._viewed_paths`) e abre diretamente nos visualizadores internos independentemente de `viewer_mode`.
- **Configurações (`ui/app.js` + `app_settings.py`):** alterações só persistem em **Aplicar** (`set_settings`), possuem rascunho/descartar (`draftSettings`), aviso ao tentar sair com mudanças pendentes (`warnUnsavedSettings`) e pré-visualização real de `icon_size` e `text_size`.

### Conversões e Detecção Local (`convert/conversions.py`)
- Conversões Office → PDF procuram nesta ordem: LibreOffice portátil (`%LOCALAPPDATA%\EasyFiles\libreoffice` / `tools\libreoffice`), LibreOffice instalado no sistema, Microsoft Office via COM invisível; se nenhum existir, baixa/extrai o LibreOffice portátil sob demanda com progresso.
- **Não adicione `@functools.lru_cache`** em `has_external_word_app`, `has_external_powerpoint_app`, `has_external_markdown_app` ou `has_external_pdf_app`: os testes fazem `patch.object(conversions, "_has_desktop_app", ...)` esperando reavaliação imediata.
- Ao extrair/converter PDF → Markdown ou Word → Markdown, imagens extraídas vão para uma subpasta ao lado do `.md` e caminhos são relativos.
- Scripts do Word e PowerPoint aceitam apenas `.docx` e `.pptx` (não `.doc` ou `.ppt`, exceto na conversão para PDF via Office/LibreOffice).

### Otimização e Padrões de Código
- **Regexes pré-compiladas:** sempre compile regexes (`re.compile`) em nível de módulo quando usadas dentro de loops por linha/célula/match (`_render_markdown_code_html`, `anonymizer.py`, `docx_viewer.py`, `pptx_viewer.py`, `_workbook`).
- **OCR (`extraction.py`):** passe arrays BGR C-contíguos (`np.ascontiguousarray(...)`) para `RapidOCR`, que é singleton lazy protegido por `_OCR_LOCK`.
- **Reexportações em `pdf/operations.py`:** `ANONYMIZE_ENTITIES` e `DEFAULT_ANONYMIZE_ENTITIES` são importadas a partir de `operations` por `main/catalog.py` e `pdf/redact.py`; nunca remova esses imports ao limpar `pdf/operations.py`.

---

## 4. Ambiente de Desenvolvimento, Testes e Build

### Ambiente e Shell (Windows PowerShell 5.1)
- Use sempre o interpretador da venv do projeto: `d:\Projetos\EasyFiles\.venv\Scripts\python.exe`.
- No Windows PowerShell 5.1, evite `&&` / `||` (use `;`) e comandos POSIX (`grep`, `head`, `tail`, `rm -rf`).

### Executar Suíte de Testes (obrigatório após edições)
```powershell
d:\Projetos\EasyFiles\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
Para testes específicos mais rápidos durante iterações:
```powershell
d:\Projetos\EasyFiles\.venv\Scripts\python.exe -m unittest tests.test_webapp tests.test_catalog -v
```

### Build do Executável (somente quando o usuário pedir)
**Não** gere `dist\easyfiles.exe` automaticamente após alterações comuns — `tray_app.py` roda diretamente pela `.venv`. Só gere o `.exe` quando explicitamente solicitado, fechando qualquer instância aberta antes:

```powershell
d:\Projetos\EasyFiles\.venv\Scripts\python.exe -m PyInstaller --noconfirm easyfiles.spec
```
*(O arquivo `easyfiles.spec` empacota `main`, `pdf`, `word`, `powerpoint`, `convert`, `pipeline`, `assets`, `ui`, `rapidocr`, `onnxruntime`, `spacy`, `thinc` e `pt_core_news_md`.)*

---

## 5. Estrutura Git, Branches e Qualidade dos Commits

### Branches do Repositório
O projeto utiliza `main` como branch principal de integração e mantém uma branch dedicada para cada pasta/domínio do repositório:

- `main`: branch principal estável (integração final) e alterações em `main/` e arquivos raiz (`tray_app.py`, `AGENTS.md`, `README.md`).
- `pdf`: alterações em `pdf/`.
- `word`: alterações em `word/`.
- `powerpoint`: alterações em `powerpoint/`.
- `excel`: alterações em `excel/`.
- `convert`: alterações em `convert/`.
- `pipeline`: alterações em `pipeline/`.
- `ui`: alterações em `ui/` (`index.html`, `styles.css`, `app.js`).
- `assets`: ícones, fontes e capturas em `assets/`.
- `tests`: suíte de testes em `tests/`.
- `tools`: utilitários auxiliares em `tools/`.

### Fluxo Recomendado para Commits de Alta Qualidade
1. **Sincronize e trabalhe na branch da pasta certa:**
   - Para alterar código de um módulo (ex.: `ui/`, `pdf/`, `pipeline/`), alinhe a branch da pasta com `main` (`git checkout <pasta>; git merge --ff-only main` ou `git rebase main`) antes de commitar.
   - Se uma funcionalidade tocar várias pastas (ex.: `pipeline/` + `ui/` + `tests/`), **separe em commits atômicos na respectiva branch de cada pasta** antes de integrar em `main`, em vez de misturar tudo em um único commit genérico.
2. **Mensagens no padrão Conventional Commits (`<tipo>(<escopo>): <resumo imperativo>`):**
   - Tipos comuns: `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `chore`.
   - Escopo: nome da pasta/módulo (`ui`, `pdf`, `word`, `powerpoint`, `convert`, `pipeline`, `main`, `tests`, `assets`, `tools`).
   - Exemplo: `feat(ui): add pipeline delete confirmation dialog` ou `fix(main): sanitize XLSX control characters`.
   - Descreva no corpo do commit **o porquê** da mudança quando envolver regra de negócio, bug sutil ou decisão de arquitetura.
3. **Validação antes de integrar e enviar (`push`):**
   - Execute `d:\Projetos\EasyFiles\.venv\Scripts\python.exe -m unittest discover -s tests -v` antes de fechar o merge em `main` — nunca integre código quebrado.
   - Faça o merge das branches de pasta para `main` (`git checkout main; git merge --no-ff <pasta>` ou `--ff-only`), atualize as branches sincronizadas e envie ao remoto (`git push origin main` e branches atualizadas).
   - Nunca faça `git add -A` cego incluindo artefatos locais ignorados (`.venv/`, `dist/`, `build/`, `*.spec`, `tools/libreoffice/`, `__pycache__/`) e nunca use `--force` em `main`.
