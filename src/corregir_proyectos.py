import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import db as dbmod

DB_PATH = Path(__file__).parent.parent / 'cotizaciones_lingshan.db'

SEP = '=' * 65
SEP2 = '-' * 65


# ---------------------------------------------------------------------------
# Read helpers
# ---------------------------------------------------------------------------

def _padres(conn) -> list:
    return conn.execute(
        "SELECT id_proyecto_padre, nombre_proyecto_padre, cliente, ubicacion "
        "FROM proyectos_padre ORDER BY nombre_proyecto_padre"
    ).fetchall()


def _subproyectos(conn) -> list:
    return conn.execute("""
        SELECT p.id_proyecto, p.nombre_proyecto, p.ubicacion,
               p.id_proyecto_padre,
               pp.nombre_proyecto_padre
        FROM proyectos p
        LEFT JOIN proyectos_padre pp ON p.id_proyecto_padre = pp.id_proyecto_padre
        ORDER BY pp.nombre_proyecto_padre, p.nombre_proyecto
    """).fetchall()


def _cotizaciones_por_subproyecto(conn, id_proyecto: int) -> int:
    return conn.execute(
        "SELECT COUNT(*) FROM cotizaciones WHERE id_proyecto = ?", (id_proyecto,)
    ).fetchone()[0]


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

def _mostrar_padres(conn):
    rows = _padres(conn)
    print(f"\n  {'ID':<6} {'Nombre padre':<30} {'Cliente':<20} {'Ubicacion'}")
    print(f"  {'-'*6} {'-'*30} {'-'*20} {'-'*20}")
    if not rows:
        print("  (sin registros)")
    for r in rows:
        print(f"  {r['id_proyecto_padre']:<6} "
              f"{str(r['nombre_proyecto_padre']):<30} "
              f"{r['cliente'] or '-':<20} "
              f"{r['ubicacion'] or '-'}")


def _mostrar_subproyectos(conn):
    rows = _subproyectos(conn)
    print(f"\n  {'ID':<6} {'Proyecto padre':<25} {'Subproyecto':<30} {'Cotiz.'}")
    print(f"  {'-'*6} {'-'*25} {'-'*30} {'-'*6}")
    if not rows:
        print("  (sin registros)")
    for r in rows:
        padre = r['nombre_proyecto_padre'] or '(sin padre)'
        n_cot = _cotizaciones_por_subproyecto(conn, r['id_proyecto'])
        print(f"  {r['id_proyecto']:<6} {padre:<25} {str(r['nombre_proyecto']):<30} {n_cot}")


def _mostrar_resumen(conn):
    print(f"\n{SEP}")
    print("  RESUMEN ACTUAL")
    print(SEP)

    padres = _padres(conn)
    subs = _subproyectos(conn)

    # Group subs by padre
    por_padre: dict = {}
    sin_padre = []
    for s in subs:
        pid = s['id_proyecto_padre']
        if pid is None:
            sin_padre.append(s)
        else:
            por_padre.setdefault(pid, []).append(s)

    for p in padres:
        pid = p['id_proyecto_padre']
        cliente = f" ({p['cliente']})" if p['cliente'] else ""
        print(f"\n  [{pid}] {p['nombre_proyecto_padre']}{cliente}")
        for s in por_padre.get(pid, []):
            n_cot = _cotizaciones_por_subproyecto(conn, s['id_proyecto'])
            print(f"       -> [{s['id_proyecto']}] {s['nombre_proyecto']}  ({n_cot} cotiz.)")

    if sin_padre:
        print(f"\n  (sin padre)")
        for s in sin_padre:
            n_cot = _cotizaciones_por_subproyecto(conn, s['id_proyecto'])
            print(f"       -> [{s['id_proyecto']}] {s['nombre_proyecto']}  ({n_cot} cotiz.)")


def _confirmar(prompt: str) -> bool:
    resp = input(f"\n  {prompt} (s/n): ").strip().lower()
    return resp == 's'


# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------

