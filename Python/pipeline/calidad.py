# Informes de calidad del pipeline: resumen de filas válidas y rechazadas por tabla,
# nulos por columna y volcado de todas las incidencias en logs/pipeline.log

import pandas as pd

import config
from utils.trazas import BLOQUEANTE, RECUPERABLE, crear_logger


# Filas de entrada, válidas, rechazadas e incidencias de cada tabla
def resumen_calidad(tablas, validas, registro):
    incidencias = registro.a_dataframe() #pasa la lista de incidencias a una tabla de pandas
    filas = []
    for tabla in config.FICHEROS:
        entrada = 0
        if tabla in tablas:
            entrada = len(tablas[tabla])
        salida = 0
        if tabla in validas:
            salida = len(validas[tabla])

        if entrada:
            porcentaje = round(salida / entrada * 100, 2)
        else:
            porcentaje = 0.0

        # Celdas vacías en el CSV leído (antes de quitar filas)
        celdas_nulas = 0
        if tabla in tablas:
            celdas_nulas = int(tablas[tabla].isna().sum().sum()) #el primer sum cuenta los vacíos de cada columna y el segundo los suma todos

        de_esta_tabla = incidencias[incidencias["tabla"] == tabla]
        filas.append({
            "tabla": tabla,
            "filas_entrada": entrada,
            "filas_validas": salida,
            "filas_rechazadas": entrada - salida,
            "porcentaje_calidad": porcentaje,
            "celdas_nulas": celdas_nulas,
            "incidencias": len(de_esta_tabla),
            "bloqueantes": int((de_esta_tabla["gravedad"] == BLOQUEANTE).sum()),
        })
    return pd.DataFrame(filas)


# Nulos de cada columna de cada tabla leída, con el % sobre las filas de la tabla
def nulos_por_columna(tablas):
    filas = []
    for tabla, datos in tablas.items(): #items recorre el diccionario sacando el nombre y la tabla
        for columna in datos.columns:
            nulos = int(datos[columna].isna().sum())
            if len(datos):
                porcentaje = round(nulos / len(datos) * 100, 2)
            else:
                porcentaje = 0.0
            filas.append({"tabla": tabla, "columna": columna, "nulos": nulos, "porcentaje_nulos": porcentaje})
    return pd.DataFrame(filas, columns=["tabla", "columna", "nulos", "porcentaje_nulos"])


# Escribe en logs/pipeline.log una línea por cada incidencia y al final el total por gravedad.
# Las bloqueantes van como ERROR y las recuperables y advertencias como WARNING.
# Se llama al terminar la carga, la validación y los cruces, así el log tiene las mismas incidencias que incidencias.csv
def escribir_incidencias_en_log(registro, origen):
    logger = crear_logger("pipeline", config.LOGS / "pipeline.log")
    bloqueantes = 0
    recuperables = 0
    advertencias = 0

    for incidencia in registro.incidencias:
        linea = (f"{incidencia['tabla']}: incidencia {incidencia['gravedad'].lower()} | " f"registro={incidencia['registro']} | regla={incidencia['regla']} | " f"{incidencia['descripcion']} | {incidencia['tratamiento']}")
        if incidencia["gravedad"] == BLOQUEANTE:
            logger.error(linea) #error escribe la línea en el log con nivel ERROR
            bloqueantes += 1
        elif incidencia["gravedad"] == RECUPERABLE:
            logger.warning(linea) #warning escribe la línea en el log con nivel WARNING
            recuperables += 1
        else:
            logger.warning(linea)
            advertencias += 1

    logger.info(f"Incidencias | origen={origen} | total={len(registro.incidencias)} | bloqueantes={bloqueantes} | " f"recuperables={recuperables} | advertencias={advertencias}")
