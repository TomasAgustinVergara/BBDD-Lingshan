import sqlite3
import sys
from pathlib import Path
from datetime import datetime

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import db as dbmod

DB_PATH = Path(__file__).parent.parent / 'cotizaciones_lingshan.db'
DIR_VALIDACIONES = Path(__file__).parent.parent / 'data' / 'validaciones'


def _usd_m2(total, area):
    if total is None or area is None or area == 0:
        return None
    return round(total / area, 4)


def _consultar(conn) -> tuple:
    """Return (df_cot, df_mat) with all data needed for the report."""

    df_cot = pd.read_sql_query("""
        SELECT
            COALESCE(pp.nombre_proyecto_padre, '(sin padre)') AS proyecto_padre,
            p.nombre_proyecto                                  AS subproyecto,
            c.id_cotizacion,
            c.version_cotizacion,
            c.area_m2,
            c.precio_total_usd,
            c.contenedores_texto,
            c.estado_validacion
        FROM cotizaciones c
        JOIN proyectos p ON c.id_proyecto = p.id_proyecto
        LEFT JOIN proyectos_padre pp ON p.id_proyecto_padre = pp.id_proyecto_padre
        ORDER BY proyecto_padre, subproyecto, c.version_cotizacion
    """, conn)

    df_mat = pd.read_sql_query("""
        SELECT
            COALESCE(pp.nombre_proyecto_padre, '(sin padre)') AS proyecto_padre,
            p.nombre_proyecto                                  AS subproyecto,
            c.id_cotizacion,
            c.version_cotizacion,
            c.area_m2,
            m.item_original,
            m.item_normalizado,
            m.categoria,
            m.unidad,
            m.cantidad,
            m.valor_unitario_usd,
            m.total_usd,
            m.especificacion,
            m.estado_lectura
        FROM materiales_cotizacion m
        JOIN cotizaciones c ON m.id_cotizacion = c.id_cotizacion
        JOIN proyectos p ON c.id_proyecto = p.id_proyecto
        LEFT JOIN proyectos_padre pp ON p.id_proyecto_padre = pp.id_proyecto_padre
        ORDER BY proyecto_padre, subproyecto, c.version_cotizacion, m.id_material
    """, conn)

    return df_cot, df_mat


def _hoja_resumen_cotizaciones(df_cot: pd.DataFrame) -> pd.DataFrame:
    df = df_cot.copy()

    # Count items per cotizacion from the already-loaded df_mat would be better,
    # but we only have df_cot here — handled in main via a merge
    df['usd_m2_total'] = df.apply(
        lambda r: _usd_m2(r['precio_total_usd'], r['area_m2']), axis=1
    )

    return df[[
        'proyecto_padre', 'subproyecto', 'id_cotizacion', 'version_cotizacion',
        'area_m2', 'precio_total_usd', 'usd_m2_total',
        'contenedores_texto', 'estado_validacion',
    ]]


def _hoja_items_m2(df_mat: pd.DataFrame) -> pd.DataFrame:
    df = df_mat.copy()
    df['usd_m2_item'] = df.apply(
        lambda r: _usd_m2(r['total_usd'], r['area_m2']), axis=1
    )
    return (
        df[[
            'proyecto_padre', 'subproyecto', 'id_cotizacion', 'version_cotizacion',
            'area_m2', 'item_original', 'item_normalizado', 'categoria', 'unidad',
            'cantidad', 'valor_unitario_usd', 'total_usd', 'usd_m2_item',
            'especificacion', 'estado_lectura',
        ]]
        .sort_values(['proyecto_padre', 'subproyecto', 'version_cotizacion', 'item_normalizado'])
        .reset_index(drop=True)
    )


