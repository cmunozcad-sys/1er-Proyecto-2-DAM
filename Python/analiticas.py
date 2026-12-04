# Cálculos del análisis: filtros, KPIs, ABC, RFM, stock, anomalías, hipótesis, clustering y conciliación con SQL

import numpy as np
import pandas as pd

from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

import config
from pipeline import resumir_por_pedido


# KPIs que se comparan con el periodo anterior
KPIS_COMPARABLES = ["ingresos_validos", "pares_vendidos", "pedidos_confirmados", "ticket_medio"]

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

# Orden de gravedad de las alertas de stock
ORDEN_ALERTAS = ["BAJO MÍNIMO", "RIESGO DE ROTURA", "DESCATALOGADO CON STOCK", "SIN DEMANDA", "DESCATALOGADO", "OK"]

# Variables con las que se agrupan los clientes
VARIABLES_CLUSTER = ["recency_dias", "frequency", "monetary", "porcentaje_custom"]


# Divide y si el denominador es 0 devuelve NaN
def dividir(numerador, denominador):
    if denominador:
        return numerador / denominador
    return np.nan


# Junta los filtros por defecto con los que se pasan
def completar_filtros(filtros):
    todos = dict(FILTROS_VACIOS)
    if filtros:
        todos.update(filtros)
    return todos


# Filtros que se han usado para calcular los datos
def filtros_usados(datos):
    return datos.get("filtros", {})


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
        texto_fecha_corte = str(fecha_corte.date())

    # Solo se guardan los filtros que tienen algo
    filtros_activos = {}
    for nombre_filtro, valor in filtros.items():
        if valor is not None and valor != []:
            filtros_activos[nombre_filtro] = valor

    tabla.attrs = {
        "nombre": nombre,
        "origen": datos["origen"],
        "fecha_corte": texto_fecha_corte,
        "ejecucion": ejecucion.strftime("%Y-%m-%d %H:%M:%S"),
        "filtros": filtros_activos,
        "filas_origen": int(filas_origen),
        "funcion": funcion,
        "reglas": "Venta válida: estado en " + str(config.ESTADOS_VENTA),
    }
    return tabla


# Junta todo lo que hace falta para el análisis. La fecha de corte es el día siguiente al último pedido
def preparar_datos(validas, lineas_enriquecidas, pedidos_unicos, origen, ejecucion=None):
    ultimo_dia = pedidos_unicos["fecha_pedido"].max().normalize()
    fecha_corte = ultimo_dia + pd.Timedelta(days=1)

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
    se_queda = pd.Series(True, index=pedidos.index)
    if filtros["fecha_desde"] is not None:
        desde = pd.Timestamp(filtros["fecha_desde"])
        se_queda = se_queda & (pedidos["fecha_pedido"] >= desde)
    if filtros["fecha_hasta"] is not None:
        hasta = pd.Timestamp(filtros["fecha_hasta"]) + pd.Timedelta(days=1)
        se_queda = se_queda & (pedidos["fecha_pedido"] < hasta)
    if filtros["tipos"]:
        se_queda = se_queda & pedidos["tipo_pedido"].isin(filtros["tipos"])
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
        pedidos = pedidos.drop(columns=["pares", "importe", "num_lineas", "num_modelos"])
        pedidos = pedidos.merge(totales, on="id_pedido", how="inner", validate="one_to_one")
        pedidos = anadir_variables_pedido(pedidos)

    filtrados = dict(datos)
    filtrados["pedidos"] = pedidos
    filtrados["lineas"] = lineas
    filtrados["filtros"] = filtros
    return filtrados


# Añade año, mes, trimestre, día de la semana, periodo y antigüedad a partir de la fecha del pedido
def anadir_calendario(tabla, fecha_corte):
    tabla = tabla.copy()
    fecha = tabla["fecha_pedido"]
    tabla["anio"] = fecha.dt.year
    tabla["mes"] = fecha.dt.month
    tabla["trimestre"] = fecha.dt.quarter
    tabla["dia_semana"] = fecha.dt.day_of_week
    tabla["periodo"] = fecha.dt.to_period("M").astype(str)
    tabla["antiguedad_dias"] = (fecha_corte - fecha).dt.days
    return tabla


# Añade el ticket y el precio medio por par de cada pedido
def anadir_variables_pedido(pedidos):
    pedidos = pedidos.copy()
    pedidos["ticket_pedido"] = pedidos["importe"]
    pares = pedidos["pares"].replace(0, np.nan)
    pedidos["precio_medio_par"] = (pedidos["importe"] / pares).round(2)
    return pedidos


# Solo los pedidos y líneas que cuentan como venta (CONFIRMADO)
def ventas(datos):
    pedidos = datos["pedidos"]
    lineas = datos["lineas"]
    pedidos_venta = pedidos[pedidos["es_venta"]]
    lineas_venta = lineas[lineas["es_venta"]]
    return pedidos_venta, lineas_venta


# Media de los 3 meses anteriores (sin contar el mes actual)
def media_3_meses_anteriores(unidades):
    return unidades.shift(1).rolling(3).mean()


# Pares por modelo y mes (con ceros) y la demanda de meses anteriores para la predicción
def demanda_modelo_mes(datos):
    pedidos_venta, lineas = ventas(datos)
    primer_dia = datos["lineas"]["fecha_pedido"].min()
    ultimo_dia = datos["fecha_corte"] - pd.Timedelta(days=1)
    meses = pd.period_range(primer_dia, ultimo_dia, freq="M")
    modelos = datos["modelos"]["id_modelo"]

    # Todas las combinaciones de modelo y mes, para que salgan también los meses sin ventas
    todas_las_combinaciones = pd.MultiIndex.from_product([modelos, meses], names=["id_modelo", "mes"])

    mes_de_cada_linea = lineas["fecha_pedido"].dt.to_period("M").rename("mes")
    pares = lineas.groupby(["id_modelo", mes_de_cada_linea])["cantidad"].sum()
    demanda = pares.reindex(todas_las_combinaciones, fill_value=0)
    demanda = demanda.rename("unidades_modelo_mes").reset_index()

    por_modelo = demanda.groupby("id_modelo")["unidades_modelo_mes"]
    demanda["demanda_mes_anterior"] = por_modelo.shift(1)
    demanda["media_3_meses_previos"] = por_modelo.transform(media_3_meses_anteriores).round(2)
    demanda["mes_del_anio"] = demanda["mes"].dt.month
    demanda["mes"] = demanda["mes"].astype(str)
    return demanda


# Talla con más pares vendidos de cada modelo
def talla_mas_solicitada(datos):
    pedidos_venta, lineas = ventas(datos)
    por_talla = lineas.groupby(["id_modelo", "talla"])["cantidad"].sum().reset_index()
    ordenado = por_talla.sort_values(["id_modelo", "cantidad", "talla"], ascending=[True, False, True])
    # Al quitar duplicados se queda la primera fila de cada modelo, que es la que más vende
    la_mayor = ordenado.drop_duplicates("id_modelo")
    return la_mayor.rename(columns={"talla": "talla_mas_solicitada", "cantidad": "pares_talla"})


# Tabla que explica las variables que se crean
def catalogo_variables():
    filas = [
        ("anio", "Calendario", "año", "línea y pedido", "Fecha del pedido"),
        ("mes", "Calendario", "mes (1-12)", "línea y pedido", "Fecha del pedido"),
        ("trimestre", "Calendario", "trimestre (1-4)", "línea y pedido", "Fecha del pedido"),
        ("dia_semana", "Calendario", "0 = lunes", "línea y pedido", "Fecha del pedido"),
        ("antiguedad_dias", "Calendario", "días", "línea y pedido", "Fecha de corte"),
        ("importe_linea", "Economía", "EUR", "línea", "Al registrar la línea"),
        ("ticket_pedido", "Economía", "EUR", "pedido", "Al cerrar el pedido"),
        ("precio_medio_par", "Economía", "EUR/par", "pedido", "Al cerrar el pedido"),
        ("frecuencia_cliente", "Comportamiento", "pedidos", "cliente", "Hasta la fecha de corte"),
        ("porcentaje_custom", "Comportamiento", "%", "cliente", "Hasta la fecha de corte"),
        ("intervalo_medio_dias", "Comportamiento", "días", "cliente", "Hasta la fecha de corte"),
        ("unidades_modelo_mes", "Demanda", "pares", "modelo y mes", "Al cerrar el mes"),
        ("demanda_mes_anterior", "Demanda", "pares", "modelo y mes", "Antes de empezar el mes"),
        ("media_3_meses_previos", "Demanda", "pares", "modelo y mes", "Antes de empezar el mes"),
        ("talla_mas_solicitada", "Operaciones", "talla EU", "modelo", "Hasta la fecha de corte"),
    ]
    return pd.DataFrame(filas, columns=["variable", "familia", "unidad", "nivel", "disponible"])


