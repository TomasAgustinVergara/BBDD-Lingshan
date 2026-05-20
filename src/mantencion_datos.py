import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import db as dbmod

DB_PATH = Path(__file__).parent.parent / 'cotizaciones_lingshan.db'

SEP  = '=' * 62
SEP2 = '-' * 62
TS   = lambda: datetime.now().strftime('%Y-%m-%d %H:%M')


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _sep(titulo: str):
    print(f"\n{SEP}")
    print(f"  {titulo}")
    print(SEP2)


def _confirmar(prompt: str = 'Guardar cambios') -> bool:
    return input(f"\n  {prompt} (s/n): ").strip().lower() == 's'


def _pedir(label: str, actual, tipo: str = 'str'):
    """Prompt for a field. Returns (new_value, changed: bool)."""
    display = str(actual) if actual is not None else '(vacio)'
    resp = input(f"    {label} [{display}]: ").strip()
    if not resp:
        return actual, False
    if tipo == 'float':
        try:
            return float(resp), True
        except ValueError:
            print(f"    ! Se esperaba un numero. Se mantiene valor actual.")
            return actual, False
    if tipo == 'estado':
        if resp.upper() in ('OK', 'REVISAR'):
            return resp.upper(), True
        print(f"    ! Solo se acepta OK o REVISAR.")
        return actual, False
    return resp, True


def _append_obs(obs_actual, nota: str) -> str:
    """Append a note to existing observaciones."""
    if obs_actual:
        return f"{obs_actual}; {nota}"
    return nota


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

def _filas_subproyectos(conn) -> list:
    return conn.execute("""
        SELECT p.id_proyecto,
               COALESCE(pp.nombre_proyecto_padre,'(sin padre)') AS proyecto_padre,
               p.nombre_proyecto,
               p.ubicacion,
               COUNT(DISTINCT c.id_cotizacion)                  AS n_cot,
               COUNT(m.id_material)                             AS n_mat,
               COALESCE(SUM(c.precio_total_usd), 0)             AS precio_total
        FROM proyectos p
        LEFT JOIN proyectos_padre pp ON p.id_proyecto_padre = pp.id_proyecto_padre
        LEFT JOIN cotizaciones c     ON c.id_proyecto = p.id_proyecto
        LEFT JOIN materiales_cotizacion m ON m.id_cotizacion = c.id_cotizacion
        GROUP BY p.id_proyecto
        ORDER BY proyecto_padre, p.nombre_proyecto
    """).fetchall()


def _listar_subproyectos(conn):
    rows = _filas_subproyectos(conn)
    print(f"\n  {'ID':<5} {'Padre':<22} {'Subproyecto':<28} {'Cotiz':>5} {'Mats':>5} {'USD Total':>14}")
    print(f"  {'-'*5} {'-'*22} {'-'*28} {'-'*5} {'-'*5} {'-'*14}")
    for r in rows:
        precio = f"{r['precio_total']:,.2f}" if r['precio_total'] else '-'
        print(f"  {r['id_proyecto']:<5} {r['proyecto_padre']:<22} {str(r['nombre_proyecto']):<28}"
              f" {r['n_cot']:>5} {r['n_mat']:>5} {precio:>14}")