def renombrar_padre(conn):
    print(f"\n{SEP2}")
    print("  A) RENOMBRAR PROYECTO PADRE")
    print(SEP2)
    _mostrar_padres(conn)

    raw = input("\n  ID del proyecto padre a renombrar: ").strip()
    if not raw.isdigit():
        print("  ID invalido.")
        return

    id_p = int(raw)
    padre = conn.execute(
        "SELECT nombre_proyecto_padre FROM proyectos_padre WHERE id_proyecto_padre = ?", (id_p,)
    ).fetchone()
    if not padre:
        print(f"  No existe proyecto padre con id={id_p}.")
        return

    nombre_actual = padre['nombre_proyecto_padre']
    nuevo = input(f"  Nuevo nombre (actual: '{nombre_actual}'): ").strip()
    if not nuevo:
        print("  Nombre vacio. Operacion cancelada.")
        return
    if nuevo == nombre_actual:
        print("  El nombre es identico. Sin cambios.")
        return

    # Check for duplicate
    existe = conn.execute(
        "SELECT id_proyecto_padre FROM proyectos_padre WHERE nombre_proyecto_padre = ?", (nuevo,)
    ).fetchone()
    if existe:
        print(f"  Ya existe un proyecto padre llamado '{nuevo}'. Operacion cancelada.")
        return

    print(f"\n  Cambio propuesto:")
    print(f"    '{nombre_actual}'  ->  '{nuevo}'")
    print(f"    id_proyecto_padre se mantiene: {id_p}")
    if not _confirmar("Confirmar cambio?"):
        print("  Cancelado.")
        return

    conn.execute(
        "UPDATE proyectos_padre SET nombre_proyecto_padre = ? WHERE id_proyecto_padre = ?",
        (nuevo, id_p)
    )
    conn.commit()
    print(f"  Proyecto padre renombrado correctamente.")


def renombrar_subproyecto(conn):
    print(f"\n{SEP2}")
    print("  B) RENOMBRAR SUBPROYECTO")
    print(SEP2)
    _mostrar_subproyectos(conn)

    raw = input("\n  ID del subproyecto a renombrar: ").strip()
    if not raw.isdigit():
        print("  ID invalido.")
        return

    id_s = int(raw)
    sub = conn.execute(
        "SELECT nombre_proyecto, id_proyecto_padre FROM proyectos WHERE id_proyecto = ?", (id_s,)
    ).fetchone()
    if not sub:
        print(f"  No existe subproyecto con id={id_s}.")
        return

    nombre_actual = sub['nombre_proyecto']
    id_padre_actual = sub['id_proyecto_padre']

    nuevo = input(f"  Nuevo nombre (actual: '{nombre_actual}'): ").strip()
    if not nuevo:
        print("  Nombre vacio. Operacion cancelada.")
        return
    if nuevo == nombre_actual:
        print("  El nombre es identico. Sin cambios.")
        return

    # Check global uniqueness (UNIQUE constraint on nombre_proyecto)
    existe = conn.execute(
        "SELECT id_proyecto FROM proyectos WHERE nombre_proyecto = ?", (nuevo,)
    ).fetchone()
    if existe:
        print(f"  Ya existe un subproyecto llamado '{nuevo}'. Operacion cancelada.")
        return

    # Show padre context
    padre_nombre = "(sin padre)"
    if id_padre_actual:
        p = conn.execute(
            "SELECT nombre_proyecto_padre FROM proyectos_padre WHERE id_proyecto_padre = ?",
            (id_padre_actual,)
        ).fetchone()
        if p:
            padre_nombre = p['nombre_proyecto_padre']

    n_cot = _cotizaciones_por_subproyecto(conn, id_s)
    print(f"\n  Cambio propuesto:")
    print(f"    Subproyecto:     '{nombre_actual}'  ->  '{nuevo}'")
    print(f"    id_proyecto se mantiene: {id_s}")
    print(f"    Proyecto padre:  {padre_nombre}")
    print(f"    Cotizaciones afectadas (sin cambio): {n_cot}")
    if not _confirmar("Confirmar cambio?"):
        print("  Cancelado.")
        return

    conn.execute(
        "UPDATE proyectos SET nombre_proyecto = ? WHERE id_proyecto = ?",
        (nuevo, id_s)
    )
    conn.commit()
    print(f"  Subproyecto renombrado correctamente.")