# Resultado 01: un pedido por fila
def pedidos_unicos(datos):
    pedidos = datos["pedidos"].copy()
    return con_metadatos(pedidos, "01_pedidos_unicos", datos, filtros_usados(datos), len(datos["lineas"]),
                        "pedidos_unicos")


# Resultado 02: ingresos, pares y pedidos por mes con variación mensual, media móvil e interanual
def ventas_por_periodo(datos):
    pedidos_venta, lineas_venta = ventas(datos)
    fechas = datos["pedidos"]["fecha_pedido"]
    meses = pd.period_range(fechas.min(), fechas.max(), freq="M")

    # Cada venta cuenta en el mes de su fecha de reconocimiento del ingreso (config)
    fecha_ingreso = pedidos_venta[config.FECHA_RECONOCIMIENTO_INGRESO]
    mes_de_cada_pedido = fecha_ingreso.dt.to_period("M").rename("mes")
    por_mes = pedidos_venta.groupby(mes_de_cada_pedido).agg(
        ingresos=("importe", "sum"),
        pares=("pares", "sum"),
        pedidos=("id_pedido", "nunique"),
    )
    # Los meses sin ventas salen con 0
    por_mes = por_mes.reindex(meses, fill_value=0)
    por_mes.index.name = "mes"

    por_mes["ingresos"] = por_mes["ingresos"].round(2)
    pedidos_sin_ceros = por_mes["pedidos"].replace(0, np.nan)
    por_mes["ticket_medio"] = (por_mes["ingresos"] / pedidos_sin_ceros).round(2)
    por_mes["variacion_mensual_pct"] = (por_mes["ingresos"].pct_change() * 100).round(2)
    por_mes["media_movil_3_previos"] = por_mes["ingresos"].shift(1).rolling(3).mean().round(2)

    hace_un_anio = por_mes["ingresos"].shift(12)
    hace_un_anio_sin_ceros = hace_un_anio.replace(0, np.nan)
    por_mes["variacion_interanual_pct"] = ((por_mes["ingresos"] - hace_un_anio) / hace_un_anio_sin_ceros * 100).round(2)

    # Un mes está completo si termina antes de la fecha de corte
    meses_completos = []
    for mes in por_mes.index:
        meses_completos.append(mes.end_time < datos["fecha_corte"])
    por_mes["mes_completo"] = meses_completos

    por_mes = por_mes.reset_index()
    por_mes["mes"] = por_mes["mes"].astype(str)
    return con_metadatos(por_mes, "02_ventas_por_periodo", datos, filtros_usados(datos), len(pedidos_venta),
                        "ventas_por_periodo")


# Ranking por ingresos con el peso de cada uno y el % acumulado
def ranking(lineas, columna, etiqueta=None):
    tabla = lineas.groupby(columna).agg(
        ingresos=("importe_linea", "sum"),
        pares=("cantidad", "sum"),
        pedidos=("id_pedido", "nunique"),
    )
    tabla = tabla.sort_values("ingresos", ascending=False).reset_index()

    # Se añade el nombre al lado del id (por ejemplo el nombre del modelo)
    if etiqueta:
        nombres = lineas.drop_duplicates(columna).set_index(columna)[etiqueta]
        tabla.insert(1, etiqueta, tabla[columna].map(nombres))

    total = tabla["ingresos"].sum()
    tabla["ingresos"] = tabla["ingresos"].round(2)
    tabla["ranking_euros"] = np.arange(1, len(tabla) + 1)
    tabla["ranking_pares"] = tabla["pares"].rank(ascending=False, method="min").astype(int)
    if total:
        tabla["peso_pct"] = (tabla["ingresos"] / total * 100).round(2)
    else:
        tabla["peso_pct"] = 0.0
    tabla["acumulado_pct"] = tabla["peso_pct"].cumsum().round(2)
    return tabla


# Resultado 03: clasificación ABC por ingresos acumulados (A hasta el 80 %, B hasta el 95 %)
def modelos_abc(datos):
    pedidos_venta, lineas = ventas(datos)
    tabla = ranking(lineas, "id_modelo", "modelo")

    # Los modelos que no han vendido nada se añaden al final
    modelos = datos["modelos"]
    sin_ventas = modelos[~modelos["id_modelo"].isin(tabla["id_modelo"])]
    if not sin_ventas.empty:
        primero = len(tabla) + 1
        ultimo = len(tabla) + len(sin_ventas) + 1
        extra = sin_ventas[["id_modelo", "nombre"]].rename(columns={"nombre": "modelo"})
        extra = extra.assign(ingresos=0.0, pares=0, pedidos=0, ranking_euros=np.arange(primero, ultimo),
                            ranking_pares=primero, peso_pct=0.0, acumulado_pct=100.0)
        tabla = pd.concat([tabla, extra], ignore_index=True)

    # La clase depende de cuánto se llevaba acumulado antes de ese modelo
    acumulado_antes = tabla["acumulado_pct"] - tabla["peso_pct"]
    limites = [-np.inf, config.UMBRAL_ABC_A * 100, config.UMBRAL_ABC_B * 100, np.inf]
    clases = pd.cut(acumulado_antes, bins=limites, labels=["A", "B", "C"], right=False)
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
    return con_metadatos(tabla, "17_ranking_clientes", datos, filtros_usados(datos), len(lineas),
                        "ranking_clientes")


# Resultado 04: pares por modelo y talla, o el % de cada talla dentro del modelo
def matriz_modelo_talla(datos, proporcion=False):
    pedidos_venta, lineas = ventas(datos)
    matriz = lineas.pivot_table(index="modelo", columns="talla", values="cantidad", aggfunc="sum", fill_value=0)
    nombre = "04_matriz_modelo_talla"
    if proporcion:
        total_por_modelo = matriz.sum(axis=1)
        matriz = (matriz.div(total_por_modelo, axis=0) * 100).round(2)
        nombre = nombre + "_pct"

    # Las tallas como texto: 40.0 pasa a "40" y 40.5 se queda "40.5"
    nombres_columnas = []
    for talla in matriz.columns:
        nombres_columnas.append(f"{talla:g}")
    matriz.columns = nombres_columnas

    matriz = matriz.reset_index()
    return con_metadatos(matriz, nombre, datos, filtros_usados(datos), len(lineas), "matriz_modelo_talla")


# Resultado 13: pares por modelo y mes
def matriz_modelo_mes(datos):
    demanda = demanda_modelo_mes(datos)
    nombres_modelos = datos["modelos"].set_index("id_modelo")["nombre"]
    demanda["modelo"] = demanda["id_modelo"].map(nombres_modelos)

    matriz = demanda.pivot_table(index="modelo", columns="mes", values="unidades_modelo_mes", aggfunc="sum",
                                fill_value=0)
    # Fuera los modelos que no han vendido nada
    matriz = matriz[matriz.sum(axis=1) > 0]
    matriz.columns.name = None
    matriz = matriz.reset_index()
    return con_metadatos(matriz, "13_matriz_modelo_mes", datos, filtros_usados(datos), len(demanda),
                        "matriz_modelo_mes")