def _listar_cotizaciones(conn, id_proyecto=None):
    where = "WHERE c.id_proyecto = ?" if id_proyecto else ""
    params = (id_proyecto,) if id_proyecto else ()
    rows = conn.execute(f"""
        SELECT c.id_cotizacion,
               COALESCE(pp.nombre_proyecto_padre,'(sin padre)') AS proyecto_padre,
               p.nombre_proyecto AS subproyecto,
               c.version_cotizacion, c.area_m2, c.precio_total_usd,
               c.contenedores_texto, c.estado_validacion
        FROM cotizaciones c
        JOIN proyectos p ON c.id_proyecto = p.id_proyecto
        LEFT JOIN proyectos_padre pp ON p.id_proyecto_padre = pp.id_proyecto_padre
        {where}
        ORDER BY proyecto_padre, subproyecto, c.id_cotizacion
    """, params).fetchall()
    print(f"\n  {'ID':>4} {'Padre':<20} {'Subproy':<22} {'Version':<18} {'Area':>8} {'USD Total':>12} {'Estado'}")
    print(f"  {'-'*4} {'-'*20} {'-'*22} {'-'*18} {'-'*8} {'-'*12} {'-'*8}")
    for r in rows:
        area = f"{r['area_m2']:.2f}" if r['area_m2'] else '-'
        precio = f"{r['precio_total_usd']:,.2f}" if r['precio_total_usd'] else '-'
        print(f"  {r['id_cotizacion']:>4} {str(r['proyecto_padre']):<20} {str(r['subproyecto']):<22}"
              f" {str(r['version_cotizacion'] or '-'):<18} {area:>8} {precio:>12} {r['estado_validacion'] or '-'}")


def _listar_materiales(conn, id_cotizacion: int):
    rows = conn.execute("""
        SELECT id_material, categoria, item_original, item_normalizado,
               unidad, cantidad, valor_unitario_usd, total_usd, estado_lectura
        FROM materiales_cotizacion
        WHERE id_cotizacion = ?
        ORDER BY id_material
    """, (id_cotizacion,)).fetchall()
    print(f"\n  {'ID':>5} {'Item original':<38} {'Unid':<5} {'Cant':>8} {'UP USD':>10} {'Total USD':>12} {'Estado'}")
    print(f"  {'-'*5} {'-'*38} {'-'*5} {'-'*8} {'-'*10} {'-'*12} {'-'*10}")
    for r in rows:
        nombre = ' '.join(str(r['item_original'] or '').split())[:36]
        cant   = f"{r['cantidad']:.4f}"  if r['cantidad']           is not None else '-'
        up     = f"{r['valor_unitario_usd']:.4f}" if r['valor_unitario_usd'] is not None else '-'
        total  = f"{r['total_usd']:.2f}" if r['total_usd']           is not None else '-'
        print(f"  {r['id_material']:>5} {nombre:<38} {str(r['unidad'] or '-'):<5}"
              f" {cant:>8} {up:>10} {total:>12} {r['estado_lectura'] or '-'}")
    return rows


# ---------------------------------------------------------------------------
# 1) Editar subproyecto
# ---------------------------------------------------------------------------

