"""Localization tables (pt-BR, en, es) for catalog labels, fields, entities and pipeline types."""

import re

_PARA_RE = re.compile(r"^(.+) para (.+)$")

_WORD_TOKENS: dict[str, dict[str, str]] = {
    "en": {"Imagens": "Images"},
    "es": {"Imagens": "Imágenes"},
}

CATEGORY_GROUP_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "Imagens": "Images",
        "Extrair": "Extract",
        "Conversor": "Converter",
        "Converter": "Convert",
        "Organizar": "Organize",
        "Otimizar": "Optimize",
        "Editar": "Edit",
        "Edição": "Edit",
        "Segurança": "Security",
        "Tabelas": "Tables",
        "Texto": "Text",
        "Referências": "References",
        "Juntar": "Merge",
        "Dividir": "Split",
        "Remover": "Remove",
        "Extrair páginas / abas": "Extract pages / sheets",
        "Reordenar": "Reorder",
        "Comprimir": "Compress",
        "Reparar": "Repair",
        "OCR": "OCR",
        "Girar / Espelhar": "Rotate / Flip",
        "Recortar": "Crop",
        "Redimensionar": "Resize",
        "Substituir texto": "Replace text",
        "Marcar / Numerar": "Stamp / Number",
        "Numerar páginas": "Page numbers",
        "Marca d'água": "Watermark",
        "Formatar": "Format",
        "Proteger": "Protect",
        "Desbloquear": "Unlock",
        "Assinar": "Sign",
        "Anonimizar": "Anonymize",
        "Comparar": "Compare",
        "Limpar dados / notas": "Clean metadata / notes",
    },
    "es": {
        "Imagens": "Imágenes",
        "Extrair": "Extraer",
        "Conversor": "Convertidor",
        "Converter": "Convertir",
        "Organizar": "Organizar",
        "Otimizar": "Optimizar",
        "Editar": "Editar",
        "Edição": "Edición",
        "Segurança": "Seguridad",
        "Tabelas": "Tablas",
        "Texto": "Texto",
        "Referências": "Referencias",
        "Juntar": "Unir",
        "Dividir": "Dividir",
        "Remover": "Eliminar",
        "Extrair páginas / abas": "Extraer páginas / pestañas",
        "Reordenar": "Reordenar",
        "Comprimir": "Comprimir",
        "Reparar": "Reparar",
        "OCR": "OCR",
        "Girar / Espelhar": "Girar / Voltear",
        "Recortar": "Recortar",
        "Redimensionar": "Redimensionar",
        "Substituir texto": "Reemplazar texto",
        "Marcar / Numerar": "Marcar / Numerar",
        "Numerar páginas": "Numerar páginas",
        "Marca d'água": "Marca de agua",
        "Formatar": "Formatear",
        "Proteger": "Proteger",
        "Desbloquear": "Desbloquear",
        "Assinar": "Firmar",
        "Anonimizar": "Anonimizar",
        "Comparar": "Comparar",
        "Limpar dados / notas": "Limpiar datos / notas",
    },
}

