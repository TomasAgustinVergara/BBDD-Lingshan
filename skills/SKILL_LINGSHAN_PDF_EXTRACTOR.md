# Skill: Lingshan PDF Extractor

## 1. Objetivo de la Skill

Extraer cotizaciones PDF de Lingshan y convertirlas en datos estructurados para SQLite.

Esta skill corresponde únicamente a la Etapa 1 del sistema:

PDF Lingshan → lectura ordenada → SQLite → Excel de validación

No corresponde todavía a:

- Dashboard
- Comparación entre versiones
- Comparación entre proyectos
- Importación
- Seguros
- Certificación
- Montaje
- Cotización final a Patio

---

## 2. Objetivo específico de la Etapa 1

Leer correctamente una cotización PDF de Lingshan, detectar sus datos generales, ordenar todos los materiales y guardar la información de forma estructurada.

La herramienta debe permitir validar si el PDF fue leído correctamente.

---

## 3. Caso de prueba inicial

El primer PDF a probar será:

Alerce-1.pdf

Datos esperados del PDF Alerce-1:

- nombre_proyecto: Alerce-1
- version_cotizacion: MM250715V5-S
- proveedor: Lingshan Steel Structure Co., Ltd.
- project_size: 23*5.77*（3.37-4.23）m /23*8.77*（3.37-4.23）m
- area_m2: 167.21
- precio_total_usd: 25925.04
- contenedores_texto: 1.6x40'HC
- contenedores_40hc: 1.6
- contenedores_40ot: 0
- contenedores_40hq: 0

La suma de todos los items debe cuadrar contra el precio total del PDF.

---

## 4. Regla principal

No inventar datos.

Si un dato no se detecta con seguridad, guardar:

- NULL
- PENDIENTE_REVISION
- REVISAR

según corresponda.

La prioridad es leer bien el PDF. Es mejor dejar un dato pendiente que inventarlo o asumirlo incorrectamente.

---

## 5. Contexto de negocio

Estructuras Marfil cotiza proyectos de Grupo Patio.

Cada proyecto puede tener distintas versiones, porque los planos se van actualizando durante el desarrollo.

Para cada versión de planos, se recibe una cotización China de Lingshan.

La herramienta debe leer esa cotización China, guardar la versión y ordenar los materiales.

En esta etapa solo se trabaja con la cotización China.

---

## 6. Proveedor objetivo

Proveedor:

Lingshan Steel Structure Co., Ltd.

Indicadores típicos dentro del PDF:

- Lingshan Steel Structure Co.,Ltd.
- www.lstianjun.com
- Matthew@lstianjun.com
- FOB QINGDAO Port
- Detailed Price List

Si el PDF contiene estos indicadores, clasificar proveedor como:

Lingshan Steel Structure Co., Ltd.

---

## 7. Datos generales a extraer

Extraer desde el PDF los siguientes campos:

- nombre_proyecto
- version_cotizacion
- proveedor
- archivo_pdf
- nombre_archivo
- project_size
- largo
- ancho
- alto_texto
- area_m2
- precio_total_usd
- contenedores_texto
- contenedores_40hc
- contenedores_40ot
- contenedores_40hq

---

## 8. Proyecto y versión

Formato típico:

Alerce-1 MM250715V5-S

Interpretación:

- nombre_proyecto = Alerce-1
- version_cotizacion = MM250715V5-S

La versión normalmente tiene formato parecido a:

- MM250715V5-S
- MM250715V2-S
- MM250715V1-S

Regla:

Buscar una línea que contenga un nombre de proyecto seguido de una versión tipo MM + números + V + número + -S.

Ejemplo de regex sugerido:

([A-Za-zÁÉÍÓÚÑáéíóúñ0-9\-\s]+)\s+(MM\d+V\d+\-S)

Si no se detecta el proyecto, dejar:

- nombre_proyecto = PENDIENTE_CONFIRMAR

Si no se detecta la versión, dejar:

- version_cotizacion = PENDIENTE_REVISION

---

## 9. Project size

Formatos típicos:

23*5.77*（3.37-4.23）m