def _hoja_comparativo(df_mat: pd.DataFrame) -> pd.DataFrame:
    df = df_mat.copy()

    # Group by cotizacion + item_normalizado
    grp = (
        df.groupby(
            ['proyecto_padre', 'subproyecto', 'version_cotizacion',
             'id_cotizacion', 'area_m2', 'item_normalizado'],
            dropna=False
        )
        .agg(
            total_usd_item=('total_usd', 'sum'),
            cantidad_total=('cantidad', 'sum'),
            unidad_principal=('unidad', 'first'),
        )
        .reset_index()
    )

    grp['usd_m2_item'] = grp.apply(
        lambda r: _usd_m2(r['total_usd_item'], r['area_m2']), axis=1
    )

    return grp[[
        'proyecto_padre', 'subproyecto', 'id_cotizacion', 'version_cotizacion',
        'item_normalizado', 'area_m2',
        'total_usd_item', 'usd_m2_item',
        'cantidad_total', 'unidad_principal',
    ]].sort_values(
        ['item_normalizado', 'proyecto_padre', 'subproyecto']
    ).reset_index(drop=True)


def _hoja_alertas(df_cot: pd.DataFrame, df_mat: pd.DataFrame) -> pd.DataFrame:
    filas = []

    # Cotizaciones sin area o area 0
    for _, r in df_cot.iterrows():
        if r['area_m2'] is None or (isinstance(r['area_m2'], float) and pd.isna(r['area_m2'])):
            filas.append({
                'tipo_alerta': 'area_m2 ausente',
                'proyecto_padre': r['proyecto_padre'],
                'subproyecto': r['subproyecto'],
                'id_cotizacion': r['id_cotizacion'],
                'version_cotizacion': r['version_cotizacion'],
                'detalle': 'area_m2 = NULL',
            })
        elif r['area_m2'] == 0:
            filas.append({
                'tipo_alerta': 'area_m2 = 0',
                'proyecto_padre': r['proyecto_padre'],
                'subproyecto': r['subproyecto'],
                'id_cotizacion': r['id_cotizacion'],
                'version_cotizacion': r['version_cotizacion'],
                'detalle': 'area_m2 = 0 — division por cero evitada',
            })

    # Estado validacion diferente de OK
    for _, r in df_cot[df_cot['estado_validacion'] != 'OK'].iterrows():
        filas.append({
            'tipo_alerta': 'estado_validacion != OK',
            'proyecto_padre': r['proyecto_padre'],
            'subproyecto': r['subproyecto'],
            'id_cotizacion': r['id_cotizacion'],
            'version_cotizacion': r['version_cotizacion'],
            'detalle': f"estado = {r['estado_validacion']}",
        })

    # Items pendientes de normalizacion
    pendientes = df_mat[df_mat['item_normalizado'] == 'PENDIENTE_NORMALIZAR']
    for _, r in pendientes.iterrows():
        filas.append({
            'tipo_alerta': 'item PENDIENTE_NORMALIZAR',
            'proyecto_padre': r['proyecto_padre'],
            'subproyecto': r['subproyecto'],
            'id_cotizacion': r['id_cotizacion'],
            'version_cotizacion': r['version_cotizacion'],
            'detalle': f"item_original: {r['item_original']}",
        })

    # Items con estado_lectura diferente de OK
    no_ok_mat = df_mat[df_mat['estado_lectura'] != 'OK']
    for _, r in no_ok_mat.iterrows():
        filas.append({
            'tipo_alerta': 'estado_lectura != OK',
            'proyecto_padre': r['proyecto_padre'],
            'subproyecto': r['subproyecto'],
            'id_cotizacion': r['id_cotizacion'],
            'version_cotizacion': r['version_cotizacion'],
            'detalle': f"item: {r['item_original']} | estado: {r['estado_lectura']}",
        })

    # Items con total_usd NULL
    nulos = df_mat[df_mat['total_usd'].isna()]
    for _, r in nulos.iterrows():
        filas.append({
            'tipo_alerta': 'total_usd NULL',
            'proyecto_padre': r['proyecto_padre'],
            'subproyecto': r['subproyecto'],
            'id_cotizacion': r['id_cotizacion'],
            'version_cotizacion': r['version_cotizacion'],
            'detalle': f"item: {r['item_original']}",
        })

    # Items con total_usd = 0
    ceros = df_mat[df_mat['total_usd'] == 0]
    for _, r in ceros.iterrows():
        filas.append({
            'tipo_alerta': 'total_usd = 0',
            'proyecto_padre': r['proyecto_padre'],
            'subproyecto': r['subproyecto'],
            'id_cotizacion': r['id_cotizacion'],
            'version_cotizacion': r['version_cotizacion'],
            'detalle': f"item: {r['item_original']}",
        })

    # Cotizaciones donde suma de items no cuadra contra precio_total_usd (> 1 USD)
    sumas = (
        df_mat.dropna(subset=['total_usd'])
        .groupby('id_cotizacion')['total_usd']
        .sum()
        .reset_index()
        .rename(columns={'total_usd': 'suma_items'})
    )
    check = df_cot.merge(sumas, on='id_cotizacion', how='left')
    for _, r in check.iterrows():
        precio = r['precio_total_usd']
        suma = r['suma_items']
        if (
            precio is not None and not pd.isna(precio)
            and suma is not None and not pd.isna(suma)
            and abs(precio - suma) > 1.0
        ):
            filas.append({
                'tipo_alerta': 'suma items != precio_total_usd',
                'proyecto_padre': r['proyecto_padre'],
                'subproyecto': r['subproyecto'],
                'id_cotizacion': r['id_cotizacion'],
                'version_cotizacion': r['version_cotizacion'],
                'detalle': (f"precio_total={precio:.2f} | "
                            f"suma_items={suma:.2f} | "
                            f"diferencia={abs(precio - suma):.2f}"),
            })

    cols = ['tipo_alerta', 'proyecto_padre', 'subproyecto',
            'id_cotizacion', 'version_cotizacion', 'detalle']

    if not filas:
        return pd.DataFrame(columns=cols)

    return (
        pd.DataFrame(filas, columns=cols)
        .sort_values(['tipo_alerta', 'proyecto_padre', 'subproyecto'])
        .reset_index(drop=True)
    )


