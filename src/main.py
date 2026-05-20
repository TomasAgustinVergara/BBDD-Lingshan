# -*- coding: utf-8 -*-
import sys
import shutil
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

import db
from extractor_lingshan import extraer_cotizacion
from normalizador_items import normalizar_item
from validador import validar_cotizacion, generar_excel

BASE_DIR = Path(__file__).parent.parent
DIR_PDFS = BASE_DIR / 'data' / 'pdfs'
DIR_PROCESADOS = BASE_DIR / 'data' / 'procesados'
DIR_REPETIDOS = DIR_PROCESADOS / 'repetidos'
DIR_VALIDACIONES = BASE_DIR / 'data' / 'validaciones'
DB_PATH = BASE_DIR / 'cotizaciones_lingshan.db'

SEP = '=' * 60
SEP2 = '-' * 52
BANG = '!' * 56


# ---------------------------------------------------------------------------
# Item comparison helpers
# ---------------------------------------------------------------------------

def _norm_key(nombre) -> str:
    if not nombre:
        return ''
    return ' '.join(str(nombre).split())


def comparar_items(materiales_nuevos: list, materiales_existentes) -> dict:
    nuevos = {_norm_key(m.get('item_original')): m for m in materiales_nuevos}
    existentes = {_norm_key(m['item_original']): dict(m) for m in materiales_existentes}

    items_nuevos = [k for k in nuevos if k not in existentes]
    items_eliminados = [k for k in existentes if k not in nuevos]
    distinto_total, distinto_up, distinta_cantidad = [], [], []

    for nombre in nuevos:
        if nombre in existentes:
            n, e = nuevos[nombre], existentes[nombre]
            if round(float(n.get('total_usd') or 0), 2) != round(float(e.get('total_usd') or 0), 2):
                distinto_total.append(nombre)
            if round(float(n.get('valor_unitario_usd') or 0), 4) != round(float(e.get('valor_unitario_usd') or 0), 4):
                distinto_up.append(nombre)
            if round(float(n.get('cantidad') or 0), 4) != round(float(e.get('cantidad') or 0), 4):
                distinta_cantidad.append(nombre)

    return {
        'items_nuevos': items_nuevos,
        'items_eliminados': items_eliminados,
        'distinto_total': distinto_total,
        'distinto_up': distinto_up,
        'distinta_cantidad': distinta_cantidad,
    }


# ---------------------------------------------------------------------------
# Duplicate handling
# ---------------------------------------------------------------------------

def manejar_duplicado(conn, duplicado, criterio: str, resultado: dict) -> tuple:
    """Show duplicate info and ask user. Returns (opcion, id_cotizacion_existente)."""
    dg = resultado['datos_generales']
    materiales_nuevos = resultado['materiales']
    id_cot_existente = duplicado['id_cotizacion']
    materiales_existentes = db.obtener_materiales_cotizacion(conn, id_cot_existente)

    print(f"\n  {BANG}")
    print(f"  POSIBLE COTIZACION REPETIDA  (criterio: {criterio})")
    print(f"  {BANG}")

    print(f"\n  Cotizacion existente:")
    print(f"    id_cotizacion:      {id_cot_existente}")
    print(f"    proyecto:           {duplicado['nombre_proyecto']}")
    print(f"    version_cotizacion: {duplicado['version_cotizacion']}")
    print(f"    precio_total_usd:   {duplicado['precio_total_usd']}")
    print(f"    area_m2:            {duplicado['area_m2']}")
    print(f"    contenedores_texto: {duplicado['contenedores_texto']}")
    print(f"    cantidad_items:     {len(materiales_existentes)}")

    print(f"\n  Cotizacion nueva:")
    print(f"    proyecto:           {dg['nombre_proyecto']}")
    print(f"    version_cotizacion: {dg['version_cotizacion']}")
    print(f"    precio_total_usd:   {dg['precio_total_usd']}")
    print(f"    area_m2:            {dg['area_m2']}")
    print(f"    contenedores_texto: {dg['contenedores_texto']}")
    print(f"    cantidad_items:     {len(materiales_nuevos)}")

    dif_precio = round((dg.get('precio_total_usd') or 0) - (duplicado['precio_total_usd'] or 0), 2)
    dif_area = round((dg.get('area_m2') or 0) - (duplicado['area_m2'] or 0), 2)
    cont_viejo = duplicado['contenedores_texto'] or '-'
    cont_nuevo = dg.get('contenedores_texto') or '-'
    diff = comparar_items(materiales_nuevos, materiales_existentes)

    def _s(v): return '+' if v >= 0 else ''
    def _lst(label, items):
        if items:
            print(f"    {label} ({len(items)}): {', '.join(items[:5])}"
                  + (' ...' if len(items) > 5 else ''))
        else:
            print(f"    {label}: ninguno")

    print(f"\n  Diferencias:")
    print(f"    diferencia_precio_total:    {_s(dif_precio)}{dif_precio}")
    print(f"    diferencia_area:            {_s(dif_area)}{dif_area}")
    if cont_viejo != cont_nuevo:
        print(f"    diferencia_contenedores:    {cont_viejo} -> {cont_nuevo}")
    else:
        print(f"    diferencia_contenedores:    sin cambio")
    _lst("items nuevos", diff['items_nuevos'])
    _lst("items eliminados", diff['items_eliminados'])
    _lst("distinto total_usd", diff['distinto_total'])
    _lst("distinto valor_unitario_usd", diff['distinto_up'])
    _lst("distinta cantidad", diff['distinta_cantidad'])

    print(f"\n  Que deseas hacer?")
    print(f"    1. Mantener existente y descartar nueva")
    print(f"    2. Guardar nueva como nueva version")
    print(f"    3. Reemplazar existente por nueva")
    print(f"    4. Cancelar proceso")

    while True:
        opcion = input("\n  Opcion (1/2/3/4): ").strip()
        if opcion in ('1', '2', '3', '4'):
            return opcion, id_cot_existente
        print("  Opcion invalida. Ingresa 1, 2, 3 o 4.")


