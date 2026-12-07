# Paso 1 del pipeline: lee los cinco CSV como texto y convierte cada columna a su tipo
# (número, fecha o booleano). Lo que no se puede leer o convertir se apunta como incidencia

from pathlib import Path

import pandas as pd

import config
from utils.trazas import BLOQUEANTE, ADVERTENCIA, RegistroIncidencias, crear_logger, fila_manifiesto

# Textos que se aceptan como verdadero o falso
VALORES_VERDADERO = {"true", "t", "1", "si", "sí"}
VALORES_FALSO = {"false", "f", "0", "no"}


# Lee un CSV como texto. Si no existe, está vacío o le faltan columnas, apunta una incidencia bloqueante
def leer_tabla(tabla, carpeta, registro):
    ruta = Path(carpeta) / config.FICHEROS[tabla] #Path con / une la carpeta y el nombre del fichero en una ruta

    if not ruta.exists(): #exists mira si el fichero está en la carpeta
        registro.anadir(tabla, "-", "01", BLOQUEANTE, "No existe el fichero " + ruta.name, "Carga abortada")
        return None, ruta

    try:
        datos = pd.read_csv(ruta, sep=config.SEPARADOR, encoding=config.CODIFICACION, dtype=str, keep_default_na=False, na_values=config.VALORES_NULOS) #read_csv lee el CSV todo como texto (dtype=str); solo NULL y vacío cuentan como nulo
    except pd.errors.EmptyDataError: #salta si el CSV está totalmente vacío
        registro.anadir(tabla, "-", "01", BLOQUEANTE, "Fichero vacío", "Carga abortada")
        return None, ruta

    datos.columns = datos.columns.str.strip() #str.strip quita los espacios de los nombres de las columnas

    faltan = []
    for columna in config.COLUMNAS_OBLIGATORIAS[tabla]:
        if columna not in datos.columns:
            faltan.append(columna)

    if faltan:
        registro.anadir(tabla, "-", "01", BLOQUEANTE, "Faltan columnas: " + ", ".join(faltan), "Carga abortada")
        return None, ruta

    if datos.empty:
        registro.anadir(tabla, "-", "01", BLOQUEANTE, "Fichero sin filas de datos", "Carga abortada")
        return None, ruta

    return datos, ruta


# Convierte una columna de texto a verdadero/falso. Lo que no se reconoce se queda vacío
def convertir_a_booleano(columna):
    texto = columna.str.strip().str.lower() #quita los espacios y pasa a minúsculas
    resultado = pd.Series(pd.NA, index=columna.index, dtype="boolean") #serie vacía de tipo boolean, que admite True, False o vacío
    resultado[texto.isin(VALORES_VERDADERO)] = True #isin mira si el texto está en la lista y pone True en esas filas
    resultado[texto.isin(VALORES_FALSO)] = False
    return resultado


# Quita espacios y convierte números, fechas y booleanos según config.
# Lo que no se puede convertir se queda vacío y se avisa
def convertir_tipos(tabla, datos, registro):
    datos = datos.copy() #copy hace una copia para no modificar la tabla original

    # Fuera los espacios de todas las columnas de texto
    for columna in datos.columns:
        if datos[columna].dtype == object or pd.api.types.is_string_dtype(datos[columna]): #mira si la columna es de texto
            datos[columna] = datos[columna].str.strip()

    numericas = config.COLUMNAS_NUMERICAS[tabla]
    fechas = config.COLUMNAS_FECHA[tabla]
    booleanas = config.COLUMNAS_BOOLEANAS[tabla]

    for columna in numericas + fechas + booleanas:
        original = datos[columna]
        if columna in numericas:
            convertido = pd.to_numeric(original, errors="coerce") #to_numeric pasa a número; con errors="coerce" lo que no es número queda vacío
        elif columna in fechas:
            convertido = pd.to_datetime(original, errors="coerce", format="ISO8601") #to_datetime pasa a fecha; lo que no es fecha queda vacío
        else:
            convertido = convertir_a_booleano(original)

        # Tenía algo escrito pero no se ha podido convertir
        no_convertidos = original.notna() & convertido.isna() #tenía algo escrito (notna) pero al convertir se quedó vacío (isna)
        clave = config.CLAVES[tabla][0]
        for fila in datos.index[no_convertidos]: #recorre solo las filas que no se han podido convertir
            registro.anadir(tabla, datos.at[fila, clave], "CONV", ADVERTENCIA, f"{columna}: no se pudo convertir '{original[fila]}'", "Valor tratado como nulo") #at coge una celda por su fila y su columna
        datos[columna] = convertido

    return datos


# Carga las cinco tablas y devuelve las tablas, el manifiesto y el registro de incidencias
def cargar_datos(carpeta, origen):
    logger = crear_logger("pipeline", config.LOGS / "pipeline.log") #logger que escribe en logs/pipeline.log
    registro = RegistroIncidencias()
    tablas = {}
    manifiesto = []

    logger.info(f"Inicio de carga | origen={origen} | carpeta={carpeta}")

    for tabla in config.FICHEROS:
        datos, ruta = leer_tabla(tabla, carpeta, registro)
        if datos is None:
            logger.error(f"{tabla}: carga abortada") #error escribe la línea en el log con nivel ERROR
            continue

        fila = fila_manifiesto(tabla, ruta, datos)
        fila["origen"] = origen
        manifiesto.append(fila)

        tablas[tabla] = convertir_tipos(tabla, datos, registro)
        logger.info(f"{tabla}: {len(datos)} filas leídas")

    logger.info(f"Fin de carga | incidencias al leer los ficheros={len(registro.incidencias)}")
    return tablas, pd.DataFrame(manifiesto), registro
