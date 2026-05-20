import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import db as dbmod

DB_PATH = Path(__file__).parent.parent / 'cotizaciones_lingshan.db'

VALORES_SOSPECHOSOS = ('PENDIENTE_CONFIRMAR', 'PENDIENTE_REVISION', '', None)

SEP = '=' * 70
SEP2 = '-' * 70


def _es_sospechoso(valor) -> bool:
    if valor is None:
        return True
    return str(valor).strip() in ('PENDIENTE_CONFIRMAR', 'PENDIENTE_REVISION', '')


def _buscar_cotizaciones_sospechosas(conn) -> list:
    """
    Returns cotizaciones where the project name or version is suspicious,
    OR where the cotizacion itself has suspicious version/observaciones.
    """
    rows = conn.execute("""
        SELECT
            c.id_cotizacion,
            c.id_proyecto,
            p.nombre_proyecto,
            p.id_proyecto_padre,
            pp.nombre_proyecto_padre,
            c.version_cotizacion,
            c.nombre_archivo,
            c.archivo_pdf,
            c.fecha_carga,
            c.project_size,
            c.area_m2,
            c.precio_total_usd,
            c.contenedores_texto,
            c.estado_validacion,
            c.observaciones
        FROM cotizaciones c
        JOIN proyectos p ON c.id_proyecto = p.id_proyecto
        LEFT JOIN proyectos_padre pp ON p.id_proyecto_padre = pp.id_proyecto_padre
        ORDER BY c.id_cotizacion
    """).fetchall()

    sospechosas = []
    for r in rows:
        if (
            _es_sospechoso(r['nombre_proyecto'])
            or _es_sospechoso(r['version_cotizacion'])
            or _es_sospechoso(r['nombre_archivo'])
            or _es_sospechoso(r['precio_total_usd'])
            or _es_sospechoso(r['area_m2'])
        ):
            sospechosas.append(r)
    return sospechosas


def _motivos(r) -> list:
    motivos = []
    if _es_sospechoso(r['nombre_proyecto']):
        motivos.append(f"nombre_proyecto = '{r['nombre_proyecto']}'")
    if _es_sospechoso(r['version_cotizacion']):
        motivos.append(f"version_cotizacion = '{r['version_cotizacion']}'")
    if _es_sospechoso(r['nombre_archivo']):
        motivos.append(f"nombre_archivo = '{r['nombre_archivo']}'")
    if _es_sospechoso(r['precio_total_usd']):
        motivos.append(f"precio_total_usd = '{r['precio_total_usd']}'")
    if _es_sospechoso(r['area_m2']):
        motivos.append(f"area_m2 = '{r['area_m2']}'")
    return motivos


def _materiales_de(conn, id_cotizacion: int) -> list:
    return conn.execute("""
        SELECT item_original, item_normalizado, unidad,
               cantidad, valor_unitario_usd, total_usd, especificacion
        FROM materiales_cotizacion
        WHERE id_cotizacion = ?
        ORDER BY id_material
    """, (id_cotizacion,)).fetchall()


