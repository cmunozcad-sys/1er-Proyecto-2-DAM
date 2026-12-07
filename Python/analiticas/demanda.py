# Cómo cambian las ventas con el tiempo: pares por modelo y mes, productos estacionales
# y cambios en la mezcla de tallas entre dos semestres

import pandas as pd

import config
from analiticas.base import con_metadatos, filtros_usados, nombre_del_mes, ventas


# Media de los 3 meses anteriores (sin contar el mes actual)
def media_3_meses_anteriores(unidades):
    return unidades.shift(1).rolling(3).mean() #shift(1) baja los datos un mes y rolling(3) hace la media de 3 en 3


# Pares por modelo y mes (con ceros) y la demanda de meses anteriores para la predicción
def demanda_modelo_mes(datos):
    pedidos_venta, lineas = ventas(datos)
    primer_dia = datos["lineas"]["fecha_pedido"].min()
    ultimo_dia = datos["fecha_corte"] - pd.Timedelta(days=1) #Timedelta es una cantidad de tiempo, aquí un día
    meses = pd.period_range(primer_dia, ultimo_dia, freq="M") #period_range crea la lista de todos los meses entre las dos fechas
    modelos = datos["modelos"]["id_modelo"]

    # Todas las combinaciones de modelo y mes, para que salgan también los meses sin ventas
    todas_las_combinaciones = pd.MultiIndex.from_product([modelos, meses], names=["id_modelo", "mes"]) #from_product crea todas las combinaciones posibles de modelo y mes

    mes_de_cada_linea = lineas["fecha_pedido"].dt.to_period("M").rename("mes") #to_period("M") convierte cada fecha en su mes
    pares = lineas.groupby(["id_modelo", mes_de_cada_linea])["cantidad"].sum() #groupby suma los pares de cada modelo y mes
    demanda = pares.reindex(todas_las_combinaciones, fill_value=0) #reindex añade las combinaciones que faltan y las rellena con 0
    demanda = demanda.rename("unidades_modelo_mes").reset_index() #rename pone nombre a la serie y reset_index la pasa a tabla

    por_modelo = demanda.groupby("id_modelo")["unidades_modelo_mes"]
    demanda["demanda_mes_anterior"] = por_modelo.shift(1) #shift(1) dentro de cada modelo: la demanda del mes anterior
    demanda["media_3_meses_previos"] = por_modelo.transform(media_3_meses_anteriores).round(2) #transform aplica la función a cada modelo y devuelve un valor por cada fila
    demanda["mes_del_anio"] = demanda["mes"].dt.month #.dt.month saca el número del mes (1 a 12)
    demanda["mes"] = demanda["mes"].astype(str) #astype cambia el tipo de la columna, aquí a texto
    return demanda


# Resultado 13: pares por modelo y mes
def matriz_modelo_mes(datos):
    demanda = demanda_modelo_mes(datos)
    nombres_modelos = datos["modelos"].set_index("id_modelo")["nombre"] #set_index usa el id como índice para buscar el nombre del modelo
    demanda["modelo"] = demanda["id_modelo"].map(nombres_modelos) #map cambia cada id por su nombre

    matriz = demanda.pivot_table(index="modelo", columns="mes", values="unidades_modelo_mes", aggfunc="sum", fill_value=0) #pivot_table hace una tabla cruzada: modelos en filas y meses en columnas
    # Fuera los modelos que no han vendido nada
    matriz = matriz[matriz.sum(axis=1) > 0] #axis=1 suma por filas, es decir, el total de cada modelo
    matriz.columns.name = None #quita el título que pandas pone encima de las columnas
    matriz = matriz.reset_index()
    return con_metadatos(matriz, "13_matriz_modelo_mes", datos, filtros_usados(datos), len(demanda), "matriz_modelo_mes")