# Resultado 14: índice de cada mes (media del mes / media de todos). Es estacional si el pico llega al umbral
def productos_estacionales(datos):
    demanda = demanda_modelo_mes(datos)

    # Solo meses completos y desde la primera venta de cada modelo
    fin_de_mes = pd.PeriodIndex(demanda["mes"], freq="M").end_time
    demanda = demanda[fin_de_mes < datos["fecha_corte"]]
    vendido_hasta_ahora = demanda.groupby("id_modelo")["unidades_modelo_mes"].cumsum()
    demanda = demanda[vendido_hasta_ahora > 0]

    meses_por_modelo = demanda.groupby("id_modelo")["mes"].nunique()
    modelos_validos = meses_por_modelo[meses_por_modelo >= config.MESES_MINIMOS_ESTACIONALIDAD].index

    if modelos_validos.empty:
        tabla = con_metadatos(pd.DataFrame(), "14_productos_estacionales", datos, filtros_usados(datos),
                                len(demanda), "productos_estacionales")
        tabla.attrs["estado"] = (f"NO CALCULABLE: ningún modelo tiene {config.MESES_MINIMOS_ESTACIONALIDAD} "
                                "meses completos desde su primera venta. "
                                "Usar el histórico sintético para demostrar el método.")
        return tabla

    demanda = demanda[demanda["id_modelo"].isin(modelos_validos)]
    media_de_cada_mes = demanda.pivot_table(index="id_modelo", columns="mes_del_anio",
                                            values="unidades_modelo_mes", aggfunc="mean")
    media_del_modelo = media_de_cada_mes.mean(axis=1)
    indice = media_de_cada_mes.div(media_del_modelo, axis=0)

    nombres_modelos = datos["modelos"].set_index("id_modelo")["nombre"]
    tabla = pd.DataFrame({
        "modelo": indice.index.map(nombres_modelos),
        "meses_historico": meses_por_modelo[indice.index],
        "mes_pico": indice.idxmax(axis=1).map(nombre_del_mes),
        "indice_pico": indice.max(axis=1).round(2),
        "mes_valle": indice.idxmin(axis=1).map(nombre_del_mes),
        "indice_valle": indice.min(axis=1).round(2),
    }, index=indice.index)
    tabla["es_estacional"] = tabla["indice_pico"] >= config.UMBRAL_ESTACIONALIDAD

    # Se añade una columna por mes con su índice
    indice.columns = indice.columns.map(nombre_del_mes)
    tabla = tabla.join(indice.round(2))
    tabla = tabla.sort_values("indice_pico", ascending=False).reset_index()

    tabla = con_metadatos(tabla, "14_productos_estacionales", datos, filtros_usados(datos), len(demanda),
                            "productos_estacionales")
    estacionales = int(tabla["es_estacional"].sum())
    tabla.attrs["estado"] = (f"CALCULADO con {len(tabla)} modelos: {estacionales} son estacionales "
                            f"(su mes pico vende al menos {config.UMBRAL_ESTACIONALIDAD} veces su media mensual).")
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
    for mes in sorted(lineas["periodo"].unique()):
        if pd.Period(mes, freq="M").end_time < datos["fecha_corte"]:
            meses_completos.append(mes)

    meses = config.MESES_MEZCLA_TALLAS
    if len(meses_completos) < 2 * meses:
        tabla = con_metadatos(pd.DataFrame(), "15_cambios_mezcla_tallas", datos, filtros_usados(datos),
                                len(lineas), "cambios_mezcla_tallas")
        tabla.attrs["estado"] = (f"NO CALCULABLE: hay {len(meses_completos)} meses completos con ventas y hacen "
                                f"falta {2 * meses} para comparar los últimos {meses} con los {meses} anteriores.")
        return tabla

    meses_anteriores = meses_completos[-2 * meses:-meses]
    meses_recientes = meses_completos[-meses:]

    pares_antes = lineas[lineas["periodo"].isin(meses_anteriores)].groupby("talla")["cantidad"].sum()
    pares_ahora = lineas[lineas["periodo"].isin(meses_recientes)].groupby("talla")["cantidad"].sum()

    tabla = pd.DataFrame({
        "pct_anterior": pares_antes / pares_antes.sum() * 100,
        "pct_reciente": pares_ahora / pares_ahora.sum() * 100,
    })
    tabla = tabla.fillna(0).round(2)
    tabla["diferencia_puntos"] = (tabla["pct_reciente"] - tabla["pct_anterior"]).round(2)
    tabla["cambio"] = tabla["diferencia_puntos"].map(tipo_de_cambio)
    tabla.index.name = "talla"
    tabla = tabla.reset_index()

    tabla = con_metadatos(tabla, "15_cambios_mezcla_tallas", datos, filtros_usados(datos), len(lineas),
                            "cambios_mezcla_tallas")
    tallas_que_cambian = int((tabla["cambio"] != "ESTABLE").sum())
    tabla.attrs["estado"] = (f"CALCULADO: {meses_anteriores[0]} a {meses_anteriores[-1]} frente a "
                            f"{meses_recientes[0]} a {meses_recientes[-1]}. "
                            f"{tallas_que_cambian} tallas cambian {config.UMBRAL_CAMBIO_TALLA} puntos o más.")
    return tabla


# Resultado 05: pedidos, pares, ingresos y cancelaciones de cada tipo de pedido
def custom_vs_estandar(datos):
    pedidos = datos["pedidos"]
    filas = []
    for tipo in config.TIPOS_PEDIDO:
        pedidos_del_tipo = pedidos[pedidos["tipo_pedido"] == tipo]
        vendidos = pedidos_del_tipo[pedidos_del_tipo["es_venta"]]
        cancelados = int((pedidos_del_tipo["estado"] == "CANCELADO").sum())
        filas.append({
            "tipo_pedido": tipo,
            "pedidos_totales": len(pedidos_del_tipo),
            "pedidos_venta": len(vendidos),
            "pedidos_cancelados": cancelados,
            "pares": int(vendidos["pares"].sum()),
            "ingresos": round(vendidos["importe"].sum(), 2),
        })
    tabla = pd.DataFrame(filas)

    totales = tabla["pedidos_totales"].replace(0, np.nan)
    pedidos_venta = tabla["pedidos_venta"].replace(0, np.nan)
    pares = tabla["pares"].replace(0, np.nan)
    tabla["tasa_cancelacion_pct"] = (tabla["pedidos_cancelados"] / totales * 100).round(2)
    tabla["ticket_medio"] = (tabla["ingresos"] / pedidos_venta).round(2)
    tabla["precio_medio_par"] = (tabla["ingresos"] / pares).round(2)

    for columna in ("pedidos_venta", "pares", "ingresos"):
        total = tabla[columna].sum()
        if total:
            tabla["peso_" + columna + "_pct"] = (tabla[columna] / total * 100).round(2)
        else:
            tabla["peso_" + columna + "_pct"] = 0.0
    return con_metadatos(tabla, "05_custom_vs_estandar", datos, filtros_usados(datos), len(pedidos),
                        "custom_vs_estandar")


# % de ingresos que se lleva el 20 % de elementos que más facturan
def participacion_top(serie, fraccion=0.2):
    serie = serie.sort_values(ascending=False)
    total = serie.sum()
    if not total or serie.empty:
        return np.nan
    cuantos = int(np.ceil(len(serie) * fraccion))
    if cuantos < 1:
        cuantos = 1
    return round(serie.iloc[:cuantos].sum() / total * 100, 2)


