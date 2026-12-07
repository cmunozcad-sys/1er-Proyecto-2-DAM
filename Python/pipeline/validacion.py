# Paso 2 del pipeline: aplica las reglas de calidad a cada tabla (clientes, modelos, stock,
# pedidos y líneas), comprueba los totales de los pedidos y se queda solo con las filas válidas

import pandas as pd

import config
from utils.trazas import RECUPERABLE, ADVERTENCIA
from pipeline.reglas import avisar_vacios, comprobar_referencia, duplicados_clave, marcar, talla_valida
from pipeline.calidad import resumen_calidad


# Reglas de clientes: duplicados, sin id, tipo y fecha de alta
def validar_clientes(clientes, registro):
    rechazados = duplicados_clave("clientes", clientes, registro)

    sin_id = clientes["id_cliente"].isna() #isna es True si el valor está vacío
    rechazados = rechazados | marcar("clientes", clientes, sin_id, "09", RECUPERABLE, "Cliente sin identificador", "Registro rechazado", registro) #el | es "o": suma estas filas a las ya rechazadas

    tipo_raro = ~clientes["tipo"].isin(config.TIPOS_CLIENTE) #isin mira si está en la lista y el ~ lo niega: tipos que NO están
    marcar("clientes", clientes, tipo_raro, "07", ADVERTENCIA, f"Tipo de cliente fuera de {config.TIPOS_CLIENTE}", "Se conserva", registro)

    sin_fecha = clientes["fecha_alta"].isna()
    marcar("clientes", clientes, sin_fecha, "04", ADVERTENCIA, "Fecha de alta nula o imposible", "Se conserva", registro)
    avisar_vacios("clientes", clientes, registro)
    return clientes[~rechazados] #se queda con las filas que no se han rechazado


# Reglas de modelos: duplicados, sin id, precio base y categoría
def validar_modelos(modelos, registro):
    rechazados = duplicados_clave("modelos", modelos, registro)

    sin_id = modelos["id_modelo"].isna()
    rechazados = rechazados | marcar("modelos", modelos, sin_id, "09", RECUPERABLE, "Modelo sin identificador", "Registro rechazado", registro)

    precio_mal = modelos["precio_base"].isna() | (modelos["precio_base"] <= 0)
    rechazados = rechazados | marcar("modelos", modelos, precio_mal, "06", RECUPERABLE, "Precio base nulo, no numérico o no positivo", "Registro rechazado", registro)

    categoria_rara = ~modelos["categoria"].isin(config.CATEGORIAS_MODELO)
    marcar("modelos", modelos, categoria_rara, "07", ADVERTENCIA, f"Categoría fuera de {config.CATEGORIAS_MODELO}",
            "Se conserva", registro)
    avisar_vacios("modelos", modelos, registro)
    return modelos[~rechazados]


# Reglas de stock: duplicados, talla, cantidad y modelo
def validar_stock(stock, modelos_csv, modelos, registro):
    rechazados = duplicados_clave("stock", stock, registro, regla="11")

    sin_variante = stock["id_variante"].isna()
    rechazados = rechazados | marcar("stock", stock, sin_variante, "09", RECUPERABLE, "Stock sin variante", "Registro rechazado", registro)

    talla_mal = ~talla_valida(stock["talla"])
    rechazados = rechazados | marcar("stock", stock, talla_mal, "08", RECUPERABLE, f"Talla fuera de {config.TALLA_MIN}-{config.TALLA_MAX}", "Registro rechazado", registro)

    cantidad_mal = stock["cantidad"].isna() | (stock["cantidad"] < 0)
    rechazados = rechazados | marcar("stock", stock, cantidad_mal, "11", RECUPERABLE, "Stock nulo o negativo", "Registro rechazado", registro)

    sin_modelo = stock["id_modelo"].isna()
    rechazados = rechazados | marcar("stock", stock, sin_modelo, "09", RECUPERABLE, "Stock sin modelo", "Registro rechazado", registro)

    rechazados = rechazados | comprobar_referencia("stock", stock, ~rechazados, ["id_modelo"], modelos_csv, modelos, "modelos.csv", registro)
    avisar_vacios("stock", stock, registro)

    # Si falta el stock mínimo se usa el de config para poder calcular las alertas
    stock = stock.copy() #copy hace una copia para no modificar la tabla original
    stock["stock_minimo"] = stock["stock_minimo"].fillna(config.STOCK_MINIMO_POR_DEFECTO) #rellenar los valores nulos con el stock mínimo de config
    return stock[~rechazados]


