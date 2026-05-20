import sqlite3
from datetime import datetime


def obtener_conexion(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def crear_tablas(conn: sqlite3.Connection):
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS proyectos_padre (
            id_proyecto_padre     INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_proyecto_padre TEXT UNIQUE NOT NULL,
            cliente               TEXT,
            ubicacion             TEXT,
            fecha_creacion        TEXT,
            observaciones         TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS proyectos (
            id_proyecto     INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_proyecto TEXT UNIQUE NOT NULL,
            ubicacion       TEXT,
            fecha_creacion  TEXT
        )
    """)

    # Safe migration: add id_proyecto_padre column if not yet present
    cols = [r[1] for r in cur.execute("PRAGMA table_info(proyectos)")]
    if 'id_proyecto_padre' not in cols:
        cur.execute("ALTER TABLE proyectos ADD COLUMN id_proyecto_padre INTEGER")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS cotizaciones (
            id_cotizacion      INTEGER PRIMARY KEY AUTOINCREMENT,
            id_proyecto        INTEGER NOT NULL,
            proveedor          TEXT,
            archivo_pdf        TEXT,
            nombre_archivo     TEXT,
            fecha_carga        TEXT,
            fecha_cotizacion   TEXT,
            version_cotizacion TEXT,
            project_size       TEXT,
            largo              REAL,
            ancho              REAL,
            alto_texto         TEXT,
            area_m2            REAL,
            precio_total_usd   REAL,
            contenedores_texto TEXT,
            contenedores_40hc  REAL,
            contenedores_40ot  REAL,
            contenedores_40hq  REAL,
            estado_validacion  TEXT,
            observaciones      TEXT,
            FOREIGN KEY (id_proyecto) REFERENCES proyectos(id_proyecto)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS materiales_cotizacion (
            id_material        INTEGER PRIMARY KEY AUTOINCREMENT,
            id_cotizacion      INTEGER NOT NULL,
            categoria          TEXT,
            item_original      TEXT,
            item_normalizado   TEXT,
            unidad             TEXT,
            cantidad           REAL,
            valor_unitario_usd REAL,
            total_usd          REAL,
            especificacion     TEXT,
            estado_lectura     TEXT,
            observaciones      TEXT,
            FOREIGN KEY (id_cotizacion) REFERENCES cotizaciones(id_cotizacion)
        )
    """)

    conn.commit()


def insertar_proyecto(conn: sqlite3.Connection, nombre_proyecto: str) -> int:
    cur = conn.cursor()
    cur.execute("SELECT id_proyecto FROM proyectos WHERE nombre_proyecto = ?", (nombre_proyecto,))
    row = cur.fetchone()
    if row:
        return row[0]

    cur.execute(
        "INSERT INTO proyectos (nombre_proyecto, fecha_creacion) VALUES (?, ?)",
        (nombre_proyecto, datetime.now().isoformat())
    )
    conn.commit()
    return cur.lastrowid


def insertar_cotizacion(conn: sqlite3.Connection, id_proyecto: int, resultado: dict, validacion: dict) -> int:
    dg = resultado['datos_generales']
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO cotizaciones (
            id_proyecto, proveedor, archivo_pdf, nombre_archivo, fecha_carga,
            version_cotizacion, project_size, largo, ancho, alto_texto,
            area_m2, precio_total_usd, contenedores_texto,
            contenedores_40hc, contenedores_40ot, contenedores_40hq,
            estado_validacion, observaciones
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, (
        id_proyecto,
        dg.get('proveedor'),
        dg.get('archivo_pdf'),
        dg.get('nombre_archivo'),
        datetime.now().isoformat(),
        dg.get('version_cotizacion'),
        dg.get('project_size'),
        dg.get('largo'),
        dg.get('ancho'),
        dg.get('alto_texto'),
        dg.get('area_m2'),
        dg.get('precio_total_usd'),
        dg.get('contenedores_texto'),
        dg.get('contenedores_40hc', 0),
        dg.get('contenedores_40ot', 0),
        dg.get('contenedores_40hq', 0),
        validacion.get('estado_validacion'),
        validacion.get('observaciones'),
    ))
    conn.commit()
    return cur.lastrowid


def insertar_materiales(conn: sqlite3.Connection, id_cotizacion: int, materiales: list):
    cur = conn.cursor()
    for mat in materiales:
        cur.execute("""
            INSERT INTO materiales_cotizacion (
                id_cotizacion, categoria, item_original, item_normalizado,
                unidad, cantidad, valor_unitario_usd, total_usd,
                especificacion, estado_lectura, observaciones
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """, (
            id_cotizacion,
            mat.get('categoria'),
            mat.get('item_original'),
            mat.get('item_normalizado'),
            mat.get('unidad'),
            mat.get('cantidad'),
            mat.get('valor_unitario_usd'),
            mat.get('total_usd'),
            mat.get('especificacion'),
            mat.get('estado_lectura'),
            mat.get('observaciones'),
        ))
    conn.commit()


_BASE_DUPLICADO = """
    SELECT c.id_cotizacion, c.id_proyecto, p.nombre_proyecto, c.version_cotizacion,
           c.precio_total_usd, c.area_m2, c.contenedores_texto, c.nombre_archivo
    FROM cotizaciones c
    JOIN proyectos p ON c.id_proyecto = p.id_proyecto
"""

_PENDIENTES = ('PENDIENTE_CONFIRMAR', 'PENDIENTE_REVISION')


def buscar_duplicado(conn, nombre_proyecto, version_cotizacion, nombre_archivo,
                     precio_total_usd, area_m2):
    """Check 3 duplicate criteria. Returns (row, criterio) or (None, None)."""
    cur = conn.cursor()

    # Criterion 1: same project + same version (skip if either is pending)
    if (nombre_proyecto and nombre_proyecto not in _PENDIENTES
            and version_cotizacion and version_cotizacion not in _PENDIENTES):
        row = cur.execute(
            _BASE_DUPLICADO + "WHERE p.nombre_proyecto = ? AND c.version_cotizacion = ?",
            (nombre_proyecto, version_cotizacion),
        ).fetchone()
        if row:
            return row, "mismo proyecto + version"

    # Criterion 2: same filename
    if nombre_archivo:
        row = cur.execute(
            _BASE_DUPLICADO + "WHERE c.nombre_archivo = ?",
            (nombre_archivo,),
        ).fetchone()
        if row:
            return row, "mismo nombre de archivo"

    # Criterion 3: same project + same price + same area
    if (nombre_proyecto and nombre_proyecto not in _PENDIENTES
            and precio_total_usd is not None and area_m2 is not None):
        row = cur.execute(
            _BASE_DUPLICADO + "WHERE p.nombre_proyecto = ? AND c.precio_total_usd = ? AND c.area_m2 = ?",
            (nombre_proyecto, precio_total_usd, area_m2),
        ).fetchone()
        if row:
            return row, "mismo proyecto + precio + area"

    return None, None


def obtener_materiales_cotizacion(conn, id_cotizacion: int) -> list:
    return conn.execute(
        "SELECT * FROM materiales_cotizacion WHERE id_cotizacion = ? ORDER BY id_material",
        (id_cotizacion,),
    ).fetchall()


def eliminar_materiales_cotizacion(conn, id_cotizacion: int):
    conn.execute("DELETE FROM materiales_cotizacion WHERE id_cotizacion = ?", (id_cotizacion,))
    conn.commit()


# ---------------------------------------------------------------------------
# Proyectos padre
# ---------------------------------------------------------------------------

def crear_tabla_proyectos_padre(conn: sqlite3.Connection):
    """Create proyectos_padre table standalone (useful for scripts)."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS proyectos_padre (
            id_proyecto_padre     INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_proyecto_padre TEXT UNIQUE NOT NULL,
            cliente               TEXT,
            ubicacion             TEXT,
            fecha_creacion        TEXT,
            observaciones         TEXT
        )
    """)
    conn.commit()