def main():
    if not DB_PATH.exists():
        print(f"No se encontro la base de datos en: {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    dbmod.crear_tabla_proyectos_padre(conn)
    dbmod.migrar_tabla_proyectos_si_falta_columna_padre(conn)

    print(f"\n{SEP}")
    print("  INVESTIGAR PENDIENTES / DATOS SOSPECHOSOS")
    print(SEP)
    print("  Criterios: PENDIENTE_CONFIRMAR | PENDIENTE_REVISION | NULL | vacio")
    print("  Campos revisados: nombre_proyecto, version_cotizacion,")
    print("                    nombre_archivo, precio_total_usd, area_m2")

    sospechosas = _buscar_cotizaciones_sospechosas(conn)

    if not sospechosas:
        print(f"\n  No se encontraron cotizaciones sospechosas.")
        print("  Todos los registros tienen datos detectados correctamente.")
        conn.close()
        return

    print(f"\n  Se encontraron {len(sospechosas)} cotizacion(es) sospechosa(s).\n")

    for i, r in enumerate(sospechosas, 1):
        materiales = _materiales_de(conn, r['id_cotizacion'])
        motivos = _motivos(r)
        padre = r['nombre_proyecto_padre'] or '(sin padre)'

        print(f"{SEP}")
        print(f"  COTIZACION {i} de {len(sospechosas)}")
        print(SEP2)

        print(f"  Motivo(s) de sospecha:")
        for m in motivos:
            print(f"    ! {m}")

        print(f"\n  Identificacion:")
        print(f"    id_cotizacion:      {r['id_cotizacion']}")
        print(f"    id_proyecto:        {r['id_proyecto']}")
        print(f"    proyecto_padre:     {padre}")
        print(f"    subproyecto:        {r['nombre_proyecto']}")
        print(f"    version_cotizacion: {r['version_cotizacion']}")

        print(f"\n  Archivo:")
        print(f"    nombre_archivo:     {r['nombre_archivo']}")
        # Show only last 2 path segments to keep output readable
        ruta = r['archivo_pdf']
        if ruta:
            partes = Path(ruta).parts
            ruta_corta = str(Path(*partes[-3:])) if len(partes) >= 3 else ruta
        else:
            ruta_corta = '(no registrado)'
        print(f"    archivo_pdf:        ...{ruta_corta}")
        print(f"    fecha_carga:        {r['fecha_carga']}")

        print(f"\n  Datos tecnicos:")
        print(f"    project_size:       {r['project_size']}")
        print(f"    area_m2:            {r['area_m2']}")
        print(f"    precio_total_usd:   {r['precio_total_usd']}")
        print(f"    contenedores_texto: {r['contenedores_texto']}")
        print(f"    estado_validacion:  {r['estado_validacion']}")
        if r['observaciones']:
            print(f"    observaciones:      {r['observaciones']}")

        print(f"\n  Materiales ({len(materiales)} items):")
        if not materiales:
            print("    (sin materiales)")
        else:
            print(f"    {'Item original':<40} {'Unid':<6} {'Cant':>8} {'UP USD':>10} {'Total USD':>12}")
            print(f"    {'-'*40} {'-'*6} {'-'*8} {'-'*10} {'-'*12}")
            for mat in materiales:
                nombre = str(mat['item_original'] or '')
                nombre_corto = ' '.join(nombre.split())[:38]
                cant = f"{mat['cantidad']:.2f}" if mat['cantidad'] is not None else '-'
                up = f"{mat['valor_unitario_usd']:.2f}" if mat['valor_unitario_usd'] is not None else '-'
                total = f"{mat['total_usd']:.2f}" if mat['total_usd'] is not None else '-'
                print(f"    {nombre_corto:<40} {str(mat['unidad'] or '-'):<6} {cant:>8} {up:>10} {total:>12}")

        print()

    # Final summary
    print(f"{SEP}")
    print("  RESUMEN FINAL")
    print(SEP)
    print(f"  Cotizaciones sospechosas:  {len(sospechosas)}")
    total_items = sum(len(_materiales_de(conn, r['id_cotizacion'])) for r in sospechosas)
    print(f"  Materiales involucrados:   {total_items}")

    print(f"\n  Por cotizacion:")
    print(f"  {'ID Cot':<8} {'Subproyecto':<30} {'Version':<22} {'Items':<6} {'Precio USD'}")
    print(f"  {'-'*8} {'-'*30} {'-'*22} {'-'*6} {'-'*14}")
    for r in sospechosas:
        n_mat = len(_materiales_de(conn, r['id_cotizacion']))
        sub = str(r['nombre_proyecto'] or '-')[:28]
        ver = str(r['version_cotizacion'] or '-')[:20]
        precio = f"{r['precio_total_usd']:.2f}" if r['precio_total_usd'] else '-'
        print(f"  {r['id_cotizacion']:<8} {sub:<30} {ver:<22} {n_mat:<6} {precio}")

    print(f"\n  Recomendaciones:")
    for r in sospechosas:
        motivos = _motivos(r)
        archivo = r['nombre_archivo'] or r['archivo_pdf'] or '(desconocido)'
        print(f"\n  [id={r['id_cotizacion']}] {archivo}")
        for m in motivos:
            if 'nombre_proyecto' in m:
                print(f"    -> Usar corregir_proyectos.py opcion B para renombrar el subproyecto")
            if 'version_cotizacion' in m:
                print(f"    -> El PDF no contenia version detectable. Revisar PDF manualmente.")
            if 'nombre_archivo' in m:
                print(f"    -> El archivo no fue registrado. Puede ser que fue procesado sin PDF.")
            if 'precio_total_usd' in m or 'area_m2' in m:
                print(f"    -> El extractor no detecto precio o area. Revisar PDF con hoja TEXTO_EXTRAIDO.")

    conn.close()


if __name__ == '__main__':
    main()
