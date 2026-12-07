# Estado del almacén: stock de cada variante y talla, demanda reciente, días de cobertura
# y alertas (bajo mínimo, riesgo de rotura, sin demanda, descatalogado)

import numpy as np
import pandas as pd

import config
from analiticas.base import con_metadatos, filtros_usados, ventas


# Orden de gravedad de las alertas de stock
ORDEN_ALERTAS = ["BAJO MÍNIMO", "RIESGO DE ROTURA", "DESCATALOGADO CON STOCK", "SIN DEMANDA", "DESCATALOGADO", "OK"]


# Alerta de una variante y talla según su stock, su mínimo y su cobertura
def alerta_stock(fila):
    if not fila["modelo_activo"]:
        if fila["stock"] > 0:
            return "DESCATALOGADO CON STOCK"
        return "DESCATALOGADO"
    if fila["stock"] < fila["stock_minimo"]:
        return "BAJO MÍNIMO"
    if pd.notna(fila["cobertura_dias"]) and fila["cobertura_dias"] < config.DIAS_COBERTURA_RIESGO: #notna es True si el valor no está vacío
        return "RIESGO DE ROTURA"
    if fila["demanda_reciente"] == 0 and fila["stock"] > 0:
        return "SIN DEMANDA"
    return "OK"


# Texto de la cobertura, por ejemplo "3.5 semanas"
def texto_cobertura(semanas):
    if pd.isna(semanas): #isna es True si el valor está vacío
        return "N/D"
    return f"{semanas:g} semanas" #:g quita los decimales que sobran (3.0 pasa a 3)


# Resultado 08: stock, demanda de los últimos 28 días y días de cobertura de cada variante y talla
def stock_cobertura(datos):
    pedidos_venta, lineas = ventas(datos)
    inicio = datos["fecha_corte"] - pd.Timedelta(days=config.DIAS_DEMANDA_RECIENTE) #Timedelta es una cantidad de tiempo, aquí los días de demanda reciente
    lineas_recientes = lineas[lineas["fecha_pedido"] >= inicio]
    demanda = lineas_recientes.groupby(["id_variante", "talla"])["cantidad"].sum().rename("demanda_reciente") #groupby suma los pares de cada variante y talla

    modelos = datos["modelos"][["id_modelo", "nombre", "activo"]]
    modelos = modelos.rename(columns={"nombre": "modelo", "activo": "modelo_activo"})
    stock = datos["stock"].rename(columns={"cantidad": "stock"})
    stock = stock.merge(modelos, on="id_modelo", how="left", validate="many_to_one") #merge une stock y modelos; validate comprueba que cada fila tiene un solo modelo
    stock["modelo_activo"] = stock["modelo_activo"].fillna(True).astype(bool) #rellenar los valores nulos con True y pasarlo a booleano
    stock = stock.merge(demanda.reset_index(), on=["id_variante", "talla"], how="left", validate="one_to_one")

    stock["demanda_reciente"] = stock["demanda_reciente"].fillna(0).astype(int) #rellenar los valores nulos con 0 y pasarlo a entero
    stock["demanda_diaria"] = (stock["demanda_reciente"] / config.DIAS_DEMANDA_RECIENTE).round(3)
    demanda_sin_ceros = stock["demanda_diaria"].replace(0, np.nan) #cambia los 0 por vacío para no dividir entre cero
    stock["cobertura_dias"] = (stock["stock"] / demanda_sin_ceros).round(1)
    stock["cobertura_semanas"] = (stock["cobertura_dias"] / 7).round(1)
    stock["alerta"] = stock.apply(alerta_stock, axis=1) #apply aplica la función a cada fila (axis=1)
    stock["cobertura_texto"] = stock["cobertura_semanas"].map(texto_cobertura) #map aplica la función a cada valor

    columnas = ["id_modelo", "modelo", "id_variante", "color", "talla", "stock", "stock_minimo", "demanda_reciente", "demanda_diaria", "cobertura_dias", "cobertura_semanas", "cobertura_texto", "alerta", "ultima_actualizacion"]
    # Se ordena por gravedad de la alerta, no por orden alfabético
    stock["alerta"] = pd.Categorical(stock["alerta"], categories=ORDEN_ALERTAS, ordered=True) #Categorical con orden: así se ordena por gravedad y no por abecedario
    stock = stock[columnas].sort_values(["alerta", "cobertura_dias"]).reset_index(drop=True) #ordena por alerta y cobertura; drop=True tira el índice viejo
    stock["alerta"] = stock["alerta"].astype(str)
    return con_metadatos(stock, "08_stock_cobertura", datos, filtros_usados(datos), len(datos["stock"]), "stock_cobertura")


# Stock actual y demanda reciente sumados por modelo, de más a menos demanda (para el dashboard)
def stock_por_modelo(stock):
    por_modelo = stock.groupby("modelo").agg(stock=("stock", "sum"), demanda=("demanda_reciente", "sum")) #groupby agrupa por modelo y agg suma el stock y la demanda
    por_modelo = por_modelo.reset_index()
    return por_modelo.sort_values("demanda", ascending=False)
