# EasyFiles

Aplicativo e scripts locais para operações e conversões de arquivos. Eles não enviam arquivos para a internet.

## Estrutura de pastas

- `main/` — módulos essenciais usados por todos os outros scripts (seleção de
  arquivos, gravação em Downloads, gravação de tabelas e imagens extraídas,
  configurações, catálogo de operações e a janela do app).
- `pdf/` — scripts e operações focados em PDF: organizar (juntar, dividir, remover,
  extrair e reordenar páginas), otimizar (comprimir, reparar, OCR PDF), editar (girar, numerar
  páginas, marca d'água, recortar) e segurança (proteger, desbloquear, assinar,
  anonimizar PDF, comparar), além de extrair texto.
- `word/` — scripts e operações focados em Word `.docx` (substituir texto,
  extrair texto, numerar páginas).
- `powerpoint/` — scripts e operações focados em PowerPoint `.pptx` (substituir
  texto, extrair texto, remover notas do apresentador).
- `convert/` — conversões entre tipos de arquivo (imagens, Word, PowerPoint, Excel e
  HTML ↔ PDF, PDF → Word/PowerPoint/Excel/JPG/PNG/Markdown).
- `tray_app.py` — aplicativo de bandeja que reúne todas as operações acima.
- `assets/` — ícones do aplicativo; `assets/fonts/` tem a fonte de ícones Font Awesome (Free, licença incluída).

## Instalação

No Windows, use um Python padrão (por exemplo, o Python 3.10 ou mais recente
instalado pelo python.org), em vez do Python distribuído com o Inkscape. Na
raiz do projeto, instale as dependências para o seu usuário:

```powershell
py -3.10 -m pip install --user --only-binary=:all: -r requirements.txt
```

Se `py -3.10` não estiver disponível, substitua-o pelo caminho para um Python
Windows padrão instalado, tanto na instalação quanto nos exemplos. No VS Code,
selecione esse mesmo Python como interpretador. A opção
`--only-binary=:all:` evita compilar dependências; caso não haja um pacote
binário compatível, use uma versão padrão do Python compatível.

Execute os exemplos a partir da raiz do projeto com o mesmo Python:

```powershell
py -3.10 pdf\merge.py combinado.pdf
py -3.10 pdf\split.py paginas
py -3.10 pdf\rotate.py girado.pdf --degrees 90
py -3.10 pdf\extract_text.py texto.txt
py -3.10 pdf\protect.py protegido.pdf
py -3.10 convert\convert_images.py fotos.pdf
py -3.10 pdf\add_watermark.py marcado.pdf --text "RASCUNHO"
py -3.10 pdf\add_page_numbers.py numerado.pdf
py -3.10 word\word_replace_text.py editado.docx --find "Rascunho" --replace "Final"
py -3.10 word\word_extract_text.py texto.txt
py -3.10 word\word_add_page_numbers.py numerado.docx
py -3.10 powerpoint\powerpoint_replace_text.py editada.pptx --find "2025" --replace "2026"
py -3.10 powerpoint\powerpoint_extract_text.py texto.txt
py -3.10 powerpoint\powerpoint_remove_notes.py sem_notas.pptx
```

Os scripts do Word e do PowerPoint só aceitam `.docx` e `.pptx` (salve arquivos
`.doc` e `.ppt` nesses formatos). Em substituir texto, a formatação é mantida
quando o trecho está em um único bloco de texto; se ele estiver dividido entre
blocos com formatações diferentes, a formatação do primeiro bloco prevalece.
Se o texto não for encontrado, nenhum arquivo é criado.

Uma janela será aberta para selecionar os arquivos de entrada. Para mesclar
PDFs ou converter imagens, é possível selecionar vários arquivos. O seletor
requer uma instalação do Python com Tkinter e uma sessão gráfica.
Também é possível informar os caminhos de entrada diretamente, como em
`py -3.10 pdf\split.py documento.pdf paginas`.

Todos os resultados são salvos na pasta Downloads do usuário (ou na pasta escolhida
em configurações). Informe somente
o nome do arquivo ou da pasta de saída, sem caminho. Se o nome já existir,
um número será acrescentado automaticamente, sem sobrescrever o original.
As extensões esperadas, como `.pdf` e `.txt`, são adicionadas caso estejam
ausentes, inclusive quando outro sufixo for informado. Os scripts exibem o
caminho de saída ao terminar.

`split.py` cria uma pasta em Downloads e grava um PDF por página, com nomes
como `pagina_001.pdf`.
As operações de PDF que trabalham com páginas (`split`, `rotate`, `extract_text`,
`add_watermark` e `add_page_numbers`) aceitam `--pages "1, 2-3, 6"`. Sem a opção,
todas as páginas são usadas. Em `rotate`, `add_watermark` e `add_page_numbers`,
as demais páginas são mantidas sem alteração; em `split` e `extract_text`, somente
as páginas selecionadas são geradas. Páginas inexistentes ou formato inválido geram erro.
`protect.py` solicita a senha no terminal e pede confirmação, sem incluí-la nos argumentos do comando.
O texto extraído depende de o PDF conter texto selecionável; documentos digitalizados podem precisar de OCR.