# Tabla de KPIs con su valor, unidad y fórmula
def calcular_kpis(datos):
    pedidos = datos["pedidos"]
    pedidos_venta, lineas_venta = ventas(datos)
    ingresos = pedidos_venta["importe"].sum()
    pares = pedidos_venta["pares"].sum()
    custom = pedidos_venta[pedidos_venta["tipo_pedido"] == "CUSTOM"]

    confirmados = int((pedidos["estado"] == "CONFIRMADO").sum())
    pendientes = int((pedidos["estado"] == "BORRADOR").sum())
    cancelados = int((pedidos["estado"] == "CANCELADO").sum())
    ingresos_por_modelo = lineas_venta.groupby("id_modelo")["importe_linea"].sum()
    ingresos_por_cliente = pedidos_venta.groupby("id_cliente")["importe"].sum()

    filas = [
        ("pedidos_totales", len(pedidos), "pedidos", "nº de pedidos únicos en cualquier estado", "-"),
        ("pedidos_confirmados", confirmados, "pedidos", "estado = CONFIRMADO", "-"),
        ("pedidos_pendientes", pendientes, "pedidos", "estado = BORRADOR", "-"),
        ("pedidos_cancelados", cancelados, "pedidos", "estado = CANCELADO", "-"),
        ("tasa_cancelacion_pct", round(dividir(cancelados, len(pedidos)) * 100, 2), "%",
        "cancelados / pedidos totales", "pedidos totales"),
        ("pares_vendidos", int(pares), "pares", "Σ cantidad de líneas de pedidos de venta", "-"),
        ("ingresos_validos", round(ingresos, 2), config.MONEDA, "Σ cantidad × precio_unitario de pedidos de venta",
        "-"),
        ("ticket_medio", round(dividir(ingresos, len(pedidos_venta)), 2), config.MONEDA,
        "ingresos / pedidos de venta", "pedidos de venta"),
        ("pares_por_pedido", round(dividir(pares, len(pedidos_venta)), 2), "pares", "pares / pedidos de venta",
        "pedidos de venta"),
        ("precio_medio_par", round(dividir(ingresos, pares), 2), config.MONEDA, "ingresos / pares vendidos",
        "pares vendidos"),
        ("peso_custom_pedidos_pct", round(dividir(len(custom), len(pedidos_venta)) * 100, 2), "%",
        "pedidos Custom de venta / pedidos de venta", "pedidos de venta"),
        ("peso_custom_pares_pct", round(dividir(custom["pares"].sum(), pares) * 100, 2), "%",
        "pares Custom / pares vendidos", "pares vendidos"),
        ("peso_custom_ingresos_pct", round(dividir(custom["importe"].sum(), ingresos) * 100, 2), "%",
        "ingresos Custom / ingresos válidos", "ingresos válidos"),
        ("clientes_compradores", int(pedidos_venta["id_cliente"].nunique()), "clientes",
        "clientes distintos con algún pedido de venta", "-"),
        ("pareto_top20_modelos_pct", participacion_top(ingresos_por_modelo), "%",
        "ingresos del 20 % de modelos que más facturan / ingresos válidos", "ingresos válidos"),
        ("pareto_top20_clientes_pct", participacion_top(ingresos_por_cliente), "%",
        "ingresos del 20 % de clientes que más compran / ingresos válidos", "ingresos válidos"),
    ]
    tabla = pd.DataFrame(filas, columns=["kpi", "valor", "unidad", "formula", "denominador"])
    return con_metadatos(tabla, "kpis", datos, filtros_usados(datos), len(pedidos), "calcular_kpis")


# Puntúa del 1 al 5 por percentiles. Se invierte en recency porque menos días es mejor
def puntuar(serie, invertir=False):
    if serie.empty:
        return serie
    posicion = serie.rank(method="average", pct=True)
    puntos = np.ceil(posicion * 5).clip(1, 5).astype(int)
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
    rfm = pedidos_venta.groupby("id_cliente").agg(
        tipo_cliente=("tipo_cliente", "first"),
        ultima_compra=("fecha_pedido", "max"),
        frequency=("id_pedido", "nunique"),
        monetary=("importe", "sum"),
    ).reset_index()
    rfm["recency_dias"] = (datos["fecha_corte"] - rfm["ultima_compra"]).dt.days
    rfm["monetary"] = rfm["monetary"].round(2)

    rfm["r"] = puntuar(rfm["recency_dias"], invertir=True)
    rfm["f"] = puntuar(rfm["frequency"])
    rfm["m"] = puntuar(rfm["monetary"])
    rfm["puntuacion_rfm"] = rfm["r"].astype(str) + rfm["f"].astype(str) + rfm["m"].astype(str)
    if rfm.empty:
        rfm["segmento"] = []
    else:
        rfm["segmento"] = rfm.apply(segmento_rfm, axis=1)

    # Cómo compra cada cliente: cuántos pedidos, % de Custom y días entre un pedido y el siguiente
    ordenados = pedidos_venta.sort_values(["id_cliente", "fecha_pedido"]).copy()
    ordenados["intervalo"] = ordenados.groupby("id_cliente")["fecha_pedido"].diff().dt.days
    ordenados["es_custom"] = ordenados["tipo_pedido"] == "CUSTOM"
    comportamiento = ordenados.groupby("id_cliente").agg(
        frecuencia_cliente=("id_pedido", "nunique"),
        porcentaje_custom=("es_custom", "mean"),
        intervalo_medio_dias=("intervalo", "mean"),
    ).reset_index()
    comportamiento["porcentaje_custom"] = (comportamiento["porcentaje_custom"] * 100).round(2)
    comportamiento["intervalo_medio_dias"] = comportamiento["intervalo_medio_dias"].round(1)
    rfm = rfm.merge(comportamiento, on="id_cliente", how="left", validate="one_to_one")

    # Los clientes que no tienen compras válidas también aparecen
    clientes = datos["clientes"]
    sin_compras = clientes[~clientes["id_cliente"].isin(rfm["id_cliente"])]
    if not sin_compras.empty:
        extra = pd.DataFrame({
            "id_cliente": sin_compras["id_cliente"],
            "tipo_cliente": sin_compras["tipo"],
            "frequency": 0,
            "monetary": 0.0,
            "segmento": "Sin compras válidas",
        })
        rfm = pd.concat([rfm, extra], ignore_index=True)
    rfm = rfm.sort_values("monetary", ascending=False).reset_index(drop=True)
    return con_metadatos(rfm, "06_clientes_rfm", datos, filtros_usados(datos), len(pedidos_venta), "clientes_rfm")


# Clientes y gasto de cada segmento RFM, con el % del gasto total (para el dashboard)
def resumen_segmentos_rfm(rfm):
    segmentos = rfm.groupby("segmento").agg(clientes=("id_cliente", "count"), gasto=("monetary", "sum"))
    segmentos = segmentos.reset_index()
    segmentos["peso_gasto_pct"] = (segmentos["gasto"] / segmentos["gasto"].sum() * 100).round(1)
    return segmentos.sort_values("gasto")


# Importe de cada pedido de venta, para ver su distribución
def importes_por_pedido(datos):
    pedidos_venta, lineas_venta = ventas(datos)
    tabla = pedidos_venta[["id_pedido", "tipo_pedido", "fecha_pedido", "pares", "importe"]].copy()
    return con_metadatos(tabla, "importes_por_pedido", datos, filtros_usados(datos), len(pedidos_venta),
                        "importes_por_pedido")


# Número de meses que hay en una diferencia entre dos meses
def numero_de_meses(diferencia):
    return diferencia.n


# Resultado 07: % de clientes de cada mes de primera compra que vuelven en los meses siguientes
def cohortes(datos):
    pedidos_venta, lineas_venta = ventas(datos)
    compras = pedidos_venta.copy()
    compras["mes"] = compras["fecha_pedido"].dt.to_period("M")
    compras = compras[["id_cliente", "mes"]].drop_duplicates()

    num_clientes = compras["id_cliente"].nunique()
    num_meses = compras["mes"].nunique()
    if num_clientes < config.MINIMO_CLIENTES_COHORTES or num_meses < config.MESES_MINIMOS_COHORTES:
        tabla = con_metadatos(pd.DataFrame(), "07_cohortes", datos, filtros_usados(datos), len(pedidos_venta),
                                "cohortes")
        tabla.attrs["estado"] = (f"NO CALCULABLE: hay {num_clientes} clientes con compras en {num_meses} meses y "
                                f"hacen falta al menos {config.MINIMO_CLIENTES_COHORTES} clientes y "
                                f"{config.MESES_MINIMOS_COHORTES} meses. "
                                "Usar el histórico sintético para demostrar el método.")
        return tabla

    # La cohorte de un cliente es el mes de su primera compra
    compras["cohorte"] = compras.groupby("id_cliente")["mes"].transform("min")
    compras["meses_desde_alta"] = (compras["mes"] - compras["cohorte"]).apply(numero_de_meses)

    activos = compras.pivot_table(index="cohorte", columns="meses_desde_alta", values="id_cliente",
                                    aggfunc="nunique", fill_value=0)
    if 0 in activos.columns:
        clientes_iniciales = activos[0]
    else:
        clientes_iniciales = pd.Series(dtype=int)
    tabla = (activos.div(clientes_iniciales, axis=0) * 100).round(1)

    nombres_columnas = []
    for meses_pasados in tabla.columns:
        nombres_columnas.append(f"mes_{meses_pasados}")
    tabla.columns = nombres_columnas

    tabla.insert(0, "clientes", clientes_iniciales)
    tabla = tabla.reset_index()
    tabla["cohorte"] = tabla["cohorte"].astype(str)
    tabla = con_metadatos(tabla, "07_cohortes", datos, filtros_usados(datos), len(pedidos_venta), "cohortes")
    tabla.attrs["estado"] = f"CALCULADO con {num_clientes} clientes en {num_meses} meses."
    return tabla


