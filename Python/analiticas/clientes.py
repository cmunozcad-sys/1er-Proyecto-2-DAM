# Quién compra y cómo: análisis RFM (recency, frequency, monetary) con segmentos
# y cohortes de clientes según el mes de su primera compra

import numpy as np
import pandas as pd

import config
from analiticas.base import con_metadatos, filtros_usados, ventas


# Puntúa del 1 al 5 por percentiles. Se invierte en recency porque menos días es mejor
def puntuar(serie, invertir=False):
    if serie.empty:
        return serie
    posicion = serie.rank(method="average", pct=True) #rank con pct=True da la posición de cada valor de 0 a 1
    puntos = np.ceil(posicion * 5).clip(1, 5).astype(int) #ceil redondea hacia arriba y clip lo deja entre 1 y 5
    if invertir:
        return 6 - puntos
    return puntos


# Segmento del cliente según sus puntos de recency (r) y frequency (f)
def segmento_rfm(fila):
    reciente = fila["r"]
    frecuente = fila["f"]
    if reciente >= 4 and frecuente >= 4:
        return "Campeones"
    if frecuente >= 4:
        return "Leales"
    if reciente <= 2 and frecuente >= 3:
        return "En riesgo"
    if reciente >= 4 and frecuente <= 2:
        return "Nuevos"
    if reciente <= 2 and frecuente <= 2:
        return "Perdidos"
    return "Potenciales"


# Resultado 06: RFM de cada cliente. Los que no han comprado salen como 'Sin compras válidas'
def clientes_rfm(datos):
    pedidos_venta, lineas_venta = ventas(datos)
    rfm = pedidos_venta.groupby("id_cliente").agg( #groupby agrupa por cliente y agg calcula varias cosas a la vez
        tipo_cliente=("tipo_cliente", "first"), #first coge el primer valor del grupo
        ultima_compra=("fecha_pedido", "max"),
        frequency=("id_pedido", "nunique"),
        monetary=("importe", "sum"),
    ).reset_index()
    rfm["recency_dias"] = (datos["fecha_corte"] - rfm["ultima_compra"]).dt.days #.dt.days saca los días que han pasado desde la última compra
    rfm["monetary"] = rfm["monetary"].round(2)

    rfm["r"] = puntuar(rfm["recency_dias"], invertir=True)
    rfm["f"] = puntuar(rfm["frequency"])
    rfm["m"] = puntuar(rfm["monetary"])
    rfm["puntuacion_rfm"] = rfm["r"].astype(str) + rfm["f"].astype(str) + rfm["m"].astype(str) #astype(str) pasa los números a texto para juntarlos, por ejemplo 545
    if rfm.empty:
        rfm["segmento"] = []
    else:
        rfm["segmento"] = rfm.apply(segmento_rfm, axis=1) #apply aplica la función a cada fila (axis=1)

    # Cómo compra cada cliente: cuántos pedidos, % de Custom y días entre un pedido y el siguiente
    ordenados = pedidos_venta.sort_values(["id_cliente", "fecha_pedido"]).copy() #ordena por cliente y fecha y copy hace una copia
    ordenados["intervalo"] = ordenados.groupby("id_cliente")["fecha_pedido"].diff().dt.days #diff resta cada fecha con la anterior del mismo cliente
    ordenados["es_custom"] = ordenados["tipo_pedido"] == "CUSTOM"
    comportamiento = ordenados.groupby("id_cliente").agg(
        frecuencia_cliente=("id_pedido", "nunique"),
        porcentaje_custom=("es_custom", "mean"),
        intervalo_medio_dias=("intervalo", "mean"),
    ).reset_index()
    comportamiento["porcentaje_custom"] = (comportamiento["porcentaje_custom"] * 100).round(2)
    comportamiento["intervalo_medio_dias"] = comportamiento["intervalo_medio_dias"].round(1)
    rfm = rfm.merge(comportamiento, on="id_cliente", how="left", validate="one_to_one") #merge une las dos tablas por id_cliente; how="left" conserva todas las filas de rfm

    # Los clientes que no tienen compras válidas también aparecen
    clientes = datos["clientes"]
    sin_compras = clientes[~clientes["id_cliente"].isin(rfm["id_cliente"])] #isin mira si está en la lista y el ~ lo niega: los clientes que NO están
    if not sin_compras.empty:
        extra = pd.DataFrame({
            "id_cliente": sin_compras["id_cliente"],
            "tipo_cliente": sin_compras["tipo"],
            "frequency": 0,
            "monetary": 0.0,
            "segmento": "Sin compras válidas",
        })
        rfm = pd.concat([rfm, extra], ignore_index=True) #concat pega una tabla debajo de la otra
    rfm = rfm.sort_values("monetary", ascending=False).reset_index(drop=True) #drop=True tira el índice viejo en vez de guardarlo como columna
    return con_metadatos(rfm, "06_clientes_rfm", datos, filtros_usados(datos), len(pedidos_venta), "clientes_rfm")


