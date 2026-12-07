# Ciclo de refresco del dashboard: lee los CSV, los valida, recalcula y decide el estado

import time
from datetime import datetime
from pathlib import Path

import pandas as pd

import analiticas
import config
import pipeline
from utils.trazas import BLOQUEANTE, crear_logger

# Estados posibles de un ciclo
CORRECTO = "correcto"
SIN_CAMBIOS = "sin cambios"
DATOS_INVALIDOS = "datos inválidos"
ERROR_CARGA = "error de carga"

# Texto de la barra de estado según el origen de los datos
PROCEDENCIA = {"REAL": "ACC · REAL", "SINTETICO": "SINTÉTICO · LABORATORIO"}


# Huella de la carpeta: nombre, fecha de modificación y tamaño de cada CSV. Sirve para saber si han cambiado
def huella(carpeta):
    datos_ficheros = []
    for fichero in sorted(Path(carpeta).glob("*.csv")): #glob busca todos los .csv de la carpeta y sorted los ordena
        informacion = fichero.stat() #stat da la información del fichero
        datos_ficheros.append((fichero.name, informacion.st_mtime_ns, informacion.st_size)) #st_mtime_ns es la fecha de modificación y st_size el tamaño
    return tuple(datos_ficheros) #tuple convierte la lista en una tupla, que no se puede modificar


# Dice si ya ha pasado el intervalo de refresco desde la última comprobación
def toca_ciclo(ultima_comprobacion, ahora=None):
    if ultima_comprobacion is None:
        return True
    if ahora is None:
        ahora = datetime.now() #now da la fecha y hora de este momento
    intervalo = pd.Timedelta(config.INTERVALO_REFRESCO).total_seconds() #convierte "60s" en una cantidad de tiempo y total_seconds la pasa a segundos
    segundos_pasados = (ahora - ultima_comprobacion).total_seconds() #segundos que han pasado desde la última comprobación
    return segundos_pasados >= intervalo - config.MARGEN_REFRESCO


# Ejecuta un ciclo completo y devuelve un diccionario con el estado, los datos y las incidencias
def ejecutar_ciclo(carpeta, origen, huella_anterior=None):
    logger = crear_logger("refresco", config.LOG_REFRESCO)
    inicio = time.perf_counter() #perf_counter da un tiempo exacto para medir cuánto tarda el ciclo
    comprobado = datetime.now()
    columnas_incidencias = ["tabla", "registro", "regla", "gravedad", "descripcion", "tratamiento"]
    ciclo = {
        "origen": origen,
        "procedencia": PROCEDENCIA.get(origen, origen), #get busca el texto del origen y si no lo encuentra deja el origen tal cual
        "comprobado": comprobado,
        "huella": (),
        "datos": None,
        "resumen": pd.DataFrame(),
        "incidencias": pd.DataFrame(columns=columnas_incidencias),
        "manifiesto": pd.DataFrame(),
        "nulos": pd.DataFrame(),
        "filas_validas": 0,
        "explicacion": "",
    }

    try:
        # Cargar, validar e integrar los CSV con el pipeline
        ciclo["huella"] = huella(carpeta)
        tablas, manifiesto, registro = pipeline.cargar_datos(carpeta, origen)
        validas, resumen = pipeline.validar_datos(tablas, registro)
        lineas, pedidos = pipeline.integrar_datos(validas, registro)
        resumen = pipeline.resumen_calidad(tablas, validas, registro)
        # El detalle de las incidencias se escribe en pipeline.log solo cuando los CSV han cambiado,
        # para no repetir lo mismo cada 60 segundos. El total se apunta siempre en refresco.log
        if ciclo["huella"] != huella_anterior:
            pipeline.escribir_incidencias_en_log(registro, origen)
        ciclo["resumen"] = resumen
        ciclo["incidencias"] = registro.a_dataframe()
        ciclo["manifiesto"] = manifiesto
        ciclo["nulos"] = pipeline.nulos_por_columna(tablas)
        ciclo["filas_validas"] = int(resumen["filas_validas"].sum())

        # Ficheros que no están en la carpeta
        faltan = []
        for fichero in config.FICHEROS.values(): #values recorre solo los nombres de los ficheros
            if not (Path(carpeta) / fichero).exists():
                faltan.append(fichero)

        # Decidir el estado: falta un fichero, datos inválidos, correcto o sin cambios
        if faltan:
            ciclo["estado"] = ERROR_CARGA
            ciclo["explicacion"] = "No existe " + ", ".join(faltan)
        elif registro.hay_bloqueantes() or pedidos is None:
            incidencias = ciclo["incidencias"]
            bloqueantes = incidencias[incidencias["gravedad"] == BLOQUEANTE]
            textos = (bloqueantes["tabla"] + ": " + bloqueantes["descripcion"]).drop_duplicates() #junta tabla y descripción y drop_duplicates quita las repetidas
            ciclo["estado"] = DATOS_INVALIDOS
            ciclo["explicacion"] = "; ".join(textos.head(3)) #head(3) coge las 3 primeras y join las une con ;
        else:
            ciclo["datos"] = analiticas.preparar_datos(validas, lineas, pedidos, origen, comprobado)
            if ciclo["huella"] == huella_anterior:
                ciclo["estado"] = SIN_CAMBIOS
            else:
                ciclo["estado"] = CORRECTO
    # Cualquier fallo al leer se trata como error de carga
    except Exception as error: #Exception captura cualquier tipo de error
        ciclo["datos"] = None
        ciclo["estado"] = ERROR_CARGA
        ciclo["explicacion"] = type(error).__name__ + " al leer los CSV" #__name__ da el nombre del error, por ejemplo FileNotFoundError

    # Escribir una línea en logs/refresco.log (WARNING si no hay datos válidos)
    ciclo["duracion"] = time.perf_counter() - inicio
    resumen = ciclo["resumen"]
    if resumen.empty:
        filas = "-"
    else:
        partes = []
        for _, fila in resumen.iterrows(): #recorrer un DataFrame fila a fila.
            partes.append(f"{fila['tabla']}={fila['filas_validas']}/{fila['filas_entrada']}")
        filas = " ".join(partes)

    anomalia = ciclo["explicacion"]
    if not anomalia:
        anomalia = "-"
    incidencias = ciclo["incidencias"]
    bloqueantes = int((incidencias["gravedad"] == BLOQUEANTE).sum())
    linea = (f"origen={origen} | filas {filas} | duracion={ciclo['duracion']:.2f}s | "
            f"estado={ciclo['estado']} | incidencias={len(incidencias)} | bloqueantes={bloqueantes} | "
            f"anomalia={anomalia}")
    if ciclo["datos"] is None:
        logger.warning(linea) #warning escribe la línea en el log con nivel WARNING
    else:
        logger.info(linea) #info escribe la línea en el log con nivel INFO
    return ciclo


# Si el ciclo es válido se publica; si no, se sigue enseñando el último válido
def publicar(ciclo, valido_anterior):
    if ciclo["datos"] is not None:
        return ciclo
    return valido_anterior