def editar_subproyecto(conn):
    _sep("1) EDITAR SUBPROYECTO")
    _listar_subproyectos(conn)

    raw = input("\n  ID del subproyecto a editar (Enter para cancelar): ").strip()
    if not raw or not raw.isdigit():
        print("  Cancelado.")
        return

    id_p = int(raw)
    sub = conn.execute("""
        SELECT p.*, COALESCE(pp.nombre_proyecto_padre,'(sin padre)') AS nombre_padre
        FROM proyectos p
        LEFT JOIN proyectos_padre pp ON p.id_proyecto_padre = pp.id_proyecto_padre
        WHERE p.id_proyecto = ?
    """, (id_p,)).fetchone()
    if not sub:
        print(f"  No existe subproyecto con id={id_p}.")
        return

    print(f"\n  Datos actuales:")
    print(f"    proyecto_padre:  {sub['nombre_padre']}")
    print(f"    nombre_proyecto: {sub['nombre_proyecto']}")
    print(f"    ubicacion:       {sub['ubicacion'] or '(vacio)'}")
    print(f"\n  Ingresa nuevos valores (Enter = sin cambio):")

    nuevo_nombre, c1 = _pedir('nombre_proyecto', sub['nombre_proyecto'])
    nueva_ubic,   c2 = _pedir('ubicacion',       sub['ubicacion'])

    # Padre selection
    padres = dbmod.listar_proyectos_padre(conn)
    n = len(padres)
    nuevo_id_padre = sub['id_proyecto_padre']
    c3 = False
    nuevo_nombre_padre = sub['nombre_padre']

    cambiar_padre = input("  Cambiar proyecto padre? (s/n): ").strip().lower() == 's'
    if cambiar_padre and padres:
        print(f"\n  Proyectos padre disponibles:")
        for i, p in enumerate(padres, 1):
            marca = " <-- actual" if p['id_proyecto_padre'] == sub['id_proyecto_padre'] else ""
            print(f"    {i}. {p['nombre_proyecto_padre']}{marca}")
        print(f"    {n+1}. Dejar sin padre")
        while True:
            op = input(f"  Opcion (1-{n+1}): ").strip()
            if op.isdigit():
                idx = int(op)
                if 1 <= idx <= n:
                    nuevo_id_padre = padres[idx-1]['id_proyecto_padre']
                    nuevo_nombre_padre = padres[idx-1]['nombre_proyecto_padre']
                    c3 = (nuevo_id_padre != sub['id_proyecto_padre'])
                    break
                elif idx == n+1:
                    nuevo_id_padre = None
                    nuevo_nombre_padre = '(sin padre)'
                    c3 = True
                    break
            print("  Opcion invalida.")

    if not any([c1, c2, c3]):
        print("  No hay cambios.")
        return

    # Duplicate check
    if c1 and nuevo_nombre != sub['nombre_proyecto']:
        dup = conn.execute(
            "SELECT id_proyecto FROM proyectos WHERE nombre_proyecto = ? AND id_proyecto != ?",
            (nuevo_nombre, id_p)
        ).fetchone()
        if dup:
            print(f"  Ya existe un subproyecto llamado '{nuevo_nombre}'. Operacion cancelada.")
            return

    print(f"\n  Cambios a aplicar:")
    if c1: print(f"    nombre_proyecto: '{sub['nombre_proyecto']}' -> '{nuevo_nombre}'")
    if c2: print(f"    ubicacion:       '{sub['ubicacion']}' -> '{nueva_ubic}'")
    if c3: print(f"    proyecto_padre:  '{sub['nombre_padre']}' -> '{nuevo_nombre_padre}'")

    if not _confirmar():
        print("  Cancelado.")
        return

    conn.execute("""
        UPDATE proyectos
        SET nombre_proyecto = ?, ubicacion = ?, id_proyecto_padre = ?
        WHERE id_proyecto = ?
    """, (nuevo_nombre, nueva_ubic, nuevo_id_padre, id_p))
    conn.commit()
    print(f"  Subproyecto id={id_p} actualizado correctamente.")


# ---------------------------------------------------------------------------
# 2) Editar cotizacion
# ---------------------------------------------------------------------------

