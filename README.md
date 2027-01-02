# <img src="assets/poppings.png" width="32" align="absmiddle" alt="Logo Poppings"> Poppings

Aplicativo desktop de bandeja e conjunto de ferramentas locais para Windows — simples, compacto e completo — voltado à **manipulação, conversão, extração, OCR, anonimização e visualização** de arquivos **PDF, Word (`.docx`), PowerPoint (`.pptx`), Excel (`.xlsx`), Imagens, Markdown (`.md`), TXT e HTML**, funcionando **100% localmente**, sem enviar seus documentos para a internet.

> **Para desenvolvedores e agentes de IA:** a documentação técnica interna, regras de arquitetura e convenções de código ficam em [`AGENTS.md`](AGENTS.md).

---

## Sumário

- [Instalação e Execução](#instalação-e-execução)
  - [Pelo Instalador Windows (Recomendado)](#pelo-instalador-windows-recomendado)
  - [Via Python (Código-fonte)](#via-python-código-fonte)
- [Visão Geral da Interface](#visão-geral-da-interface)
- [Funcionalidades por Categoria](#funcionalidades-por-categoria)
  - [PDF](#pdf)
  - [Word e PowerPoint](#word-e-powerpoint)
  - [Extrair (Tabelas, Imagens e Texto)](#extrair-tabelas-imagens-e-texto)
  - [Conversor](#conversor)
  - [Visualizadores Integrados (Ícone de Olho)](#visualizadores-integrados-ícone-de-olho)
- [Histórico, Configurações e Informações](#histórico-configurações-e-informações)
- [Uso via Linha de Comando (CLI)](#uso-via-linha-de-comando-cli)
- [Informações Técnicas](#informações-técnicas)
- [Futuras Features](#futuras-features)
- [Gerar Executável (`.exe`), Instalador e Rodar Testes](#gerar-executável-exe-instalador-e-rodar-testes)

---

## Instalação e Execução

### Pré-requisitos
- **Windows 10 ou Windows 11** (com **Microsoft Edge WebView2 Runtime**, já incluso nos sistemas atualizados).
- **Python 3.10+** padrão ([python.org](https://www.python.org/downloads/)) — necessário **apenas** se você optar pela execução via código-fonte.

### Pelo Instalador Windows (Recomendado)

Não é necessário instalar Python nem dependências manualmente:

1. Baixe e execute o instalador **`Poppings-Setup-1.6.3.exe`** (disponível em `dist\` após o build ou na página de releases).
2. Siga o assistente em português:
   - Instala por usuário por padrão (sem exigir privilégios de administrador) ou para todos os usuários.
   - Permite escolher **Criar atalho na Área de Trabalho** e **Iniciar o Poppings automaticamente na bandeja do Windows** (`--tray`).
3. Ao finalizar com **Abrir o Poppings agora** marcado — ou ao abrir pelos atalhos do Menu Iniciar / Área de Trabalho — a janela compacta abre diretamente no canto inferior direito da tela e o ícone permanece na área de notificação.
4. Para remover o aplicativo, use **Configurações → Aplicativos instalados** do Windows ou o atalho de desinstalação no Menu Iniciar.

### Via Python (Código-fonte)

1. Clone ou baixe o repositório e crie um ambiente virtual na raiz do projeto:

```powershell
python -m venv .venv
```

2. Instale as dependências usando o Python da `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
```

3. *(Opcional, para anonimização automática com NLP em português)* instale o modelo `pt_core_news_md` do spaCy, se ainda não estiver instalado no ambiente:

```powershell
.\.venv\Scripts\python.exe -m spacy download pt_core_news_md
```

4. Inicie o aplicativo na bandeja do sistema:

```powershell
.\.venv\Scripts\python.exe tray_app.py
```

Após iniciar, o ícone do **Poppings** aparece na área de notificação do Windows (próximo ao relógio / ícones ocultos):
- **Clique esquerdo** no ícone da bandeja: abre ou oculta a janela flutuante do app.
- **Clique direito** no ícone da bandeja: abre o menu rápido de texto com todas as categorias e a opção **Sair**.
- **Clique direito** no botão minimizar (`—`) no topo da janela: acessa **Informações** e **Fechar Poppings**.

### Sobre Conversões de Office (`.docx`, `.pptx`, `.xlsx` → `.pdf`)
Não é obrigatório instalar o Microsoft Office ou o LibreOffice manualmente:
- Se houver **LibreOffice** ou **Microsoft Office** instalado no computador, o Poppings os utiliza silenciosamente em segundo plano.
- Caso não haja nenhum deles na primeira conversão Office → PDF, o aplicativo baixa e extrai uma cópia **portátil** em `%LOCALAPPDATA%\EasyFiles\libreoffice` com barra de progresso (sem instalar programas no Windows).
- Se desejar preparar essa cópia portátil antes, execute:
  ```powershell
  .\.venv\Scripts\python.exe tools\setup_libreoffice_portable.py
  ```

---

## Visão Geral da Interface

A tela inicial reúne as **6 áreas principais** em uma janela compacta com cantos arredondados e barra superior de acesso rápido (**Histórico**, **Configurações** e **Minimizar**). Os pontos abaixo do título indicam em quantos níveis de navegação você está, com a cor correspondente ao tipo de arquivo (vermelho para PDF, azul para Word, laranja para PowerPoint, cinza para operações múltiplas/gerais).

| Tela Inicial | Menu PDF | Menu Conversor | Menu Extrair |
| :---: | :---: | :---: | :---: |
| ![Tela inicial do Poppings](assets/screenshots/01-tela-inicial.png) | ![Menu de operações PDF](assets/screenshots/02-menu-pdf.png) | ![Menu Conversor agrupado por formato de origem](assets/screenshots/03-menu-conversor.png) | ![Menu Extrair tabelas, imagens e texto](assets/screenshots/04-menu-extrair.png) |

Ao concluir qualquer tarefa, todos os resultados são salvos automaticamente na sua pasta **Downloads** (ou na pasta personalizada definida em **Configurações**) sem nunca sobrescrever arquivos existentes (numeração automática em caso de colisão). Na tela final, você pode **Voltar**, **Fechar** ou clicar em **Abrir** para visualizar o resultado imediatamente.

---

## Funcionalidades por Categoria

### PDF

Organizada em 4 subgrupos dentro da aba **PDF**:

- **Organizar:**
  - **Juntar PDFs:** une múltiplos arquivos na ordem selecionada.
  - **Dividir PDF:** gera um arquivo por página (`pagina_001.pdf`, etc.) em uma nova pasta.
  - **Remover páginas / Extrair páginas:** aceita listas e atalhos como `1-5, 6, 9`, `f` (primeira), `l` (última), `o` (ímpares) e `e` (pares) — por exemplo, `1-3o` ou `2-l`. Clique no botão `?` ao lado do campo para expandir o guia rápido.
  - **Organizar páginas:** reordena páginas livremente (`3, 1, 2-4` ou `l-f` para inverter); páginas omitidas são removidas.
  - **Extrair texto:** salva o conteúdo textual das páginas selecionadas em `.txt`.
- **Otimizar:**
  - **Comprimir PDF:** níveis *Baixa* (somente estrutura), *Recomendada* e *Extrema* (reduz resolução das imagens embutidas).
  - **Reparar PDF:** reconstrói referências internas danificadas e regrava o documento limpo.
  - **OCR PDF:** adiciona camada de texto pesquisável e selecionável em PDFs digitalizados usando **RapidOCR** offline (com opção de pular páginas que já têm texto ou forçar OCR em todas).
- **Editar:**
  - **Girar:** rotaciona páginas selecionadas em `90°`, `180°` ou `270°`.
  - **Numerar páginas:** escolha posição (cabeçalho ou rodapé; esquerda, centro ou direita), fonte e tamanho com pré-visualização em tempo real.
  - **Marca d'água:** texto personalizado (com escolha de fonte) ou imagem PNG, ajustando opacidade, tamanho e padrão (*diagonal no centro*, *posição fixa*, *grade repetida* ou *preenchendo a página inteira*).
  - **Recortar:** modo **Automático** (margens em mm) ou **Manual** no visualizador interativo com régua arrastável com o mouse (para todas as páginas ou por página).
- **Segurança:**
  - **Proteger / Desbloquear:** criptografa com senha ou remove proteção mediante senha atual.
  - **Assinar PDF:** modo **Automática** (posição fixa adaptada à orientação retrato/paisagem) ou **Manual** (clique esquerdo para posicionar/arrastar, botão direito para adicionar múltiplas assinaturas, suporte a fontes manuscritas ou PNG transparente; assinatura visual, não criptográfica).
  - **Anonimizar PDF:** modo **Automática** (Regex + modelo NLP `spaCy` com seleção granular de CPF, CNPJ, RG, nomes, endereços/CEP, datas, horários, e-mail, telefone, organizações e dados bancários) e modo **Manual** (seleção de texto direta ou formas geométricas retangulares/circulares editáveis com o mouse).
  - **Comparar PDFs:** gera comparação textual lado a lado (adicionado, alterado, removido) visualizada diretamente dentro do app.

#### Visualizadores Interativos de Edição PDF
Nos visualizadores com suporte a zoom, use `Ctrl + scroll` (ou os botões `−` / `+`) para ampliar e clique com o botão do scroll ou `Ctrl + botão esquerdo` para arrastar a página.

| Assinar PDF (Manual) | Anonimizar PDF (Manual) | Recortar PDF (Manual) |
| :---: | :---: | :---: |
| ![Visualizador interativo de assinatura em PDF](assets/screenshots/08-assinar-manual.png) | ![Visualizador interativo de anonimização em PDF](assets/screenshots/09-anonimizar-manual.png) | ![Visualizador interativo de recorte com régua](assets/screenshots/10-recortar-manual.png) |

---

### Word e PowerPoint

- **Word (`.docx`):**
  - **Substituir texto:** substitui ocorrências em parágrafos, tabelas e rodapés preservando a formatação dos blocos.
  - **Extrair texto:** exporta parágrafos e linhas de tabelas para `.txt`.
  - **Numerar páginas:** insere campo dinâmico de numeração de páginas no rodapé.
  - **Word para PDF / Word para Markdown:** converte `.docx` para PDF ou para `.md` preservando títulos, listas, tabelas e imagens embutidas.
- **PowerPoint (`.pptx`):**
  - **Substituir texto:** altera texto em formas, grupos e células de tabelas mantendo a formatação.
  - **Extrair texto:** gera `.txt` separado por slide (`--- Slide N ---`).
  - **Remover notas:** limpa anotações do apresentador em todos os slides.
  - **PowerPoint para PDF:** exporta apresentações `.pptx`/`.ppt` para `.pdf`.

> **Observação:** as operações diretas de edição/extração do Word e do PowerPoint aceitam `.docx` e `.pptx` (arquivos antigos `.doc` e `.ppt` precisam ser salvos no formato moderno, exceto na conversão para PDF).

---

### Extrair (Tabelas, Imagens e Texto)

Acesse **Extrair** na tela inicial para escolher o tipo de dado e o arquivo de origem:
- **Tabelas:** extrai tabelas de **PDF** (com ajuste automático para páginas rotacionadas na vertical), **Word**, **PowerPoint** e **Imagens** (via RapidOCR + agrupamento espacial de colunas), exportando para `.xlsx`, `.csv` (uma pasta com arquivos UTF-8 BOM), `.json`, `.md`, `.html` ou `.txt`.
- **Imagens:** extrai imagens embutidas de **PDF**, **Word** e **PowerPoint** convertendo para `png`, `jpg`, `webp`, `bmp`, `tiff` ou `ico`.
- **Texto:** extrai texto de **PDF**, **Word**, **PowerPoint** e **Imagens** (OCR local em `.txt`).

---

### Conversor

Organizado pelo **arquivo de origem**:
- **PDF →** `PNG`, `JPG`, `Word (.docx)`, `PowerPoint (.pptx)`, `Excel (.xlsx)` e `Markdown (.md)`.
- **Word →** `PDF` e `Markdown (.md)`.
- **PowerPoint →** `PDF`.
- **Excel →** `PDF`, `CSV`, `JSON`, `Markdown (.md)`, `HTML` e `TXT`.
- **Imagens (`PNG`, `JPG`, `WEBP`, `TIFF`, `BMP`) →** conversão cruzada entre formatos de imagem, geração de `.ico` e conversão de uma ou múltiplas imagens para `.pdf`.
- **TXT →** `PDF` e `Word (.docx)`.
- **Markdown →** `PDF`, `Word (.docx)` e `HTML`.
- **HTML →** `PDF` (com ajuste automático para tabelas largas e diffs).

---

### Visualizadores Integrados (Ícone de Olho)

Clique no ícone de **Olho (`Visualizar`)** na tela inicial para abrir qualquer arquivo **PDF (`.pdf`)**, **Word (`.docx`)**, **PowerPoint (`.pptx`)**, **Markdown (`.md`)** ou **HTML (`.html`)** diretamente nos visualizadores internos do Poppings — mesmo que você não tenha Word, PowerPoint ou leitor Markdown instalados no PC:

- **PDF:** navegação por páginas, zoom e arrasto da folha.
- **Word (`.docx`):** páginas estilizadas com cabeçalho, rodapé, tabelas e imagens.
- **PowerPoint (`.pptx`):** renderização de slides nas proporções originais, planos de fundo, cores de tema, formas, tabelas, imagens e notas do apresentador.
- **Markdown (`.md`):** alternância entre modo **Visual** (documento formatado com imagens) e modo **Código** (numeração de linhas e destaque de sintaxe para títulos, negrito, itálico, listas, tabelas e blocos HTML).
- **HTML (`.html`/`.htm`):** renderização em sandbox com fundo branco padrão para leitura confortável.

| Visualizador de PDF | Visualizador de PowerPoint (`.pptx`) | Visualizador de Markdown (`Visual / Código`) |
| :---: | :---: | :---: |
| ![Visualizador interno de PDF](assets/screenshots/11-visualizador-pdf.png) | ![Visualizador interno de PowerPoint](assets/screenshots/12-visualizador-powerpoint.png) | ![Visualizador interno de Markdown com destaque de código](assets/screenshots/13-visualizador-markdown.png) |

---

## Histórico, Configurações e Informações

- **Histórico:** acessível pelo botão de relógio no canto superior esquerdo; lista todos os arquivos criados/alterados na sessão atual para reabrir rapidamente (limpo automaticamente ao encerrar o aplicativo).
- **Configurações:** ative ou desative animações individuais (*Subir a janela*, *Ícones pulando ao abrir*, *Ícones ao passar o mouse*, *Texto digitando*), escolha entre **6 temas de aparência** (*Escuro*, *Claro*, *Cyber*, *Oceano*, *Floresta* e *Âmbar*), ajuste o **Tamanho dos ícones** (`48–96 px`) e o **Tamanho do texto** (`11–16 px`) com pré-visualização em tempo real, escolha se **Abrir arquivos via** usa **Apps locais** (com fallback automático para o Poppings se o app não existir no PC) ou sempre **Poppings**, e altere a **Pasta de downloads**. As alterações pendentes pedem confirmação com **Aplicar** ou **Descartar**.
- **Informações:** acessível clicando com o botão direito no ícone minimizar (`—`); exibe versão, último commit, quantidade de ferramentas, motor OCR, status do backend Office e pasta de destino.

| Configurações | Histórico da Sessão | Informações do App |
| :---: | :---: | :---: |
| ![Tela de Configurações do Poppings](assets/screenshots/05-configuracoes.png) | ![Tela de Histórico da sessão](assets/screenshots/06-historico.png) | ![Tela de Informações do aplicativo](assets/screenshots/07-sobre.png) |

---

## Uso via Linha de Comando (CLI)

Todos os scripts individuais também podem ser executados pelo terminal. Se os arquivos de entrada forem omitidos nos argumentos, uma janela de seleção é aberta automaticamente:

```powershell
.\.venv\Scripts\python.exe pdf\merge.py combinado.pdf
.\.venv\Scripts\python.exe pdf\split.py paginas --pages "1-3, l"
.\.venv\Scripts\python.exe pdf\rotate.py girado.pdf --degrees 90
.\.venv\Scripts\python.exe pdf\ocr.py pesquisavel.pdf
.\.venv\Scripts\python.exe pdf\redact.py anonimizado.pdf
.\.venv\Scripts\python.exe pdf\extract_tables.py tabelas --format xlsx
.\.venv\Scripts\python.exe convert\convert_images.py fotos.pdf
.\.venv\Scripts\python.exe word\word_replace_text.py editado.docx --find "Rascunho" --replace "Final"
.\.venv\Scripts\python.exe powerpoint\powerpoint_extract_text.py slides.txt
```

---

## Informações Técnicas

- **Interface Desktop:** HTML5 / CSS3 / JavaScript em `ui/` servido localmente via `ThreadingHTTPServer` (`127.0.0.1`) para **pywebview** (WinForms + Microsoft Edge WebView2), com ícone de bandeja via **pystray** e recorte nativo de bordas arredondadas via Win32 GDI (`CreateRoundRectRgn` / `SetWindowRgn`).
- **Bibliotecas principais (`requirements.txt`):**
  - `PyMuPDF >= 1.24.3` e `pypdf >= 5.0` (manipulação, renderização, tabelas, OCR overlay e criptografia PDF)
  - `reportlab >= 4.0` (desenho e marcações em PDF)
  - `python-docx >= 1.1`, `python-pptx >= 1.0`, `openpyxl >= 3.1`, `pdf2docx >= 0.5.8` (Office & conversões)
  - `rapidocr >= 3.10` + `onnxruntime >= 1.20` (OCR local em PDFs e imagens)
  - `spacy >= 3.8` (detecção NLP auxiliar na anonimização automática)
  - `Pillow >= 10.0` (processamento e conversão de imagens)
- **Persistência de preferências:** `%APPDATA%\EasyFiles\settings.json`.
- **LibreOffice portátil (quando baixado sob demanda):** `%LOCALAPPDATA%\EasyFiles\libreoffice`.

---

## Futuras Features

Recursos planejados para próximas versões, mantendo o princípio de processamento **100% local e offline**:

- **Tradutor de documentos:** tradução local de arquivos (PDF, Word, PowerPoint, Excel, Markdown, HTML, E-mail e TXT) preservando a estrutura, usando modelos neurais dedicados de tradução (NMT/NLP offline, sem LLMs generativos), com download sob demanda dos pacotes de idiomas.
- **Versionamento de documentos:** histórico local de versões por arquivo, permitindo acompanhar alterações ao longo do tempo, comparar revisões e restaurar versões anteriores com segurança.
- **Registro de assinaturas:** registro e verificação local de assinaturas aplicadas aos documentos (metadados, hash/integridade e data/hora) para validar se uma assinatura feita permanece íntegra e autêntica.

---

## Gerar Executável (`.exe`), Instalador e Rodar Testes

### Executar todos os testes unitários
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

### Gerar o executável único (`dist\easyfiles.exe`)
Feche qualquer instância aberta do `easyfiles.exe` antes de gerar novamente:

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm easyfiles.spec
```

O executável gerado em `dist\easyfiles.exe` empacota todas as dependências (`main`, `pdf`, `word`, `powerpoint`, `convert`, `pipeline`, `ui`, `assets`, `rapidocr`, `onnxruntime`, `spacy`, `thinc` e `pt_core_news_md`) e não exige Python instalado na máquina de destino.

### Gerar o instalador Windows (`dist\Poppings-Setup-1.6.3.exe`)
O instalador utiliza o **Inno Setup 6** ([`tools/easyfiles.iss`](tools/easyfiles.iss) + [`tools/build_installer.py`](tools/build_installer.py)):

1. Instale o Inno Setup 6 (uma única vez):
   ```powershell
   winget install --id JRSoftware.InnoSetup -e
   ```
2. Compile o `.exe` e gere o instalador automaticamente em `dist\`:
   ```powershell
   .\.venv\Scripts\python.exe tools\build_installer.py --rebuild-exe
   ```
   *(Se `dist\easyfiles.exe` já estiver atualizado, você pode omitir `--rebuild-exe`.)*
