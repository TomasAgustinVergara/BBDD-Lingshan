import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import db as dbmod

DB_PATH = Path(__file__).parent.parent / 'cotizaciones_lingshan.db'


def sep(titulo: str):
    print(f"\n{'=' * 65}")
    print(f"  {titulo}")
    print('=' * 65)


def main():
    if not DB_PATH.exists():
        print(f"No se encontro la base de datos en: {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    # Ensure schema is up to date before querying
    dbmod.crear_tabla_proyectos_padre(conn)
    dbmod.migrar_tabla_proyectos_si_falta_columna_padre(conn)

    # 1. Proyectos padre
    sep("1. PROYECTOS PADRE")
    rows = conn.execute(
        "SELECT id_proyecto_padre, nombre_proyecto_padre, cliente, ubicacion "
        "FROM proyectos_padre ORDER BY nombre_proyecto_padre"
    ).fetchall()
    if not rows:
        print("  (sin registros)")
    else:
        print(f"  {'ID':<5} {'Nombre':<25} {'Cliente':<20} {'Ubicacion'}")
        print(f"  {'-'*5} {'-'*25} {'-'*20} {'-'*20}")
        for r in rows:
            print(f"  {r['id_proyecto_padre']:<5} "
                  f"{str(r['nombre_proyecto_padre']):<25} "
                  f"{r['cliente'] or '-':<20} "
                  f"{r['ubicacion'] or '-'}")

    # 2. Subproyectos
    sep("2. SUBPROYECTOS")
    rows = conn.execute("""
        SELECT p.id_proyecto, pp.nombre_proyecto_padre, p.nombre_proyecto, p.ubicacion
        FROM proyectos p
        LEFT JOIN proyectos_padre pp ON p.id_proyecto_padre = pp.id_proyecto_padre
        ORDER BY pp.nombre_proyecto_padre, p.nombre_proyecto
    """).fetchall()
    if not rows:
        print("  (sin registros)")
    else:
        print(f"  {'ID':<5} {'Proyecto Padre':<20} {'Subproyecto':<25} {'Ubicacion'}")
        print(f"  {'-'*5} {'-'*20} {'-'*25} {'-'*20}")
        for r in rows:
            padre = r['nombre_proyecto_padre'] or '(sin padre)'
            print(f"  {r['id_proyecto']:<5} {padre:<20} {str(r['nombre_proyecto']):<25} {r['ubicacion'] or '-'}")

    # 3. Cotizaciones
    sep("3. COTIZACIONES")
    rows = conn.execute("""
        SELECT c.id_cotizacion,
               pp.nombre_proyecto_padre,
               p.nombre_proyecto,
               c.version_cotizacion,
               c.precio_total_usd,
               c.area_m2,
               c.contenedores_texto,
               c.estado_validacion
        FROM cotizaciones c
        JOIN proyectos p ON c.id_proyecto = p.id_proyecto
        LEFT JOIN proyectos_padre pp ON p.id_proyecto_padre = pp.id_proyecto_padre
        ORDER BY pp.nombre_proyecto_padre, p.nombre_proyecto, c.id_cotizacion
    """).fetchall()
    if not rows:
        print("  (sin registros)")
    else:
        for r in rows:
            padre = r['nombre_proyecto_padre'] or '(sin padre)'
            print(f"  [{r['id_cotizacion']}] {padre} / {r['nombre_proyecto']}")
            print(f"       version:     {r['version_cotizacion']}")
            print(f"       precio USD:  {r['precio_total_usd']}")
            print(f"       area m2:     {r['area_m2']}")
            print(f"       contenedor:  {r['contenedores_texto']}")
            print(f"       estado:      {r['estado_validacion']}")
            print()

    # 4. Materiales por cotizacion
    sep("4. MATERIALES POR COTIZACION")
    rows = conn.execute("""
        SELECT pp.nombre_proyecto_padre,
               p.nombre_proyecto,
               c.version_cotizacion,
               c.id_cotizacion,
               COUNT(m.id_material) AS cantidad_items
        FROM cotizaciones c
        JOIN proyectos p ON c.id_proyecto = p.id_proyecto
        LEFT JOIN proyectos_padre pp ON p.id_proyecto_padre = pp.id_proyecto_padre
        LEFT JOIN materiales_cotizacion m ON m.id_cotizacion = c.id_cotizacion
        GROUP BY c.id_cotizacion
        ORDER BY pp.nombre_proyecto_padre, p.nombre_proyecto, c.id_cotizacion
    """).fetchall()
    if not rows:
        print("  (sin registros)")
    else:
        print(f"  {'ID':<6} {'Padre':<20} {'Subproyecto':<20} {'Version':<18} {'Items'}")
        print(f"  {'-'*6} {'-'*20} {'-'*20} {'-'*18} {'-'*5}")
        for r in rows:
            padre = str(r['nombre_proyecto_padre'] or '(sin padre)')
            print(f"  {r['id_cotizacion']:<6} {padre:<20} "
                  f"{str(r['nombre_proyecto']):<20} "
                  f"{str(r['version_cotizacion']):<18} "
                  f"{r['cantidad_items']}")

    conn.close()


if __name__ == '__main__':
    main()
