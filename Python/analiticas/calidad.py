# Comprobaciones de que los datos son fiables: semáforo de calidad por tabla, incidencias por regla,
# valores atípicos (anomalías) y conciliación de las cifras de Python con las de SQL

import numpy as np
import pandas as pd

import config
from analiticas.base import con_metadatos, filtros_usados, ventas


# Estado de calidad de una tabla
def estado_calidad(fila):
    if fila["bloqueante"] > 0:
        return "BLOQUEADO"
    if fila["filas_rechazadas"] > 0:
        return "CON RECHAZOS"
    return "CORRECTO"


# Cuántas incidencias de cada tabla cumplen una condición
def contar_por_tabla(incidencias, condicion):
    return incidencias[condicion].groupby("tabla").size() #size cuenta cuántas filas hay en cada grupo


# Resultado 09: semáforo de calidad por tabla. Además del recuento por gravedad, separa los duplicados por clave,
# las referencias sin resolver y los importes no válidos, y añade las celdas nulas.
# porcentaje_calidad es la tasa de integridad: % de filas que pasan todas las reglas
def calidad_datos(resumen, incidencias):
    conteo = incidencias.pivot_table(index="tabla", columns="gravedad", values="regla", aggfunc="count", fill_value=0) #pivot_table cuenta incidencias: tablas en filas y gravedades en columnas
    tabla = resumen.merge(conteo, left_on="tabla", right_index=True, how="left") #une la columna tabla del resumen con el índice del conteo
    for gravedad in ("BLOQUEANTE", "RECUPERABLE", "ADVERTENCIA"):
        if gravedad in tabla: #mira si existe esa columna en la tabla
            tabla[gravedad.lower()] = tabla[gravedad].fillna(0).astype(int) #rellenar los valores nulos con 0 y pasarlo a entero
        else:
            tabla[gravedad.lower()] = 0

    # Tipos de problema: duplicados (reglas 02 y 11 de copias), referencias (regla 03 y cruces sin pareja)
    # e importes (regla 06 de precios y regla 12 de totales que no cuadran)
    descripcion = incidencias["descripcion"].fillna("") #rellenar los valores nulos
    es_duplicado = descripcion.str.contains("repetida|duplicad", case=False) #str.contains mira si el texto tiene alguna de esas palabras (| significa "o")
    es_referencia = (incidencias["regla"] == "03") | descripcion.str.contains("sin correspondencia")
    es_importe = (incidencias["regla"] == "06") | descripcion.str.contains("total no coincide")
    tipos = {
        "duplicados_clave": es_duplicado,
        "referencias_sin_resolver": es_referencia,
        "importes_no_validos": es_importe,
    }
    for nombre, condicion in tipos.items():
        cuantos = contar_por_tabla(incidencias, condicion)
        tabla[nombre] = tabla["tabla"].map(cuantos).fillna(0).astype(int) #map busca cuántas tiene cada tabla y fillna pone 0 si no tiene ninguna

    if tabla.empty:
        tabla["estado"] = []
    else:
        tabla["estado"] = tabla.apply(estado_calidad, axis=1) #apply aplica la función a cada fila (axis=1)
    return tabla[["tabla", "filas_entrada", "filas_validas", "filas_rechazadas", "porcentaje_calidad", "celdas_nulas", "duplicados_clave", "referencias_sin_resolver", "importes_no_validos", "bloqueante", "recuperable", "advertencia", "estado"]]


# Cuenta las incidencias por regla, gravedad y tabla
def incidencias_por_regla(incidencias):
    conteo = incidencias.groupby(["regla", "gravedad", "tabla", "descripcion"]).size() #groupby agrupa y size cuenta cuántas incidencias hay de cada tipo
    conteo = conteo.rename("registros").reset_index() #rename pone nombre a la serie y reset_index la pasa a tabla
    return conteo.sort_values(["regla", "tabla"])


# Límites inferior y superior para atípicos con el método IQR
def limites_iqr(serie):
    q1 = serie.quantile(0.25) #quantile(0.25) es el percentil 25 (Q1)
    q3 = serie.quantile(0.75) #quantile(0.75) es el percentil 75 (Q3)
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
            for _, pedido in pedidos[fuera].iterrows(): #recorrer un DataFrame fila a fila.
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
    for id_modelo, lineas_del_modelo in lineas.groupby("id_modelo"): #recorre cada modelo con todas sus líneas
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


# Resultado 12: compara cada indicador con referencia_sql.csv (OK si la diferencia es menor de 0,01)
def reconciliacion_sql(datos, carpeta):
    # Valores que calculó la base de datos
    ruta = carpeta / config.FICHERO_REFERENCIA_SQL
    valores_sql = {}
    if ruta.exists(): #exists mira si el fichero está en la carpeta
        referencia = pd.read_csv(ruta, dtype={"indicador": str}) #read_csv lee el CSV y dtype obliga a que indicador sea texto
        for indicador, valor in zip(referencia["indicador"], referencia["valor_sql"]): #zip recorre las dos columnas a la vez
            valores_sql[indicador] = valor

    # Los mismos valores calculados con Python
    pedidos_venta, lineas_venta = ventas(datos)
    mes_de_cada_pedido = pedidos_venta[config.FECHA_RECONOCIMIENTO_INGRESO].dt.to_period("M").astype(str) #to_period("M") saca el mes de cada pedido y astype(str) lo pasa a texto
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
        valor_sql = valores_sql.get(indicador) #get devuelve None si no existe ese indicador
        if valor_sql is None:
            estado = "SIN REFERENCIA"
            diferencia = np.nan
        else:
            diferencia = round(valor_python - float(valor_sql), 2)
            if abs(diferencia) < config.TOLERANCIA_IMPORTE: #abs quita el signo (-3 pasa a 3)
                estado = "OK"
            else:
                estado = "DIFERENCIA"
        filas.append({"indicador": indicador, "criterio": criterios[indicador], "valor_python": valor_python, "valor_sql": valor_sql, "diferencia": diferencia, "estado": estado})
    tabla = pd.DataFrame(filas)
    return con_metadatos(tabla, "12_reconciliacion_sql", datos, {}, len(datos["pedidos"]), "reconciliacion_sql")