23*5.77*(3.37-4.23)m

23*5.77*（3.37-4.23）m /23*8.77*（3.37-4.23）m

Guardar siempre el texto completo en:

- project_size

Si hay una sola medida clara, extraer:

- largo
- ancho
- alto_texto

Ejemplo:

23*5.77*（3.37-4.23）m

Resultado:

- largo = 23
- ancho = 5.77
- alto_texto = 3.37-4.23

Si hay dos medidas o medidas compuestas, como:

23*5.77*（3.37-4.23）m /23*8.77*（3.37-4.23）m

guardar:

- project_size = texto completo
- largo = NULL
- ancho = NULL
- alto_texto = 3.37-4.23, si se detecta con seguridad

No inventar largo/ancho cuando hay medidas compuestas.

---

## 10. Área

Formato típico:

167.21

En los PDFs Lingshan, el área suele aparecer bajo el project_size.

Guardar como:

- area_m2

Regla:

Buscar un número decimal cercano a la línea de proyecto y project_size.

Para Alerce-1 debe detectar:

- area_m2 = 167.21

Si no se detecta con seguridad:

- area_m2 = NULL
- observaciones = area no detectada

---

## 11. Precio total

Formatos típicos:

Total Price US$25,925.04

TOTAL Price FOB QINGDAO Port

25925.04

Prioridad de extracción:

1. Primero buscar el monto junto a “Total Price US$”
2. Si no existe, buscar el número asociado a “TOTAL Price FOB QINGDAO Port”
3. Si hay un número final aislado después de “TOTAL Price FOB QINGDAO Port”, usar ese número solo si coincide con la suma de items o si no hay otra alternativa.

Guardar como:

- precio_total_usd

Para Alerce-1 debe detectar:

- precio_total_usd = 25925.04

Si no se detecta:

- precio_total_usd = NULL
- estado_validacion = REVISAR
- observaciones = precio total no detectado

---

## 12. Contenedores

Formatos típicos:

1.6x40'HC

1x40'OT+1x40'HC

2x40'OT+1x40'HC

5x40'OT+0.5x40'HC

Guardar el texto completo en:

- contenedores_texto

Además descomponer en:

- contenedores_40hc
- contenedores_40ot
- contenedores_40hq

Ejemplo 1:

1.6x40'HC

Resultado:

- contenedores_texto = 1.6x40'HC
- contenedores_40hc = 1.6
- contenedores_40ot = 0
- contenedores_40hq = 0

Ejemplo 2:

1x40'OT+1x40'HC

Resultado:

- contenedores_texto = 1x40'OT+1x40'HC
- contenedores_40ot = 1
- contenedores_40hc = 1
- contenedores_40hq = 0

Ejemplo 3:

2x40'OT+1x40'HC

Resultado:

- contenedores_texto = 2x40'OT+1x40'HC
- contenedores_40ot = 2
- contenedores_40hc = 1
- contenedores_40hq = 0

Si no se detecta:

- contenedores_texto = NULL
- contenedores_40hc = 0
- contenedores_40ot = 0
- contenedores_40hq = 0
- observaciones = contenedor no detectado

---

## 13. Categorías típicas

Las categorías del PDF pueden aparecer así:

A. Main Steel Frame System

B. Second Steel Structure

C. Roof and wall system

D. Installation Fittings

E. Other Cost

Cada item debe quedar asociado a una categoría.

Interpretación:

- A. Main Steel Frame System = estructura principal
- B. Second Steel Structure = estructura secundaria
- C. Roof and wall system = cubierta y muros
- D. Installation Fittings = fijaciones / instalación
- E. Other Cost = otros costos

Guardar en campo:

- categoria

Si no se logra asociar categoría:

- categoria = PENDIENTE_REVISION

---

## 14. Items típicos de Lingshan

Los PDFs Lingshan suelen contener items como:

- columns and beams
- Roof purlin
- Wall Purin
- Wall Purlin
- Bracing
- cross support
- column support
- tie bar
- Roof panel
- Wall panel
- Glass wall curtain
- Edge cover
- Fittings & accessories for Roof panel
- Intensive bolt
- Anchor bolt
- Ordinary bolt
- Steel structure loading
- Panel loading
- steel pallet
- Inland transport and port fee

