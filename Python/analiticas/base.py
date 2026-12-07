# Piezas comunes que usan todos los demás archivos de analiticas: constantes, filtros vacíos,
# división segura, metadatos (linaje) de cada resultado y la función que separa las ventas

import numpy as np
import pandas as pd

import config


# Filtros por defecto: vacío significa que no se filtra
FILTROS_VACIOS = {
    "fecha_desde": None,
    "fecha_hasta": None,
    "modelos": [],
    "tallas": [],
    "tipos": [],
    "estados": [],
    "clientes": [],
}

# Abreviaturas de los meses para las tablas
MESES_DEL_ANIO = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


# Divide y si el denominador es 0 devuelve NaN
def dividir(numerador, denominador):
    if denominador:
        return numerador / denominador
    return np.nan


# Junta los filtros por defecto con los que se pasan
def completar_filtros(filtros):
    todos = dict(FILTROS_VACIOS)
    if filtros:
        todos.update(filtros) #mete los filtros recibidos encima de los de por defecto
    return todos


# Filtros que se han usado para calcular los datos
def filtros_usados(datos):
    return datos.get("filtros", {}) #get devuelve {} si no existe la clave filtros


# Nombre del mes a partir de su número (1 = ene)
def nombre_del_mes(numero):
    return MESES_DEL_ANIO[numero - 1]


# Guarda en tabla.attrs la información del resultado para después añadir el linaje
def con_metadatos(tabla, nombre, datos, filtros, filas_origen, funcion):
    fecha_corte = datos.get("fecha_corte")
    ejecucion = datos.get("ejecucion")
    if ejecucion is None:
        ejecucion = pd.Timestamp.now()

    if fecha_corte is None:
        texto_fecha_corte = "-"
    else:
        texto_fecha_corte = str(fecha_corte.date()) #date() quita la hora y deja solo el día

    # Solo se guardan los filtros que tienen algo
    filtros_activos = {}
    for nombre_filtro, valor in filtros.items():
        if valor is not None and valor != []:
            filtros_activos[nombre_filtro] = valor

    tabla.attrs = { #attrs guarda datos extra dentro de la tabla sin crear columnas
        "nombre": nombre,
        "origen": datos["origen"],
        "fecha_corte": texto_fecha_corte,
        "ejecucion": ejecucion.strftime("%Y-%m-%d %H:%M:%S"), #strftime pasa la fecha a texto con ese formato
        "filtros": filtros_activos,
        "filas_origen": int(filas_origen),
        "funcion": funcion,
        "reglas": "Venta válida: estado en " + str(config.ESTADOS_VENTA),
    }
    return tabla


# Solo los pedidos y líneas que cuentan como venta (CONFIRMADO)
def ventas(datos):
    pedidos = datos["pedidos"]
    lineas = datos["lineas"]
    pedidos_venta = pedidos[pedidos["es_venta"]] #se queda solo con las filas donde es_venta es True
    lineas_venta = lineas[lineas["es_venta"]]
    return pedidos_venta, lineas_venta