OPERATION_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "Remover páginas": "Remove pages",
        "Extrair páginas": "Extract pages",
        "Organizar páginas": "Organize pages",
        "Comprimir PDF": "Compress PDF",
        "Reparar PDF": "Repair PDF",
        "OCR PDF": "OCR PDF",
        "Recortar PDF": "Crop PDF",
        "Desbloquear PDF": "Unlock PDF",
        "Assinar PDF": "Sign PDF",
        "Anonimizar PDF": "Anonymize PDF",
        "Comparar PDFs": "Compare PDFs",
        "Juntar PDFs": "Merge PDFs",
        "Dividir em páginas": "Split pages",
        "Girar páginas": "Rotate pages",
        "Extrair texto do PDF": "Extract text from PDF",
        "Proteger com senha": "Protect with password",
        "Marca d'água": "Watermark",
        "Numerar páginas": "Add page numbers",
        "Extrair tabelas do PDF": "Extract tables from PDF",
        "Extrair tabelas do Word": "Extract tables from Word",
        "Extrair tabelas do PowerPoint": "Extract tables from PowerPoint",
        "Extrair tabelas de imagem": "Extract tables from image",
        "Extrair imagens do PDF": "Extract images from PDF",
        "Extrair imagens do Word": "Extract images from Word",
        "Extrair imagens do PowerPoint": "Extract images from PowerPoint",
        "Extrair imagens do Excel": "Extract images from Excel",
        "Substituir texto": "Replace text",
        "Extrair texto do Word": "Extract text from Word",
        "Anonimizar Word": "Anonymize Word",
        "Remover metadados": "Remove metadata",
        "Extrair texto do PowerPoint": "Extract text from PowerPoint",
        "Extrair texto de imagem": "Extract text from image",
        "Extrair referências do PDF": "Extract references from PDF",
        "Extrair referências do Word": "Extract references from Word",
        "Extrair referências de texto": "Extract references from text",
        "Remover notas": "Remove speaker notes",
        "Juntar planilhas": "Merge spreadsheets",
        "Separar abas": "Split sheets",
        "Remover abas": "Remove sheets",
        "Extrair abas": "Extract sheets",
        "Comparar planilhas": "Compare spreadsheets",
        "Anonimizar Excel": "Anonymize Excel",
        "Formatar JSON": "Format JSON",
        "Comprimir imagens": "Compress images",
        "Cortar imagens": "Crop images",
        "Redimensionar imagens": "Resize images",
        "Girar / Espelhar": "Rotate / Flip",
        "Remover metadados EXIF": "Remove EXIF metadata",
    },
    "es": {
        "Remover páginas": "Eliminar páginas",
        "Extrair páginas": "Extraer páginas",
        "Organizar páginas": "Organizar páginas",
        "Comprimir PDF": "Comprimir PDF",
        "Reparar PDF": "Reparar PDF",
        "OCR PDF": "OCR PDF",
        "Recortar PDF": "Recortar PDF",
        "Desbloquear PDF": "Desbloquear PDF",
        "Assinar PDF": "Firmar PDF",
        "Anonimizar PDF": "Anonimizar PDF",
        "Comparar PDFs": "Comparar PDFs",
        "Juntar PDFs": "Unir PDFs",
        "Dividir em páginas": "Dividir en páginas",
        "Girar páginas": "Girar páginas",
        "Extrair texto do PDF": "Extraer texto del PDF",
        "Proteger com senha": "Proteger con contraseña",
        "Marca d'água": "Marca de agua",
        "Numerar páginas": "Numerar páginas",
        "Extrair tabelas do PDF": "Extraer tablas del PDF",
        "Extrair tabelas do Word": "Extraer tablas de Word",
        "Extrair tabelas do PowerPoint": "Extraer tablas de PowerPoint",
        "Extrair tabelas de imagem": "Extraer tablas de imagen",
        "Extrair imagens do PDF": "Extraer imágenes del PDF",
        "Extrair imagens do Word": "Extraer imágenes de Word",
        "Extrair imagens do PowerPoint": "Extraer imágenes de PowerPoint",
        "Extrair imagens do Excel": "Extraer imágenes de Excel",
        "Substituir texto": "Reemplazar texto",
        "Extrair texto do Word": "Extraer texto de Word",
        "Anonimizar Word": "Anonimizar Word",
        "Remover metadados": "Eliminar metadatos",
        "Extrair texto do PowerPoint": "Extraer texto de PowerPoint",
        "Extrair texto de imagem": "Extraer texto de imagen",
        "Extrair referências do PDF": "Extraer referencias del PDF",
        "Extrair referências do Word": "Extraer referencias de Word",
        "Extrair referências de texto": "Extraer referencias de texto",
        "Remover notas": "Eliminar notas",
        "Juntar planilhas": "Unir hojas de cálculo",
        "Separar abas": "Separar pestañas",
        "Remover abas": "Eliminar pestañas",
        "Extrair abas": "Extraer pestañas",
        "Comparar planilhas": "Comparar hojas de cálculo",
        "Anonimizar Excel": "Anonimizar Excel",
        "Formatar JSON": "Formatear JSON",
        "Comprimir imagens": "Comprimir imágenes",
        "Cortar imagens": "Recortar imágenes",
        "Redimensionar imagens": "Redimensionar imágenes",
        "Girar / Espelhar": "Girar / Voltear",
        "Remover metadados EXIF": "Eliminar metadatos EXIF",
    },
}