---

## 15. Campos por cada item

Para cada item extraer:

- categoria
- item_original
- item_normalizado
- unidad
- cantidad
- valor_unitario_usd
- total_usd
- especificacion
- estado_lectura
- observaciones

---

## 16. Unidades esperadas

Las unidades típicas son:

- ton
- m
- m2
- set
- pcs

También pueden aparecer:

- unit
- kg
- sqm

Si la unidad no se detecta:

- unidad = NULL
- estado_lectura = PENDIENTE_REVISION

---

## 17. Normalización de items

Usar este diccionario base:

columns and beams = estructura principal

Roof purlin = correa techo

Wall Purin = correa muro

Wall Purlin = correa muro

Bracing = arriostramiento

cross support = soporte cruzado

column support = soporte columna

tie bar = tirante

Roof panel = panel techo

Wall panel = panel muro

Glass wall curtain = muro cortina vidrio

Edge cover = hojalatería / remates

Fittings & accessories for Roof panel = accesorios cubierta

Intensive bolt = perno alta resistencia

Anchor bolt = perno anclaje

Ordinary bolt = perno común

Steel structure loading = carga estructura acero

Panel loading = carga paneles

steel pallet = pallet acero

Inland transport and port fee = transporte interior y puerto

Si un item no existe en el diccionario:

- item_original = texto leído
- item_normalizado = PENDIENTE_NORMALIZAR

---

## 18. Items esperados para el caso Alerce-1

Para el PDF Alerce-1, se espera encontrar estos items:

1. columns and beams
2. Roof purlin
3. Wall Purin
4. cross support
5. column support
6. tie bar
7. Roof panel
8. Wall panel
9. Glass wall curtain
10. Edge cover
11. Fittings & accessories for Roof panel
12. Intensive bolt
13. Anchor bolt
14. Ordinary bolt
15. Steel structure loading
16. Panel loading
17. steel pallet
18. Inland transport and port fee

Cantidad esperada de items:

18

Si detecta menos de 18 items:

- estado_validacion = REVISAR
- observaciones = faltan items esperados

---

## 19. Valores esperados para Alerce-1

Los valores esperados para el PDF Alerce-1 son:

columns and beams
- unidad: ton
- cantidad: 5.17
- valor_unitario_usd: 842.86
- total_usd: 4356.07

Roof purlin
- unidad: ton
- cantidad: 1.20
- valor_unitario_usd: 671.43
- total_usd: 806.87

Wall Purin
- unidad: ton
- cantidad: 0.98
- valor_unitario_usd: 671.43
- total_usd: 656.32

cross support
- unidad: ton
- cantidad: 0.25
- valor_unitario_usd: 885.71
- total_usd: 221.60

column support
- unidad: ton
- cantidad: 0.28
- valor_unitario_usd: 885.71
- total_usd: 251.75

tie bar
- unidad: ton
- cantidad: 1.56
- valor_unitario_usd: 842.86
- total_usd: 1315.67

Roof panel
- unidad: m
- cantidad: 246.43
- valor_unitario_usd: 17.44
- total_usd: 4296.46

Wall panel
- unidad: m
- cantidad: 218.89
- valor_unitario_usd: 17.44
- total_usd: 3816.41

Glass wall curtain
- unidad: m2
- cantidad: 68.56
- valor_unitario_usd: 92.86
- total_usd: 6366.47

Edge cover
- unidad: m
- cantidad: 292
- valor_unitario_usd: 3.57
- total_usd: 1042.14

Fittings & accessories for Roof panel
- unidad: m2
- cantidad: 533.88
- valor_unitario_usd: 0.43
- total_usd: 228.81

Intensive bolt
- unidad: set
- cantidad: 456
- valor_unitario_usd: 0.86
- total_usd: 390.86

Anchor bolt
- unidad: pcs
- cantidad: 64
- valor_unitario_usd: 4.29
- total_usd: 274.29