def migrar_tabla_proyectos_si_falta_columna_padre(conn: sqlite3.Connection) -> bool:
    """Add id_proyecto_padre column to proyectos if missing. Returns True if migrated."""
    cols = [r[1] for r in conn.execute("PRAGMA table_info(proyectos)")]
    if 'id_proyecto_padre' not in cols:
        conn.execute("ALTER TABLE proyectos ADD COLUMN id_proyecto_padre INTEGER")
        conn.commit()
        return True
    return False


def listar_proyectos_padre(conn: sqlite3.Connection) -> list:
    return conn.execute(
        "SELECT id_proyecto_padre, nombre_proyecto_padre, cliente, ubicacion "
        "FROM proyectos_padre ORDER BY nombre_proyecto_padre"
    ).fetchall()


def obtener_o_crear_proyecto_padre(conn: sqlite3.Connection, nombre: str,
                                   cliente: str = None, ubicacion: str = None) -> int:
    row = conn.execute(
        "SELECT id_proyecto_padre FROM proyectos_padre WHERE nombre_proyecto_padre = ?",
        (nombre,)
    ).fetchone()
    if row:
        return row[0]
    conn.execute(
        "INSERT INTO proyectos_padre (nombre_proyecto_padre, cliente, ubicacion, fecha_creacion) "
        "VALUES (?, ?, ?, ?)",
        (nombre, cliente, ubicacion, datetime.now().isoformat())
    )
    conn.commit()
    return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def obtener_o_crear_proyecto_con_padre(conn: sqlite3.Connection, nombre_proyecto: str,
                                       id_proyecto_padre: int) -> int:
    """Find or create a subproject linked to a padre. Returns id_proyecto."""
    row = conn.execute(
        "SELECT id_proyecto, id_proyecto_padre FROM proyectos WHERE nombre_proyecto = ?",
        (nombre_proyecto,)
    ).fetchone()
    if row:
        # Assign padre if not yet set
        if row['id_proyecto_padre'] is None and id_proyecto_padre is not None:
            conn.execute(
                "UPDATE proyectos SET id_proyecto_padre = ? WHERE id_proyecto = ?",
                (id_proyecto_padre, row['id_proyecto'])
            )
            conn.commit()
        return row['id_proyecto']
    conn.execute(
        "INSERT INTO proyectos (nombre_proyecto, id_proyecto_padre, fecha_creacion) VALUES (?, ?, ?)",
        (nombre_proyecto, id_proyecto_padre, datetime.now().isoformat())
    )
    conn.commit()
    return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def obtener_nombre_padre_proyecto(conn: sqlite3.Connection, id_proyecto: int):
    """Return nombre_proyecto_padre for a given id_proyecto, or None."""
    row = conn.execute("""
        SELECT pp.nombre_proyecto_padre
        FROM proyectos p
        LEFT JOIN proyectos_padre pp ON p.id_proyecto_padre = pp.id_proyecto_padre
        WHERE p.id_proyecto = ?
    """, (id_proyecto,)).fetchone()
    return row[0] if (row and row[0]) else None