# Alerta de una variante y talla según su stock, su mínimo y su cobertura
def alerta_stock(fila):
    if not fila["modelo_activo"]:
        if fila["stock"] > 0:
            return "DESCATALOGADO CON STOCK"
        return "DESCATALOGADO"
    if fila["stock"] < fila["stock_minimo"]:
        return "BAJO MÍNIMO"
    if pd.notna(fila["cobertura_dias"]) and fila["cobertura_dias"] < config.DIAS_COBERTURA_RIESGO:
        return "RIESGO DE ROTURA"
    if fila["demanda_reciente"] == 0 and fila["stock"] > 0:
        return "SIN DEMANDA"
    return "OK"


# Texto de la cobertura, por ejemplo "3.5 semanas"
def texto_cobertura(semanas):
    if pd.isna(semanas):
        return "N/D"
    return f"{semanas:g} semanas"


# Resultado 08: stock, demanda de los últimos 28 días y días de cobertura de cada variante y talla
def stock_cobertura(datos):
    pedidos_venta, lineas = ventas(datos)
    inicio = datos["fecha_corte"] - pd.Timedelta(days=config.DIAS_DEMANDA_RECIENTE)
    lineas_recientes = lineas[lineas["fecha_pedido"] >= inicio]
    demanda = lineas_recientes.groupby(["id_variante", "talla"])["cantidad"].sum().rename("demanda_reciente")

    modelos = datos["modelos"][["id_modelo", "nombre", "activo"]]
    modelos = modelos.rename(columns={"nombre": "modelo", "activo": "modelo_activo"})
    stock = datos["stock"].rename(columns={"cantidad": "stock"})
    stock = stock.merge(modelos, on="id_modelo", how="left", validate="many_to_one")
    stock["modelo_activo"] = stock["modelo_activo"].fillna(True).astype(bool)
    stock = stock.merge(demanda.reset_index(), on=["id_variante", "talla"], how="left", validate="one_to_one")

    stock["demanda_reciente"] = stock["demanda_reciente"].fillna(0).astype(int)
    stock["demanda_diaria"] = (stock["demanda_reciente"] / config.DIAS_DEMANDA_RECIENTE).round(3)
    demanda_sin_ceros = stock["demanda_diaria"].replace(0, np.nan)
    stock["cobertura_dias"] = (stock["stock"] / demanda_sin_ceros).round(1)
    stock["cobertura_semanas"] = (stock["cobertura_dias"] / 7).round(1)
    stock["alerta"] = stock.apply(alerta_stock, axis=1)
    stock["cobertura_texto"] = stock["cobertura_semanas"].map(texto_cobertura)

    columnas = ["id_modelo", "modelo", "id_variante", "color", "talla", "stock", "stock_minimo", "demanda_reciente",
                "demanda_diaria", "cobertura_dias", "cobertura_semanas", "cobertura_texto", "alerta",
                "ultima_actualizacion"]
    # Se ordena por gravedad de la alerta, no por orden alfabético
    stock["alerta"] = pd.Categorical(stock["alerta"], categories=ORDEN_ALERTAS, ordered=True)
    stock = stock[columnas].sort_values(["alerta", "cobertura_dias"]).reset_index(drop=True)
    stock["alerta"] = stock["alerta"].astype(str)
    return con_metadatos(stock, "08_stock_cobertura", datos, filtros_usados(datos), len(datos["stock"]),
                        "stock_cobertura")


# Stock actual y demanda reciente sumados por modelo, de más a menos demanda (para el dashboard)
def stock_por_modelo(stock):
    por_modelo = stock.groupby("modelo").agg(stock=("stock", "sum"), demanda=("demanda_reciente", "sum"))
    por_modelo = por_modelo.reset_index()
    return por_modelo.sort_values("demanda", ascending=False)


# Estado de calidad de una tabla
def estado_calidad(fila):
    if fila["bloqueante"] > 0:
        return "BLOQUEADO"
    if fila["filas_rechazadas"] > 0:
        return "CON RECHAZOS"
    return "CORRECTO"


# Cuántas incidencias de cada tabla cumplen una condición
def contar_por_tabla(incidencias, condicion):
    return incidencias[condicion].groupby("tabla").size()


# Resultado 09: semáforo de calidad por tabla. Además del recuento por gravedad, separa los duplicados por clave,
# las referencias sin resolver y los importes no válidos, y añade las celdas nulas.
# porcentaje_calidad es la tasa de integridad: % de filas que pasan todas las reglas
def calidad_datos(resumen, incidencias):
    conteo = incidencias.pivot_table(index="tabla", columns="gravedad", values="regla", aggfunc="count",
                                    fill_value=0)
    tabla = resumen.merge(conteo, left_on="tabla", right_index=True, how="left")
    for gravedad in ("BLOQUEANTE", "RECUPERABLE", "ADVERTENCIA"):
        if gravedad in tabla:
            tabla[gravedad.lower()] = tabla[gravedad].fillna(0).astype(int)
        else:
            tabla[gravedad.lower()] = 0

    # Tipos de problema: duplicados (reglas 02 y 11 de copias), referencias (regla 03 y cruces sin pareja)
    # e importes (regla 06 de precios y regla 12 de totales que no cuadran)
    descripcion = incidencias["descripcion"].fillna("")
    es_duplicado = descripcion.str.contains("repetida|duplicad", case=False)
    es_referencia = (incidencias["regla"] == "03") | descripcion.str.contains("sin correspondencia")
    es_importe = (incidencias["regla"] == "06") | descripcion.str.contains("total no coincide")
    tipos = {
        "duplicados_clave": es_duplicado,
        "referencias_sin_resolver": es_referencia,
        "importes_no_validos": es_importe,
    }
    for nombre, condicion in tipos.items():
        cuantos = contar_por_tabla(incidencias, condicion)
        tabla[nombre] = tabla["tabla"].map(cuantos).fillna(0).astype(int)

    if tabla.empty:
        tabla["estado"] = []
    else:
        tabla["estado"] = tabla.apply(estado_calidad, axis=1)
    return tabla[["tabla", "filas_entrada", "filas_validas", "filas_rechazadas", "porcentaje_calidad",
                    "celdas_nulas", "duplicados_clave", "referencias_sin_resolver", "importes_no_validos",
                    "bloqueante", "recuperable", "advertencia", "estado"]]


# Cuenta las incidencias por regla, gravedad y tabla
def incidencias_por_regla(incidencias):
    conteo = incidencias.groupby(["regla", "gravedad", "tabla", "descripcion"]).size()
    conteo = conteo.rename("registros").reset_index()
    return conteo.sort_values(["regla", "tabla"])


# Límites inferior y superior para atípicos con el método IQR
def limites_iqr(serie):
    q1 = serie.quantile(0.25)
    q3 = serie.quantile(0.75)
    rango = q3 - q1
    inferior = q1 - config.FACTOR_IQR * rango
    superior = q3 + config.FACTOR_IQR * rango
    return inferior, superior