def editar_cotizacion(conn):
    _sep("2) EDITAR COTIZACION / RESUMEN")
    _listar_cotizaciones(conn)

    raw = input("\n  ID de la cotizacion a editar (Enter para cancelar): ").strip()
    if not raw or not raw.isdigit():
        print("  Cancelado.")
        return

    id_c = int(raw)
    cot = conn.execute("SELECT * FROM cotizaciones WHERE id_cotizacion = ?", (id_c,)).fetchone()
    if not cot:
        print(f"  No existe cotizacion con id={id_c}.")
        return

    print(f"\n  Datos actuales de id_cotizacion={id_c}:")
    campos = [
        ('version_cotizacion', 'str'), ('fecha_cotizacion', 'str'),
        ('project_size', 'str'),       ('largo', 'float'),
        ('ancho', 'float'),            ('alto_texto', 'str'),
        ('area_m2', 'float'),          ('precio_total_usd', 'float'),
        ('contenedores_texto', 'str'), ('contenedores_40hc', 'float'),
        ('contenedores_40ot', 'float'),('contenedores_40hq', 'float'),
        ('estado_validacion', 'estado'),
    ]
    for campo, _ in campos:
        print(f"    {campo}: {cot[campo]}")

    print(f"\n  Ingresa nuevos valores (Enter = sin cambio):")
    cambios = {}
    for campo, tipo in campos:
        nuevo, cambio = _pedir(campo, cot[campo], tipo)
        if cambio:
            cambios[campo] = nuevo

    # observaciones — always append, never overwrite
    obs_raw = input(f"    observaciones [{cot['observaciones'] or '(vacio)'}]: ").strip()
    if obs_raw:
        cambios['observaciones'] = _append_obs(cot['observaciones'], obs_raw)

    # Always append timestamp note
    nota_ts = f"Editado manualmente el {TS()}"
    cambios['observaciones'] = _append_obs(cambios.get('observaciones', cot['observaciones']), nota_ts)

    if len(cambios) == 1 and 'observaciones' in cambios and cambios['observaciones'] == _append_obs(cot['observaciones'], nota_ts):
        # Only change is the timestamp (no real edit)
        print("  No hay cambios de datos.")
        return

    # Show usd/m2 preview if area or price changed
    area_nueva   = cambios.get('area_m2',          cot['area_m2'])
    precio_nuevo = cambios.get('precio_total_usd',  cot['precio_total_usd'])
    if area_nueva and precio_nuevo and area_nueva > 0:
        print(f"\n  USD/m2 resultante: {precio_nuevo / area_nueva:.2f}")

    print(f"\n  Cambios a aplicar ({len(cambios)} campo(s)):")
    for campo, val in cambios.items():
        if campo != 'observaciones':
            print(f"    {campo}: '{cot[campo]}' -> '{val}'")

    if not _confirmar():
        print("  Cancelado.")
        return

    set_clause = ', '.join(f"{c} = ?" for c in cambios)
    conn.execute(
        f"UPDATE cotizaciones SET {set_clause} WHERE id_cotizacion = ?",
        list(cambios.values()) + [id_c]
    )
    conn.commit()
    print(f"  Cotizacion id={id_c} actualizada correctamente.")


# ---------------------------------------------------------------------------
# 3) Editar / Agregar material
# ---------------------------------------------------------------------------

_CAMPOS_MAT = [
    ('categoria',          'str'),
    ('item_original',      'str'),
    ('item_normalizado',   'str'),
    ('unidad',             'str'),
    ('cantidad',           'float'),
    ('valor_unitario_usd', 'float'),
    ('total_usd',          'float'),
    ('especificacion',     'str'),
    ('estado_lectura',     'str'),
]


def _agregar_material(conn, id_c: int):
    print(f"\n  Agregando nuevo material a cotizacion id={id_c}.")
    print("  Ingresa los datos (Enter = dejar vacio):")

    datos = {}
    for campo, tipo in _CAMPOS_MAT:
        valor, _ = _pedir(campo, None, tipo)
        datos[campo] = valor

    # Auto-calcular total si no fue ingresado
    cant = datos.get('cantidad')
    up   = datos.get('valor_unitario_usd')
    if cant is not None and up is not None and datos.get('total_usd') is None:
        total_calc = round(cant * up, 2)
        print(f"\n  cantidad ({cant}) x valor_unitario ({up}) = {total_calc}")
        if input("  Usar ese valor como total_usd? (s/n): ").strip().lower() == 's':
            datos['total_usd'] = total_calc

    obs_raw = input("    observaciones: ").strip()
    nota_ts = f"Agregado manualmente el {TS()}"
    datos['observaciones'] = _append_obs(obs_raw if obs_raw else None, nota_ts)

    print(f"\n  Resumen del nuevo material:")
    for campo, val in datos.items():
        if val is not None:
            print(f"    {campo}: {val}")

    if not _confirmar("Agregar material"):
        print("  Cancelado.")
        return

    columnas      = list(datos.keys())
    valores       = list(datos.values())
    placeholders  = ', '.join('?' for _ in columnas)
    cur = conn.execute(
        f"INSERT INTO materiales_cotizacion (id_cotizacion, {', '.join(columnas)}) VALUES (?, {placeholders})",
        [id_c] + valores
    )
    conn.commit()
    print(f"  Material agregado correctamente con id_material={cur.lastrowid}.")


