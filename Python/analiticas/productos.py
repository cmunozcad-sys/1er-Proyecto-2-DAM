# Qué se vende: rankings por ingresos, clasificación ABC de modelos, ranking de tallas y clientes,
# matriz modelo x talla, talla más pedida de cada modelo y margen

import numpy as np
import pandas as pd

import config
from analiticas.base import con_metadatos, filtros_usados, ventas


# Talla con más pares vendidos de cada modelo
def talla_mas_solicitada(datos):
    pedidos_venta, lineas = ventas(datos)
    por_talla = lineas.groupby(["id_modelo", "talla"])["cantidad"].sum().reset_index() #groupby suma los pares de cada modelo y talla y reset_index lo pasa a tabla
    ordenado = por_talla.sort_values(["id_modelo", "cantidad", "talla"], ascending=[True, False, True]) #ordena por modelo y, dentro de cada modelo, de más a menos pares
    # Al quitar duplicados se queda la primera fila de cada modelo, que es la que más vende
    la_mayor = ordenado.drop_duplicates("id_modelo") #drop_duplicates deja solo la primera fila de cada modelo
    return la_mayor.rename(columns={"talla": "talla_mas_solicitada", "cantidad": "pares_talla"}) #rename cambia el nombre de las columnas


# Ranking por ingresos con el peso de cada uno y el % acumulado
def ranking(lineas, columna, etiqueta=None):
    tabla = lineas.groupby(columna).agg( #groupby agrupa y agg calcula varias cosas a la vez de cada grupo
        ingresos=("importe_linea", "sum"),
        pares=("cantidad", "sum"),
        pedidos=("id_pedido", "nunique"),
    )
    tabla = tabla.sort_values("ingresos", ascending=False).reset_index()

    # Se añade el nombre al lado del id (por ejemplo el nombre del modelo)
    if etiqueta:
        nombres = lineas.drop_duplicates(columna).set_index(columna)[etiqueta] #set_index usa esa columna como índice para poder buscar por ella
        tabla.insert(1, etiqueta, tabla[columna].map(nombres)) #insert mete la columna en la posición 1 y map busca el nombre de cada id

    total = tabla["ingresos"].sum()
    tabla["ingresos"] = tabla["ingresos"].round(2)
    tabla["ranking_euros"] = np.arange(1, len(tabla) + 1) #arange crea los números 1, 2, 3... hasta el total
    tabla["ranking_pares"] = tabla["pares"].rank(ascending=False, method="min").astype(int) #rank da el puesto; con method="min" los empates comparten puesto
    if total:
        tabla["peso_pct"] = (tabla["ingresos"] / total * 100).round(2)
    else:
        tabla["peso_pct"] = 0.0
    tabla["acumulado_pct"] = tabla["peso_pct"].cumsum().round(2) #cumsum va sumando acumulado fila a fila
    return tabla


# Resultado 03: clasificación ABC por ingresos acumulados (A hasta el 80 %, B hasta el 95 %)
def modelos_abc(datos):
    pedidos_venta, lineas = ventas(datos)
    tabla = ranking(lineas, "id_modelo", "modelo")

    # Los modelos que no han vendido nada se añaden al final
    modelos = datos["modelos"]
    sin_ventas = modelos[~modelos["id_modelo"].isin(tabla["id_modelo"])] #isin mira si está en la lista y el ~ lo niega: los modelos que NO están
    if not sin_ventas.empty:
        primero = len(tabla) + 1
        ultimo = len(tabla) + len(sin_ventas) + 1
        extra = sin_ventas[["id_modelo", "nombre"]].rename(columns={"nombre": "modelo"})
        extra = extra.assign(ingresos=0.0, pares=0, pedidos=0, ranking_euros=np.arange(primero, ultimo), ranking_pares=primero, peso_pct=0.0, acumulado_pct=100.0) #assign añade columnas con esos valores
        tabla = pd.concat([tabla, extra], ignore_index=True) #concat pega una tabla debajo de la otra

    # La clase depende de cuánto se llevaba acumulado antes de ese modelo
    acumulado_antes = tabla["acumulado_pct"] - tabla["peso_pct"]
    limites = [-np.inf, config.UMBRAL_ABC_A * 100, config.UMBRAL_ABC_B * 100, np.inf]
    clases = pd.cut(acumulado_antes, bins=limites, labels=["A", "B", "C"], right=False) #cut mete cada valor en un tramo (A, B o C) según los límites
    tabla["clase_abc"] = clases.astype(str)
    return con_metadatos(tabla, "03_modelos_abc", datos, filtros_usados(datos), len(lineas), "modelos_abc")


# Resultado 16: ranking de tallas por ingresos, con su peso y el % acumulado
def ranking_tallas(datos):
    pedidos_venta, lineas = ventas(datos)
    tabla = ranking(lineas, "talla")
    return con_metadatos(tabla, "16_ranking_tallas", datos, filtros_usados(datos), len(lineas), "ranking_tallas")


# Resultado 17: ranking de clientes por ingresos, con su peso y el % acumulado (sin nombres, solo el id)
def ranking_clientes(datos):
    pedidos_venta, lineas = ventas(datos)
    tabla = ranking(lineas, "id_cliente", "tipo_cliente")
    return con_metadatos(tabla, "17_ranking_clientes", datos, filtros_usados(datos), len(lineas), "ranking_clientes")


# Resultado 04: pares por modelo y talla, o el % de cada talla dentro del modelo
def matriz_modelo_talla(datos, proporcion=False):
    pedidos_venta, lineas = ventas(datos)
    matriz = lineas.pivot_table(index="modelo", columns="talla", values="cantidad", aggfunc="sum", fill_value=0) #pivot_table hace una tabla cruzada: modelos en filas y tallas en columnas
    nombre = "04_matriz_modelo_talla"
    if proporcion:
        total_por_modelo = matriz.sum(axis=1) #axis=1 suma por filas, es decir, el total de cada modelo
        matriz = (matriz.div(total_por_modelo, axis=0) * 100).round(2) #div divide cada fila entre su total
        nombre = nombre + "_pct"

    # Las tallas como texto: 40.0 pasa a "40" y 40.5 se queda "40.5"
    nombres_columnas = []
    for talla in matriz.columns:
        nombres_columnas.append(f"{talla:g}") #:g quita los decimales que sobran (40.0 pasa a 40)
    matriz.columns = nombres_columnas

    matriz = matriz.reset_index()
    return con_metadatos(matriz, nombre, datos, filtros_usados(datos), len(lineas), "matriz_modelo_talla")


# Resultado 11: el margen no se puede calcular porque no hay coste unitario
def margen(datos):
    pedidos_venta, lineas = ventas(datos)
    tabla = ranking(lineas, "id_modelo", "modelo")
    tabla = tabla[["id_modelo", "modelo", "ingresos", "pares"]]
    tabla["coste"] = "NO DISPONIBLE"
    tabla["margen"] = np.nan #nan es un valor vacío
    tabla["estado"] = "NO CALCULABLE: el contrato de datos no incluye coste unitario"
    return con_metadatos(tabla, "11_margen", datos, filtros_usados(datos), len(lineas), "margen")