# Resultado 10: pedidos con importe o pares atípicos y líneas con un precio atípico para su modelo
def anomalias(datos):
    pedidos, lineas = ventas(datos)
    filas = []

    # Pedidos raros por importe o por pares (hacen falta al menos 4 pedidos)
    if len(pedidos) >= 4:
        for variable in ("importe", "pares"):
            inferior, superior = limites_iqr(pedidos[variable])
            fuera = (pedidos[variable] < inferior) | (pedidos[variable] > superior)
            for _, pedido in pedidos[fuera].iterrows():
                if pedido["tipo_pedido"] == "CUSTOM" and pedido["tipo_cliente"] in ("CLUB", "EQUIPO"):
                    explicacion = "Pedido Custom de club o equipo: volumen grande esperable"
                else:
                    explicacion = "Revisar con negocio"
                filas.append({
                    "nivel": "pedido",
                    "registro": pedido["id_pedido"],
                    "variable": variable,
                    "valor": pedido[variable],
                    "limite_inferior": round(inferior, 2),
                    "limite_superior": round(superior, 2),
                    "explicacion": explicacion,
                })

    # Líneas con un precio raro para su modelo
    for id_modelo, lineas_del_modelo in lineas.groupby("id_modelo"):
        if len(lineas_del_modelo) < 4:
            continue
        precios = lineas_del_modelo["precio_unitario"]
        inferior, superior = limites_iqr(precios)
        fuera = (precios < inferior) | (precios > superior)
        for _, linea in lineas_del_modelo[fuera].iterrows():
            if linea["personalizada"]:
                explicacion = "Recargo de personalización"
            else:
                explicacion = "Precio distinto al habitual del modelo: posible promoción"
            filas.append({
                "nivel": "linea",
                "registro": linea["id_linea"],
                "variable": "precio_unitario (" + str(linea["modelo"]) + ")",
                "valor": linea["precio_unitario"],
                "limite_inferior": round(inferior, 2),
                "limite_superior": round(superior, 2),
                "explicacion": explicacion,
            })

    columnas = ["nivel", "registro", "variable", "valor", "limite_inferior", "limite_superior", "explicacion"]
    tabla = pd.DataFrame(filas, columns=columnas)
    tabla["decision"] = "Se conserva y se marca"
    return con_metadatos(tabla, "10_anomalias", datos, filtros_usados(datos), len(lineas), "anomalias")


# Resultado 11: el margen no se puede calcular porque no hay coste unitario
def margen(datos):
    pedidos_venta, lineas = ventas(datos)
    tabla = ranking(lineas, "id_modelo", "modelo")
    tabla = tabla[["id_modelo", "modelo", "ingresos", "pares"]]
    tabla["coste"] = "NO DISPONIBLE"
    tabla["margen"] = np.nan
    tabla["estado"] = "NO CALCULABLE: el contrato de datos no incluye coste unitario"
    return con_metadatos(tabla, "11_margen", datos, filtros_usados(datos), len(lineas), "margen")


# Resultado 12: compara cada indicador con referencia_sql.csv (OK si la diferencia es menor de 0,01)
def reconciliacion_sql(datos, carpeta):
    # Valores que calculó la base de datos
    ruta = carpeta / config.FICHERO_REFERENCIA_SQL
    valores_sql = {}
    if ruta.exists():
        referencia = pd.read_csv(ruta, dtype={"indicador": str})
        for indicador, valor in zip(referencia["indicador"], referencia["valor_sql"]):
            valores_sql[indicador] = valor

    # Los mismos valores calculados con Python
    pedidos_venta, lineas_venta = ventas(datos)
    mes_de_cada_pedido = pedidos_venta[config.FECHA_RECONOCIMIENTO_INGRESO].dt.to_period("M").astype(str)
    pedidos_del_mes = pedidos_venta[mes_de_cada_pedido == config.MES_CONCILIACION]
    lineas_de_la_talla = lineas_venta[lineas_venta["talla"] == config.TALLA_CONCILIACION]
    valores_python = {
        "pedidos_totales": len(datos["pedidos"]),
        "lineas_totales": len(datos["lineas"]),
        "pedidos_confirmados": len(pedidos_venta),
        "pares_vendidos": int(pedidos_venta["pares"].sum()),
        "ingresos_validos": round(pedidos_venta["importe"].sum(), 2),
        "ingresos_" + config.MES_CONCILIACION: round(pedidos_del_mes["importe"].sum(), 2),
        "pares_talla_" + str(config.TALLA_CONCILIACION): int(lineas_de_la_talla["cantidad"].sum()),
    }

    # Qué entra en cada cifra (igual en Python que en la consulta SQL de exportar_csv.sql)
    criterios = {
        "pedidos_totales": "todos los pedidos, en cualquier estado",
        "lineas_totales": "todas las líneas de pedido",
        "pedidos_confirmados": "pedidos en estado CONFIRMADO",
        "pares_vendidos": "Σ cantidad de las líneas de pedidos CONFIRMADO",
        "ingresos_validos": "Σ cantidad × precio_unitario de pedidos CONFIRMADO",
        "ingresos_" + config.MES_CONCILIACION: "ingresos de pedidos CONFIRMADO con fecha_pedido en ese mes",
        "pares_talla_" + str(config.TALLA_CONCILIACION): "pares de pedidos CONFIRMADO en esa talla",
    }

    filas = []
    for indicador, valor_python in valores_python.items():
        valor_sql = valores_sql.get(indicador)
        if valor_sql is None:
            estado = "SIN REFERENCIA"
            diferencia = np.nan
        else:
            diferencia = round(valor_python - float(valor_sql), 2)
            if abs(diferencia) < config.TOLERANCIA_IMPORTE:
                estado = "OK"
            else:
                estado = "DIFERENCIA"
        filas.append({"indicador": indicador, "criterio": criterios[indicador], "valor_python": valor_python,
                        "valor_sql": valor_sql, "diferencia": diferencia, "estado": estado})
    tabla = pd.DataFrame(filas)
    return con_metadatos(tabla, "12_reconciliacion_sql", datos, {}, len(datos["pedidos"]), "reconciliacion_sql")


# Estadísticos de una serie: media, mediana, moda, desviación, percentiles e IQR
def describir(serie):
    serie = serie.dropna()
    if serie.empty:
        return {}
    modas = serie.mode()
    q1 = serie.quantile(0.25)
    q3 = serie.quantile(0.75)
    media = serie.mean()
    mediana = serie.median()

    # Si todos los valores se repiten igual no hay moda
    if len(modas) < len(serie):
        moda = round(modas.iloc[0], 2)
    else:
        moda = np.nan

    if len(serie) > 1:
        desviacion = round(serie.std(), 2)
    else:
        desviacion = np.nan

    # Si la media se aleja más de un 20 % de la mediana, representa mejor la mediana
    if mediana and abs(media - mediana) / abs(mediana) > 0.2:
        representativo = "mediana"
    else:
        representativo = "media"

    return {
        "n": len(serie),
        "media": round(media, 2),
        "mediana": round(mediana, 2),
        "moda": moda,
        "desviacion": desviacion,
        "minimo": round(serie.min(), 2),
        "p25": round(q1, 2),
        "p75": round(q3, 2),
        "p90": round(serie.quantile(0.90), 2),
        "maximo": round(serie.max(), 2),
        "iqr": round(q3 - q1, 2),
        "representativo": representativo,
    }


# Estadísticos de importe, pares y precio por par, en total y por tipo de pedido
def estadisticos(datos):
    pedidos, lineas = ventas(datos)
    variables = {"importe": "EUR por pedido", "pares": "pares por pedido", "precio_medio_par": "EUR por par"}

    grupos = [("TODOS", pedidos)]
    for tipo in config.TIPOS_PEDIDO:
        grupos.append((tipo, pedidos[pedidos["tipo_pedido"] == tipo]))

    filas = []
    for variable, unidad in variables.items():
        for nombre_grupo, pedidos_del_grupo in grupos:
            resumen = describir(pedidos_del_grupo[variable])
            if resumen:
                fila = {"variable": variable, "unidad": unidad, "grupo": nombre_grupo}
                fila.update(resumen)
                filas.append(fila)
    tabla = pd.DataFrame(filas)
    return con_metadatos(tabla, "estadisticos", datos, filtros_usados(datos), len(pedidos), "estadisticos")


