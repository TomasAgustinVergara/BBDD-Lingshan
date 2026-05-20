# Cotizador Lingshan — Etapa 1

Herramienta para leer cotizaciones PDF de Lingshan Steel Structure, extraer materiales y guardar en SQLite.

## Mantención de datos

Permite editar o eliminar subproyectos, cotizaciones y materiales ya guardados:

```bash
python src/mantencion_datos.py
```

| Opción | Acción |
|---|---|
| `1) Editar subproyecto` | Renombrar, cambiar ubicación o proyecto padre |
| `2) Editar cotización` | Corregir area, precio, versión, contenedores, estado |
| `3) Editar material` | Editar material existente **o agregar uno nuevo** a una cotización |
| `4) Eliminar subproyecto` | Borra subproyecto + cotizaciones + materiales (requiere confirmación fuerte) |
| `5) Ver resumen` | Vista jerárquica completa de la base |

**Advertencia:** La opción 4 es irreversible. El sistema pide escribir exactamente `ELIMINAR [nombre]` para confirmar. Los PDFs y Excel de validación no se eliminan.

---

## Resumen de items por m²

Genera un Excel con análisis de costo por m² para todas las cotizaciones guardadas:

```bash
python src/resumen_items_m2.py
```

Salida: `data/validaciones/resumen_items_m2_YYYYMMDD_HHMMSS.xlsx`

| Hoja | Contenido |
|---|---|
| `RESUMEN_COTIZACIONES` | Precio total y USD/m² por cotización |
| `ITEMS_M2` | Cada item con su USD/m² calculado |
| `COMPARATIVO_ITEM_NORMALIZADO` | Items agrupados por nombre normalizado y cotización |
| `ALERTAS` | Cotizaciones sin área, items pendientes, estados REVISAR |

También disponible desde el menú: opción `6) Resumen items por m2`.

---

## Uso con menu principal

```bash
python src/menu.py
```

Flujo habitual:

1. Poner PDFs en `data/pdfs/`
2. Ejecutar `python src/menu.py`
3. Elegir `1) Agregar PDFs`
4. Seguir las preguntas en consola (proyecto padre, nombre subproyecto)
5. Revisar Excel en `data/validaciones/`
6. Verificar base con `3) Revisar base de datos`

---

## Instalación

```bash
pip install -r requirements.txt
```

## Uso

1. Coloca el PDF Lingshan en `data/pdfs/`
2. Ejecuta desde la raíz del proyecto:

```bash
python src/main.py
```

3. Revisa el Excel generado en `data/validaciones/`

## Qué produce

| Archivo / carpeta | Descripción |
|---|---|
| `data/validaciones/validacion_<nombre>_<timestamp>.xlsx` | Excel de validación con 3 hojas |
| `cotizaciones_lingshan.db` | Base SQLite con proyectos, cotizaciones y materiales |
| `data/procesados/<nombre>.pdf` | PDF movido tras procesarlo |

## Excel de validación — hojas

- **RESUMEN**: datos generales del PDF + resultado de validación
- **MATERIALES**: todos los items extraídos con categoría, unidad, cantidades y precios
- **TEXTO_EXTRAIDO**: texto crudo extraído de cada página (útil para depurar)

## Estado de validación

| Estado | Significado |
|---|---|
| **OK** | Suma de items cuadra con precio total del PDF (diferencia ≤ USD 1) |
| **REVISAR** | Hay diferencia > USD 1, faltan datos, o el precio total no fue detectado |

## Criterio de éxito para Alerce-1

El PDF Alerce-1 queda validado si:

- `nombre_proyecto` = Alerce-1
- `version_cotizacion` = MM250715V5-S
- `area_m2` = 167.21
- `precio_total_usd` = 25925.04
- `contenedores_texto` = 1.6x40'HC
- 18 items detectados
- `suma_total_items` = 25925.04
- `estado_validacion` = OK

## Estructura de carpetas

```
cotizador_lingshan/
├── data/
│   ├── pdfs/           ← Coloca aquí los PDFs nuevos
│   ├── procesados/     ← PDFs ya procesados (movidos automáticamente)
│   └── validaciones/   ← Excel de validación generado por cada PDF
├── skills/
│   └── SKILL_LINGSHAN_PDF_EXTRACTOR.md
├── src/
│   ├── main.py
│   ├── db.py
│   ├── extractor_lingshan.py
│   ├── normalizador_items.py
│   └── validador.py
├── cotizaciones_lingshan.db
├── requirements.txt
└── README.md
```
