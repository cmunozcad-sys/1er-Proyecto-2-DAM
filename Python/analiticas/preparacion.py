# Prepara los datos antes de analizarlos: fecha de corte, columnas de calendario,
# variables de cada pedido, aplicación de filtros y catálogo de variables creadas

import numpy as np
import pandas as pd

from pipeline import resumir_por_pedido
from analiticas.base import completar_filtros


# Junta todo lo que hace falta para el análisis. La fecha de corte es el día siguiente al último pedido
def preparar_datos(validas, lineas_enriquecidas, pedidos_unicos, origen, ejecucion=None):
    ultimo_dia = pedidos_unicos["fecha_pedido"].max().normalize() #normalize quita la hora y deja la fecha a las 00:00
    fecha_corte = ultimo_dia + pd.Timedelta(days=1) #Timedelta es una cantidad de tiempo, aquí un día

    if ejecucion is None:
        ejecucion = pd.Timestamp.now()
    else:
        ejecucion = pd.Timestamp(ejecucion)

    pedidos = anadir_calendario(pedidos_unicos, fecha_corte)
    pedidos = anadir_variables_pedido(pedidos)

    return {
        "origen": origen,
        "fecha_corte": fecha_corte,
        "ejecucion": ejecucion,
        "lineas": anadir_calendario(lineas_enriquecidas, fecha_corte),
        "pedidos": pedidos,
        "clientes": validas["clientes"],
        "modelos": validas["modelos"],
        "stock": validas["stock"],
    }


# Aplica los filtros a pedidos y líneas. Si se filtra por modelo o talla se recalculan los totales de cada pedido
def aplicar_filtros(datos, filtros=None):
    filtros = completar_filtros(filtros)
    pedidos = datos["pedidos"]
    lineas = datos["lineas"]

    # Filtros de pedido: fechas, tipo, estado y cliente
    se_queda = pd.Series(True, index=pedidos.index) #empieza con todas las filas a True, es decir, sin quitar ninguna
    if filtros["fecha_desde"] is not None:
        desde = pd.Timestamp(filtros["fecha_desde"])
        se_queda = se_queda & (pedidos["fecha_pedido"] >= desde)
    if filtros["fecha_hasta"] is not None:
        hasta = pd.Timestamp(filtros["fecha_hasta"]) + pd.Timedelta(days=1)
        se_queda = se_queda & (pedidos["fecha_pedido"] < hasta)
    if filtros["tipos"]:
        se_queda = se_queda & pedidos["tipo_pedido"].isin(filtros["tipos"]) #isin mira si el valor está dentro de la lista elegida
    if filtros["estados"]:
        se_queda = se_queda & pedidos["estado"].isin(filtros["estados"])
    if filtros["clientes"]:
        se_queda = se_queda & pedidos["id_cliente"].isin(filtros["clientes"])
    pedidos = pedidos[se_queda]

    # Filtros de línea: modelo y talla
    lineas = lineas[lineas["id_pedido"].isin(pedidos["id_pedido"])]
    if filtros["modelos"]:
        lineas = lineas[lineas["id_modelo"].isin(filtros["modelos"])]
    if filtros["tallas"]:
        lineas = lineas[lineas["talla"].isin(filtros["tallas"])]

    # Si se quitan líneas, los totales del pedido cambian
    if filtros["modelos"] or filtros["tallas"]:
        totales = resumir_por_pedido(lineas)
        pedidos = pedidos.drop(columns=["pares", "importe", "num_lineas", "num_modelos"]) #drop quita esas columnas
        pedidos = pedidos.merge(totales, on="id_pedido", how="inner", validate="one_to_one") #merge une las dos tablas por id_pedido, como un JOIN de SQL
        pedidos = anadir_variables_pedido(pedidos)

    filtrados = dict(datos) #copia el diccionario para no tocar el original
    filtrados["pedidos"] = pedidos
    filtrados["lineas"] = lineas
    filtrados["filtros"] = filtros
    return filtrados


# Añade año, mes, trimestre, día de la semana, periodo y antigüedad a partir de la fecha del pedido
def anadir_calendario(tabla, fecha_corte):
    tabla = tabla.copy() #copy hace una copia para no modificar la tabla original
    fecha = tabla["fecha_pedido"]
    tabla["anio"] = fecha.dt.year #.dt da acceso a las partes de la fecha (año, mes, día...)
    tabla["mes"] = fecha.dt.month
    tabla["trimestre"] = fecha.dt.quarter
    tabla["dia_semana"] = fecha.dt.day_of_week
    tabla["periodo"] = fecha.dt.to_period("M").astype(str) #to_period("M") convierte la fecha en su mes, por ejemplo 2026-10
    tabla["antiguedad_dias"] = (fecha_corte - fecha).dt.days #.dt.days saca los días que hay entre las dos fechas
    return tabla


# Añade el ticket y el precio medio por par de cada pedido
def anadir_variables_pedido(pedidos):
    pedidos = pedidos.copy()
    pedidos["ticket_pedido"] = pedidos["importe"]
    pares = pedidos["pares"].replace(0, np.nan) #cambia los 0 por vacío para no dividir entre cero
    pedidos["precio_medio_par"] = (pedidos["importe"] / pares).round(2)
    return pedidos


# Tabla que explica las variables que se crean
def catalogo_variables():
    filas = [("anio", "Calendario", "año", "línea y pedido", "Fecha del pedido"), ("mes", "Calendario", "mes (1-12)", "línea y pedido", "Fecha del pedido"), ("trimestre", "Calendario", "trimestre (1-4)", "línea y pedido", "Fecha del pedido"), ("dia_semana", "Calendario", "0 = lunes", "línea y pedido", "Fecha del pedido"), ("antiguedad_dias", "Calendario", "días", "línea y pedido", "Fecha de corte"), ("importe_linea", "Economía", "EUR", "línea", "Al registrar la línea"), ("ticket_pedido", "Economía", "EUR", "pedido", "Al cerrar el pedido"), ("precio_medio_par", "Economía", "EUR/par", "pedido", "Al cerrar el pedido"), ("frecuencia_cliente", "Comportamiento", "pedidos", "cliente", "Hasta la fecha de corte"), ("porcentaje_custom", "Comportamiento", "%", "cliente", "Hasta la fecha de corte"),
        ("intervalo_medio_dias", "Comportamiento", "días", "cliente", "Hasta la fecha de corte"), ("unidades_modelo_mes", "Demanda", "pares", "modelo y mes", "Al cerrar el mes"),
        ("demanda_mes_anterior", "Demanda", "pares", "modelo y mes", "Antes de empezar el mes"),
        ("media_3_meses_previos", "Demanda", "pares", "modelo y mes", "Antes de empezar el mes"),
        ("talla_mas_solicitada", "Operaciones", "talla EU", "modelo", "Hasta la fecha de corte"),
    ]
    return pd.DataFrame(filas, columns=["variable", "familia", "unidad", "nivel", "disponible"])
