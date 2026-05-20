import pdfplumber
import re
from pathlib import Path

CATEGORIAS_MAP = {
    'A': 'Main Steel Frame System',
    'B': 'Second Steel Structure',
    'C': 'Roof and wall system',
    'D': 'Installation Fittings',
    'E': 'Other Cost',
}

UNIDADES_VALIDAS = {'ton', 'm2', 'm', 'set', 'pcs', 'unit', 'kg', 'sqm'}

SKIP_PRIMERA = ('no.', 'no ', 'description', 'spec', 'total', 'sub', 'grand',
                'item', 'qty', 'unit price', 'price', 'amount')


def limpiar_numero(texto) -> float | None:
    if texto is None:
        return None
    s = str(texto).strip().replace(',', '').replace(' ', '')
    if not s:
        return None
    try:
        return float(s)
    except (ValueError, TypeError):
        return None


# ---------------------------------------------------------------------------
# General data extractors
# ---------------------------------------------------------------------------

def extraer_proveedor(texto: str) -> str:
    indicadores = ['Lingshan Steel Structure', 'lstianjun', 'FOB QINGDAO']
    for ind in indicadores:
        if ind.lower() in texto.lower():
            return 'Lingshan Steel Structure Co., Ltd.'
    return 'PENDIENTE_REVISION'


def extraer_proyecto_version(texto: str) -> tuple:
    # Primary: "Project Name: Alerce-1 No.: MM250715V5-S"
    pattern1 = r'[Pp]roject\s+[Nn]ame:\s*([\w\-]+(?:\s+[\w\-]+)*?)\s+[Nn]o\.?:\s*(MM\d+V\d+\-[A-Z])'
    match = re.search(pattern1, texto)
    if match:
        return match.group(1).strip(), match.group(2).strip()

    # Fallback: word(s) directly adjacent to version code
    pattern2 = r'([\w\-]+(?:\s+[\w\-]+)*?)\s+(?:[Nn]o\.?:\s*)?(MM\d+V\d+\-[A-Z])'
    match = re.search(pattern2, texto)
    if match:
        return match.group(1).strip(), match.group(2).strip()

    return 'PENDIENTE_CONFIRMAR', 'PENDIENTE_REVISION'


def extraer_project_size(texto: str) -> tuple:
    # Format A: with parentheses around height — 23*5.77*（3.37-4.23）m
    pattern_parens = (
        r'(\d+(?:\.\d+)?\*\d+(?:\.\d+)?\*'
        r'[（(][\d.\-]+[）)]m'
        r'(?:\s*/\s*\d+(?:\.\d+)?\*\d+(?:\.\d+)?\*[（(][\d.\-]+[）)]m)?)'
    )
    # Format B: no parentheses — 164.55*62*8.85m
    pattern_simple = r'(\d+(?:\.\d+)?\*\d+(?:\.\d+)?\*\d+(?:\.\d+)?m\b)'

    match = re.search(pattern_parens, texto) or re.search(pattern_simple, texto)
    if not match:
        return None, None, None, None

    size_text = match.group(1)

    if '/' in size_text:
        # Compound dimensions — do not invent largo/ancho
        alto_match = re.search(r'[（(]([\d.\-]+)[）)]', size_text)
        alto_texto = alto_match.group(1) if alto_match else None
        return size_text, None, None, alto_texto

    # Try with parentheses first
    dim_match = re.match(
        r'(\d+(?:\.\d+)?)\*(\d+(?:\.\d+)?)\*[（(]([\d.\-]+)[）)]',
        size_text
    )
    if dim_match:
        return (
            size_text,
            float(dim_match.group(1)),
            float(dim_match.group(2)),
            dim_match.group(3),
        )

    # Try without parentheses: largo*ancho*altom
    dim_match = re.match(
        r'(\d+(?:\.\d+)?)\*(\d+(?:\.\d+)?)\*(\d+(?:\.\d+)?)m',
        size_text
    )
    if dim_match:
        return (
            size_text,
            float(dim_match.group(1)),
            float(dim_match.group(2)),
            dim_match.group(3),
        )

    return size_text, None, None, None


