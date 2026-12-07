# Utilidades compartidas: logs, registro de incidencias y linaje de los resultados

import logging
from datetime import datetime
from pathlib import Path

import pandas as pd

# Gravedad de una incidencia: BLOQUEANTE impide publicar, RECUPERABLE rechaza el registro y ADVERTENCIA solo avisa
BLOQUEANTE = "BLOQUEANTE"
RECUPERABLE = "RECUPERABLE"
ADVERTENCIA = "ADVERTENCIA"


# Crea un logger que escribe en un fichero con fecha, nivel y mensaje. Si ya existe, no duplica el manejador
def crear_logger(nombre, ruta_fichero):
    ruta_fichero = Path(ruta_fichero)
    ruta_fichero.parent.mkdir(parents=True, exist_ok=True) #crea la carpeta del log si no existe

    logger = logging.getLogger(nombre) #getLogger da el logger con ese nombre; si ya existe devuelve el mismo
    logger.setLevel(logging.INFO) #setLevel(INFO) guarda los mensajes INFO, WARNING y ERROR

    if not logger.handlers: #si ya tiene manejador no se añade otro, así no se repiten las líneas
        manejador = logging.FileHandler(ruta_fichero, encoding="utf-8") #FileHandler escribe el log en un fichero
        formato = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", "%Y-%m-%d %H:%M:%S") #Formatter decide cómo se ve cada línea: fecha | nivel | mensaje
        manejador.setFormatter(formato)
        logger.addHandler(manejador) #addHandler conecta el fichero al logger

    return logger


# Datos de un CSV leído para el manifiesto: filas, columnas, tamaño y fecha
def fila_manifiesto(tabla, ruta, datos):
    ruta = Path(ruta)
    return {
        "tabla": tabla,
        "fichero": ruta.name,
        "fecha_analisis": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "filas": len(datos),
        "columnas": len(datos.columns),
        "tamano_bytes": ruta.stat().st_size, #st_size es el tamaño del fichero en bytes
    }


# Guarda todas las incidencias que salen al cargar y validar los datos
class RegistroIncidencias:

    # Empieza con la lista vacía
    def __init__(self):
        self.incidencias = []

    # Añade una incidencia con su tabla, registro, regla, gravedad, descripción y tratamiento
    def anadir(self, tabla, registro, regla, gravedad, descripcion, tratamiento):
        self.incidencias.append({
            "tabla": tabla,
            "registro": registro,
            "regla": regla,
            "gravedad": gravedad,
            "descripcion": descripcion,
            "tratamiento": tratamiento,
        })

    # True si alguna incidencia es bloqueante
    def hay_bloqueantes(self):
        for incidencia in self.incidencias:
            if incidencia["gravedad"] == BLOQUEANTE:
                return True
        return False

    # Pasa las incidencias a un DataFrame para guardarlas o enseñarlas
    def a_dataframe(self):
        columnas = ["tabla", "registro", "regla", "gravedad", "descripcion", "tratamiento"]
        return pd.DataFrame(self.incidencias, columns=columnas) #crea la tabla con esas columnas aunque no haya incidencias


# Añade al final las columnas de linaje: origen, fecha de corte, ejecución, filtros, filas y función.
# Los filtros se escriben como texto, por ejemplo 'modelos=1,2; tallas=41'
def con_linaje(tabla):
    informacion = tabla.attrs #attrs es la información que se guardó dentro de la tabla con con_metadatos
    filtros = informacion.get("filtros")
    if not filtros:
        filtros = {}

    partes = []
    for nombre, valor in filtros.items():
        if isinstance(valor, (list, tuple)): #isinstance mira si el valor es una lista o una tupla
            textos = []
            for elemento in valor:
                textos.append(str(elemento))
            valor = ",".join(textos)
        partes.append(f"{nombre}={valor}")

    if partes:
        texto_filtros = "; ".join(partes)
    else:
        texto_filtros = "sin filtros"

    return tabla.assign( #assign añade las columnas de linaje al final sin tocar la tabla original
        linaje_origen=informacion.get("origen", "-"),
        linaje_fecha_corte=informacion.get("fecha_corte", "-"),
        linaje_ejecucion=informacion.get("ejecucion", "-"),
        linaje_filtros=texto_filtros,
        linaje_filas_origen=informacion.get("filas_origen", "-"),
        linaje_funcion=informacion.get("funcion", "-"),
    )


# Guarda un DataFrame en CSV y crea la carpeta si no existe
def guardar_csv(tabla, ruta):
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(ruta, index=False, encoding="utf-8") #to_csv guarda la tabla en CSV; index=False no guarda el índice
