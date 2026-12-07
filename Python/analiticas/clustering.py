# Agrupa a los clientes con KMeans según su RFM y su % de pedidos Custom,
# elige el número de grupos con la silhouette y pone un nombre a cada grupo

import numpy as np
import pandas as pd

from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

import config
from analiticas.base import con_metadatos, filtros_usados
from analiticas.clientes import clientes_rfm


# Variables con las que se agrupan los clientes
VARIABLES_CLUSTER = ["recency_dias", "frequency", "monetary", "porcentaje_custom"]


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
        con_metadatos(tablas[nombre], "clusters_" + nombre, datos, filtros_usados(datos), num_clientes, "clustering_clientes")


# KMeans de clientes: prueba k de 2 a 5, se queda con el de mayor silhouette y describe cada grupo
def clustering_clientes(datos):
    rfm = clientes_rfm(datos)
    compradores = rfm[rfm["frequency"] > 0].dropna(subset=VARIABLES_CLUSTER).reset_index(drop=True) #dropna quita las filas que tienen vacíos en esas columnas

    if len(compradores) < config.MINIMO_CLIENTES_CLUSTER:
        vacio = {
            "evaluacion": pd.DataFrame(),
            "perfil": pd.DataFrame(),
            "asignacion": pd.DataFrame(),
            "comparacion_rfm": pd.DataFrame(),
        }
        marcar_tablas_cluster(vacio, datos, len(compradores))
        vacio["estado"] = (f"NO CALCULABLE: hay {len(compradores)} clientes con compras y hacen falta al menos " f"{config.MINIMO_CLIENTES_CLUSTER}. Usar el histórico sintético para demostrar el método.")
        return vacio

    # Logaritmo en pedidos y gasto para que los clientes grandes no lo dominen todo, y después se escala
    variables = compradores[VARIABLES_CLUSTER].copy()
    variables["frequency"] = np.log1p(variables["frequency"]) #log1p es el logaritmo de (1 + x), así el 0 no da error
    variables["monetary"] = np.log1p(variables["monetary"])
    escaladas = StandardScaler().fit_transform(variables) #StandardScaler pone todas las variables en la misma escala (media 0 y desviación 1)

    # Se prueba cada k y se mide la silhouette
    pruebas = []
    for k in config.VALORES_K:
        if k >= len(compradores):
            continue
        modelo = KMeans(n_clusters=k, n_init=10, random_state=config.SEMILLA).fit(escaladas) #KMeans agrupa los clientes en k grupos; random_state hace que salga siempre igual
        nota = silhouette_score(escaladas, modelo.labels_) #silhouette da una nota de -1 a 1 de lo bien separados que están los grupos
        pruebas.append({"k": k, "silhouette": round(nota, 4), "inercia": round(modelo.inertia_, 2)}) #inertia_ mide lo juntos que están los clientes de cada grupo
    evaluacion = pd.DataFrame(pruebas)
    fila_mejor = evaluacion["silhouette"].idxmax() #idxmax da la fila con la silhouette más alta
    mejor_k = int(evaluacion.loc[fila_mejor, "k"]) #loc coge una celda por su fila y su columna
    evaluacion["elegido"] = evaluacion["k"] == mejor_k

    # Modelo final con el mejor k y un nombre para cada grupo
    modelo = KMeans(n_clusters=mejor_k, n_init=10, random_state=config.SEMILLA).fit(escaladas)
    compradores["cluster"] = modelo.labels_ #labels_ dice a qué grupo ha ido cada cliente
    centros = pd.DataFrame(modelo.cluster_centers_, columns=VARIABLES_CLUSTER) #cluster_centers_ es el cliente medio de cada grupo
    nombres = {}
    for numero_cluster, centro in centros.iterrows(): #recorrer un DataFrame fila a fila.
        nombre = nombrar_cluster(centro)
        # Si dos grupos se llaman igual, al segundo se le pone un 2, al tercero un 3...
        repetidos = 0
        for nombre_puesto in nombres.values():
            if nombre_puesto.startswith(nombre): #startswith mira si el texto empieza por ese nombre
                repetidos += 1
        if repetidos > 0:
            nombre = f"{nombre} {repetidos + 1}"
        nombres[numero_cluster] = nombre
    compradores["nombre_cluster"] = compradores["cluster"].map(nombres) #map cambia cada número de grupo por su nombre

    # Perfil medio de cada grupo
    total_ingresos = compradores["monetary"].sum()
    perfil = compradores.groupby(["cluster", "nombre_cluster"]).agg( #groupby agrupa por clúster y agg calcula las medias de cada uno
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
    comparacion = pd.crosstab(compradores["nombre_cluster"], compradores["segmento"]) #crosstab cuenta cuántos clientes hay en cada combinación de clúster y segmento
    comparacion = comparacion.reset_index().rename(columns={"nombre_cluster": "cluster"})

    columnas = ["id_cliente", "tipo_cliente", "cluster", "nombre_cluster", "segmento"] + VARIABLES_CLUSTER
    asignacion = compradores[columnas]

    resultado = {
        "evaluacion": evaluacion,
        "perfil": perfil,
        "asignacion": asignacion,
        "comparacion_rfm": comparacion,
        "estado": (f"CALCULADO con {len(compradores)} clientes y k = {mejor_k} (mayor silhouette). " "Un clúster es un grupo matemático de clientes parecidos en estas 4 variables; no equivale " "automáticamente a un segmento comercial."),
    }
    marcar_tablas_cluster(resultado, datos, len(compradores))
    return resultado