## App de bandeja EasyFiles

Para usar as operações sem o terminal, execute:

```powershell
py -3.10 tray_app.py
```

O ícone **EasyFiles** aparece na área de notificação (ícones ocultos). Clique
com o botão **esquerdo** para abrir a janela, que sobe com animação. A interface
é feita em HTML e CSS (`ui/`) e exibida com **pywebview**, usando o WebView2 do
Windows; ele já vem instalado no Windows 10/11 atualizados. A janela mostra
ícones coloridos de PDF, Word, PowerPoint, Extrair e Conversor (ícones da Font Awesome);
passe o mouse sobre um ícone para subi-lo e ver o nome da função digitado. Clique
para entrar na categoria. PDF e Conversor têm grupos (por exemplo, Organizar,
Otimizar, Editar e Segurança), e cada grupo mostra as suas operações. Cada operação
aparece como um ícone colorido
(mesma cor do tipo de arquivo; verde para Excel; cinza para operações que combinam vários
arquivos, como "Juntar PDFs" e "Imagens para PDF"). Nas operações de PDF que aceitam
páginas, a caixa **Páginas** pede o padrão `1, 2-3, 6` (vazio = todas); o **?** ao
lado mostra essa dica. Em **Girar**, escolha 90, 180 ou 270 graus. Enquanto um arquivo
é processado, uma barra de progresso mostra o andamento. Use as setas para voltar.
As telas mantêm o tamanho da janela principal; quando necessário, role o conteúdo.
Os pontos abaixo do título indicam a profundidade da navegação. Ao concluir uma
operação, use **Abrir** para abrir o arquivo ou a pasta gerada no aplicativo padrão.

O botão de histórico no topo esquerdo da janela principal lista os arquivos gerados ou modificados
durante a sessão atual (o histórico é mantido apenas em memória e limpo ao encerrar o app).
A engrenagem no topo da janela abre as **configurações**, onde é possível desligar
cada animação (subir a janela, ícones pulando ao abrir, ícones ao passar o mouse e
texto digitando), ajustar o **Tamanho dos ícones** (com controle deslizante entre
48 px e 96 px e pré-visualização em tamanho real com a logo do app), escolher a **Pasta de downloads** (o padrão é a pasta Downloads do
Windows) e, futuramente, o idioma. As preferências ficam em
`%APPDATA%\EasyFiles\settings.json`. O botão de minimizar, ao lado da engrenagem no
canto superior direito, esconde o app na bandeja. A linha colorida abaixo do título muda conforme
o tipo de arquivo (PDF vermelho, Word azul, PowerPoint laranja, conversões e
operações com vários arquivos cinza). O botão **direito** do ícone na bandeja
oferece as mesmas categorias em menu de texto tradicional. Em **Sair**, o app é
encerrado.

O conversor é organizado pelo tipo do arquivo de origem: **PDF** (para PNG, JPG, Word,
PowerPoint, Excel e Markdown), **Word** (para PDF e Markdown), **PowerPoint** (para PDF),
**Excel** (para PDF, CSV, JSON, Markdown, HTML e TXT), **Imagens** (submenu com formatos **PNG**, **JPG**, **WEBP**, **TIFF** e **BMP** para converter entre si, para **ICO** ou para **PDF**, além de várias imagens para PDF), **TXT** (para PDF e Word), **Markdown**
(para PDF, Word e HTML) e **HTML** (para PDF).
Em PNG e JPG, cada página gera uma imagem em uma nova pasta em Downloads. Imagens
para PDF aceita múltiplos arquivos na ordem selecionada.
A conversão de PDF para Word tenta preservar o conteúdo e a formatação, mas
pode precisar de ajustes: PDFs em duas colunas, com tabelas complexas ou
digitalizados (sem OCR) podem sair desorganizados. Limites das demais conversões:
PDF para PowerPoint gera um slide por página com a página como imagem (o texto não
fica editável); PDF para Excel cria uma planilha por tabela encontrada (tabelas sem
linhas de grade podem não ser detectadas); PDF para Markdown e Word para Markdown
preservam títulos, negrito, itálico, listas, tabelas (em formato Markdown) e imagens
(salvas em uma subpasta ao lado do arquivo `.md`); HTML para PDF aceita páginas simples, usando
imagens e estilos que estejam na mesma pasta do arquivo, sem acessar a internet.