def _editar_material_existente(conn, id_c: int):
    raw = input("\n  ID del material a editar (Enter para cancelar): ").strip()
    if not raw or not raw.isdigit():
        print("  Cancelado.")
        return
    id_m = int(raw)
    mat = conn.execute(
        "SELECT * FROM materiales_cotizacion WHERE id_material = ? AND id_cotizacion = ?",
        (id_m, id_c)
    ).fetchone()
    if not mat:
        print(f"  No existe material id={id_m} en cotizacion id={id_c}.")
        return

    print(f"\n  Material actual (id={id_m}):")
    for campo in ['categoria', 'item_original', 'item_normalizado', 'unidad',
                  'cantidad', 'valor_unitario_usd', 'total_usd',
                  'especificacion', 'estado_lectura', 'observaciones']:
        print(f"    {campo}: {mat[campo]}")

    print(f"\n  Ingresa nuevos valores (Enter = sin cambio):")
    cambios = {}
    for campo, tipo in _CAMPOS_MAT:
        nuevo, cambio = _pedir(campo, mat[campo], tipo)
        if cambio:
            cambios[campo] = nuevo

    # Recalculate total_usd?
    cant_final = cambios.get('cantidad',           mat['cantidad'])
    up_final   = cambios.get('valor_unitario_usd', mat['valor_unitario_usd'])
    if 'cantidad' in cambios or 'valor_unitario_usd' in cambios:
        if cant_final is not None and up_final is not None:
            total_calc = round(cant_final * up_final, 2)
            print(f"\n  cantidad ({cant_final}) x valor_unitario ({up_final}) = {total_calc}")
            if input("  Recalcular total_usd con ese valor? (s/n): ").strip().lower() == 's':
                cambios['total_usd'] = total_calc

    # observaciones
    obs_raw = input(f"    observaciones [{mat['observaciones'] or '(vacio)'}]: ").strip()
    nota_ts = f"Material editado manualmente el {TS()}"
    obs_base = obs_raw if obs_raw else mat['observaciones']
    cambios['observaciones'] = _append_obs(obs_base, nota_ts)

    if not cambios:
        print("  No hay cambios.")
        return

    print(f"\n  Cambios a aplicar ({len(cambios)} campo(s)):")
    for campo, val in cambios.items():
        if campo != 'observaciones':
            print(f"    {campo}: '{mat[campo]}' -> '{val}'")

    if not _confirmar():
        print("  Cancelado.")
        return

    set_clause = ', '.join(f"{c} = ?" for c in cambios)
    conn.execute(
        f"UPDATE materiales_cotizacion SET {set_clause} WHERE id_material = ?",
        list(cambios.values()) + [id_m]
    )
    conn.commit()
    print(f"  Material id={id_m} actualizado correctamente.")


def editar_material(conn):
    _sep("3) EDITAR MATERIAL")

    # Step 1: choose cotizacion
    _listar_cotizaciones(conn)
    raw = input("\n  ID de la cotizacion (Enter para cancelar): ").strip()
    if not raw or not raw.isdigit():
        print("  Cancelado.")
        return
    id_c = int(raw)
    existe = conn.execute("SELECT id_cotizacion FROM cotizaciones WHERE id_cotizacion = ?", (id_c,)).fetchone()
    if not existe:
        print(f"  No existe cotizacion id={id_c}.")
        return

    # Step 2: list materials
    rows = _listar_materiales(conn, id_c)

    # Step 3: sub-menu
    print("\n  A) Editar material existente")
    print("  N) Agregar material nuevo")
    op = input("\n  Opcion (Enter para cancelar): ").strip().upper()

    if op == 'N':
        _agregar_material(conn, id_c)
    elif op == 'A':
        if not rows:
            print("  Esta cotizacion no tiene materiales para editar.")
            return
        _editar_material_existente(conn, id_c)
    else:
        print("  Cancelado.")


# ---------------------------------------------------------------------------
# 4) Eliminar subproyecto
# ---------------------------------------------------------------------------