# Resultado 14: índice de cada mes (media del mes / media de todos). Es estacional si el pico llega al umbral
def productos_estacionales(datos):
    demanda = demanda_modelo_mes(datos)

    # Solo meses completos y desde la primera venta de cada modelo
    fin_de_mes = pd.PeriodIndex(demanda["mes"], freq="M").end_time #convierte cada texto en mes y end_time saca su último instante
    demanda = demanda[fin_de_mes < datos["fecha_corte"]]
    vendido_hasta_ahora = demanda.groupby("id_modelo")["unidades_modelo_mes"].cumsum() #cumsum por modelo: lo vendido acumulado hasta ese mes
    demanda = demanda[vendido_hasta_ahora > 0]

    meses_por_modelo = demanda.groupby("id_modelo")["mes"].nunique() #nunique cuenta cuántos meses distintos tiene cada modelo
    modelos_validos = meses_por_modelo[meses_por_modelo >= config.MESES_MINIMOS_ESTACIONALIDAD].index

    if modelos_validos.empty:
        tabla = con_metadatos(pd.DataFrame(), "14_productos_estacionales", datos, filtros_usados(datos), len(demanda), "productos_estacionales")
        tabla.attrs["estado"] = (f"NO CALCULABLE: ningún modelo tiene {config.MESES_MINIMOS_ESTACIONALIDAD} " "meses completos desde su primera venta. " "Usar el histórico sintético para demostrar el método.")
        return tabla

    demanda = demanda[demanda["id_modelo"].isin(modelos_validos)] #isin se queda solo con los modelos válidos
    media_de_cada_mes = demanda.pivot_table(index="id_modelo", columns="mes_del_anio", values="unidades_modelo_mes", aggfunc="mean") #pivot_table con aggfunc="mean": la media de cada modelo en cada mes del año
    media_del_modelo = media_de_cada_mes.mean(axis=1) #axis=1 hace la media por filas (cada modelo)
    indice = media_de_cada_mes.div(media_del_modelo, axis=0) #div divide cada fila entre la media de su modelo

    nombres_modelos = datos["modelos"].set_index("id_modelo")["nombre"]
    tabla = pd.DataFrame({
        "modelo": indice.index.map(nombres_modelos),
        "meses_historico": meses_por_modelo[indice.index],
        "mes_pico": indice.idxmax(axis=1).map(nombre_del_mes), #idxmax dice en qué columna (mes) está el valor más alto
        "indice_pico": indice.max(axis=1).round(2),
        "mes_valle": indice.idxmin(axis=1).map(nombre_del_mes), #idxmin dice en qué columna (mes) está el valor más bajo
        "indice_valle": indice.min(axis=1).round(2),
    }, index=indice.index)
    tabla["es_estacional"] = tabla["indice_pico"] >= config.UMBRAL_ESTACIONALIDAD

    # Se añade una columna por mes con su índice
    indice.columns = indice.columns.map(nombre_del_mes) #cambia el número de cada mes por su nombre (1 pasa a ene)
    tabla = tabla.join(indice.round(2)) #join une las dos tablas por el índice (el modelo)
    tabla = tabla.sort_values("indice_pico", ascending=False).reset_index() #sort_values ordena de mayor a menor

    tabla = con_metadatos(tabla, "14_productos_estacionales", datos, filtros_usados(datos), len(demanda), "productos_estacionales")
    estacionales = int(tabla["es_estacional"].sum())
    tabla.attrs["estado"] = (f"CALCULADO con {len(tabla)} modelos: {estacionales} son estacionales " f"(su mes pico vende al menos {config.UMBRAL_ESTACIONALIDAD} veces su media mensual).")
    return tabla


# Dice si la diferencia de una talla es una subida, una bajada o se queda igual
def tipo_de_cambio(diferencia):
    if diferencia >= config.UMBRAL_CAMBIO_TALLA:
        return "SUBE"
    if diferencia <= -config.UMBRAL_CAMBIO_TALLA:
        return "BAJA"
    return "ESTABLE"


# Resultado 15: % de cada talla en los últimos 6 meses frente a los 6 anteriores
def cambios_mezcla_tallas(datos):
    pedidos_venta, lineas = ventas(datos)

    meses_completos = []
    for mes in sorted(lineas["periodo"].unique()): #unique saca los meses sin repetir y sorted los ordena
        if pd.Period(mes, freq="M").end_time < datos["fecha_corte"]: #Period representa un mes entero y end_time es su último instante
            meses_completos.append(mes)

    meses = config.MESES_MEZCLA_TALLAS
    if len(meses_completos) < 2 * meses:
        tabla = con_metadatos(pd.DataFrame(), "15_cambios_mezcla_tallas", datos, filtros_usados(datos), len(lineas), "cambios_mezcla_tallas")
        tabla.attrs["estado"] = (f"NO CALCULABLE: hay {len(meses_completos)} meses completos con ventas y hacen " f"falta {2 * meses} para comparar los últimos {meses} con los {meses} anteriores.")
        return tabla

    meses_anteriores = meses_completos[-2 * meses:-meses] #con números negativos se cuenta desde el final: los 6 meses antes de los últimos 6
    meses_recientes = meses_completos[-meses:] #los últimos 6 meses

    pares_antes = lineas[lineas["periodo"].isin(meses_anteriores)].groupby("talla")["cantidad"].sum()
    pares_ahora = lineas[lineas["periodo"].isin(meses_recientes)].groupby("talla")["cantidad"].sum()

    tabla = pd.DataFrame({ "pct_anterior": pares_antes / pares_antes.sum() * 100, "pct_reciente": pares_ahora / pares_ahora.sum() * 100,
    })
    tabla = tabla.fillna(0).round(2) #rellenar los valores nulos con 0
    tabla["diferencia_puntos"] = (tabla["pct_reciente"] - tabla["pct_anterior"]).round(2)
    tabla["cambio"] = tabla["diferencia_puntos"].map(tipo_de_cambio) #map aplica la función a cada valor
    tabla.index.name = "talla"
    tabla = tabla.reset_index()

    tabla = con_metadatos(tabla, "15_cambios_mezcla_tallas", datos, filtros_usados(datos), len(lineas), "cambios_mezcla_tallas")
    tallas_que_cambian = int((tabla["cambio"] != "ESTABLE").sum())
    tabla.attrs["estado"] = (f"CALCULADO: {meses_anteriores[0]} a {meses_anteriores[-1]} frente a " f"{meses_recientes[0]} a {meses_recientes[-1]}. " f"{tallas_que_cambian} tallas cambian {config.UMBRAL_CAMBIO_TALLA} puntos o más.")
    return tabla