def extraer_area(texto: str) -> float | None:
    # Priority 1: explicit "Project Area" label — prevents confusion with Project Size numbers
    match = re.search(
        r'[Pp]roject\s+[Aa]rea[^0-9\n]{0,30}?(\d{2,6}(?:\.\d+)?)',
        texto
    )
    if match:
        val = float(match.group(1))
        if 10.0 <= val <= 500000.0:
            return val

    # Priority 2: "Total area" label
    match = re.search(
        r'[Tt]otal\s+[Aa]rea[^0-9\n]{0,30}?(\d{2,6}(?:\.\d+)?)',
        texto
    )
    if match:
        val = float(match.group(1))
        if 10.0 <= val <= 500000.0:
            return val

    # Priority 3: explicit unit m² or sqm (safe — requires unit suffix)
    for pattern in [
        r'(\d{2,6}(?:\.\d+)?)\s*m[²2]',
        r'(\d{2,6}(?:\.\d+)?)\s*(?:sqm|SQM)',
    ]:
        match = re.search(pattern, texto)
        if match:
            val = float(match.group(1))
            if 10.0 <= val <= 500000.0:
                return val

    # No reliable area found — do NOT fall back to generic scan to avoid
    # confusing Project Size dimensions (e.g. 164.55 from 164.55*62*8.85m) with area
    return None


def extraer_precio_total(texto: str) -> float | None:
    patterns = [
        r'[Tt]otal\s+[Pp]rice\s+US\$\s*([\d,]+\.?\d*)',
        r'TOTAL\s+[Pp]rice[^$\n]*US\$\s*([\d,]+\.?\d*)',
        r'[Tt]otal\s+US\$\s*([\d,]+\.?\d*)',
        r'Total\s+[Pp]rice[^0-9\n]*([\d,]+\.\d{2})',
    ]
    for p in patterns:
        matches = re.findall(p, texto)
        for m in matches:
            val = limpiar_numero(m)
            if val and val > 1000.0:
                return val
    return None


def extraer_contenedores(texto: str) -> tuple:
    pattern = r"([\d.]+[xX]40'(?:HC|OT|HQ)(?:\+[\d.]+[xX]40'(?:HC|OT|HQ))*)"
    match = re.search(pattern, texto, re.IGNORECASE)
    if not match:
        return None, 0.0, 0.0, 0.0

    texto_cont = match.group(1)
    hc = ot = hq = 0.0

    for comp in re.finditer(r"([\d.]+)[xX]40'(HC|OT|HQ)", texto_cont, re.IGNORECASE):
        qty = float(comp.group(1))
        tipo = comp.group(2).upper()
        if tipo == 'HC':
            hc += qty
        elif tipo == 'OT':
            ot += qty
        elif tipo == 'HQ':
            hq += qty

    return texto_cont, hc, ot, hq


# ---------------------------------------------------------------------------
# Table item extraction
# ---------------------------------------------------------------------------