# Reglas de pedidos: fecha, estado, tipo y cliente. Las fechas que no cuadran solo avisan
def validar_pedidos(pedidos, clientes_csv, clientes, registro, ahora):
    rechazados = duplicados_clave("pedidos", pedidos, registro)

    fecha_mal = pedidos["fecha_pedido"].isna() | (pedidos["fecha_pedido"] > ahora)
    rechazados = rechazados | marcar("pedidos", pedidos, fecha_mal, "04", RECUPERABLE, "Fecha de pedido nula, imposible o futura", "Registro rechazado", registro)

    estado_mal = ~pedidos["estado"].isin(config.ESTADOS_PEDIDO)
    rechazados = rechazados | marcar("pedidos", pedidos, estado_mal, "07", RECUPERABLE, f"Estado fuera de {config.ESTADOS_PEDIDO}", "Registro rechazado", registro)

    tipo_mal = ~pedidos["tipo"].isin(config.TIPOS_PEDIDO)
    rechazados = rechazados | marcar("pedidos", pedidos, tipo_mal, "07", RECUPERABLE, f"Tipo fuera de {config.TIPOS_PEDIDO}", "Registro rechazado", registro)

    sin_id = pedidos["id_pedido"].isna()
    rechazados = rechazados | marcar("pedidos", pedidos, sin_id, "09", RECUPERABLE, "Pedido sin identificador", "Registro rechazado", registro)

    sin_cliente = pedidos["id_cliente"].isna()
    rechazados = rechazados | marcar("pedidos", pedidos, sin_cliente, "09", RECUPERABLE, "Pedido sin cliente", "Registro rechazado", registro)

    rechazados = rechazados | comprobar_referencia("pedidos", pedidos, ~rechazados, ["id_cliente"], clientes_csv, clientes, "clientes.csv", registro)

    # Avisos de fechas que no tienen sentido (el pedido se conserva)
    cancelado = pedidos["estado"] == "CANCELADO"
    confirmado = pedidos["estado"] == "CONFIRMADO"
    marcar("pedidos", pedidos, pedidos["fecha_confirmacion"] < pedidos["fecha_pedido"], "12", ADVERTENCIA, "Confirmación anterior a la fecha de pedido", "Se conserva", registro)
    marcar("pedidos", pedidos, pedidos["fecha_entrega_prevista"] < pedidos["fecha_pedido"].dt.normalize(), "12", ADVERTENCIA, "Entrega prevista anterior al pedido", "Se conserva", registro) #dt.normalize quita la hora para comparar solo el día
    marcar("pedidos", pedidos, cancelado & pedidos["fecha_cancelacion"].isna(), "12", ADVERTENCIA, "Pedido cancelado sin fecha de cancelación", "Se conserva", registro)
    marcar("pedidos", pedidos, ~cancelado & pedidos["fecha_cancelacion"].notna(), "12", ADVERTENCIA, "Fecha de cancelación en un pedido no cancelado", "Se conserva", registro)
    marcar("pedidos", pedidos, confirmado & pedidos["fecha_confirmacion"].isna(), "12", ADVERTENCIA, "Pedido confirmado sin fecha de confirmación", "Se conserva", registro)
    marcar("pedidos", pedidos, confirmado & pedidos["fecha_entrega_prevista"].isna(), "12", ADVERTENCIA, "Pedido confirmado sin fecha de entrega prevista", "Se conserva", registro)
    avisar_vacios("pedidos", pedidos, registro)
    return pedidos[~rechazados]


