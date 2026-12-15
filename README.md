# EasyFiles

Aplicativo e scripts locais para operações e conversões de arquivos. Eles não enviam arquivos para a internet.

## Estrutura de pastas

- `main/` — módulos essenciais usados por todos os outros scripts (seleção de
  arquivos, gravação em Downloads, configurações, catálogo de operações e a janela do app).
- `pdf/` — scripts e operações focados em PDF (juntar, dividir, girar,
  extrair texto, proteger, marca d'água, numerar páginas).
- `word/` — scripts e operações focados em Word `.docx` (substituir texto,
  extrair texto, numerar páginas).
- `powerpoint/` — scripts e operações focados em PowerPoint `.pptx` (substituir
  texto, extrair texto, remover notas do apresentador).
- `convert/` — scripts de conversão entre tipos de arquivo (imagens ↔ PDF,
  PDF → Word, Word/PowerPoint → PDF).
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
ícones coloridos de PDF, Word, PowerPoint e Conversor (ícones da Font Awesome);
passe o mouse sobre um ícone para subi-lo e ver o nome da função digitado. Clique
para entrar na categoria. Dentro dela, cada operação também aparece como um ícone
colorido (mesma cor do tipo de arquivo; cinza para operações que combinam vários
arquivos, como "Juntar PDFs" e "Imagens para PDF"). Nas operações de PDF que aceitam
páginas, a caixa **Páginas** pede o padrão `1, 2-3, 6` (vazio = todas); o **?** ao
lado mostra essa dica. Em **Girar**, escolha 90, 180 ou 270 graus. Enquanto um arquivo
é processado, uma barra de progresso mostra o andamento. Use as setas para voltar.

A engrenagem no topo da janela abre as **configurações**, onde é possível desligar
cada animação (subir a janela, ícones pulando ao abrir, ícones ao passar o mouse e
texto digitando), escolher a **Pasta de downloads** (o padrão é a pasta Downloads do
Windows) e, futuramente, o idioma. As preferências ficam em
`%APPDATA%\EasyFiles\settings.json`. O botão de minimizar, ao lado da engrenagem no
canto superior direito, esconde o app na bandeja. A linha colorida abaixo do título muda conforme
o tipo de arquivo (PDF vermelho, Word azul, PowerPoint laranja, conversões e
operações com vários arquivos cinza). O botão **direito** do ícone na bandeja
oferece as mesmas categorias em menu de texto tradicional. Em **Sair**, o app é
encerrado.

O conversor oferece PDF para PNG, imagens para PDF, PDF para Word (`.docx`),
Word (`.doc` ou `.docx`) para PDF e PowerPoint (`.ppt` ou `.pptx`) para PDF.
Na conversão de PDF para PNG, cada página gera uma imagem em uma nova pasta
em Downloads. Imagens para PDF aceita múltiplos arquivos na ordem selecionada.
A conversão de PDF para Word tenta preservar o conteúdo e a formatação, mas
pode precisar de ajustes: PDFs em duas colunas, com tabelas complexas ou
digitalizados (sem OCR) podem sair desorganizados.

Para converter Word ou PowerPoint em PDF, instale o LibreOffice no Windows.
Ele é executado localmente em segundo plano; as outras conversões não exigem
o LibreOffice. O executável distribuído também precisa dele para essas operações.

Para gerar o executável (`dist\easyfiles.exe`, sem janela de console), sempre
na pasta `dist` original:

```powershell
py -3.10 -m pip install --user pyinstaller
py -3.10 -m PyInstaller --noconfirm --onefile --windowed --name easyfiles --icon assets\EF.ico --add-data "assets;assets" --add-data "ui;ui" --paths main --paths pdf --paths word --paths powerpoint --paths convert --distpath dist tray_app.py
```

Gere novamente o executável após atualizar o código ou as dependências. Feche o
EasyFiles antes de gerar, pois o Windows não sobrescreve um `.exe` em uso.
O executável não precisa de Python instalado para ser usado. O PyInstaller
cria a pasta `build\` e o arquivo `easyfiles.spec`; apague-os depois, se quiser.