def eliminar_subproyecto(conn):
    _sep("4) ELIMINAR SUBPROYECTO  [ACCION DESTRUCTIVA]")
    rows = _filas_subproyectos(conn)

    print(f"\n  {'ID':<5} {'Padre':<22} {'Subproyecto':<28} {'Cotiz':>5} {'Mats':>5} {'USD Total':>14}")
    print(f"  {'-'*5} {'-'*22} {'-'*28} {'-'*5} {'-'*5} {'-'*14}")
    for r in rows:
        precio = f"{r['precio_total']:,.2f}" if r['precio_total'] else '-'
        print(f"  {r['id_proyecto']:<5} {r['proyecto_padre']:<22} {str(r['nombre_proyecto']):<28}"
              f" {r['n_cot']:>5} {r['n_mat']:>5} {precio:>14}")

    raw = input("\n  ID del subproyecto a eliminar (Enter para cancelar): ").strip()
    if not raw or not raw.isdigit():
        print("  Cancelado.")
        return

    id_p = int(raw)
    fila = next((r for r in rows if r['id_proyecto'] == id_p), None)
    if not fila:
        print(f"  No existe subproyecto con id={id_p}.")
        return

    nombre_sub  = fila['nombre_proyecto']
    nombre_padre = fila['proyecto_padre']
    n_cot       = fila['n_cot']
    n_mat       = fila['n_mat']
    precio_total = fila['precio_total']

    print(f"\n  Se eliminara PERMANENTEMENTE:")
    print(f"    Subproyecto:            {nombre_sub}")
    print(f"    Proyecto padre:         {nombre_padre}")
    print(f"    Cotizaciones:           {n_cot}")
    print(f"    Materiales:             {n_mat}")
    print(f"    Precio total acumulado: USD {precio_total:,.2f}")
    print(f"\n  Esta accion NO se puede deshacer.")
    print(f"  Los PDFs y Excel de validacion NO se eliminan.")

    clave = f"ELIMINAR {nombre_sub}"
    confirmacion = input(f"\n  Para confirmar, escriba exactamente '{clave}': ").strip()
    if confirmacion != clave:
        print("  Texto no coincide. Operacion cancelada.")
        return

    try:
        conn.execute("""
            DELETE FROM materiales_cotizacion
            WHERE id_cotizacion IN (SELECT id_cotizacion FROM cotizaciones WHERE id_proyecto = ?)
        """, (id_p,))
        conn.execute("DELETE FROM cotizaciones WHERE id_proyecto = ?", (id_p,))
        conn.execute("DELETE FROM proyectos WHERE id_proyecto = ?", (id_p,))
        conn.commit()
        print(f"\n  Eliminado correctamente:")
        print(f"    Materiales eliminados:   {n_mat}")
        print(f"    Cotizaciones eliminadas: {n_cot}")
        print(f"    Subproyecto eliminado:   {nombre_sub}")
    except Exception as exc:
        conn.rollback()
        print(f"\n  Error durante la eliminacion: {exc}")
        print("  Se hizo rollback. No se elimino nada.")


# ---------------------------------------------------------------------------
# 5) Ver resumen
# ---------------------------------------------------------------------------

