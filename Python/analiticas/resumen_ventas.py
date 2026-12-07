# Visión general de las ventas: pedidos únicos, ventas por mes, importe de cada pedido,
# Custom frente a estándar, tabla de KPIs y comparación con el periodo anterior

import numpy as np
import pandas as pd

import config
from analiticas.base import completar_filtros, con_metadatos, dividir, filtros_usados, ventas
from analiticas.preparacion import aplicar_filtros


# KPIs que se comparan con el periodo anterior
KPIS_COMPARABLES = ["ingresos_validos", "pares_vendidos", "pedidos_confirmados", "ticket_medio"]


# Resultado 01: un pedido por fila
def pedidos_unicos(datos):
    pedidos = datos["pedidos"].copy() #copy hace una copia para no modificar la tabla original
    return con_metadatos(pedidos, "01_pedidos_unicos", datos, filtros_usados(datos), len(datos["lineas"]), "pedidos_unicos")


# Resultado 02: ingresos, pares y pedidos por mes con variación mensual, media móvil e interanual
def ventas_por_periodo(datos):
    pedidos_venta, lineas_venta = ventas(datos)
    fechas = datos["pedidos"]["fecha_pedido"]
    meses = pd.period_range(fechas.min(), fechas.max(), freq="M") #period_range crea la lista de todos los meses entre la primera y la última fecha

    # Cada venta cuenta en el mes de su fecha de reconocimiento del ingreso (config)
    fecha_ingreso = pedidos_venta[config.FECHA_RECONOCIMIENTO_INGRESO]
    mes_de_cada_pedido = fecha_ingreso.dt.to_period("M").rename("mes") #to_period("M") convierte cada fecha en su mes y rename le pone de nombre mes
    por_mes = pedidos_venta.groupby(mes_de_cada_pedido).agg(ingresos=("importe", "sum"), pares=("pares", "sum"), pedidos=("id_pedido", "nunique"), #groupby agrupa por mes y agg calcula la suma o el recuento de cada grupo
    )
    # Los meses sin ventas salen con 0
    por_mes = por_mes.reindex(meses, fill_value=0) #reindex añade los meses que faltan y los rellena con 0
    por_mes.index.name = "mes"

    por_mes["ingresos"] = por_mes["ingresos"].round(2)
    pedidos_sin_ceros = por_mes["pedidos"].replace(0, np.nan) #cambia los 0 por vacío para no dividir entre cero
    por_mes["ticket_medio"] = (por_mes["ingresos"] / pedidos_sin_ceros).round(2)
    por_mes["variacion_mensual_pct"] = (por_mes["ingresos"].pct_change() * 100).round(2) #pct_change calcula cuánto ha cambiado respecto al mes anterior
    por_mes["media_movil_3_previos"] = por_mes["ingresos"].shift(1).rolling(3).mean().round(2) #shift(1) baja los datos un mes y rolling(3) hace la media de 3 en 3

    hace_un_anio = por_mes["ingresos"].shift(12) #shift(12) da el valor del mismo mes del año anterior
    hace_un_anio_sin_ceros = hace_un_anio.replace(0, np.nan)
    por_mes["variacion_interanual_pct"] = ((por_mes["ingresos"] - hace_un_anio) / hace_un_anio_sin_ceros * 100).round(2)

    # Un mes está completo si termina antes de la fecha de corte
    meses_completos = []
    for mes in por_mes.index:
        meses_completos.append(mes.end_time < datos["fecha_corte"]) #end_time es el último instante del mes
    por_mes["mes_completo"] = meses_completos

    por_mes = por_mes.reset_index() #reset_index pasa el índice (el mes) a ser una columna normal
    por_mes["mes"] = por_mes["mes"].astype(str) #astype cambia el tipo de la columna, aquí a texto
    return con_metadatos(por_mes, "02_ventas_por_periodo", datos, filtros_usados(datos), len(pedidos_venta), "ventas_por_periodo")


# Resultado 05: pedidos, pares, ingresos y cancelaciones de cada tipo de pedido
def custom_vs_estandar(datos):
    pedidos = datos["pedidos"]
    filas = []
    for tipo in config.TIPOS_PEDIDO:
        pedidos_del_tipo = pedidos[pedidos["tipo_pedido"] == tipo]
        vendidos = pedidos_del_tipo[pedidos_del_tipo["es_venta"]]
        cancelados = int((pedidos_del_tipo["estado"] == "CANCELADO").sum()) #al sumar True y False se cuentan los True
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
    return con_metadatos(tabla, "05_custom_vs_estandar", datos, filtros_usados(datos), len(pedidos), "custom_vs_estandar")