def cambiar_padre_subproyecto(conn):
    print(f"\n{SEP2}")
    print("  C) CAMBIAR SUBPROYECTO DE PROYECTO PADRE")
    print(SEP2)
    _mostrar_subproyectos(conn)

    raw = input("\n  ID del subproyecto a mover: ").strip()
    if not raw.isdigit():
        print("  ID invalido.")
        return

    id_s = int(raw)
    sub = conn.execute(
        "SELECT nombre_proyecto, id_proyecto_padre FROM proyectos WHERE id_proyecto = ?", (id_s,)
    ).fetchone()
    if not sub:
        print(f"  No existe subproyecto con id={id_s}.")
        return

    nombre_sub = sub['nombre_proyecto']
    id_padre_actual = sub['id_proyecto_padre']

    padre_actual_nombre = "(sin padre)"
    if id_padre_actual:
        p = conn.execute(
            "SELECT nombre_proyecto_padre FROM proyectos_padre WHERE id_proyecto_padre = ?",
            (id_padre_actual,)
        ).fetchone()
        if p:
            padre_actual_nombre = p['nombre_proyecto_padre']

    print(f"\n  Subproyecto seleccionado: [{id_s}] {nombre_sub}")
    print(f"  Proyecto padre actual:    {padre_actual_nombre}")

    padres = _padres(conn)
    n = len(padres)

    print(f"\n  Nuevo proyecto padre:")
    for i, p in enumerate(padres, 1):
        marca = " <-- actual" if p['id_proyecto_padre'] == id_padre_actual else ""
        print(f"    {i}. {p['nombre_proyecto_padre']}{marca}")
    print(f"    {n + 1}. Dejar sin proyecto padre")

    while True:
        opcion = input(f"\n  Opcion (1-{n + 1}): ").strip()
        if opcion.isdigit():
            idx = int(opcion)
            if 1 <= idx <= n:
                nuevo_padre = padres[idx - 1]
                nuevo_id_padre = nuevo_padre['id_proyecto_padre']
                nuevo_nombre_padre = nuevo_padre['nombre_proyecto_padre']
                break
            elif idx == n + 1:
                nuevo_id_padre = None
                nuevo_nombre_padre = "(sin padre)"
                break
        print(f"  Opcion invalida.")

    if nuevo_id_padre == id_padre_actual:
        print("  El padre es el mismo. Sin cambios.")
        return

    n_cot = _cotizaciones_por_subproyecto(conn, id_s)
    print(f"\n  Cambio propuesto:")
    print(f"    Subproyecto:  [{id_s}] {nombre_sub}")
    print(f"    Padre actual: {padre_actual_nombre}")
    print(f"    Nuevo padre:  {nuevo_nombre_padre}")
    print(f"    Cotizaciones (sin modificar): {n_cot}")
    if not _confirmar("Confirmar cambio?"):
        print("  Cancelado.")
        return

    conn.execute(
        "UPDATE proyectos SET id_proyecto_padre = ? WHERE id_proyecto = ?",
        (nuevo_id_padre, id_s)
    )
    conn.commit()
    print(f"  Padre actualizado correctamente.")


def crear_proyecto_padre(conn):
    print(f"\n{SEP2}")
    print("  D) CREAR NUEVO PROYECTO PADRE")
    print(SEP2)

    while True:
        nombre = input("  Nombre del nuevo proyecto padre: ").strip()
        if nombre:
            break
        print("  El nombre no puede estar vacio.")

    existe = conn.execute(
        "SELECT id_proyecto_padre FROM proyectos_padre WHERE nombre_proyecto_padre = ?", (nombre,)
    ).fetchone()
    if existe:
        print(f"  Ya existe un proyecto padre llamado '{nombre}'. Operacion cancelada.")
        return

    cliente = input("  Cliente (opcional, Enter para omitir): ").strip() or None
    ubicacion = input("  Ubicacion (opcional, Enter para omitir): ").strip() or None

    print(f"\n  Nuevo proyecto padre a crear:")
    print(f"    Nombre:    {nombre}")
    print(f"    Cliente:   {cliente or '-'}")
    print(f"    Ubicacion: {ubicacion or '-'}")
    if not _confirmar("Confirmar creacion?"):
        print("  Cancelado.")
        return

    id_nuevo = dbmod.obtener_o_crear_proyecto_padre(conn, nombre, cliente, ubicacion)
    print(f"  Proyecto padre creado (id={id_nuevo}).")


# ---------------------------------------------------------------------------
# Main menu
# ---------------------------------------------------------------------------

def main():
    if not DB_PATH.exists():
        print(f"No se encontro la base de datos en: {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    dbmod.crear_tabla_proyectos_padre(conn)
    dbmod.migrar_tabla_proyectos_si_falta_columna_padre(conn)

    OPCIONES = {
        'A': ('Renombrar proyecto padre',         renombrar_padre),
        'B': ('Renombrar subproyecto',            renombrar_subproyecto),
        'C': ('Cambiar subproyecto de padre',     cambiar_padre_subproyecto),
        'D': ('Crear nuevo proyecto padre',       crear_proyecto_padre),
        'E': ('Ver resumen',                      lambda c: _mostrar_resumen(c)),
        'F': ('Salir',                            None),
    }

    _mostrar_resumen(conn)

    while True:
        print(f"\n{SEP}")
        print("  MENU DE CORRECCIONES")
        print(SEP)
        for clave, (desc, _) in OPCIONES.items():
            print(f"  {clave}) {desc}")

        opcion = input("\n  Opcion: ").strip().upper()

        if opcion not in OPCIONES:
            print("  Opcion invalida.")
            continue

        desc, accion = OPCIONES[opcion]

        if opcion == 'F':
            print("  Saliendo.")
            break

        accion(conn)
        _mostrar_resumen(conn)

    conn.close()


if __name__ == '__main__':
    main()