# ---------------------------------------------------------------------------

def actualizar_cabecera_cotizacion(conn, id_cotizacion: int, resultado: dict, validacion: dict):
    dg = resultado['datos_generales']
    conn.execute("""
        UPDATE cotizaciones SET
            proveedor = ?, archivo_pdf = ?, nombre_archivo = ?, fecha_carga = ?,
            version_cotizacion = ?, project_size = ?, largo = ?, ancho = ?, alto_texto = ?,
            area_m2 = ?, precio_total_usd = ?, contenedores_texto = ?,
            contenedores_40hc = ?, contenedores_40ot = ?, contenedores_40hq = ?,
            estado_validacion = ?, observaciones = ?
        WHERE id_cotizacion = ?
    """, (
        dg.get('proveedor'), dg.get('archivo_pdf'), dg.get('nombre_archivo'),
        datetime.now().isoformat(),
        dg.get('version_cotizacion'), dg.get('project_size'),
        dg.get('largo'), dg.get('ancho'), dg.get('alto_texto'),
        dg.get('area_m2'), dg.get('precio_total_usd'), dg.get('contenedores_texto'),
        dg.get('contenedores_40hc', 0), dg.get('contenedores_40ot', 0), dg.get('contenedores_40hq', 0),
        validacion.get('estado_validacion'), validacion.get('observaciones'),
        id_cotizacion,
    ))
    conn.commit()