# Intervalo de confianza del 95 % de la diferencia entre dos grupos por bootstrap
def bootstrap_diferencia(a, b, estadistico, semilla=config.SEMILLA, repeticiones=config.REPETICIONES_BOOTSTRAP):
    azar = np.random.default_rng(semilla)
    grupo_a = np.asarray(a, dtype=float)
    grupo_b = np.asarray(b, dtype=float)
    diferencias = np.empty(repeticiones)
    for i in range(repeticiones):
        # Se sacan muestras al azar con repetición de cada grupo y se comparan
        muestra_a = azar.choice(grupo_a, len(grupo_a))
        muestra_b = azar.choice(grupo_b, len(grupo_b))
        diferencias[i] = estadistico(muestra_a) - estadistico(muestra_b)
    return np.percentile(diferencias, [2.5, 97.5])


# Contrasta una hipótesis: si el intervalo no incluye el 0 se apoya; si lo incluye no hay evidencia
def contrastar(hipotesis, metrica, grupo_a, a, grupo_b, b, estadistico, sentido="mayor"):
    fila = {"hipotesis": hipotesis, "metrica": metrica, "grupo_a": grupo_a, "n_a": len(a), "grupo_b": grupo_b,
            "n_b": len(b)}

    if len(a) < config.MUESTRA_MINIMA or len(b) < config.MUESTRA_MINIMA:
        fila.update({
            "valor_a": np.nan, "valor_b": np.nan, "diferencia": np.nan,
            "ic95_inferior": np.nan, "ic95_superior": np.nan,
            "conclusion": "EVIDENCIA INSUFICIENTE",
            "explicacion": f"Hacen falta al menos {config.MUESTRA_MINIMA} casos en cada grupo.",
        })
        return fila

    valor_a = estadistico(np.asarray(a, dtype=float))
    valor_b = estadistico(np.asarray(b, dtype=float))
    inferior, superior = bootstrap_diferencia(a, b, estadistico)

    if sentido == "mayor":
        se_cumple = inferior > 0
    else:
        se_cumple = superior < 0

    if se_cumple:
        conclusion = "APOYADA"
        explicacion = "El intervalo del 95 % no incluye el 0: la diferencia es consistente en los remuestreos."
    elif inferior <= 0 <= superior:
        conclusion = "EVIDENCIA INSUFICIENTE"
        explicacion = "El intervalo del 95 % incluye el 0: la diferencia podría deberse al azar."
    else:
        conclusion = "NO APOYADA"
        explicacion = "La diferencia va en sentido contrario al planteado."

    fila.update({
        "valor_a": round(valor_a, 4),
        "valor_b": round(valor_b, 4),
        "diferencia": round(valor_a - valor_b, 4),
        "ic95_inferior": round(inferior, 4),
        "ic95_superior": round(superior, 4),
        "conclusion": conclusion,
        "explicacion": explicacion,
    })
    return fila


# Las tres hipótesis: importe Custom, cancelaciones Custom y crecimiento frente al año anterior
def hipotesis(datos):
    pedidos = datos["pedidos"]
    pedidos_venta, lineas_venta = ventas(datos)
    cerrados = pedidos[pedidos["estado"] != "BORRADOR"]

    # H1: importe de Custom frente a estándar
    importes_custom = pedidos_venta.loc[pedidos_venta["tipo_pedido"] == "CUSTOM", "importe"]
    importes_estandar = pedidos_venta.loc[pedidos_venta["tipo_pedido"] == "ESTANDAR", "importe"]
    h1 = contrastar("H1. La mediana del importe de un pedido Custom es mayor que la de un pedido estándar",
                    "mediana del importe por pedido (EUR)", "CUSTOM", importes_custom, "ESTANDAR",
                    importes_estandar, np.median)

    # H2: cancelaciones de Custom frente a estándar (1 = cancelado, 0 = no)
    cancelado = (cerrados["estado"] == "CANCELADO").astype(float)
    cancelados_custom = cancelado[cerrados["tipo_pedido"] == "CUSTOM"]
    cancelados_estandar = cancelado[cerrados["tipo_pedido"] == "ESTANDAR"]
    h2 = contrastar("H2. Los pedidos Custom se cancelan con más frecuencia que los estándar",
                    "proporción de cancelados entre pedidos cerrados", "CUSTOM", cancelados_custom,
                    "ESTANDAR", cancelados_estandar, np.mean)

    # H3: últimos 3 meses completos frente a los mismos meses del año anterior
    meses = ventas_por_periodo(datos)
    ultimos_3 = meses[meses["mes_completo"]].tail(3)
    mismos_meses_anio_anterior = (pd.PeriodIndex(ultimos_3["mes"], freq="M") - 12).astype(str)
    anio_anterior = meses[meses["mes"].isin(mismos_meses_anio_anterior)]
    importes_ahora = pedidos_venta[pedidos_venta["periodo"].isin(ultimos_3["mes"])]["importe"]
    importes_antes = pedidos_venta[pedidos_venta["periodo"].isin(anio_anterior["mes"])]["importe"]
    # Si no hay año anterior completo se deja vacío para que salga evidencia insuficiente
    if len(anio_anterior) < len(ultimos_3) or len(ultimos_3) < 3:
        importes_antes = importes_antes.iloc[:0]
    h3 = contrastar("H3. El importe medio por pedido de los últimos 3 meses supera al de los mismos meses del año "
                    "anterior", "media del importe por pedido (EUR)", "últimos 3 meses", importes_ahora,
                    "mismos meses año anterior", importes_antes, np.mean)

    tabla = pd.DataFrame([h1, h2, h3])
    return con_metadatos(tabla, "hipotesis", datos, filtros_usados(datos), len(pedidos), "hipotesis")


# Frases con lo que no se puede afirmar con estos datos
def limitaciones(datos):
    pedidos_venta, lineas_venta = ventas(datos)
    meses = datos["pedidos"]["periodo"].nunique()
    frases = [
        "Una diferencia entre grupos no demuestra que una variable cause la otra: solo describe lo observado.",
        "No puede calcularse beneficio ni margen: el contrato de datos no incluye coste unitario.",
        "El stock es una foto en la fecha de corte; no permite saber cuánto stock hubo en meses anteriores.",
    ]
    if datos["origen"] != "REAL":
        frases.append("Los datos son SINTÉTICOS: sirven para probar los métodos, no son evidencia de clientes reales.")
    if len(pedidos_venta) < 30:
        frases.append(f"Con solo {len(pedidos_venta)} pedidos de venta no se pueden generalizar tendencias ni "
                        "comparar grupos con fiabilidad.")
    if meses < 13:
        frases.append(f"Con {meses} meses de histórico no se puede medir estacionalidad ni comparar con el año "
                        "anterior.")
    tabla = pd.DataFrame({"no_puede_afirmarse": frases})
    return con_metadatos(tabla, "limitaciones", datos, filtros_usados(datos), len(pedidos_venta), "limitaciones")