def _parsear_fila_item(cells: list, categoria: str) -> dict | None:
    # Normalize
    cells = [str(c).strip() if c is not None else '' for c in cells]

    primera = next((c for c in cells if c), '')
    if not primera:
        return None

    # Skip label rows like "Project Area:", "Project Name:", "Project Size:"
    if primera.rstrip().endswith(':'):
        return None

    lower_p = primera.lower()
    if any(lower_p.startswith(kw) for kw in SKIP_PRIMERA):
        return None

    # Find all positive numeric values in the row
    nums = []
    for i, c in enumerate(cells):
        v = limpiar_numero(c)
        if v is not None and v > 0:
            nums.append((i, v))

    if not nums:
        return None

    total_usd = nums[-1][1]
    if total_usd < 1.0:
        return None

    unit_price = nums[-2][1] if len(nums) >= 2 else None
    qty = nums[-3][1] if len(nums) >= 3 else None

    # Find unit (exact match against known units)
    unit = None
    unit_idx = -1
    for i, c in enumerate(cells):
        if c.lower() in UNIDADES_VALIDAS:
            unit = c
            unit_idx = i
            break

    # Gather text cells (non-numeric, non-unit, non-row-number)
    numeric_idxs = {i for i, _ in nums}
    text_cells = []
    for i, c in enumerate(cells):
        if not c:
            continue
        if i in numeric_idxs:
            continue
        if i == unit_idx:
            continue
        if re.match(r'^\d{1,2}$', c):  # skip row numbers like "1", "12"
            continue
        text_cells.append(c)

    if not text_cells:
        return None

    desc = text_cells[0]
    spec = ' '.join(text_cells[1:]) if len(text_cells) > 1 else None

    # Reject if description looks like a total or category label
    if re.match(r'^(total|sub|grand|\d)', desc, re.IGNORECASE):
        return None
    if re.match(r'^[A-E][.\s]', desc):
        return None

    has_all = bool(unit) and qty is not None and unit_price is not None
    estado = 'OK' if has_all else 'PENDIENTE_REVISION'
    obs = 'unidad no detectada' if not unit else None

    return {
        'categoria': categoria,
        'item_original': desc,
        'unidad': unit,
        'cantidad': qty,
        'valor_unitario_usd': unit_price,
        'total_usd': total_usd,
        'especificacion': spec,
        'estado_lectura': estado,
        'observaciones': obs,
    }


def extraer_items_tablas(pdf) -> list:
    items = []
    categoria_actual = 'PENDIENTE_REVISION'

    for page in pdf.pages:
        tables = page.extract_tables()
        if not tables:
            continue

        for table in tables:
            for row in table:
                if not row or not any(row):
                    continue

                cells = [str(c).strip() if c is not None else '' for c in row]
                primera = next((c for c in cells if c), '')

                # Detect category header (e.g. "A. Main Steel Frame System")
                cat_match = re.match(r'^([A-E])[.\s]', primera)
                if cat_match:
                    letra = cat_match.group(1).upper()
                    if letra in CATEGORIAS_MAP:
                        categoria_actual = CATEGORIAS_MAP[letra]
                        continue

                item = _parsear_fila_item(cells, categoria_actual)
                if item:
                    items.append(item)

    return items


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def extraer_cotizacion(archivo_pdf: str) -> dict:
    ruta = Path(archivo_pdf)

    texto_completo = ''
    texto_por_pagina = []

    with pdfplumber.open(str(ruta)) as pdf:
        for num_pag, page in enumerate(pdf.pages, 1):
            texto = page.extract_text() or ''
            texto_completo += '\n' + texto
            texto_por_pagina.append({
                'pagina': num_pag,
                'texto_extraido': texto,
            })

        materiales = extraer_items_tablas(pdf)

    proveedor = extraer_proveedor(texto_completo)
    nombre_proyecto, version = extraer_proyecto_version(texto_completo)
    size_text, largo, ancho, alto_texto = extraer_project_size(texto_completo)
    area_m2 = extraer_area(texto_completo)
    precio_total = extraer_precio_total(texto_completo)
    cont_texto, hc, ot, hq = extraer_contenedores(texto_completo)

    return {
        'datos_generales': {
            'nombre_proyecto': nombre_proyecto,
            'version_cotizacion': version,
            'proveedor': proveedor,
            'archivo_pdf': str(ruta.resolve()),
            'nombre_archivo': ruta.name,
            'project_size': size_text,
            'largo': largo,
            'ancho': ancho,
            'alto_texto': alto_texto,
            'area_m2': area_m2,
            'precio_total_usd': precio_total,
            'contenedores_texto': cont_texto,
            'contenedores_40hc': hc,
            'contenedores_40ot': ot,
            'contenedores_40hq': hq,
        },
        'materiales': materiales,
        'texto_extraido': texto_por_pagina,
    }
