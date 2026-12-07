# Pipeline de datos: carga los CSV, convierte los tipos, valida las reglas y une las tablas
#
# Antes todo estaba en un único pipeline.py. Ahora cada paso tiene su archivo, en el orden en que se ejecutan:
#   carga.py        paso 1: lee los CSV y convierte números, fechas y booleanos
#   reglas.py       herramientas de las validaciones: marcar incidencias, duplicados, tallas y claves ajenas
#   validacion.py   paso 2: reglas de cada tabla y comprobación de totales
#   calidad.py      resumen de calidad, nulos por columna e incidencias en el log
#   integracion.py  paso 3: une las tablas en líneas enriquecidas y pedidos únicos
#   __main__.py     prueba rápida con los datos reales (python -m pipeline)
#
# Aquí se importa todo para que el resto del proyecto siga usando "import pipeline"
# y "pipeline.cargar_datos(...)" igual que antes

from pipeline.carga import (
    VALORES_VERDADERO,
    VALORES_FALSO,
    leer_tabla,
    convertir_a_booleano,
    convertir_tipos,
    cargar_datos,
)
from pipeline.reglas import (
    marcar,
    avisar_vacios,
    duplicados_clave,
    talla_valida,
    esta_en,
    comprobar_referencia,
)
from pipeline.calidad import (
    resumen_calidad,
    nulos_por_columna,
    escribir_incidencias_en_log,
)
from pipeline.validacion import (
    validar_clientes,
    validar_modelos,
    validar_stock,
    validar_pedidos,
    validar_lineas,
    comprobar_totales,
    validar_datos,
)
from pipeline.integracion import (
    unir,
    resumir_por_pedido,
    integrar_datos,
)