# Compara los KPIs del periodo actual (el de los filtros o, si no hay, el último mes completo)
# con los del periodo anterior de la misma duración
def comparar_periodo_anterior(datos, filtros=None):
    filtros = completar_filtros(filtros)

    # Periodo actual
    if filtros["fecha_desde"] is not None and filtros["fecha_hasta"] is not None:
        desde = pd.Timestamp(filtros["fecha_desde"])
        hasta = pd.Timestamp(filtros["fecha_hasta"])
    else:
        por_mes = ventas_por_periodo(datos)
        meses_completos = por_mes[por_mes["mes_completo"]]
        if meses_completos.empty:
            ultimo_mes = por_mes["mes"].iloc[-1]
        else:
            ultimo_mes = meses_completos["mes"].iloc[-1]
        ultimo_mes = pd.Period(ultimo_mes, freq="M")
        desde = ultimo_mes.start_time
        hasta = ultimo_mes.end_time.normalize()

    # Periodo anterior: si son meses enteros se restan meses, si no se restan días
    empieza_a_principio_de_mes = desde.is_month_start
    acaba_a_final_de_mes = (hasta + pd.Timedelta(days=1)).is_month_start
    anterior_hasta = desde - pd.Timedelta(days=1)
    if empieza_a_principio_de_mes and acaba_a_final_de_mes:
        meses = (hasta.to_period("M") - desde.to_period("M")).n + 1
        anterior_desde = desde - pd.DateOffset(months=meses)
    else:
        dias = (hasta - desde).days
        anterior_desde = anterior_hasta - pd.Timedelta(days=dias)

    filtros_actual = dict(filtros)
    filtros_actual["fecha_desde"] = desde
    filtros_actual["fecha_hasta"] = hasta
    filtros_anterior = dict(filtros)
    filtros_anterior["fecha_desde"] = anterior_desde
    filtros_anterior["fecha_hasta"] = anterior_hasta

    kpis_actual = calcular_kpis(aplicar_filtros(datos, filtros_actual))
    kpis_anterior = calcular_kpis(aplicar_filtros(datos, filtros_anterior))

    actual = kpis_actual[["kpi", "valor", "unidad"]].rename(columns={"valor": "actual"})
    anterior = kpis_anterior[["kpi", "valor"]].rename(columns={"valor": "anterior"})
    tabla = actual.merge(anterior, on="kpi", validate="one_to_one")
    tabla = tabla[tabla["kpi"].isin(KPIS_COMPARABLES)].reset_index(drop=True)

    anterior_sin_ceros = tabla["anterior"].replace(0, np.nan)
    tabla["variacion_pct"] = ((tabla["actual"] - tabla["anterior"]) / anterior_sin_ceros * 100).round(2)
    tabla["periodo_actual"] = desde.strftime("%Y-%m-%d") + " a " + hasta.strftime("%Y-%m-%d")
    tabla["periodo_anterior"] = anterior_desde.strftime("%Y-%m-%d") + " a " + anterior_hasta.strftime("%Y-%m-%d")
    return con_metadatos(tabla, "comparacion_periodo_anterior", datos, filtros, len(datos["pedidos"]),
                        "comparar_periodo_anterior")


# Nombre de un clúster según su centro (variables escaladas: mayor que 0 es por encima de la media)
def nombrar_cluster(centro):
    if centro["recency_dias"] > 0.5:
        return "Inactivos o en riesgo"
    if centro["monetary"] > 0.5 and centro["frequency"] > 0.5:
        return "Grandes cuentas recurrentes"
    if centro["frequency"] > 0.5:
        return "Compradores frecuentes de estándar"
    if centro["porcentaje_custom"] > 0.5:
        return "Compradores de personalización"
    if centro["monetary"] < 0 and centro["frequency"] < 0:
        return "Ocasionales de bajo gasto"
    return "Regulares"


# Pone a cada tabla de clústeres su información de linaje
def marcar_tablas_cluster(tablas, datos, num_clientes):
    for nombre in ("evaluacion", "perfil", "asignacion", "comparacion_rfm"):
        con_metadatos(tablas[nombre], "clusters_" + nombre, datos, filtros_usados(datos), num_clientes,
                        "clustering_clientes")


# KMeans de clientes: prueba k de 2 a 5, se queda con el de mayor silhouette y describe cada grupo
def clustering_clientes(datos):
    rfm = clientes_rfm(datos)
    compradores = rfm[rfm["frequency"] > 0].dropna(subset=VARIABLES_CLUSTER).reset_index(drop=True)

    if len(compradores) < config.MINIMO_CLIENTES_CLUSTER:
        vacio = {
            "evaluacion": pd.DataFrame(),
            "perfil": pd.DataFrame(),
            "asignacion": pd.DataFrame(),
            "comparacion_rfm": pd.DataFrame(),
        }
        marcar_tablas_cluster(vacio, datos, len(compradores))
        vacio["estado"] = (f"NO CALCULABLE: hay {len(compradores)} clientes con compras y hacen falta al menos "
                            f"{config.MINIMO_CLIENTES_CLUSTER}. Usar el histórico sintético para demostrar el método.")
        return vacio

    # Logaritmo en pedidos y gasto para que los clientes grandes no lo dominen todo, y después se escala
    variables = compradores[VARIABLES_CLUSTER].copy()
    variables["frequency"] = np.log1p(variables["frequency"])
    variables["monetary"] = np.log1p(variables["monetary"])
    escaladas = StandardScaler().fit_transform(variables)

    # Se prueba cada k y se mide la silhouette
    pruebas = []
    for k in config.VALORES_K:
        if k >= len(compradores):
            continue
        modelo = KMeans(n_clusters=k, n_init=10, random_state=config.SEMILLA).fit(escaladas)
        nota = silhouette_score(escaladas, modelo.labels_)
        pruebas.append({"k": k, "silhouette": round(nota, 4), "inercia": round(modelo.inertia_, 2)})
    evaluacion = pd.DataFrame(pruebas)
    fila_mejor = evaluacion["silhouette"].idxmax()
    mejor_k = int(evaluacion.loc[fila_mejor, "k"])
    evaluacion["elegido"] = evaluacion["k"] == mejor_k

    # Modelo final con el mejor k y un nombre para cada grupo
    modelo = KMeans(n_clusters=mejor_k, n_init=10, random_state=config.SEMILLA).fit(escaladas)
    compradores["cluster"] = modelo.labels_
    centros = pd.DataFrame(modelo.cluster_centers_, columns=VARIABLES_CLUSTER)
    nombres = {}
    for numero_cluster, centro in centros.iterrows():
        nombre = nombrar_cluster(centro)
        # Si dos grupos se llaman igual, al segundo se le pone un 2, al tercero un 3...
        repetidos = 0
        for nombre_puesto in nombres.values():
            if nombre_puesto.startswith(nombre):
                repetidos += 1
        if repetidos > 0:
            nombre = f"{nombre} {repetidos + 1}"
        nombres[numero_cluster] = nombre
    compradores["nombre_cluster"] = compradores["cluster"].map(nombres)

    # Perfil medio de cada grupo
    total_ingresos = compradores["monetary"].sum()
    perfil = compradores.groupby(["cluster", "nombre_cluster"]).agg(
        clientes=("id_cliente", "count"),
        recency_media_dias=("recency_dias", "mean"),
        pedidos_medios=("frequency", "mean"),
        gasto_medio=("monetary", "mean"),
        gasto_mediano=("monetary", "median"),
        porcentaje_custom_medio=("porcentaje_custom", "mean"),
        ingresos=("monetary", "sum"),
    ).reset_index()
    perfil["peso_clientes_pct"] = (perfil["clientes"] / len(compradores) * 100).round(2)
    perfil["peso_ingresos_pct"] = (perfil["ingresos"] / total_ingresos * 100).round(2)
    perfil = perfil.round(2)

    # Cuántos clientes de cada segmento RFM caen en cada clúster
    comparacion = pd.crosstab(compradores["nombre_cluster"], compradores["segmento"])
    comparacion = comparacion.reset_index().rename(columns={"nombre_cluster": "cluster"})

    columnas = ["id_cliente", "tipo_cliente", "cluster", "nombre_cluster", "segmento"] + VARIABLES_CLUSTER
    asignacion = compradores[columnas]

    resultado = {
        "evaluacion": evaluacion,
        "perfil": perfil,
        "asignacion": asignacion,
        "comparacion_rfm": comparacion,
        "estado": (f"CALCULADO con {len(compradores)} clientes y k = {mejor_k} (mayor silhouette). "
                    "Un clúster es un grupo matemático de clientes parecidos en estas 4 variables; no equivale "
                    "automáticamente a un segmento comercial."),
    }
    marcar_tablas_cluster(resultado, datos, len(compradores))
    return resultado