Em **Extrair** (na tela principal), escolha o conteúdo (**Tabelas**, **Imagens** ou **Texto**) e
depois o ícone do tipo de arquivo a extrair (**PDF**, **Word** ou **PowerPoint**). As tabelas
permitem selecionar o formato de saída em `xlsx`, `json`, `md`, `html` ou `txt` (um arquivo) ou
`csv` (uma pasta com um arquivo por tabela, em UTF-8 com BOM). As imagens permitem selecionar
`png`, `jpg`, `webp`, `bmp`, `tiff` ou `ico`, em uma nova pasta (`imagem_001.png`, ...); no PDF
são as imagens embutidas, não as páginas (para páginas, use PDF para PNG/JPG no
Conversor), e transparência vira fundo branco em `jpg` e `bmp`. O texto sai em `txt`. No
PDF, tabelas e imagens aceitam o campo **Páginas**. No PDF só tabelas com linhas de grade
são detectadas; Word e PowerPoint aceitam apenas `.docx` e `.pptx`, e células mescladas
saem vazias nas posições repetidas. PDF para Excel (no Conversor) usa o mesmo extrator.

Em **Organizar**, "Organizar páginas" aceita a nova ordem escrita (`3, 1, 2-4`; `5-1`
inverte; páginas não citadas são removidas). **Comprimir** tem os níveis Baixa (só
otimiza a estrutura), Recomendada e Extrema (reduzem a resolução das imagens).
**OCR PDF** (em **Otimizar**, usando **RapidOCR** localmente) adiciona uma camada de
texto pesquisável e selecionável a PDFs digitalizados sem alterar a aparência das páginas;
é possível pular páginas que já têm texto ou forçar OCR em todas.
**Recortar** corta margens em milímetros (**Automático**) ou abre o visualizador com régua interativa ajustável com o mouse (**Manual**, com opção para todas as páginas ou por página); nos visualizadores com zoom, clique com o botão do scroll ou segure `Ctrl` + botão esquerdo para arrastar o arquivo.
**Numerar páginas** (em PDF e Word) permite escolher a localização (rodapé ou cabeçalho,
esquerda/centro/direita), a fonte e o tamanho com pré-visualização em tempo real.
**Marca d'água** aceita texto (com escolha de fonte) ou imagem PNG, com opacidade, tamanho
e seleção de padrão (diagonal no centro, posição fixa, grade repetida ou preenchendo a página inteira).
**Assinar** permite escolher o modo **Automática** (posição fixa nas páginas escolhidas)
ou **Manual** (abre um visualizador quadrado centralizado para clicar e arrastar com o
botão esquerdo ou adicionar múltiplas assinaturas com o botão direito), podendo alterar
a fonte do texto ou usar uma imagem PNG com a assinatura (assinatura visual, não criptográfica).
**Anonimizar PDF** oferece modo **Automática** (regex + modelo open source de NLP `spaCy` `pt_core_news_md`, com seleção dos tipos de dados como CPF, CNPJ, RG, nomes de pessoas, endereços/CEP, data de nascimento, e-mail, telefone, empresas e dados bancários) e modo **Manual** (abre o visualizador interno para selecionar texto ou desenhar quadrados e círculos editáveis com o mouse).
**Comparar** gera uma página HTML com os textos de dois PDFs lado a lado e, ao clicar
em **Abrir**, exibe a comparação diretamente no visualizador interno do app.
Não estão incluídos: recursos de IA (resumir e traduzir), digitalizar, PDF para PDF/A
(precisa do Ghostscript), editar PDF e formulários.

Para converter Word, PowerPoint ou Excel em PDF, o app procura automaticamente uma
cópia portátil do LibreOffice (por exemplo em `%LOCALAPPDATA%\EasyFiles\libreoffice` ou
`tools\libreoffice`), uma instalação padrão do LibreOffice no Windows ou o Microsoft Office
já instalado (via COM em segundo plano). Se nenhum deles estiver presente na primeira vez
que você converter um documento do Office para PDF, o EasyFiles baixa e extrai o LibreOffice
portátil automaticamente com barra de progresso (sem instalar o LibreOffice como aplicativo
no Windows); você também pode preparar antes com `python tools\setup_libreoffice_portable.py`.
As demais conversões não exigem LibreOffice nem Office.

Para gerar o executável (`dist\easyfiles.exe`, sem janela de console), sempre
na pasta `dist` original:

```powershell
py -3.10 -m pip install --user pyinstaller
py -3.10 -m PyInstaller --noconfirm --onefile --windowed --name easyfiles --icon assets\EF.ico --add-data "assets;assets" --add-data "ui;ui" --collect-all rapidocr --collect-all onnxruntime --exclude-module tensorflow --exclude-module keras --paths main --paths pdf --paths word --paths powerpoint --paths convert --distpath dist tray_app.py
```

Gere novamente o executável após atualizar o código ou as dependências. Feche o
EasyFiles antes de gerar, pois o Windows não sobrescreve um `.exe` em uso.
O executável não precisa de Python instalado para ser usado. O PyInstaller
cria a pasta `build\` e o arquivo `easyfiles.spec`; apague-os depois, se quiser.