def ver_resumen(conn):
    _sep("5) RESUMEN ACTUAL")

    # Proyectos padre
    padres = conn.execute("""
        SELECT pp.id_proyecto_padre, pp.nombre_proyecto_padre,
               COUNT(p.id_proyecto) AS n_sub
        FROM proyectos_padre pp
        LEFT JOIN proyectos p ON p.id_proyecto_padre = pp.id_proyecto_padre
        GROUP BY pp.id_proyecto_padre
        ORDER BY pp.nombre_proyecto_padre
    """).fetchall()
    print(f"\n  PROYECTOS PADRE ({len(padres)}):")
    print(f"  {'ID':<5} {'Nombre':<30} {'Subproy':>7}")
    print(f"  {'-'*5} {'-'*30} {'-'*7}")
    for r in padres:
        print(f"  {r['id_proyecto_padre']:<5} {str(r['nombre_proyecto_padre']):<30} {r['n_sub']:>7}")

    # Subproyectos
    subs = _filas_subproyectos(conn)
    print(f"\n  SUBPROYECTOS ({len(subs)}):")
    print(f"  {'ID':<5} {'Padre':<22} {'Subproyecto':<28} {'Cotiz':>5} {'Mats':>5}")
    print(f"  {'-'*5} {'-'*22} {'-'*28} {'-'*5} {'-'*5}")
    for r in subs:
        print(f"  {r['id_proyecto']:<5} {r['proyecto_padre']:<22} {str(r['nombre_proyecto']):<28}"
              f" {r['n_cot']:>5} {r['n_mat']:>5}")

    # Cotizaciones
    cots = conn.execute("""
        SELECT c.id_cotizacion,
               COALESCE(pp.nombre_proyecto_padre,'(sin padre)') AS proyecto_padre,
               p.nombre_proyecto AS subproyecto,
               c.version_cotizacion, c.area_m2, c.precio_total_usd, c.estado_validacion
        FROM cotizaciones c
        JOIN proyectos p ON c.id_proyecto = p.id_proyecto
        LEFT JOIN proyectos_padre pp ON p.id_proyecto_padre = pp.id_proyecto_padre
        ORDER BY proyecto_padre, subproyecto, c.id_cotizacion
    """).fetchall()
    print(f"\n  COTIZACIONES ({len(cots)}):")
    print(f"  {'ID':>4} {'Padre':<20} {'Subproy':<22} {'Version':<18} {'Area':>8} {'USD Total':>14} {'USD/m2':>10} {'Estado'}")
    print(f"  {'-'*4} {'-'*20} {'-'*22} {'-'*18} {'-'*8} {'-'*14} {'-'*10} {'-'*8}")
    for r in cots:
        area   = r['area_m2']
        precio = r['precio_total_usd']
        usd_m2 = f"{precio/area:.2f}" if area and area > 0 and precio else '-'
        area_s = f"{area:.2f}" if area else '-'
        prec_s = f"{precio:,.2f}" if precio else '-'
        print(f"  {r['id_cotizacion']:>4} {str(r['proyecto_padre']):<20} {str(r['subproyecto']):<22}"
              f" {str(r['version_cotizacion'] or '-'):<18} {area_s:>8} {prec_s:>14} {usd_m2:>10}"
              f" {r['estado_validacion'] or '-'}")


# ---------------------------------------------------------------------------
# Main menu
# ---------------------------------------------------------------------------

def main():
    if not DB_PATH.exists():
        print(f"No se encontro la base de datos en: {DB_PATH}")
        return

    conn = _conn()
    dbmod.crear_tabla_proyectos_padre(conn)
    dbmod.migrar_tabla_proyectos_si_falta_columna_padre(conn)

    OPCIONES = {
        '1': ('Editar subproyecto',        editar_subproyecto),
        '2': ('Editar cotizacion / resumen', editar_cotizacion),
        '3': ('Editar material',            editar_material),
        '4': ('Eliminar subproyecto',       eliminar_subproyecto),
        '5': ('Ver resumen',               ver_resumen),
        '6': ('Salir',                     None),
    }

    ver_resumen(conn)

    while True:
        print(f"\n{SEP}")
        print("  MANTENCION DE DATOS - ETAPA 1")
        print(SEP)
        for k, (desc, _) in OPCIONES.items():
            print(f"  {k}) {desc}")

        opcion = input("\n  Opcion: ").strip()
        if opcion not in OPCIONES:
            print("  Opcion invalida.")
            continue

        desc, accion = OPCIONES[opcion]
        if opcion == '6':
            print("  Saliendo.")
            break

        try:
            accion(conn)
        except Exception as exc:
            print(f"\n  Error inesperado: {exc}")
            try:
                conn.rollback()
            except Exception:
                pass

    conn.close()


if __name__ == '__main__':
    main()