# ---------------------------------------------------------------------------
# Proyecto padre selection
# ---------------------------------------------------------------------------

def mostrar_datos_detectados(dg: dict, validacion: dict):
    print(f"\n  Datos detectados del PDF:")
    print(f"    proyecto detectado:  {dg.get('nombre_proyecto')}")
    print(f"    version_cotizacion:  {dg.get('version_cotizacion')}")
    print(f"    precio_total_usd:    {dg.get('precio_total_usd')}")
    print(f"    area_m2:             {dg.get('area_m2')}")
    print(f"    contenedores_texto:  {dg.get('contenedores_texto')}")
    print(f"    items detectados:    {validacion.get('cantidad_items_detectados')}")
    print(f"    estado_validacion:   {validacion.get('estado_validacion')}")


def seleccionar_proyecto_padre(conn) -> tuple:
    """Interactive: list existing padres, let user choose or create new.
    Returns (id_proyecto_padre, nombre_proyecto_padre)."""
    padres = db.listar_proyectos_padre(conn)
    n = len(padres)

    print(f"\n  Proyectos padre existentes:")
    if padres:
        for i, p in enumerate(padres, 1):
            cliente_txt = f"  (cliente: {p['cliente']})" if p['cliente'] else ""
            print(f"    {i}. {p['nombre_proyecto_padre']}{cliente_txt}")
    else:
        print("    (ninguno aun)")
    print(f"    {n + 1}. Crear nuevo proyecto padre")

    while True:
        opcion = input(f"\n  A que proyecto padre corresponde? (1-{n + 1}): ").strip()
        if opcion.isdigit():
            idx = int(opcion)
            if 1 <= idx <= n:
                p = padres[idx - 1]
                return p['id_proyecto_padre'], p['nombre_proyecto_padre']
            elif idx == n + 1:
                while True:
                    nombre = input("  Nombre del nuevo proyecto padre: ").strip()
                    if nombre:
                        break
                    print("  El nombre no puede estar vacio.")
                cliente = input("  Cliente (opcional, Enter para omitir): ").strip() or None
                ubicacion = input("  Ubicacion (opcional, Enter para omitir): ").strip() or None
                id_padre = db.obtener_o_crear_proyecto_padre(conn, nombre, cliente, ubicacion)
                return id_padre, nombre
        print(f"  Opcion invalida. Ingresa un numero entre 1 y {n + 1}.")


def confirmar_nombre_subproyecto(nombre_detectado: str) -> str:
    resp = input(f"\n  Nombre del subproyecto (Enter para usar '{nombre_detectado}'): ").strip()
    return resp if resp else nombre_detectado


