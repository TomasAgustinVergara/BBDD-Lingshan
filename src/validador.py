import pandas as pd
from pathlib import Path


def validar_cotizacion(resultado: dict) -> dict:
    dg = resultado['datos_generales']
    materiales = resultado['materiales']

    suma_items = round(sum(m.get('total_usd') or 0 for m in materiales), 2)
    precio_total = dg.get('precio_total_usd')

    observaciones = []

    if precio_total is None:
        diferencia = None
        estado = 'REVISAR'
        observaciones.append('precio total no detectado')
    else:
        diferencia = round(precio_total - suma_items, 2)
        if abs(diferencia) <= 1.0:
            estado = 'OK'
        else:
            estado = 'REVISAR'
            observaciones.append(f'diferencia USD {diferencia:.2f} entre suma items y precio PDF')

    n = len(materiales)
    if n == 0:
        estado = 'REVISAR'
        observaciones.append('no se detectaron items')
    elif n < 5:
        estado = 'REVISAR'
        observaciones.append(f'solo {n} items detectados, revisar extracción de tabla')

    # Defensive: area_m2 coincides with largo from project_size → likely extraction error
    area = dg.get('area_m2')
    largo = dg.get('largo')
    if area is not None and largo is not None:
        if abs(area - largo) < 0.01:
            estado = 'REVISAR'
            observaciones.append(
                'posible error: area_m2 coincide con largo del project_size — verificar PDF'
            )

    return {
        'cantidad_items_detectados': n,
        'suma_total_items': suma_items,
        'diferencia_vs_total_pdf': diferencia,
        'estado_validacion': estado,
        'observaciones': '; '.join(observaciones) if observaciones else '',
    }


def generar_excel(resultado: dict, validacion: dict, ruta_salida: str) -> str:
    dg = resultado['datos_generales']
    materiales = resultado['materiales']
    texto_extraido = resultado['texto_extraido']

    ruta = Path(ruta_salida)
    ruta.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(str(ruta), engine='openpyxl') as writer:

        # --- Hoja 1: RESUMEN ---
        resumen = {
            'Campo': [
                'nombre_archivo',
                'proyecto_padre',
                'subproyecto',
                'proyecto_detectado',
                'version_cotizacion',
                'proveedor',
                'project_size',
                'area_m2',
                'precio_total_usd',
                'contenedores_texto',
                'contenedores_40hc',
                'contenedores_40ot',
                'contenedores_40hq',
                'cantidad_items_detectados',
                'suma_total_items',
                'diferencia_vs_total_pdf',
                'estado_validacion',
                'observaciones',
            ],
            'Valor': [
                dg.get('nombre_archivo'),
                dg.get('proyecto_padre'),
                dg.get('subproyecto'),
                dg.get('nombre_proyecto'),
                dg.get('version_cotizacion'),
                dg.get('proveedor'),
                dg.get('project_size'),
                dg.get('area_m2'),
                dg.get('precio_total_usd'),
                dg.get('contenedores_texto'),
                dg.get('contenedores_40hc'),
                dg.get('contenedores_40ot'),
                dg.get('contenedores_40hq'),
                validacion.get('cantidad_items_detectados'),
                validacion.get('suma_total_items'),
                validacion.get('diferencia_vs_total_pdf'),
                validacion.get('estado_validacion'),
                validacion.get('observaciones'),
            ],
        }
        pd.DataFrame(resumen).to_excel(writer, sheet_name='RESUMEN', index=False)

        # --- Hoja 2: MATERIALES ---
        cols_mat = [
            'categoria', 'item_original', 'item_normalizado', 'unidad',
            'cantidad', 'valor_unitario_usd', 'total_usd',
            'especificacion', 'estado_lectura', 'observaciones',
        ]
        if materiales:
            df_mat = pd.DataFrame(materiales)
            for col in cols_mat:
                if col not in df_mat.columns:
                    df_mat[col] = None
            df_mat = df_mat[cols_mat]
        else:
            df_mat = pd.DataFrame(columns=cols_mat)
        df_mat.to_excel(writer, sheet_name='MATERIALES', index=False)

        # --- Hoja 3: TEXTO_EXTRAIDO ---
        if texto_extraido:
            df_texto = pd.DataFrame(texto_extraido)
        else:
            df_texto = pd.DataFrame(columns=['pagina', 'texto_extraido'])
        df_texto.to_excel(writer, sheet_name='TEXTO_EXTRAIDO', index=False)

    return str(ruta)