Ordinary bolt
- unidad: set
- cantidad: 662
- valor_unitario_usd: 0.11
- total_usd: 75.70

Steel structure loading
- unidad: ton
- cantidad: 9.44
- valor_unitario_usd: 5.71
- total_usd: 53.96

Panel loading
- unidad: m2
- cantidad: 533.88
- valor_unitario_usd: 0.43
- total_usd: 228.81

steel pallet
- unidad: set
- cantidad: 0.60
- valor_unitario_usd: 857.14
- total_usd: 514.29

Inland transport and port fee
- unidad: set
- cantidad: 1.60
- valor_unitario_usd: 642.86
- total_usd: 1028.57

---

## 20. Especificaciones esperadas para Alerce-1

El extractor debe guardar la especificación técnica asociada a cada item cuando exista.

Ejemplos:

columns and beams:

Q235B,S235JR,SS400,ASTM A653 50ksi, Hot rolled- HN198*99、HN248*124, clean steel to Sa2.5 Grade, 2 layer primer and 1 layer finish paint, 100um

Roof purlin:

C120*50*20*2.0, Q235, ASTM A653, galvanzation 80g/m2

Wall Purin:

C160*60*20*2, Q235, ASTM A653, galvanzation 80g/m2

Roof panel:

1000 type 75mmPU edge sealed rockwool sandwichpanel,RAL5015

Wall panel:

1000 type 75mmPU edge sealed rockwool sandwichpanel,RAL9002

Glass wall curtain:

5+1.14+5mm Laminated glass

Anchor bolt:

M24, foundation bolt

Intensive bolt:

M20, Included nut, bolt and washer, Grade 10.9s

Ordinary bolt:

M12, using for connection, galvanizing 4.8S

No es necesario que las especificaciones queden perfectas en esta primera versión, pero no deben mezclarse entre items.

Si la especificación se mezcla o queda dudosa:

- estado_lectura = PENDIENTE_REVISION
- observaciones = especificacion requiere revisión

---

## 21. Validación obligatoria

Después de extraer los datos:

1. Sumar todos los total_usd de los materiales.
2. Comparar contra precio_total_usd.
3. Calcular diferencia_vs_total_pdf:

diferencia_vs_total_pdf = precio_total_usd - suma_total_items

4. Si la diferencia absoluta es menor o igual a 1 USD:

estado_validacion = OK

5. Si la diferencia absoluta es mayor a 1 USD:

estado_validacion = REVISAR

6. Si falta precio total:

estado_validacion = REVISAR
observaciones = precio total no detectado

---

## 22. Validación especial para Alerce-1

Para Alerce-1, la suma esperada de items es:

25925.04

El precio total esperado es:

25925.04

Por lo tanto, la validación esperada es:

- suma_total_items = 25925.04
- diferencia_vs_total_pdf = 0.00
- estado_validacion = OK

Si la suma no da 25925.04, revisar:

- items no detectados
- items duplicados
- totales mal leídos
- precio final mal detectado
- especificaciones confundidas con items

---

## 23. Estado de lectura por item

Para cada item:

Si tiene:

- item_original
- unidad
- cantidad
- valor_unitario_usd
- total_usd

entonces:

estado_lectura = OK

Si falta algún dato:

estado_lectura = PENDIENTE_REVISION

Si el item fue detectado pero la especificación es dudosa:

estado_lectura = PENDIENTE_REVISION
observaciones = revisar especificación

---

## 24. Excel de validación

Cada PDF procesado debe generar un Excel de validación con 3 hojas.

### Hoja 1: RESUMEN

Campos:

- nombre_archivo
- proyecto_detectado
- version_cotizacion
- proveedor
- project_size
- area_m2
- precio_total_usd
- contenedores_texto
- contenedores_40hc
- contenedores_40ot
- contenedores_40hq
- cantidad_items_detectados
- suma_total_items
- diferencia_vs_total_pdf
- estado_validacion
- observaciones

### Hoja 2: MATERIALES

Campos:

- categoria
- item_original
- item_normalizado
- unidad
- cantidad
- valor_unitario_usd
- total_usd
- especificacion
- estado_lectura
- observaciones