# % de ingresos que se lleva el 20 % de elementos que más facturan
def participacion_top(serie, fraccion=0.2):
    serie = serie.sort_values(ascending=False) #sort_values ordena de mayor a menor
    total = serie.sum()
    if not total or serie.empty:
        return np.nan
    cuantos = int(np.ceil(len(serie) * fraccion)) #ceil redondea siempre hacia arriba
    if cuantos < 1:
        cuantos = 1
    return round(serie.iloc[:cuantos].sum() / total * 100, 2) #iloc coge filas por su posición, aquí las primeras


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
    ingresos_por_modelo = lineas_venta.groupby("id_modelo")["importe_linea"].sum() #groupby agrupa por modelo y suma los ingresos de cada uno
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
        ("clientes_compradores", int(pedidos_venta["id_cliente"].nunique()), "clientes", #nunique cuenta los valores distintos
        "clientes distintos con algún pedido de venta", "-"),
        ("pareto_top20_modelos_pct", participacion_top(ingresos_por_modelo), "%",
        "ingresos del 20 % de modelos que más facturan / ingresos válidos", "ingresos válidos"),
        ("pareto_top20_clientes_pct", participacion_top(ingresos_por_cliente), "%",
        "ingresos del 20 % de clientes que más compran / ingresos válidos", "ingresos válidos"),
    ]
    tabla = pd.DataFrame(filas, columns=["kpi", "valor", "unidad", "formula", "denominador"])
    return con_metadatos(tabla, "kpis", datos, filtros_usados(datos), len(pedidos), "calcular_kpis")


# Importe de cada pedido de venta, para ver su distribución
def importes_por_pedido(datos):
    pedidos_venta, lineas_venta = ventas(datos)
    tabla = pedidos_venta[["id_pedido", "tipo_pedido", "fecha_pedido", "pares", "importe"]].copy()
    return con_metadatos(tabla, "importes_por_pedido", datos, filtros_usados(datos), len(pedidos_venta), "importes_por_pedido")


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
            ultimo_mes = meses_completos["mes"].iloc[-1] #iloc[-1] coge la última fila
        ultimo_mes = pd.Period(ultimo_mes, freq="M") #Period representa un mes entero
        desde = ultimo_mes.start_time #start_time es el primer instante del mes
        hasta = ultimo_mes.end_time.normalize() #normalize quita la hora y deja el último día a las 00:00

    # Periodo anterior: si son meses enteros se restan meses, si no se restan días
    empieza_a_principio_de_mes = desde.is_month_start #is_month_start es True si la fecha es el día 1 del mes
    acaba_a_final_de_mes = (hasta + pd.Timedelta(days=1)).is_month_start
    anterior_hasta = desde - pd.Timedelta(days=1)
    if empieza_a_principio_de_mes and acaba_a_final_de_mes:
        meses = (hasta.to_period("M") - desde.to_period("M")).n + 1 #.n da el número de meses entre las dos fechas
        anterior_desde = desde - pd.DateOffset(months=meses) #DateOffset resta meses de calendario, no días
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

    actual = kpis_actual[["kpi", "valor", "unidad"]].rename(columns={"valor": "actual"}) #rename cambia el nombre de la columna
    anterior = kpis_anterior[["kpi", "valor"]].rename(columns={"valor": "anterior"})
    tabla = actual.merge(anterior, on="kpi", validate="one_to_one") #merge une las dos tablas por kpi, como un JOIN de SQL
    tabla = tabla[tabla["kpi"].isin(KPIS_COMPARABLES)].reset_index(drop=True) #isin se queda con los kpis de la lista y drop=True tira el índice viejo

    anterior_sin_ceros = tabla["anterior"].replace(0, np.nan)
    tabla["variacion_pct"] = ((tabla["actual"] - tabla["anterior"]) / anterior_sin_ceros * 100).round(2)
    tabla["periodo_actual"] = desde.strftime("%Y-%m-%d") + " a " + hasta.strftime("%Y-%m-%d")
    tabla["periodo_anterior"] = anterior_desde.strftime("%Y-%m-%d") + " a " + anterior_hasta.strftime("%Y-%m-%d")
    return con_metadatos(tabla, "comparacion_periodo_anterior", datos, filtros, len(datos["pedidos"]), "comparar_periodo_anterior")