FIELD_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "Abas a extrair": "Sheets to extract",
        "Abas a remover": "Sheets to remove",
        "Altura em px (opcional)": "Height in px (optional)",
        "Confirme a senha": "Confirm password",
        "Dados a anonimizar": "Data to anonymize",
        "Fonte": "Font",
        "Fonte da assinatura": "Signature font",
        "Formato das imagens": "Image format",
        "Formato das referências": "Reference format",
        "Formato das tabelas": "Table format",
        "Estilo das referências": "Reference style",
        "Estrutura do texto": "Text layout",
        "Graus no sentido horário": "Degrees clockwise",
        "Largura em px (opcional)": "Width in px (optional)",
        "Largura máxima em px (opcional)": "Max width in px (optional)",
        "Localização": "Placement",
        "Manter proporção": "Keep aspect ratio",
        "Margens a cortar (mm)": "Margins to crop (mm)",
        "Margens em % (esq, sup, dir, inf)": "Margins in % (left, top, right, bottom)",
        "Modo": "Mode",
        "Nome da pasta em Downloads": "Folder name in Downloads",
        "Nome do arquivo em Downloads": "File name in Downloads",
        "Nome do arquivo ou pasta em Downloads": "File or folder name in Downloads",
        "Nova ordem das páginas": "New page order",
        "Nível de compressão": "Compression level",
        "Opacidade": "Opacity",
        "Padrão": "Pattern",
        "Posição": "Position",
        "Proporção": "Aspect ratio",
        "Páginas": "Pages",
        "Páginas a extrair": "Pages to extract",
        "Páginas a remover": "Pages to remove",
        "Páginas com texto": "Pages with text",
        "Qualidade (10 a 95)": "Quality (10 to 95)",
        "Rotação": "Rotation",
        "Senha": "Password",
        "Senha do PDF": "PDF password",
        "Substituir por": "Replace with",
        "Tamanho": "Size",
        "Texto a procurar": "Text to find",
        "Texto da assinatura": "Signature text",
        "Texto da marca d'água": "Watermark text",
    },
    "es": {
        "Abas a extrair": "Pestañas a extraer",
        "Abas a remover": "Pestañas a eliminar",
        "Altura em px (opcional)": "Altura en px (opcional)",
        "Confirme a senha": "Confirmar contraseña",
        "Dados a anonimizar": "Datos a anonimizar",
        "Fonte": "Fuente",
        "Fonte da assinatura": "Fuente de la firma",
        "Formato das imagens": "Formato de imágenes",
        "Formato das referências": "Formato de referencias",
        "Formato das tabelas": "Formato de tablas",
        "Estilo das referências": "Estilo de referencias",
        "Estrutura do texto": "Estructura del texto",
        "Graus no sentido horário": "Grados en sentido horario",
        "Largura em px (opcional)": "Ancho en px (opcional)",
        "Largura máxima em px (opcional)": "Ancho máximo en px (opcional)",
        "Localização": "Ubicación",
        "Manter proporção": "Mantener proporción",
        "Margens a cortar (mm)": "Márgenes a recortar (mm)",
        "Margens em % (esq, sup, dir, inf)": "Márgenes en % (izq, sup, der, inf)",
        "Modo": "Modo",
        "Nome da pasta em Downloads": "Nombre de carpeta en Descargas",
        "Nome do arquivo em Downloads": "Nombre de archivo en Descargas",
        "Nome do arquivo ou pasta em Downloads": "Nombre de archivo o carpeta en Descargas",
        "Nova ordem das páginas": "Nuevo orden de páginas",
        "Nível de compressão": "Nivel de compresión",
        "Opacidade": "Opacidad",
        "Padrão": "Patrón",
        "Posição": "Posición",
        "Proporção": "Proporción",
        "Páginas": "Páginas",
        "Páginas a extrair": "Páginas a extraer",
        "Páginas a remover": "Páginas a eliminar",
        "Páginas com texto": "Páginas con texto",
        "Qualidade (10 a 95)": "Calidad (10 a 95)",
        "Rotação": "Rotación",
        "Senha": "Contraseña",
        "Senha do PDF": "Contraseña del PDF",
        "Substituir por": "Reemplazar con",
        "Tamanho": "Tamaño",
        "Texto a procurar": "Texto a buscar",
        "Texto da assinatura": "Texto de la firma",
        "Texto da marca d'água": "Texto de marca de agua",
    },
}