### Hoja 3: TEXTO_EXTRAIDO

Campos:

- pagina
- texto_extraido

---

## 25. Resultado esperado del extractor

El extractor debe devolver un diccionario o JSON con esta estructura:

{
  "datos_generales": {
    "nombre_proyecto": "",
    "version_cotizacion": "",
    "proveedor": "Lingshan Steel Structure Co., Ltd.",
    "archivo_pdf": "",
    "nombre_archivo": "",
    "project_size": "",
    "largo": null,
    "ancho": null,
    "alto_texto": "",
    "area_m2": null,
    "precio_total_usd": null,
    "contenedores_texto": "",
    "contenedores_40hc": 0,
    "contenedores_40ot": 0,
    "contenedores_40hq": 0
  },
  "materiales": [],
  "validacion": {
    "cantidad_items_detectados": 0,
    "suma_total_items": 0,
    "diferencia_vs_total_pdf": null,
    "estado_validacion": "REVISAR",
    "observaciones": ""
  },
  "texto_extraido": []
}

---

## 26. Base de datos SQLite

La herramienta debe guardar los datos en SQLite.

Nombre de la base:

cotizaciones_lingshan.db

Tablas mínimas para Etapa 1:

### Tabla proyectos

Campos:

- id_proyecto
- nombre_proyecto
- ubicacion
- fecha_creacion

### Tabla cotizaciones

Campos:

- id_cotizacion
- id_proyecto
- proveedor
- archivo_pdf
- nombre_archivo
- fecha_carga
- fecha_cotizacion
- version_cotizacion
- project_size
- largo
- ancho
- alto_texto
- area_m2
- precio_total_usd
- contenedores_texto
- contenedores_40hc
- contenedores_40ot
- contenedores_40hq
- estado_validacion
- observaciones

### Tabla materiales_cotizacion

Campos:

- id_material
- id_cotizacion
- categoria
- item_original
- item_normalizado
- unidad
- cantidad
- valor_unitario_usd
- total_usd
- especificacion
- estado_lectura
- observaciones

---

## 27. Reglas de guardado

Cada PDF procesado debe guardar:

1. Un proyecto, si no existe.
2. Una cotización asociada al proyecto.
3. Todos los materiales asociados a esa cotización.

Si el proyecto ya existe:

- no duplicar proyecto
- asociar la nueva cotización al proyecto existente

Si ya existe una cotización con el mismo archivo o misma versión:

- no duplicar automáticamente
- preguntar o marcar como posible duplicado

---

## 28. Flujo esperado de uso

1. Usuario deja PDF en carpeta data/pdfs.
2. Ejecuta python src/main.py.
3. El sistema detecta PDFs nuevos.
4. Lee el PDF.
5. Extrae datos generales.
6. Extrae materiales.
7. Valida suma de items contra precio total.
8. Guarda en SQLite.
9. Genera Excel de validación.
10. Mueve PDF a carpeta data/procesados.

---

## 29. Criterio para decir que Alerce-1 quedó OK

Alerce-1 queda OK solamente si:

- Detecta nombre_proyecto = Alerce-1
- Detecta version_cotizacion = MM250715V5-S
- Detecta area_m2 = 167.21
- Detecta precio_total_usd = 25925.04
- Detecta contenedores_texto = 1.6x40'HC
- Detecta 18 items
- La suma de items es 25925.04
- La diferencia contra el total es menor o igual a 1 USD
- El Excel de validación muestra estado_validacion = OK

Si no cumple uno de estos puntos:

- no considerar cerrado el caso Alerce-1
- corregir extractor
- volver a ejecutar

---

## 30. Límites finales de esta Skill

No avanzar a nuevas funcionalidades hasta que Alerce-1 quede validado.

No desarrollar todavía:

- dashboard
- comparación entre versiones
- comparación entre proyectos
- métricas avanzadas
- importación
- seguros
- certificación
- montaje
- cotización final Patio

La skill termina en:

PDF Lingshan leído correctamente + SQLite + Excel de validación.