# Reglas de líneas: cantidad, precio, talla y referencias a pedido, modelo y stock
def validar_lineas(lineas, tablas, validas, registro):
    rechazadas = duplicados_clave("lineas", lineas, registro)

    cantidad_mal = lineas["cantidad"].isna() | (lineas["cantidad"] <= 0)
    rechazadas = rechazadas | marcar("lineas", lineas, cantidad_mal, "05", RECUPERABLE, "Cantidad nula, cero o negativa", "Registro rechazado", registro)

    precio_mal = lineas["precio_unitario"].isna() | (lineas["precio_unitario"] < 0)
    rechazadas = rechazadas | marcar("lineas", lineas, precio_mal, "06", RECUPERABLE, "Precio unitario nulo, no numérico o negativo", "Registro rechazado", registro)

    talla_mal = ~talla_valida(lineas["talla"])
    rechazadas = rechazadas | marcar("lineas", lineas, talla_mal, "08", RECUPERABLE, f"Talla fuera de {config.TALLA_MIN}-{config.TALLA_MAX}", "Registro rechazado", registro)

    sin_identificadores = (lineas["id_linea"].isna() | lineas["id_pedido"].isna() | lineas["id_modelo"].isna() | lineas["id_variante"].isna())
    rechazadas = rechazadas | marcar("lineas", lineas, sin_identificadores, "09", RECUPERABLE, "Línea sin identificador, pedido, modelo o variante", "Registro rechazado", registro)

    # Que existan su pedido, su modelo y su variante en stock
    rechazadas = rechazadas | comprobar_referencia("lineas", lineas, ~rechazadas, ["id_pedido"], tablas["pedidos"], validas["pedidos"], "pedidos.csv", registro)
    rechazadas = rechazadas | comprobar_referencia("lineas", lineas, ~rechazadas, ["id_modelo"], tablas["modelos"], validas["modelos"], "modelos.csv", registro)
    rechazadas = rechazadas | comprobar_referencia("lineas", lineas, ~rechazadas, ["id_variante", "talla"], tablas["stock"], validas["stock"], "stock.csv", registro)

    # Aviso si el modelo de la línea no es el mismo que el de su variante en stock
    variantes = validas["stock"][["id_variante", "talla", "id_modelo"]]
    con_stock = lineas.merge(variantes, on=["id_variante", "talla"], how="left", suffixes=("", "_stock"), validate="many_to_one") #suffixes añade _stock a las columnas repetidas para no confundirlas
    con_stock.index = lineas.index #le pone el mismo índice que lineas para poder compararlas fila a fila
    otro_modelo = con_stock["id_modelo_stock"].notna() & (con_stock["id_modelo"] != con_stock["id_modelo_stock"])
    marcar("lineas", lineas, ~rechazadas & otro_modelo, "12", ADVERTENCIA, "El modelo no coincide con el de la variante en stock", "Se conserva", registro)

    # Aviso si un pedido tiene la misma variante y talla en varias líneas
    aceptadas = lineas[~rechazadas]
    repetidas = aceptadas.duplicated(subset=["id_pedido", "id_variante", "talla"], keep=False) #duplicated marca las líneas con el mismo pedido, variante y talla
    repetidas = repetidas.reindex(lineas.index, fill_value=False) #reindex vuelve a todas las líneas y pone False en las que faltan
    marcar("lineas", lineas, repetidas, "10", ADVERTENCIA, "Varias líneas con el mismo pedido, variante y talla", "Se conservan", registro)
    avisar_vacios("lineas", lineas, registro)
    return lineas[~rechazadas]


# Compara el total de cada pedido con la suma de sus líneas
def comprobar_totales(pedidos, lineas, registro):
    importe_de_cada_linea = lineas["cantidad"] * lineas["precio_unitario"]
    suma_por_pedido = importe_de_cada_linea.groupby(lineas["id_pedido"]).sum() #groupby suma el importe de las líneas de cada pedido
    total_calculado = pedidos["id_pedido"].map(suma_por_pedido).fillna(0).round(config.DECIMALES_IMPORTE) #map busca la suma de cada pedido y fillna pone 0 si no tiene líneas

    sin_lineas = ~pedidos["id_pedido"].isin(lineas["id_pedido"])
    no_cuadra = ~sin_lineas & ((total_calculado - pedidos["total"]).abs() >= config.TOLERANCIA_IMPORTE) #abs quita el signo para comparar solo la diferencia
    marcar("pedidos", pedidos, no_cuadra, "12", ADVERTENCIA, "El total no coincide con la suma de sus líneas", "Se usa la suma de las líneas", registro)
    marcar("pedidos", pedidos, sin_lineas, "12", ADVERTENCIA, "Pedido sin líneas válidas", "Se conserva en actividad", registro)


# Valida todas las tablas en orden, porque las líneas dependen de pedidos, modelos y stock.
# Al terminar escribe en el log un WARNING por cada incidencia recuperable
def validar_datos(tablas, registro):
    # Si alguna tabla no se pudo cargar no se valida nada
    if len(tablas) < len(config.FICHEROS):
        return {}, resumen_calidad(tablas, {}, registro)

    ahora = pd.Timestamp.now() #Timestamp.now da la fecha y hora de este momento
    validas = {}
    validas["clientes"] = validar_clientes(tablas["clientes"], registro)
    validas["modelos"] = validar_modelos(tablas["modelos"], registro)
    validas["stock"] = validar_stock(tablas["stock"], tablas["modelos"], validas["modelos"], registro)
    validas["pedidos"] = validar_pedidos(tablas["pedidos"], tablas["clientes"], validas["clientes"], registro, ahora)
    validas["lineas"] = validar_lineas(tablas["lineas"], tablas, validas, registro)
    comprobar_totales(validas["pedidos"], validas["lineas"], registro)

    return validas, resumen_calidad(tablas, validas, registro)