ENTITY_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "cpf": "National ID / SSN / CPF",
        "cnpj": "Tax ID / EIN / CNPJ",
        "rg": "ID Card / Driver License / Passport",
        "person": "Person names (NLP)",
        "address": "Addresses & ZIP / Postal codes (Regex + NLP)",
        "birth_date": "Birth dates / Dates",
        "time": "Times",
        "email": "Email",
        "phone": "Phone / Mobile",
        "identifier": "Records, medical IDs & codes",
        "organization": "Companies / Agencies (NLP)",
        "financial": "Cards / Bank accounts",
        "numbers": "Numbers, ages & measurements",
    },
    "es": {
        "cpf": "DNI / NIE / CPF",
        "cnpj": "NIF / CIF / CNPJ",
        "rg": "Cédula / Licencia / Pasaporte",
        "person": "Nombres de personas (NLP)",
        "address": "Direcciones y código postal (Regex + NLP)",
        "birth_date": "Fecha de nacimiento / Fechas",
        "time": "Horarios",
        "email": "Correo electrónico",
        "phone": "Teléfono / Móvil",
        "identifier": "Registros, historiales e IDs",
        "organization": "Empresas / Organismos (NLP)",
        "financial": "Tarjetas / Datos bancarios",
        "numbers": "Números, edades y medidas",
    },
}

PIPELINE_TYPE_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "1+ PDFs": "1+ PDFs",
        "2 PDFs": "2 PDFs",
        "2+ Excel (.xlsx)": "2+ Excel (.xlsx)",
        "2 Excel (.xlsx)": "2 Excel (.xlsx)",
        "Imagem": "Image",
        "1+ Imagens": "1+ Images",
        "Pasta de PDFs": "PDF folder",
        "Pasta de PNGs": "PNG folder",
        "Pasta de JPGs": "JPG folder",
        "Pasta de WEBPs": "WEBP folder",
        "Pasta de TIFFs": "TIFF folder",
        "Pasta de BMPs": "BMP folder",
        "Pasta de ICOs": "ICO folder",
        "Pasta de CSVs": "CSV folder",
        "Pasta de Excel": "Excel folder",
    },
    "es": {
        "Imagem": "Imagen",
        "1+ Imagens": "1+ Imágenes",
        "Pasta de PDFs": "Carpeta de PDFs",
        "Pasta de PNGs": "Carpeta de PNGs",
        "Pasta de JPGs": "Carpeta de JPGs",
        "Pasta de WEBPs": "Carpeta de WEBPs",
        "Pasta de TIFFs": "Carpeta de TIFFs",
        "Pasta de BMPs": "Carpeta de BMPs",
        "Pasta de ICOs": "Carpeta de ICOs",
        "Pasta de CSVs": "Carpeta de CSVs",
        "Pasta de Excel": "Carpeta de Excel",
    },
}


def tr_category_or_group(label: str, lang: str) -> str:
    if lang == "pt-BR":
        return label
    return CATEGORY_GROUP_LABELS.get(lang, {}).get(label, label)


def tr_operation(label: str, lang: str) -> str:
    if lang == "pt-BR":
        return label
    direct = OPERATION_LABELS.get(lang, {}).get(label)
    if direct:
        return direct
    m = _PARA_RE.match(label)
    if m:
        tokens = _WORD_TOKENS.get(lang, {})
        left = tokens.get(m.group(1), m.group(1))
        right = tokens.get(m.group(2), m.group(2))
        prep = "to" if lang == "en" else "a"
        return f"{left} {prep} {right}"
    return label


def tr_field(label: str, lang: str) -> str:
    if lang == "pt-BR":
        return label
    return FIELD_LABELS.get(lang, {}).get(label, label)


def tr_help(help_text: str | None, lang: str) -> str | None:
    if not help_text or lang == "pt-BR":
        return help_text
    if "1-3o" in help_text or "f =" in help_text or "f " in help_text:
        if lang == "en":
            return (
                "Examples: 1-5, 8, 10 • f = first, l = last\n"
                "o = odd, e = even (e.g. 1-6o = odd pages from 1 to 6)"
            )
        return (
            "Ejemplos: 1-5, 8, 10 • f = primera, l = última\n"
            "o = impares, e = pares (ej.: 1-6o = impares de 1 a 6)"
        )
    if "Resumo, Vendas" in help_text:
        if lang == "en":
            return (
                "Use numbers, ranges (1-3, f, l, o, e) or sheet names\n"
                "separated by commas. E.g.: 1, 3 or Summary, Sales"
            )
        return (
            "Usa números, rangos (1-3, f, l, o, e) o nombres de pestañas\n"
            "separados por coma. Ej.: 1, 3 o Resumen, Ventas"
        )
    return help_text


def tr_entity(key: str, default_label: str, lang: str) -> str:
    if lang == "pt-BR":
        return default_label
    return ENTITY_LABELS.get(lang, {}).get(key, default_label)


def tr_pipeline_type(label: str, lang: str) -> str:
    if lang == "pt-BR":
        return label
    return PIPELINE_TYPE_LABELS.get(lang, {}).get(label, label)
