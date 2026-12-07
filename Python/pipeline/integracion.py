# Paso 3 del pipeline: une las tablas válidas y construye las dos vistas de trabajo,
# líneas enriquecidas (cada línea con su pedido, cliente y modelo) y pedidos únicos

import pandas as pd

import config
from utils.trazas import BLOQUEANTE


# Une dos tablas con cuidado: si cambia el número de filas o faltan parejas,
# apunta un bloqueante y devuelve None.
# El nombre es "tabla-otra" (por ejemplo "lineas-pedidos"); la incidencia se apunta en la primera tabla
# para que cuente en su fila del resumen de calidad
def unir(nombre, izquierda, derecha, clave, validacion, registro, exigir_pareja=True):
    tabla = nombre.split("-")[0] #split corta el texto por el guion y [0] coge la primera parte
    try:
        unidas = izquierda.merge(derecha, on=clave, how="left", validate=validacion, indicator=True) #validate comprueba la relación entre tablas e indicator añade la columna _merge
    except pd.errors.MergeError as error: #salta si la relación no es la esperada
        primera_linea_error = str(error).splitlines()[0] #splitlines separa el error por líneas y [0] coge la primera
        registro.anadir(tabla, nombre, "CRUCE", BLOQUEANTE, "Cardinalidad incorrecta: " + primera_linea_error, "Cruce abortado")
        return None

    if len(unidas) != len(izquierda):
        registro.anadir(tabla, nombre, "CRUCE", BLOQUEANTE, f"El cruce pasa de {len(izquierda)} a {len(unidas)} filas", "Cruce abortado")
        return None

    sin_pareja = int((unidas["_merge"] == "left_only").sum()) #left_only son las filas que no han encontrado pareja en la otra tabla
    if sin_pareja and exigir_pareja:
        registro.anadir(tabla, nombre, "CRUCE", BLOQUEANTE, f"{sin_pareja} filas sin correspondencia en {clave}", "Cruce abortado")
        return None

    return unidas.drop(columns="_merge") #drop quita la columna _merge, que ya no hace falta


# Suma pares, importe, líneas y modelos de cada pedido
def resumir_por_pedido(lineas):

    resumen = lineas.groupby("id_pedido").agg( #groupby agrupa por pedido y agg calcula varias cosas a la vez
        pares=("cantidad", "sum"),
        importe=("importe_linea", "sum"),
        num_lineas=("id_linea", "nunique"), #nunique cuenta los valores distintos
        num_modelos=("id_modelo", "nunique"),
    )
    return resumen.reset_index() #reset_index pasa id_pedido de índice a columna normal


# Construye las dos vistas de trabajo: líneas enriquecidas y pedidos únicos
def integrar_datos(validas, registro):
    if not validas:
        return None, None

    # Líneas enriquecidas: cada línea con los datos de su pedido, su cliente y su modelo
    columnas_pedido = ["id_pedido", "tipo", "estado", "fecha_pedido", "fecha_confirmacion", "fecha_cancelacion", "id_cliente"]
    pedidos = validas["pedidos"][columnas_pedido].rename(columns={"tipo": "tipo_pedido"}) #rename cambia el nombre de la columna tipo a tipo_pedido
    clientes = validas["clientes"][["id_cliente", "tipo", "ciudad"]].rename(columns={"tipo": "tipo_cliente"})
    modelos = validas["modelos"][["id_modelo", "nombre", "categoria", "precio_base"]].rename( columns={"nombre": "modelo"})

    lineas = unir("lineas-pedidos", validas["lineas"], pedidos, "id_pedido", "many_to_one", registro)
    if lineas is None:
        return None, None
    lineas = unir("lineas-clientes", lineas, clientes, "id_cliente", "many_to_one", registro)
    if lineas is None:
        return None, None
    lineas = unir("lineas-modelos", lineas, modelos, "id_modelo", "many_to_one", registro)
    if lineas is None:
        return None, None

    lineas["importe_linea"] = (lineas["cantidad"] * lineas["precio_unitario"]).round(config.DECIMALES_IMPORTE)
    lineas["es_venta"] = lineas["estado"].isin(config.ESTADOS_VENTA) #isin es True si el estado está en la lista de estados de venta

    # Pedidos únicos: una fila por pedido con sus totales
    totales = resumir_por_pedido(lineas)
    pedidos = validas["pedidos"].drop(columns=["ref_odoo", "total"]).rename(columns={"tipo": "tipo_pedido"}) #drop quita esas columnas y rename cambia el nombre de tipo
    clientes = validas["clientes"][["id_cliente", "tipo"]].rename(columns={"tipo": "tipo_cliente"})

    pedidos = unir("pedidos-lineas", pedidos, totales, "id_pedido", "one_to_one", registro, exigir_pareja=False)
    if pedidos is None:
        return lineas, None
    pedidos = unir("pedidos-clientes", pedidos, clientes, "id_cliente", "many_to_one", registro)
    if pedidos is None:
        return lineas, None

    # Los pedidos sin líneas se quedan a 0
    for columna in ["pares", "num_lineas", "num_modelos"]:
        pedidos[columna] = pedidos[columna].fillna(0).astype(int) #rellenar los valores nulos con 0 y pasarlo a entero
    pedidos["importe"] = pedidos["importe"].fillna(0).round(2)
    pedidos["es_venta"] = pedidos["estado"].isin(config.ESTADOS_VENTA)

    # Comprobación final: el importe de los pedidos tiene que ser igual al de las líneas
    suma_pedidos = round(pedidos["importe"].sum(), config.DECIMALES_IMPORTE)
    suma_lineas = round(lineas["importe_linea"].sum(), config.DECIMALES_IMPORTE)
    if suma_pedidos != suma_lineas:
        registro.anadir("pedidos", "pedidos-unicos", "CRUCE", BLOQUEANTE, "La suma de importes no coincide con la de las líneas", "Vista descartada")
        return lineas, None
    return lineas, pedidos
