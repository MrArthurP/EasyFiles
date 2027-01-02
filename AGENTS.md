# AGENTS.md — Guia Técnico e de Orientação do Poppings para IA

Este documento orienta agentes de IA e desenvolvedores sobre a arquitetura, convenções, fluxos internos, restrições técnicas e procedimentos de teste do repositório **Poppings** (repositório `MrArthurP/Poppings`; pastas de dados `%APPDATA%\EasyFiles` e pacote interno `src/easyfiles/` são mantidos por compatibilidade até migração dedicada).

> **Nota para o usuário final:** instruções de instalação e uso do aplicativo ficam em [`README.md`](README.md).
>
> **Regra obrigatória de manutenção:** sempre que uma implementação alterar arquitetura, módulos, convenções de UI, comportamentos críticos, paletas, testes ou armadilhas técnicas relevantes ao trabalho de IA, **atualize este `AGENTS.md` imediatamente após as mudanças** (antes de encerrar a entrega ou commitar).

---

## 1. Visão Geral e Princípios do Projeto

- **Objetivo:** aplicativo Windows desktop (ícone na bandeja do sistema + scripts CLI independentes) para manipulação e conversão **100% local** de PDF, Word (`.docx`), PowerPoint (`.pptx`), Excel (`.xlsx`), Imagens, CSV, JSON, Markdown (`.md`), TXT, HTML, Referências (`.bib`, `.ris`, `.xml`, `.nbib`, `.rdf`, `.enw`) e E-mail (`.eml`), **sem enviar arquivos para a internet**.
- **Stack principal:**
  - **UI Desktop:** HTML/CSS/JS puro em `ui/` (`index.html`, `styles.css`, `app.js`, `picker.html`, `picker.js`), sem frameworks/bundlers, exibido via **pywebview** (WinForms + Edge WebView2) e ícone de bandeja **pystray** (`tray_app.py`).
  - **PDF:** `PyMuPDF` (`pymupdf` — renderização de páginas, inserção de texto/imagem, OCR overlay, `find_tables`, redação, recorte, `pdf_to_html`, compressão `rewrite_images`), `pypdf` (`PdfReader`/`PdfWriter` para mesclar, dividir, criptografar/desbloquear, girar), `reportlab` (camadas de texto/numeração/marca d'água quando necessário).
  - **Office & Documentos:** `python-docx` (Word `.docx`), `python-pptx` (PowerPoint `.pptx`), `openpyxl` (Excel `.xlsx`), `pdf2docx` (PDF → Word).
  - **E-mail (`.eml`):** biblioteca padrão do Python (`email` / `BytesParser(policy=email.policy.default)`), sem dependências extras.
  - **OCR & NLP:** `rapidocr` + `onnxruntime` (OCR local em PDFs e imagens), `spacy` (`pt_core_news_md` com fallback gracioso) para anonimização automática.
  - **Imagens:** `Pillow` (`PNG`, `JPG`, `WEBP`, `TIFF`, `BMP`, `ICO`).

---

## 2. Estrutura de Pastas e Convenção de Imports

Todos os scripts assumem que os 7 diretórios de código estão no `sys.path`:

```python
for folder in ("main", "pdf", "word", "powerpoint", "excel", "convert", "pipeline"):
    sys.path.insert(0, str(ROOT / folder))
```

Mapeamento dos módulos:
- `tray_app.py`: ponto de entrada da bandeja do sistema (`pystray` + `webview.start(..., icon=assets/poppings.ico)` + `SetCurrentProcessExplicitAppUserModelID("Poppings.Desktop")` para ícone correto na barra de tarefas; `make_icon()` com fallback `poppings.png → poppings.ico → ícone RGBA em memória`).
- `main/`:
  - `splash.py`: splash screen leve 100% stdlib (Win32 User32/GDI32 via `ctypes.WinDLL(...)` **privados** — nunca `ctypes.windll`, pois alterar `.argtypes` no singleton global quebra `SetWindowPos` do `pywebview`/`winforms.py` — `CreateRoundRectRgn` + `DrawIconEx` com `assets/poppings.ico` + `queue` em thread daemon, nunca `tkinter` para evitar `Tcl_AsyncDelete` em thread secundária), usa gradiente com a paleta das ferramentas principais (`indigo`, `teal`, `lime`, `gold`, `pink`, `fuchsia`, `violet` e `silver` no percentual), ativa `SetProcessDPIAware()` antes de medir DPI/tela (evitando salto de resolução/posição quando `webapp.py` carrega), exibida em ~20–75 ms logo em `tray_app.py` (somente fora de `--tray`/`--hidden` e após `_claim_single_instance`) antes de importar `pystray`/`webview`/`webapp`, com barra de progresso gradiente suave (`0–100%` monotônica) e fade-out ao carregar a janela principal (também fecha eventual `pyi_splash`).
  - `catalog.py`: registro central de `CATEGORIES` e `OPERATIONS` (usado pela UI e pelos testes).
  - `webapp.py`: classe `WebApi` (ponte `pywebview.api`), `_PickerBridge` (ponte do seletor em janela separada), criação/redimensionamento/arraste/recorte arredondado/animação da janela WinForms, desativação de zoom do WebView2 (`_disable_webview_zoom`) e servidor HTTP loopback local (`_serve_ui`). Reexporta os helpers extraídos em `pdf_repair.py` e `picker_helpers.py`.
  - `pdf_repair.py`: `_is_repairable_pdf_error()` e `_repair_pdf_to_temp()` (reparo seguro via MuPDF com fallback `pypdf`).
  - `picker_helpers.py`: `_format_file_size`, `_windows_drives`, `_png_preview_data_url` e cache LRU thread-safe `_pdf_render_cache` (`_pdf_cache_get`/`_pdf_cache_put`).
  - `downloads.py`: seleção e criação segura de arquivos/pastas em Downloads ou pasta customizada (nunca sobrescreve existentes; adiciona sufixo numérico).
  - `extraction.py`: utilitários compartilhados de gravação de tabelas (`xlsx`, `csv`, `json`, `md`, `html`, `txt`), imagens (`png`, `jpg`, `webp`, `bmp`, `tiff`, `ico`), correção de orientação de tabelas PDF rotacionadas (`extract_pdf_page_tables`) e OCR com `RapidOCR` (`get_ocr_engine`, `run_ocr_on_bgr`, `extract_image_text`, `extract_image_tables`).
  - `references.py`: extração e formatação de referências bibliográficas (`ABNT`, `APA`, `IEEE`, `Vancouver`, etc.) em múltiplos formatos.
  - `page_ranges.py`: parser de intervalos e atalhos (`1-5`, `f` primeira, `l` última, `o` ímpares, `e` pares, ordem reversa/customizada).
  - `text_replace.py`: substituição preservando formatação de runs em `.docx` e `.pptx`.
  - `app_settings.py`: leitura/validação/persistência em `%APPDATA%\EasyFiles\settings.json` (`custom_viewers`, `home_mode`, `home_order`, `home_hidden`, `language`, `icon_size`, `text_size`, animações) e histórico persistente em `%APPDATA%\EasyFiles\history.json` (`load_history`, `save_history`, `clear_history`, `MAX_HISTORY_ITEMS = 200`).
  - `app_info.py`: metadados dinâmicos exibidos na tela **Informações** (versão, último commit, runtime, status do LibreOffice/Office, pasta de downloads).
  - `app_updater.py`: consulta GitHub Releases (`/releases/latest`), compara versões numericamente (com fallback para extrair a versão do nome do instalador `.exe`/release quando a tag não for numérica, ex.: `"update"`), baixa o instalador `.exe` (prioriza asset com `setup` no nome) e inicia a atualização.
  - `i18n.py`: traduções (`pt-BR`, `en`, `es`) para categorias, operações (incluindo padrão `X para Y`), campos e tipos do pipeline.
  - `file_picker.py`: seletor de arquivos Tkinter usado pelos scripts CLI em `pdf/`, `word/`, `powerpoint/`, `convert/`.
- `pdf/`: `operations.py` (lógica principal), `anonymizer.py` (regex + spaCy), além dos CLIs individuais (`merge.py`, `split.py`, `rotate.py`, `compress.py`, `repair.py`, `ocr.py`, `sign.py`, `redact.py`, `crop.py`, `compare.py`, `add_page_numbers.py`, `add_watermark.py`, etc.).
- `word/`: `docx_operations.py`, `docx_viewer.py` (renderizador HTML fiel de `.docx` para o visualizador interno) e CLIs `word_*.py`.
- `powerpoint/`: `pptx_operations.py`, `pptx_viewer.py` (renderizador HTML/CSS/SVG de slides `.pptx` com notas do apresentador) e CLIs `powerpoint_*.py`.
- `excel/`: `excel_operations.py` (mesclar/separar/remover/extrair abas, comparar, anonimizar, extrair imagens).
- `convert/`: dividido em módulos coesos com **`conversions.py` como fachada pública** (reexportando todos os símbolos para preservar compatibilidade com testes/`patch.object(conversions, ...)`): `image_ops.py` (geometria, compressão, metadados, conversão e `images_to_pdf`), `formatters.py` (`format_json`, `format_xml`, `format_html`, `format_csv`, `format_markdown`, `format_txt` + `_read_text_file`, `_detect_csv_delimiter`, `_split_md_table_row`), `previews.py` (highlighters e `render_text_preview`, `render_excel_preview`, `render_markdown_preview`), `pdf_docx_polish.py` (vetores PDF, SVG inline, `_keep_word_spaces`, `_enhance_pdf_docx`, `pdf_to_word`), `office_converters.py` (`word_to_*`, `powerpoint_to_*`), `data_converters.py` (`json_to_*`, `xml_to_*`, `txt_to_html`, `markdown_to_txt/powerpoint`, `html_to_markdown/txt`), `conversions.py` (conversões PDF/MD/CSV, LibreOffice/COM, Chromium offline com CSP e detecção de apps desktop), `eml_operations.py` (visualizador HTML + fonte RFC 5322, `read_eml_meta`, `_prepare_email_html_parts`, editor de cabeçalhos/corpo e conversões `.eml → html/pdf/docx/md/txt`), `convert_images.py`, `portable_libreoffice.py`.
- `pipeline/`: `pipeline_engine.py` (catálogo de compatibilidade entrada/saída, validação, `PipelineStepError`, `out_paths`, `per_file_values`, execução adaptativa `1→1`/`1→N`/`N→1`/`N→N`, pausa/retomada interativa e persistência em `%APPDATA%\EasyFiles\pipelines.json`) e `run_pipeline.py` (CLI para especificações JSON).
- `tools/`: `easyfiles.iss` (instalador Inno Setup 6) e `setup_libreoffice_portable.py`.
- `pyproject.toml`: metadados PEP 621, **fonte única da versão** (`app_info.py` e `build_installer.py` leem dali), dependências, configuração de `pytest`/`ruff` e entrypoint GUI (`easyfiles = "easyfiles.__main__:main"`).
- `src/easyfiles/`: pacote Python profissional (**Fase 3A/3B — fachada incremental sobre as pastas existentes**, sem duplicar lógica nem quebrar scripts/CLIs/PyInstaller): `core/` (`paths` como fonte única de `PROJECT_ROOT`/`ASSETS_DIR`/`UI_DIR`, `catalog`, `settings`, `i18n`, `downloads`, `extraction`, `page_ranges`, `text_replace`, `updater`, `app_info`), `formats/` (`pdf`, `pdf_anonymizer`, `word`, `word_viewer`, `powerpoint`, `powerpoint_viewer`, `excel`, `images`, `email`, `text_data`, `references`), `conversions/` (`conversions`, `image_ops`, `formatters`, `previews`, `pdf_docx_polish`, `office_converters`, `data_converters`, `portable_libreoffice`), `pipeline/` (`engine`), `app/` (`splash`, `webapp`) e `cli/` (`python -m easyfiles.cli <comando>`, unificando os scripts CLI existentes).
- `ui/`: **modular sem bundler** — `index.html`, `picker.html`, `picker.js`, **`styles.css`** (entrypoint com `@import` nativo em ordem de cascata para `ui/css/base.css`, `viewers.css`, `components.css`, `organize_picker.css`, `pipeline.css`; atenção: caminhos relativos dentro de `ui/css/` precisam subir dois níveis, ex.: `url("../../assets/fonts/fa-solid-900.ttf")`), e **`ui/js/`** (`core.js`, `home.js`, `operations.js`, `viewers_pdf.js`, `viewers_media.js`, `pipeline.js`, `settings.js`, `bootstrap.js`, carregados em ordem fixa por `index.html`).
- `assets/`: `poppings.ico`, `poppings.png`, `assets/fonts/fa-solid-900.ttf` (Font Awesome 6 Free Solid), `assets/screenshots/` (prints do `README.md`).
- `tests/`: suíte `unittest` completa (`test_*.py`, incluindo `test_eml.py`, `test_pipeline.py`, `test_webapp.py`, `test_catalog.py`).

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
4. **Atributos privados em `WebApi`:** o `pywebview` serializa atributos públicos do `js_api` para o JS; mantenha estado interno com prefixo `_` (`_window`, `_lock`, `_viewed_paths`, `_resize_origin`, etc.) para evitar recursão em objetos WinForms.
5. **Foco / Blur:** `on_blur` é intencionalmente no-op; a janela não minimiza ao perder foco.
6. **Zoom nativo do WebView2 desativado (`_disable_webview_zoom`):** o `pywebview` liga `CoreWebView2.Settings.IsZoomControlEnabled = True` por padrão. Sempre chame `_disable_webview_zoom(window)` (nos hooks nativos e em `loaded`) na janela principal e no seletor para que `Ctrl+Scroll` / pinça nunca deem zoom na interface inteira.
7. **Redimensionamento de janelas (principal, `.viewer-mode` e seletor):** `start_window_resize(edge, compact=False)` / `resize_window` (via `_compute_resized_rect`, `_capture_resize_origin`, `_apply_resize_bounds`) expõem 8 alças (`n`, `s`, `e`, `w`, `ne`, `nw`, `se`, `sw`) sempre visíveis (`.win-resize-handles { display: contents; }`), usando deltas em `screenX`/`screenY` + `SetWindowPos` respeitando DPI e mantendo os cantos arredondados (`min 192×220` na janela principal com `.card.user-resized` e grade `repeat(auto-fit, var(--tile-size, 88px))` sem alterar o tamanho dos botões; `min 540×380` nos visualizadores/pipeline; `min 540×360` no seletor). Duplo clique em qualquer um dos 4 cantos (`ne`, `nw`, `se`, `sw`) restaura o tamanho original da janela (`fit()` na principal, `reset_viewer_size()` em `.viewer-mode`, `reset_window_size()` no seletor).
8. **Filtros de arquivo do `pywebview`:** `pywebview.util.parse_file_type` rejeita hífen (`-`) na descrição do filtro em `main/catalog.py` (ex.: use `"Emails (*.eml)"`, nunca `"E-mails (*.eml)"`).

### Interface, Paleta e Catálogo (`ui/` + `main/catalog.py`)
- **Hierarquia da tela principal:** ferramenta → subferramenta → tipo de arquivo (`Organizar`, `Otimizar`, `Editar`, `Segurança`, `Extrair`, `Converter` + `Pipeline` + `Visualizar`). Em **Organizar**, todos os 5 subgrupos incluem **Word** (por seções: `word_merge`, `word_split`, `word_remove_sections`, `word_extract_sections`, `word_organize_sections`) e **PowerPoint** (por slides: `powerpoint_merge`, `powerpoint_split`, `powerpoint_remove_slides`, `powerpoint_extract_slides`, `powerpoint_organize_slides`).
- **Paletas distintas (obrigatório respeitar em `catalog.py`, `app.js`, `picker.js` e `webapp.py`):**
  - **Ferramentas principais:** `indigo` (`#818CF8`), `teal` (`#2DD4BF`), `violet` (`#A78BFA`), `gold` (`#E2C08D`), `lime` (`#A3D977`), `fuchsia` (`#E879F9`), `pink` (`#EC4899` Pipeline), `silver` (`#CBD5E1` Visualizar).
  - **Arquivos (unificada por família):** `pdf` (`#E5484D`), `word` (`#3B82F6`), `powerpoint` (`#F97316`), `excel` (`#22C55E`), `image` (`#06B6D4` — todas as imagens), `data` (`#FACC15` — `csv`, `tsv`, `json`, `xml`, `yaml`), `html` (`#38BDF8`), `email` (`#FB7185` — `.eml`), `text` (`#B8C0CC` — `txt`, `md`, referências e logs), `multi` (`#9CA3AF` apenas para genérico/misto). Nunca deixe ícones de tipos de arquivo (`file-pdf`, `file-word`, `file-powerpoint`, `file-excel`, `file-image`) com `color="multi"`.
- **Grade de ícones:** cada subgrupo em `CATEGORIES` deve ter no máximo **6 itens** (`len(group.groups) + len(group.operations) <= 6`), validado por `tests/test_catalog.py`. Em `Converter → PDF`, as 6 conversões para imagem (`PNG`, `JPG`, `WEBP`, `TIFF`, `BMP`, `ICO`) ficam no subgrupo `conv_pdf_images`.
- **Consistência do catálogo:** toda operação em `OPERATIONS` precisa ser alcançável em `CATEGORIES` sem duplicação dentro da mesma categoria (`test_catalog.py`).
- **Hitbox estável:** os botões de grade usam `.tile-hit` (área fixa de hover) envolvendo `.tile-card` (elemento que sobe na animação de hover), evitando flicker de entrada/saída na borda inferior.
- **Dropdown customizado (`enhanceSelect` em `ui/app.js` + `.ef-select-menu` em `ui/styles.css`):** substitui o popup nativo do `<select>` (que vaza da janela e exibe barra branca grossa no WebView2), mantendo o `<select>` oculto no DOM, limitando `max-height` estritamente dentro de `#card` (abre para cima se faltar espaço abaixo) e aplicando barra de rolagem fina escura (`#464B59`).
- **Setas de ordenação e exclusão:** em listas reordenáveis (Pipeline, `Organizar páginas`, `Juntar`) use sempre os ícones Font Awesome sólidos `caret-up` (`f0d8`) e `caret-down` (`f0d7`) — nunca `↑`/`↓` finas — e `trash-can` (`f2ed`) para remover etapas do pipeline.
- **Zoom de `<iframe>` sem escalar barra de rolagem:** em `applyWordZoom`, `applyCompareZoom`, `applyWordRedactZoom`, `applyExcelRedactZoom`, `applyEmlEditorZoom` e `setOrganizeZoom` (modo não-PDF), **use sempre `frame.style.zoom = String(zoom)`** com `width: 100%; height: 100%; transform: none;`. Nunca use `transform: scale(...)` em `<iframe>`, pois isso multiplica a largura da barra de rolagem nativa. Em `#word-frame`, `#compare-frame`, `#eml-preview-frame` e `#organize-frame` (que devem permanecer `sandbox=""`), `body.ctrl-zoom-active` desativa `pointer-events` enquanto `Ctrl` está pressionado para que `Ctrl+Scroll` aplique zoom no arquivo.
- **Assinatura PDF (`view-sign-viewer`):**
  - Mantenha a barra inline `#viewer-sign-editor` (`Texto`/`Imagem PNG`, nome, fonte com prévia e seletor PNG com `openSignViewer({ preservePlacements: true })`).
  - Use sempre `"Imagem PNG"` (nunca `"Imagem"`) como valor de `signState.source`.
  - Mantenha `minSignatureSize()`, `flex: none` em `.sig-overlay-text`/`.sig-overlay-line`/`.sig-overlay-date` e altura mínima de `30pt` em `_stamp_signature()` para impedir que o texto da assinatura suma ao redimensionar.
- **Seletor interno exclusivo (`ui/picker.html` + `ui/picker.js`):** abre em janela própria ao lado da janela do canto, suporta arrastar e soltar para a janela do processo e ocultação de colunas por botão direito. Em `injectViewerTextScale()` (`ui/picker.js`), injete sempre overrides responsivos para `.code-sheet`/`.md-page`/`.word-page`/`.csv-card`/`.xlsx-card`/`.eml-card` (evitando corte lateral de larguras fixas dentro da prévia estreita) e barras de rolagem finas escuras; em `preview_picker_file()` (`main/webapp.py`), `.md` usa `preview["html"]` (não `preview_html`), `.eml` renderiza via `eml_operations.render_eml_preview()` e `.pptx` aplica `zoom` proporcional ao slide.
- **Matriz de conversões (`convert/conversions.py` + `main/catalog.py` + `pipeline/pipeline_engine.py`):** além dos grupos já existentes, **Converter** inclui `XML` (`conv_xml`: JSON, CSV, Excel, HTML, TXT, PDF), `JSON` completo (Excel, CSV, XML, HTML, Markdown, PDF), `Word` (+ HTML, TXT, PowerPoint), `PowerPoint` (+ Word, Markdown, HTML, TXT), `TXT` (+ HTML), `Markdown` (+ PowerPoint, TXT) e `HTML` (+ Markdown, TXT) — respeitando o limite de 6 itens por subgrupo.
- **Visualizadores internos:**
  - `view-pdf-viewer`: renderização de páginas PDF via `api.pdf_info` + `api.pdf_page_image` com zoom/pan.
  - `view-sign-viewer`, `view-redact-viewer`, `view-crop-viewer`, `view-organize-viewer`, `view-image-editor`: visualizadores interativos com zoom (`Ctrl+scroll` / botões) e pan. O `view-organize-viewer` (`ORGANIZE_VIEWER_OPS`) é compartilhado entre **PDF**, **PowerPoint** (`pptx_slides_preview`), **Word** (`docx_sections_preview` com seletor ao vivo `#organize-split-mode` usando `WORD_SPLIT_MODES`: `Automático`, `Páginas do Word` via `<w:lastRenderedPageBreak/>`, `Quebra de página`, `Quebra de seção`, `Título 1/2/3`, `Qualquer título (1-3)`, `Por tabela`, `Por parágrafo`, `Linha em branco`) e **Excel** (`xlsx_sheets_preview`) para todas as 11 operações com modo `Automático`/`Manual`, reutilizando `#organize-img` (PDF), `#organize-frame` (`sandbox=""`, demais formatos) e miniaturas `.organize-mini-frame` para Word/PowerPoint.
  - `view-compare-viewer`: diff HTML em `#compare-frame` (`sandbox=""`).
  - `view-word-viewer` (`presentWordFrame`): reutiliza `#word-frame` (`sandbox=""`) para `.docx` (`read_word_html`), `.pptx` (`read_powerpoint_html`), `.md`/`.markdown` (`read_markdown_html`), `.eml` (`read_eml_html`, com abas Visual/Código), `.xlsx`/`.xlsm` (`read_excel_html`, abas de planilha), `.html`/`.htm` (`styledPlainHtml` + `.html-mode`) e arquivos de texto genéricos (`read_text_html`).
  - `view-eml-editor` (`openEmlEditor`): editor `.viewer-mode` em tela dividida (`fit_viewer(1020, 660)`, divisória arrastável `#eml-editor-splitter`) com cabeçalhos (`De`, `Para`, `Cc`, `Cco`, `Data` + `Agora`, `Assunto`), corpo em texto com contador e preservação de HTML original até edição do corpo, barra de anexos preservados, `Restaurar`, toggle `Prévia`, pré-visualização ao vivo em `#eml-preview-frame` (`sandbox=""`, `frame.style.zoom`), nome de saída inline e retorno por `BACK_ON_MINIMIZE_VIEWS`.
  - **Botão "Visualizar" (ícone `"eye"` `f06e`):** fica na grade principal (`renderMain()`), chama `api.pick_viewer_file()` (que autoriza o caminho em `WebApi._viewed_paths`) e abre diretamente nos visualizadores internos independentemente de `viewer_mode`.
- **Pipeline Studio (`#view-pipeline`):**
  - Abre inicialmente em `fit_viewer(1060, 620)` com painel **Filtros** animado à esquerda de **Funções** (`#pipeline-filter-popover` + `#pipeline-splitter-filters`, checkboxes em colunas `Tipos de funções` e `Tipos de arquivos`, e `#pipeline-hide-invalid`).
  - **Cascata CSS crítica:** regras de `min-width` das colunas (`190px` Filtros, `185px` Funções, `300px` Fluxo, `215px` Detalhes) devem usar especificidade `.pipeline-workspace ...` para não serem sobrescritas por `.pipeline-pane { min-width: 0; }`.
  - **Conexões contínuas e arraste livre:** o próprio `.pipe-connector` é a área de soltura entre etapas adjacentes (`flex: none;`, conduto `top: -3px; bottom: -3px;`). Funções incompatíveis podem ser arrastadas (exibem aviso/conector vermelho e bloqueiam salvar até corrigir).
  - **Etapas manuais por documento e erros:** `PER_FILE_MANUAL_OPS` (`sign`, `crop`, `redact`, `organize_pages`, `remove_pages`, `extract_pages`, `powerpoint_organize_slides`, `powerpoint_remove_slides`, `powerpoint_extract_slides`, `word_organize_sections`, `word_remove_sections`, `word_extract_sections`, `excel_remove_sheets`, `excel_extract_sheets`, `word_redact`, `excel_redact`) usam `manualQueue` + `per_file_values` com numeração consistente `(i/N)` no cabeçalho e no botão. `execute_pipeline(..., out_paths=...)` retorna os caminhos reais (nunca `step_dir` bruto), `excel_merge` faz pass-through com 1 planilha dentro do pipeline e `PipelineStepError` alimenta o diálogo `#pipeline-error-dialog` (Reparar / Pular e continuar / Encerrar) preservando a pasta temporária da sessão.
  - **Uso direto e aviso de saída sem salvar:** não há botão dedicado de *Pipe rápido* no hub. Dentro do criador (`#view-pipeline`), o botão **`Usar`** (`#pipeline-use`) executa o fluxo atual em memória (`id: "__quick__"`, `quick: true`) preservando o rascunho ao voltar. Ao tentar sair de `#view-pipeline` com alterações pendentes (`isPipelineDirty()` comparando `pipelineSnapshot()` com `pipelineState.initialSnapshot`), exibe o diálogo `#pipeline-unsaved-confirm` (`Continuar editando` / `Sair sem salvar`).
- **Configurações (`ui/js/settings.js` + `app_settings.py`):** **Design e Animações** e **Geral** usam o mesmo padrão de **acordeões compactos** (`.settings-acc` com resumo do valor atual à direita via `updateSettingsAccordionSummaries()` e animação `grid-template-rows`, `bindSettingsAccordions()`). Em **Design e Animações**, ficam os acordeões `Tema de aparência` (`#theme-grid` responsivo 3→6 colunas), `Tamanhos`, `Animações` e `Tela de Início` (`.segmented.home-tri` com `@container (min-width: 260px)` para larguras iguais em janelas largas). Em **Geral**, ficam `Idioma`, `Abrir arquivos via`, `Pasta de downloads` e `Histórico`. Alterações só persistem em **Aplicar** (`set_settings`), possuem rascunho/descartar (`draftSettings`), aviso ao tentar sair com mudanças pendentes (`warnUnsavedSettings`) e pré-visualização real de `icon_size`, `text_size` e **6 temas de aparência** (`THEMES`: `dark`, `light`, `cyber`, `ocean`, `forest`, `sunset`, via `data-theme` em `<html>` com tokens semânticos em `ui/css/base.css` e sincronização automática com o seletor separado via `window.applyTheme`). O histórico persiste em `%APPDATA%\EasyFiles\history.json` (não é limpo ao fechar o app) e só pode ser apagado em **Configurações → Geral** via `#settings-clear-history` + confirmação irreversível `#history-clear-confirm` (sem excluir arquivos do disco). Na tela de resultado (`#view-result`), **Abrir** usa `openProcessedInPicker()` (`initial_dir` + `auto_preview`); no **Histórico** (`#view-history`), arquivos abrem diretamente via `openOutputFile()` (sem passar pelo seletor), enquanto pastas usam `openProcessedInPicker()`.

### Conversões e Detecção Local (`convert/conversions.py`)
- Conversões Office → PDF procuram nesta ordem: LibreOffice portátil (`%LOCALAPPDATA%\EasyFiles\libreoffice` / `tools\libreoffice`), LibreOffice instalado no sistema, Microsoft Office via COM invisível; se nenhum existir, baixa/extrai o LibreOffice portátil sob demanda com progresso.
- **Não adicione `@functools.lru_cache`** em `has_external_word_app`, `has_external_powerpoint_app`, `has_external_markdown_app` ou `has_external_pdf_app`: os testes fazem `patch.object(conversions, "_has_desktop_app", ...)` esperando reavaliação imediata.
- Ao extrair/converter PDF → Markdown ou Word → Markdown, imagens extraídas vão para uma subpasta ao lado do `.md` e caminhos são relativos.
- Scripts do Word e PowerPoint aceitam apenas `.docx` e `.pptx` (não `.doc` ou `.ppt`, exceto na conversão para PDF via Office/LibreOffice).
- **`eml_to_pdf` offline via Chromium/Edge (`convert/eml_operations.py` + `convert/conversions.py`):** e-mails reais (ex.: LinkedIn/newsletters) usam CSS flexbox, tabelas aninhadas, `<style>` e pixels de rastreamento que o `pymupdf.Story` desconfigura. `eml_to_pdf` desenrola `<html>`/`<body>` (`_prepare_email_html_parts`), usa cabeçalho `<table class="eml-head-table">`, remove pixels/imagens remotas quebradas offline e renderiza via `_html_to_pdf_via_chromium()` (Microsoft Edge/Chrome local com `--headless=new`, `--disable-background-networking`, `CREATE_NO_WINDOW` e CSP `default-src 'none'; img-src data: file:; style-src 'unsafe-inline' data: file:; font-src data: file:;`). Nunca remova o CSP nem faça requisições externas; mantenha o fallback para `_html_string_to_pdf_bytes()` caso nenhum navegador Chromium esteja disponível.
- **Qualidade de conversão `pdf_to_word` e demais formatos (`convert/conversions.py`):**
  - Mantenha `parse_stream_table=True` no `pdf2docx` (desligar quebra tabelas estilo *booktabs* sem bordas verticais). Logo após `converter.convert()`, `_enhance_pdf_docx(source, converted)` usa a geometria do `PyMuPDF` para: (1) corrigir alinhamento `CENTER`/`RIGHT` em relação ao centro real da página (o `pdf2docx` usa margens assimétricas), (2) reinserir campos de preenchimento vetoriais (ex.: `CPF: ____`) com sublinhados `_` visíveis (nunca `\u00a0` sublinhado, pois Word/LibreOffice omitem o sublinhado em espaços finais), (3) restaurar divisórias horizontais e linhas de assinatura centralizadas via parágrafos compactos (`line_spacing=Pt(1)`, `space_before/after=Pt(0)`) com `<w:pBdr>` de largura real (evita recorte pela indentação do parágrafo de texto e reduz `bottom_margin` apenas o mínimo necessário para impedir quebra extra de página), e (4) limpar bordas superiores cheias indevidas sobre cabeçalhos de assinatura capturados por *stream tables*.
  - `pdf_to_html` (`Layout fiel`) injeta `<svg class="ef-pdf-vec">` atrás do texto (`z-index: 0`) com linhas e retângulos vetoriais da página. `pdf_to_markdown` (e `pdf_to_html` `Texto corrido`) emite `---` para divisórias largas, `_` proporcionais para linhas vetoriais de preenchimento na mesma baseline e agrupa bullets consecutivos em um único `<ul>`.
  - `_HtmlToWordParser` preserva `text-align`, usa `<w:pBdr>` em `<hr>` e formatação inline dentro de tabelas (com `_apply_docx_table_borders`). `markdown_to_word` e `markdown_to_html` suportam `hr` (`---`/`***`/`___`) e `blockquote` (`>`); `markdown_to_word` e `powerpoint_to_word` aplicam bordas/cabeçalho em tabelas e formatação inline em células. `markdown_to_powerpoint` usa `_parse_markdown_blocks` (criando tabelas PPTX reais em vez de texto cru) e `word_to_powerpoint` itera `doc.iter_inner_content()` preservando tabelas e imagens. `html_to_markdown` preserva espaço antes de tags inline e converte `<table>` via `_markdown_table()`.

### Otimização e Padrões de Código
- **Regexes pré-compiladas:** sempre compile regexes (`re.compile`) em nível de módulo quando usadas dentro de loops por linha/célula/match (`_render_markdown_code_html`, `_HTML_TAG_STRIP_RE`, `references.py`, `anonymizer.py`, `docx_viewer.py`, `pptx_viewer.py`, `_workbook`).
- **Cache LRU de renderização PDF (`main/webapp.py`):** `preview_picker_file()`, `pdf_page_image()` e `pdf_thumbnails()` compartilham `_pdf_render_cache` (`OrderedDict` thread-safe, máx. 40 entradas, chaveado por `(caminho, st_mtime_ns, st_size, página, largura)`) mantendo `data:image/png;base64,`. Em `list_picker_dir()`, filtre extensões com `os.path.splitext` antes de `is_file()`/`stat()`.
- **Leitura/clonagem eficiente em Office e helpers compartilhados:** `excel/excel_operations.py` importa `openpyxl` de forma *lazy* (reduzindo ~800 ms no boot), `redact_workbook()` usa memoização por execução (`cache` em `_redact_string` + `num_ctx_cache`) evitando chamadas redundantes ao spaCy/regex, `render_excel_preview()` ativa `read_only=True` para planilhas ≥ 2 MB, `word/docx_operations.py` lê os bytes do `.docx` uma única vez em `split_document()`, usa `sect_pr.addprevious()` ($O(1)$) em `merge_documents()` e clona apenas `w:pPr` ao fatiar `w:lastRenderedPageBreak`, e `find_manual_term_spans()` vive centralizado em `main/extraction.py` (reutilizado por Word e Excel, mantendo `str.find()` pois supera alternância NFA do `re` em dezenas de termos e preserva sobreposições). Em `_enhance_pdf_docx()`, use índice hash (`exact_idx`) + `bisect_left` em `line_ys`; em `_ocr_rows_to_table()`, use Sweep-Line + `bisect_left` mantendo fatiamento esparso em `dark_mask` (mais rápido que `cumsum` de imagem inteira). Prefira *two-pointer* (`lo`/`hi`) a `list.pop(0)`. Em `convert/conversions.py`, mantenha uma única definição de `_split_md_table_row(..., unescape_pipes=...)` (nunca duplique).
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
*(O arquivo `easyfiles.spec` empacota `main`, `pdf`, `word`, `powerpoint`, `excel`, `convert`, `pipeline`, `assets`, `ui`, `rapidocr`, `onnxruntime`, `spacy`, `thinc` e modelos spaCy instalados.)*

### Instalador e Releases (`tools/easyfiles.iss` + `main/app_updater.py`)
- O compilador Inno Setup 6 fica em `$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe` e gera `dist\EasyFiles-Setup-<versão>.exe`.
- Para o auto-updater (`app_updater.py`) detectar e baixar uma atualização, publique o release no GitHub **sem** marcar `draft`/`prerelease`, com tag `v<versão>` (ex.: `v1.6.2`) estritamente maior que `APP_VERSION` (`main/app_info.py`) e anexe o **`EasyFiles-Setup-<versão>.exe`** (o `pick_installer_asset()` prioriza `.exe` com `setup` no nome).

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
3. **Validação e atualização de documentação antes de integrar e enviar (`push`):**
   - Execute `d:\Projetos\EasyFiles\.venv\Scripts\python.exe -m unittest discover -s tests -v` antes de fechar o merge em `main` — nunca integre código quebrado.
   - Sempre que as mudanças alterarem regras, arquitetura, fluxos ou armadilhas relevantes para agentes de IA, **atualize `AGENTS.md` imediatamente após as implementações**.
   - Faça o merge das branches de pasta para `main` (`git checkout main; git merge --no-ff <pasta>` ou `--ff-only`), atualize as branches sincronizadas e envie ao remoto (`git push origin main` e branches atualizadas).
   - Nunca faça `git add -A` cego incluindo artefatos locais ignorados (`.venv/`, `dist/`, `build/`, `*.spec`, `tools/libreoffice/`, `__pycache__/`) e nunca use `--force` em `main`.
