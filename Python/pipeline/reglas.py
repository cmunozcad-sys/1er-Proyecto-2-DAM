# Herramientas que usan las validaciones: marcar filas con incidencia, avisar de vacíos,
# detectar claves repetidas, comprobar tallas y comprobar que una clave ajena existe en otra tabla

import pandas as pd

import config
from utils.trazas import BLOQUEANTE, RECUPERABLE, ADVERTENCIA


# Apunta una incidencia por cada fila marcada (se identifica por su clave unida con guiones)
# y devuelve qué filas se han marcado
def marcar(tabla, datos, filas_marcadas, regla, gravedad, descripcion, tratamiento, registro):
    filas_marcadas = filas_marcadas.fillna(False).astype(bool) #rellenar los valores nulos con False y pasarlo a booleano
    for fila in datos.index[filas_marcadas]: #recorre solo las filas marcadas
        partes_clave = []
        for columna in config.CLAVES[tabla]:
            partes_clave.append(str(datos.at[fila, columna])) #at coge una celda por su fila y su columna
        clave = "-".join(partes_clave) #join une las partes de la clave con guiones
        registro.anadir(tabla, clave, regla, gravedad, descripcion, tratamiento)
    return filas_marcadas


# Avisa de las columnas opcionales que vienen vacías (la fila se conserva)
def avisar_vacios(tabla, datos, registro):
    for columna in config.COLUMNAS_AVISO_SI_VACIO[tabla]:
        marcar(tabla, datos, datos[columna].isna(), "NULO", ADVERTENCIA, f"{columna} vacío", "Se conserva vacío", registro) #isna es True en las celdas vacías


# Claves repetidas: si la fila es idéntica se queda una copia y si tiene datos distintos se rechazan todas
def duplicados_clave(tabla, datos, registro, regla="02"):
    claves = config.CLAVES[tabla]
    clave_repetida = datos.duplicated(subset=claves, keep=False) #duplicated marca las filas con la clave repetida; keep=False marca todas las copias
    if not clave_repetida.any(): #any es True si al menos una es True
        return clave_repetida

    # Copias exactas: se quitan todas menos la primera
    copias_exactas = datos.duplicated(keep="first") #keep="first" marca todas las copias menos la primera
    marcar(tabla, datos, copias_exactas, regla, RECUPERABLE, "Fila repetida idéntica", "Se conserva una sola copia", registro)

    # Misma clave pero datos distintos: no se sabe cuál es la buena, se quitan todas
    fila_repetida = datos.duplicated(keep=False)
    con_datos_distintos = clave_repetida & ~fila_repetida #el & es "y" y el ~ niega: clave repetida pero fila distinta
    marcar(tabla, datos, con_datos_distintos, regla, RECUPERABLE, "Clave repetida con datos distintos", "Se rechazan todas las copias", registro)

    return copias_exactas | con_datos_distintos #el | es "o": une las dos condiciones


# Talla dentro del rango y entera o media talla (40 o 40.5, pero no 40.3)
def talla_valida(tallas):
    dentro_del_rango = tallas.between(config.TALLA_MIN, config.TALLA_MAX) #between mira si la talla está entre el mínimo y el máximo
    entera_o_media = (tallas * 2) % 1 == 0 #% 1 da la parte decimal: si talla x 2 no tiene decimales, la talla es entera o media
    return dentro_del_rango & entera_o_media


# Dice qué filas de la tabla tienen su valor en la otra tabla
def esta_en(tabla, otra_tabla, columnas):
    otros_valores = otra_tabla[columnas].drop_duplicates() #drop_duplicates quita los valores repetidos
    cruce = tabla[columnas].merge(otros_valores, on=columnas, how="left", indicator=True) #indicator=True añade la columna _merge, que dice si se ha encontrado pareja
    encontrado = (cruce["_merge"] == "both").to_numpy() #to_numpy pasa la columna a un array de numpy
    return pd.Series(encontrado, index=tabla.index)


# Clave ajena: si no existe en el CSV es bloqueante y si existe pero se rechazó es recuperable
def comprobar_referencia(tabla, datos, pendientes, columnas, destino_csv, destino_valido, fichero, registro):
    tiene_valor = datos[columnas].notna().all(axis=1) #all(axis=1) es True si la fila tiene todas esas columnas rellenas
    en_el_csv = esta_en(datos, destino_csv, columnas)
    en_los_validos = esta_en(datos, destino_valido, columnas)
    referencia = " y ".join(columnas) #join une los nombres de las columnas con " y "

    no_existe = pendientes & tiene_valor & ~en_el_csv
    no_existe = marcar(tabla, datos, no_existe, "03", BLOQUEANTE, f"{referencia} no existe en {fichero}", "Registro rechazado", registro)

    fue_rechazada = pendientes & tiene_valor & en_el_csv & ~en_los_validos
    fue_rechazada = marcar(tabla, datos, fue_rechazada, "03", RECUPERABLE, f"{referencia} fue rechazado en {fichero}", "Registro rechazado", registro)
    return no_existe | fue_rechazada
