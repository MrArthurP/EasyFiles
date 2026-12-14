# Utilitários de PDF

Scripts locais em Python para operações comuns com PDFs. Eles não enviam arquivos para a internet.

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
py -3.10 pdf\convert_images.py fotos.pdf
py -3.10 pdf\add_watermark.py marcado.pdf --text "RASCUNHO"
py -3.10 pdf\add_page_numbers.py numerado.pdf
```

Uma janela será aberta para selecionar os arquivos de entrada. Para mesclar
PDFs ou converter imagens, é possível selecionar vários arquivos. O seletor
requer uma instalação do Python com Tkinter e uma sessão gráfica.
Também é possível informar os caminhos de entrada diretamente, como em
`py -3.10 pdf\split.py documento.pdf paginas`.

Todos os resultados são salvos na pasta Downloads do usuário. Informe somente
o nome do arquivo ou da pasta de saída, sem caminho. Se o nome já existir,
um número será acrescentado automaticamente, sem sobrescrever o original.
Os scripts exibem o caminho de saída ao terminar.

`split.py` cria uma pasta em Downloads e grava um PDF por página, com nomes
como `pagina_001.pdf`.
`protect.py` solicita a senha no terminal e pede confirmação, sem incluí-la nos argumentos do comando.
O texto extraído depende de o PDF conter texto selecionável; documentos digitalizados podem precisar de OCR.

## App de bandeja (ícone PDF)

Para usar as operações sem o terminal, execute:

```powershell
py -3.10 pdf\tray_app.py
```

Um ícone vermelho **PDF** aparece na área de notificação (ícones ocultos). Clique
com o botão **esquerdo** nele para abrir a lista de operações, ou clique com o
botão **direito** para abrir o menu **PDF**. Escolha a operação, selecione os
arquivos na janela do Windows e informe o nome de saída. O resultado é salvo em
Downloads. Em **Sair**, o app é encerrado.

Para gerar o executável (`dist\easyfiles.exe`, sem janela de console):

```powershell
py -3.10 -m pip install --user pyinstaller
py -3.10 -m PyInstaller --noconfirm --onefile --windowed --name easyfiles --icon pdf\assets\EF.ico --add-data "pdf\assets;assets" --paths pdf pdf\tray_app.py
```

O executável não precisa de Python instalado para ser usado. Como o PyInstaller
cria a pasta `build\` e o arquivo `easyfiles.spec`, apague-os depois, se quiser.