# ---------------------------------------------------------------------------
# Main processing
# ---------------------------------------------------------------------------

def procesar_pdf(archivo_pdf: Path) -> str:
    print(f"\n{SEP}")
    print(f"Procesando: {archivo_pdf.name}")
    print(SEP)

    # 1. Extraer
    print("  [1/5] Extrayendo datos del PDF...")
    resultado = extraer_cotizacion(str(archivo_pdf))

    # 2. Normalizar
    print("  [2/5] Normalizando items...")
    for mat in resultado['materiales']:
        mat['item_normalizado'] = normalizar_item(mat.get('item_original', ''))

    # 3. Validar
    print("  [3/5] Validando...")
    validacion = validar_cotizacion(resultado)

    # 4. Verificar duplicados y guardar
    print("  [4/5] Verificando duplicados...")
    conn = db.obtener_conexion(str(DB_PATH))
    db.crear_tablas(conn)  # includes proyectos_padre creation + migration

    dg = resultado['datos_generales']
    duplicado, criterio = db.buscar_duplicado(
        conn,
        dg.get('nombre_proyecto'),
        dg.get('version_cotizacion'),
        dg.get('nombre_archivo'),
        dg.get('precio_total_usd'),
        dg.get('area_m2'),
    )

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    id_cotizacion = None
    id_proyecto_final = None
    nombre_padre_excel = None
    nombre_sub_excel = dg.get('nombre_proyecto')
    accion_tomada = 'guardado_nuevo'

    if duplicado:
        opcion, id_cot_existente = manejar_duplicado(conn, duplicado, criterio, resultado)

        if opcion == '1':
            conn.close()
            DIR_REPETIDOS.mkdir(parents=True, exist_ok=True)
            destino = DIR_REPETIDOS / f"{archivo_pdf.stem}_{timestamp}{archivo_pdf.suffix}"
            shutil.move(str(archivo_pdf), str(destino))
            print(f"\n  Cotizacion existente mantenida. Nueva descartada.")
            print(f"  PDF -> {destino}")
            _imprimir_resumen_corto(dg, validacion, 'descartada (duplicado)')
            return validacion['estado_validacion']

        elif opcion == '2':
            obs_extra = "guardada como nueva version pese a posible duplicado"
            if validacion.get('observaciones'):
                validacion['observaciones'] += f"; {obs_extra}"
            else:
                validacion['observaciones'] = obs_extra
            id_proyecto_final = db.insertar_proyecto(conn, dg['nombre_proyecto'])
            id_cotizacion = db.insertar_cotizacion(conn, id_proyecto_final, resultado, validacion)
            db.insertar_materiales(conn, id_cotizacion, resultado['materiales'])
            accion_tomada = f'guardado_nueva_version (id={id_cotizacion})'
            print(f"\n  Nueva version guardada (id_cotizacion={id_cotizacion}).")

        elif opcion == '3':
            id_proyecto_final = duplicado['id_proyecto']
            db.eliminar_materiales_cotizacion(conn, id_cot_existente)
            db.actualizar_cabecera_cotizacion(conn, id_cot_existente, resultado, validacion)
            db.insertar_materiales(conn, id_cot_existente, resultado['materiales'])
            id_cotizacion = id_cot_existente
            accion_tomada = f'reemplazado_existente (id={id_cot_existente})'
            print(f"\n  Cotizacion existente reemplazada (id_cotizacion={id_cot_existente}).")

        elif opcion == '4':
            conn.close()
            print(f"\n  Proceso cancelado. PDF queda en: {archivo_pdf}")
            _imprimir_resumen_corto(dg, validacion, 'cancelado por usuario')
            return validacion['estado_validacion']

    else:
        # No duplicate — ask for proyecto padre and confirm subproject name
        mostrar_datos_detectados(dg, validacion)
        id_padre, nombre_padre_excel = seleccionar_proyecto_padre(conn)
        nombre_sub_excel = confirmar_nombre_subproyecto(dg['nombre_proyecto'])
        id_proyecto_final = db.obtener_o_crear_proyecto_con_padre(conn, nombre_sub_excel, id_padre)
        id_cotizacion = db.insertar_cotizacion(conn, id_proyecto_final, resultado, validacion)
        db.insertar_materiales(conn, id_cotizacion, resultado['materiales'])

    # For duplicate options 2/3: look up padre from DB (already set for no-duplicate path)
    if nombre_padre_excel is None and id_proyecto_final is not None:
        nombre_padre_excel = db.obtener_nombre_padre_proyecto(conn, id_proyecto_final)

    resultado['datos_generales']['proyecto_padre'] = nombre_padre_excel
    resultado['datos_generales']['subproyecto'] = nombre_sub_excel

    conn.close()

    # 5. Generar Excel
    print("  [5/5] Generando Excel de validacion...")
    nombre_excel = f"validacion_{archivo_pdf.stem}_{timestamp}.xlsx"
    ruta_excel = DIR_VALIDACIONES / nombre_excel
    generar_excel(resultado, validacion, str(ruta_excel))

    # Mover PDF procesado
    DIR_PROCESADOS.mkdir(parents=True, exist_ok=True)
    destino = DIR_PROCESADOS / archivo_pdf.name
    if destino.exists():
        destino = DIR_PROCESADOS / f"{archivo_pdf.stem}_{timestamp}{archivo_pdf.suffix}"
    shutil.move(str(archivo_pdf), str(destino))

    # Resumen completo
    val = validacion
    print(f"\n  {SEP2}")
    print(f"  Proyecto padre:    {nombre_padre_excel or '(sin asignar)'}")
    print(f"  Subproyecto:       {nombre_sub_excel}")
    print(f"  Version:           {dg['version_cotizacion']}")
    print(f"  Proveedor:         {dg['proveedor']}")
    print(f"  Area m2:           {dg['area_m2']}")
    print(f"  Precio total USD:  {dg['precio_total_usd']}")
    print(f"  Contenedores:      {dg['contenedores_texto']}")
    print(f"    40HC={dg['contenedores_40hc']}  40OT={dg['contenedores_40ot']}  40HQ={dg['contenedores_40hq']}")
    print(f"  Items detectados:  {val['cantidad_items_detectados']}")
    print(f"  Suma items USD:    {val['suma_total_items']}")
    print(f"  Diferencia USD:    {val['diferencia_vs_total_pdf']}")
    print(f"  Estado:            {val['estado_validacion']}")
    print(f"  Accion BD:         {accion_tomada}")
    if val['observaciones']:
        print(f"  Observaciones:     {val['observaciones']}")
    print(f"  {SEP2}")
    print(f"  Excel:  {ruta_excel}")
    print(f"  PDF ->  {destino}")

    return val['estado_validacion']


