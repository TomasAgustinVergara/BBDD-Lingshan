import sqlite3
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))
import db as dbmod

DB_PATH = Path(__file__).parent.parent / 'cotizaciones_lingshan.db'

SEP = '=' * 60


def main():
    if not DB_PATH.exists():
        print(f"No se encontro la base de datos en: {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    dbmod.crear_tabla_proyectos_padre(conn)
    dbmod.migrar_tabla_proyectos_si_falta_columna_padre(conn)

    # Subprojects without a padre
    sin_padre = conn.execute(
        "SELECT id_proyecto, nombre_proyecto FROM proyectos "
        "WHERE id_proyecto_padre IS NULL ORDER BY nombre_proyecto"
    ).fetchall()

    if not sin_padre:
        print("\nTodos los subproyectos ya tienen proyecto padre asignado.")
        conn.close()
        return

    print(f"\n{SEP}")
    print("  ASIGNAR PROYECTO PADRE A SUBPROYECTOS EXISTENTES")
    print(SEP)
    print(f"\n  Subproyectos sin proyecto padre ({len(sin_padre)}):")
    for r in sin_padre:
        print(f"    [{r['id_proyecto']}] {r['nombre_proyecto']}")

    for subproyecto in sin_padre:
        print(f"\n{'-' * 60}")
        print(f"  Subproyecto: [{subproyecto['id_proyecto']}] {subproyecto['nombre_proyecto']}")

        padres = dbmod.listar_proyectos_padre(conn)
        n = len(padres)

        print(f"\n  Proyectos padre existentes:")
        if padres:
            for i, p in enumerate(padres, 1):
                cliente_txt = f"  (cliente: {p['cliente']})" if p['cliente'] else ""
                print(f"    {i}. {p['nombre_proyecto_padre']}{cliente_txt}")
        else:
            print("    (ninguno aun)")
        print(f"    {n + 1}. Crear nuevo proyecto padre")
        print(f"    {n + 2}. Omitir este subproyecto por ahora")

        while True:
            opcion = input(f"\n  Opcion (1-{n + 2}): ").strip()
            if not opcion.isdigit():
                print("  Ingresa un numero valido.")
                continue
            idx = int(opcion)
            if 1 <= idx <= n:
                id_padre = padres[idx - 1]['id_proyecto_padre']
                nombre_padre = padres[idx - 1]['nombre_proyecto_padre']
                break
            elif idx == n + 1:
                while True:
                    nombre = input("  Nombre del nuevo proyecto padre: ").strip()
                    if nombre:
                        break
                    print("  El nombre no puede estar vacio.")
                cliente = input("  Cliente (opcional, Enter para omitir): ").strip() or None
                ubicacion = input("  Ubicacion (opcional, Enter para omitir): ").strip() or None
                id_padre = dbmod.obtener_o_crear_proyecto_padre(conn, nombre, cliente, ubicacion)
                nombre_padre = nombre
                break
            elif idx == n + 2:
                print(f"  Omitido.")
                id_padre = None
                nombre_padre = None
                break
            else:
                print(f"  Opcion invalida. Ingresa un numero entre 1 y {n + 2}.")

        if id_padre is not None:
            conn.execute(
                "UPDATE proyectos SET id_proyecto_padre = ? WHERE id_proyecto = ?",
                (id_padre, subproyecto['id_proyecto'])
            )
            conn.commit()
            print(f"  Asignado: {subproyecto['nombre_proyecto']} -> {nombre_padre}")

    # Final summary
    print(f"\n{SEP}")
    print("  RESUMEN FINAL")
    print(SEP)
    rows = conn.execute("""
        SELECT p.nombre_proyecto, pp.nombre_proyecto_padre
        FROM proyectos p
        LEFT JOIN proyectos_padre pp ON p.id_proyecto_padre = pp.id_proyecto_padre
        ORDER BY pp.nombre_proyecto_padre, p.nombre_proyecto
    """).fetchall()
    print(f"\n  {'Subproyecto':<25} {'Proyecto padre'}")
    print(f"  {'-'*25} {'-'*25}")
    for r in rows:
        padre = r['nombre_proyecto_padre'] or '(sin padre)'
        print(f"  {str(r['nombre_proyecto']):<25} {padre}")

    conn.close()


if __name__ == '__main__':
    main()