# Clientes y gasto de cada segmento RFM, con el % del gasto total (para el dashboard)
def resumen_segmentos_rfm(rfm):
    segmentos = rfm.groupby("segmento").agg(clientes=("id_cliente", "count"), gasto=("monetary", "sum"))
    segmentos = segmentos.reset_index()
    segmentos["peso_gasto_pct"] = (segmentos["gasto"] / segmentos["gasto"].sum() * 100).round(1)
    return segmentos.sort_values("gasto")


# Número de meses que hay en una diferencia entre dos meses
def numero_de_meses(diferencia):
    return diferencia.n #.n da el número de meses de la diferencia


# Resultado 07: % de clientes de cada mes de primera compra que vuelven en los meses siguientes
def cohortes(datos):
    pedidos_venta, lineas_venta = ventas(datos)
    compras = pedidos_venta.copy()
    compras["mes"] = compras["fecha_pedido"].dt.to_period("M")
    compras = compras[["id_cliente", "mes"]].drop_duplicates() #drop_duplicates deja una sola fila por cliente y mes

    num_clientes = compras["id_cliente"].nunique() #nunique cuenta los clientes distintos
    num_meses = compras["mes"].nunique()
    if num_clientes < config.MINIMO_CLIENTES_COHORTES or num_meses < config.MESES_MINIMOS_COHORTES:
        tabla = con_metadatos(pd.DataFrame(), "07_cohortes", datos, filtros_usados(datos), len(pedidos_venta), "cohortes")
        tabla.attrs["estado"] = (f"NO CALCULABLE: hay {num_clientes} clientes con compras en {num_meses} meses y " f"hacen falta al menos {config.MINIMO_CLIENTES_COHORTES} clientes y " f"{config.MESES_MINIMOS_COHORTES} meses. " "Usar el histórico sintético para demostrar el método.")
        return tabla

    # La cohorte de un cliente es el mes de su primera compra
    compras["cohorte"] = compras.groupby("id_cliente")["mes"].transform("min") #transform pone en cada fila el primer mes de su cliente
    compras["meses_desde_alta"] = (compras["mes"] - compras["cohorte"]).apply(numero_de_meses) #apply aplica la función a cada valor

    activos = compras.pivot_table(index="cohorte", columns="meses_desde_alta", values="id_cliente", aggfunc="nunique", fill_value=0) #pivot_table hace una tabla cruzada: cohortes en filas y meses en columnas
    if 0 in activos.columns:
        clientes_iniciales = activos[0]
    else:
        clientes_iniciales = pd.Series(dtype=int)
    tabla = (activos.div(clientes_iniciales, axis=0) * 100).round(1) #div divide cada fila entre los clientes que empezaron ese mes

    nombres_columnas = []
    for meses_pasados in tabla.columns:
        nombres_columnas.append(f"mes_{meses_pasados}")
    tabla.columns = nombres_columnas

    tabla.insert(0, "clientes", clientes_iniciales) #insert mete la columna clientes en la primera posición
    tabla = tabla.reset_index()
    tabla["cohorte"] = tabla["cohorte"].astype(str)
    tabla = con_metadatos(tabla, "07_cohortes", datos, filtros_usados(datos), len(pedidos_venta), "cohortes")
    tabla.attrs["estado"] = f"CALCULADO con {num_clientes} clientes en {num_meses} meses."
    return tabla
