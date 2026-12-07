# Estadística: medidas descriptivas (media, mediana, percentiles...), contraste de las tres hipótesis
# con bootstrap y lista de lo que no se puede afirmar con estos datos

import numpy as np
import pandas as pd

import config
from analiticas.base import con_metadatos, filtros_usados, ventas
from analiticas.resumen_ventas import ventas_por_periodo


# Estadísticos de una serie: media, mediana, moda, desviación, percentiles e IQR
def describir(serie):
    serie = serie.dropna() #dropna quita los valores vacíos
    if serie.empty:
        return {}
    modas = serie.mode() #mode devuelve el valor o los valores que más se repiten
    q1 = serie.quantile(0.25) #quantile(0.25) es el percentil 25 (Q1)
    q3 = serie.quantile(0.75)
    media = serie.mean()
    mediana = serie.median()

    # Si todos los valores se repiten igual no hay moda
    if len(modas) < len(serie):
        moda = round(modas.iloc[0], 2) #iloc[0] coge el primer valor
    else:
        moda = np.nan

    if len(serie) > 1:
        desviacion = round(serie.std(), 2) #std es la desviación típica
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
                fila.update(resumen) #update añade al diccionario los datos del resumen
                filas.append(fila)
    tabla = pd.DataFrame(filas)
    return con_metadatos(tabla, "estadisticos", datos, filtros_usados(datos), len(pedidos), "estadisticos")


# Intervalo de confianza del 95 % de la diferencia entre dos grupos por bootstrap
def bootstrap_diferencia(a, b, estadistico, semilla=config.SEMILLA, repeticiones=config.REPETICIONES_BOOTSTRAP):
    azar = np.random.default_rng(semilla) #default_rng crea un generador de números al azar con semilla, así sale siempre igual
    grupo_a = np.asarray(a, dtype=float) #asarray convierte la lista en un array de numpy con decimales
    grupo_b = np.asarray(b, dtype=float)
    diferencias = np.empty(repeticiones) #empty crea un array con hueco para todas las repeticiones
    for i in range(repeticiones):
        # Se sacan muestras al azar con repetición de cada grupo y se comparan
        muestra_a = azar.choice(grupo_a, len(grupo_a)) #choice saca valores al azar con repetición
        muestra_b = azar.choice(grupo_b, len(grupo_b))
        diferencias[i] = estadistico(muestra_a) - estadistico(muestra_b)
    return np.percentile(diferencias, [2.5, 97.5]) #los percentiles 2,5 y 97,5 son los extremos del intervalo del 95 %


# Contrasta una hipótesis: si el intervalo no incluye el 0 se apoya; si lo incluye no hay evidencia
def contrastar(hipotesis, metrica, grupo_a, a, grupo_b, b, estadistico, sentido="mayor"):
    fila = {"hipotesis": hipotesis, "metrica": metrica, "grupo_a": grupo_a, "n_a": len(a), "grupo_b": grupo_b, "n_b": len(b)}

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
    importes_custom = pedidos_venta.loc[pedidos_venta["tipo_pedido"] == "CUSTOM", "importe"] #loc filtra las filas Custom y coge solo la columna importe
    importes_estandar = pedidos_venta.loc[pedidos_venta["tipo_pedido"] == "ESTANDAR", "importe"]
    h1 = contrastar("H1. La mediana del importe de un pedido Custom es mayor que la de un pedido estándar", "mediana del importe por pedido (EUR)", "CUSTOM", importes_custom, "ESTANDAR", importes_estandar, np.median) #np.median va sin paréntesis: se pasa la función para que contrastar la use dentro

    # H2: cancelaciones de Custom frente a estándar (1 = cancelado, 0 = no)
    cancelado = (cerrados["estado"] == "CANCELADO").astype(float) #astype(float) pasa True a 1.0 y False a 0.0
    cancelados_custom = cancelado[cerrados["tipo_pedido"] == "CUSTOM"]
    cancelados_estandar = cancelado[cerrados["tipo_pedido"] == "ESTANDAR"]
    h2 = contrastar("H2. Los pedidos Custom se cancelan con más frecuencia que los estándar", "proporción de cancelados entre pedidos cerrados", "CUSTOM", cancelados_custom, "ESTANDAR", cancelados_estandar, np.mean)

    # H3: últimos 3 meses completos frente a los mismos meses del año anterior
    meses = ventas_por_periodo(datos)
    ultimos_3 = meses[meses["mes_completo"]].tail(3) #tail(3) coge las 3 últimas filas
    mismos_meses_anio_anterior = (pd.PeriodIndex(ultimos_3["mes"], freq="M") - 12).astype(str) #restar 12 a un mes da el mismo mes del año anterior
    anio_anterior = meses[meses["mes"].isin(mismos_meses_anio_anterior)]
    importes_ahora = pedidos_venta[pedidos_venta["periodo"].isin(ultimos_3["mes"])]["importe"]
    importes_antes = pedidos_venta[pedidos_venta["periodo"].isin(anio_anterior["mes"])]["importe"]
    # Si no hay año anterior completo se deja vacío para que salga evidencia insuficiente
    if len(anio_anterior) < len(ultimos_3) or len(ultimos_3) < 3:
        importes_antes = importes_antes.iloc[:0] #iloc[:0] deja la serie vacía
    h3 = contrastar("H3. El importe medio por pedido de los últimos 3 meses supera al de los mismos meses del año " "anterior", "media del importe por pedido (EUR)", "últimos 3 meses", importes_ahora, "mismos meses año anterior", importes_antes, np.mean)

    tabla = pd.DataFrame([h1, h2, h3])
    return con_metadatos(tabla, "hipotesis", datos, filtros_usados(datos), len(pedidos), "hipotesis")


# Frases con lo que no se puede afirmar con estos datos
def limitaciones(datos):
    pedidos_venta, lineas_venta = ventas(datos)
    meses = datos["pedidos"]["periodo"].nunique() #nunique cuenta los meses distintos
    frases = [
        "Una diferencia entre grupos no demuestra que una variable cause la otra: solo describe lo observado.",
        "No puede calcularse beneficio ni margen: el contrato de datos no incluye coste unitario.",
        "El stock es una foto en la fecha de corte; no permite saber cuánto stock hubo en meses anteriores.",
    ]
    if datos["origen"] != "REAL":
        frases.append("Los datos son SINTÉTICOS: sirven para probar los métodos, no son evidencia de clientes reales.")
    if len(pedidos_venta) < 30:
        frases.append(f"Con solo {len(pedidos_venta)} pedidos de venta no se pueden generalizar tendencias ni " "comparar grupos con fiabilidad.")
    if meses < 13:
        frases.append(f"Con {meses} meses de histórico no se puede medir estacionalidad ni comparar con el año " "anterior.")
    tabla = pd.DataFrame({"no_puede_afirmarse": frases})
    return con_metadatos(tabla, "limitaciones", datos, filtros_usados(datos), len(pedidos_venta), "limitaciones")