def _imprimir_resumen_corto(dg: dict, validacion: dict, accion: str):
    print(f"\n  {SEP2}")
    print(f"  Proyecto:   {dg.get('nombre_proyecto')}")
    print(f"  Version:    {dg.get('version_cotizacion')}")
    print(f"  Estado:     {validacion.get('estado_validacion')}")
    print(f"  Accion:     {accion}")
    print(f"  {SEP2}")


def procesar_pdfs():
    """Entry point reutilizable: busca PDFs en data/pdfs/ y los procesa."""
    DIR_PDFS.mkdir(parents=True, exist_ok=True)
    DIR_PROCESADOS.mkdir(parents=True, exist_ok=True)
    DIR_VALIDACIONES.mkdir(parents=True, exist_ok=True)

    pdfs = sorted(DIR_PDFS.glob('*.pdf'))

    if not pdfs:
        print(f"\nNo se encontraron PDFs en: {DIR_PDFS}")
        print("Coloca los PDFs Lingshan en esa carpeta y vuelve a ejecutar.")
        return

    print(f"\nSe encontraron {len(pdfs)} PDF(s) para procesar.")

    resultados = []
    for pdf in pdfs:
        estado = procesar_pdf(pdf)
        resultados.append((pdf.name, estado))

    print(f"\n{SEP}")
    print("RESUMEN FINAL")
    print(SEP)
    for nombre, estado in resultados:
        marca = 'OK' if estado == 'OK' else '!!'
        print(f"  [{marca}] {nombre}: {estado}")

    ok = sum(1 for _, e in resultados if e == 'OK')
    revisar = len(resultados) - ok
    print(f"\n  Total: {len(resultados)}  |  OK: {ok}  |  REVISAR: {revisar}")


def main():
    procesar_pdfs()


if __name__ == '__main__':
    main()