def generar_excel(df_cot, df_mat, df_cot_counts) -> str:
    DIR_VALIDACIONES.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    ruta = DIR_VALIDACIONES / f"resumen_items_m2_{timestamp}.xlsx"

    df_resumen = _hoja_resumen_cotizaciones(df_cot)
    # Merge item count
    df_resumen = df_resumen.merge(
        df_cot_counts[['id_cotizacion', 'cantidad_items']],
        on='id_cotizacion', how='left'
    )

    df_items = _hoja_items_m2(df_mat)
    df_comp = _hoja_comparativo(df_mat)
    df_alertas = _hoja_alertas(df_cot, df_mat)

    with pd.ExcelWriter(str(ruta), engine='openpyxl') as writer:
        df_resumen.to_excel(writer, sheet_name='RESUMEN_COTIZACIONES', index=False)
        df_items.to_excel(writer, sheet_name='ITEMS_M2', index=False)
        df_comp.to_excel(writer, sheet_name='COMPARATIVO_ITEM_NORMALIZADO', index=False)
        df_alertas.to_excel(writer, sheet_name='ALERTAS', index=False)

    return str(ruta)


def main():
    if not DB_PATH.exists():
        print(f"No se encontro la base de datos en: {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    dbmod.crear_tabla_proyectos_padre(conn)
    dbmod.migrar_tabla_proyectos_si_falta_columna_padre(conn)

    print("Consultando base de datos...")
    df_cot, df_mat = _consultar(conn)

    # Item count per cotizacion
    df_cot_counts = (
        df_mat.groupby('id_cotizacion')
        .size()
        .reset_index(name='cantidad_items')
    )

    conn.close()

    n_padres = df_cot['proyecto_padre'].nunique()
    n_subproy = df_cot['subproyecto'].nunique()
    n_cot = len(df_cot)
    n_mat = len(df_mat)

    print("Generando Excel...")
    ruta = generar_excel(df_cot, df_mat, df_cot_counts)

    # Count alerts from the generated file (recompute for console)
    df_alertas_console = _hoja_alertas(df_cot, df_mat)
    n_alertas = len(df_alertas_console)

    print(f"\nResumen generado correctamente.")
    print(f"  Proyectos padre:         {n_padres}")
    print(f"  Subproyectos:            {n_subproy}")
    print(f"  Cotizaciones analizadas: {n_cot}")
    print(f"  Items analizados:        {n_mat}")
    print(f"  Alertas encontradas:     {n_alertas}")
    print(f"\nArchivo generado: {ruta}")


if __name__ == '__main__':
    main()
