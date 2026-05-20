import sqlite3
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
from normalizador_items import normalizar_item

DB_PATH = Path(__file__).parent.parent / 'cotizaciones_lingshan.db'


def main():
    if not DB_PATH.exists():
        print(f"No se encontro la base de datos en: {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    materiales = conn.execute(
        "SELECT id_material, item_original, item_normalizado FROM materiales_cotizacion"
    ).fetchall()

    total = len(materiales)
    pendientes_antes = sum(1 for m in materiales if m['item_normalizado'] == 'PENDIENTE_NORMALIZAR')

    print(f"Total materiales:              {total}")
    print(f"PENDIENTE_NORMALIZAR antes:    {pendientes_antes}")

    actualizados = 0
    for m in materiales:
        nuevo = normalizar_item(m['item_original'])
        if nuevo != m['item_normalizado']:
            conn.execute(
                "UPDATE materiales_cotizacion SET item_normalizado = ? WHERE id_material = ?",
                (nuevo, m['id_material'])
            )
            actualizados += 1

    conn.commit()

    pendientes_despues_rows = conn.execute(
        "SELECT item_original FROM materiales_cotizacion WHERE item_normalizado = 'PENDIENTE_NORMALIZAR'"
    ).fetchall()
    pendientes_despues = len(pendientes_despues_rows)

    print(f"Items actualizados:            {actualizados}")
    print(f"PENDIENTE_NORMALIZAR despues:  {pendientes_despues}")

    if pendientes_despues_rows:
        print("\nItems que siguen pendientes:")
        vistos = set()
        for r in pendientes_despues_rows:
            item = r['item_original']
            if item not in vistos:
                print(f"  - {item}")
                vistos.add(item)
    else:
        print("\nTodos los items fueron normalizados correctamente.")

    conn.close()


if __name__ == '__main__':
    main()
