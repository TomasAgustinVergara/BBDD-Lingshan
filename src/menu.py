# -*- coding: utf-8 -*-
import sys
import subprocess
from pathlib import Path

SRC_DIR = Path(__file__).parent

sys.path.insert(0, str(SRC_DIR))

from main import procesar_pdfs

SEP = '=' * 42


def _ejecutar_script(nombre: str):
    """Run a sibling script in src/ using the same Python interpreter."""
    ruta = SRC_DIR / nombre
    if not ruta.exists():
        print(f"\n  Script '{nombre}' no encontrado en {SRC_DIR}")
        return
    try:
        subprocess.run([sys.executable, str(ruta)], check=False)
    except Exception as exc:
        print(f"\n  Error al ejecutar {nombre}: {exc}")


def _pausa():
    input("\n  Presiona Enter para volver al menu...")


# ---------------------------------------------------------------------------
# Submenus
# ---------------------------------------------------------------------------

def submenu_correcciones():
    while True:
        print(f"\n{SEP}")
        print("  MENU DE CORRECCIONES")
        print(SEP)
        print("  1) Corregir proyectos padre / subproyectos")
        print("  2) Asignar proyecto padre a pendientes")
        print("  3) Investigar pendientes")
        print("  4) Renormalizar items")
        print("  5) Volver al menu principal")

        opcion = input("\n  Opcion: ").strip()

        if opcion == '1':
            _ejecutar_script('corregir_proyectos.py')
        elif opcion == '2':
            _ejecutar_script('asignar_proyecto_padre.py')
        elif opcion == '3':
            _ejecutar_script('investigar_pendientes.py')
            _pausa()
        elif opcion == '4':
            _ejecutar_script('renormalizar_items.py')
            _pausa()
        elif opcion == '5':
            break
        else:
            print("  Opcion invalida.")


# ---------------------------------------------------------------------------
# Main menu
# ---------------------------------------------------------------------------

def main():
    while True:
        print(f"\n{SEP}")
        print("  COTIZADOR LINGSHAN - ETAPA 1")
        print(SEP)
        print("  1) Agregar PDFs")
        print("  2) Menu de correcciones")
        print("  3) Revisar base de datos")
        print("  4) Investigar pendientes")
        print("  5) Renormalizar items")
        print("  6) Resumen items por m2")
        print("  7) Mantencion de datos")
        print("  8) Salir")

        opcion = input("\n  Opcion: ").strip()

        if opcion == '1':
            try:
                procesar_pdfs()
            except Exception as exc:
                print(f"\n  Error al procesar PDFs: {exc}")
            _pausa()

        elif opcion == '2':
            submenu_correcciones()

        elif opcion == '3':
            _ejecutar_script('revisar_db.py')
            _pausa()

        elif opcion == '4':
            _ejecutar_script('investigar_pendientes.py')
            _pausa()

        elif opcion == '5':
            _ejecutar_script('renormalizar_items.py')
            _pausa()

        elif opcion == '6':
            _ejecutar_script('resumen_items_m2.py')
            _pausa()

        elif opcion == '7':
            _ejecutar_script('mantencion_datos.py')

        elif opcion == '8':
            print("\n  Hasta luego.")
            break

        else:
            print("  Opcion invalida.")


if __name__ == '__main__':
    main()
