# Pipeline de datos: carga los CSV, convierte los tipos, valida las reglas y une las tablas

from pathlib import Path

import pandas as pd

import config
from utils.trazas import (BLOQUEANTE, RECUPERABLE, ADVERTENCIA, RegistroIncidencias, crear_logger, fila_manifiesto, guardar_csv)

# Textos que se aceptan como verdadero o falso
VALORES_VERDADERO = {"true", "t", "1", "si", "sí"}
VALORES_FALSO = {"false", "f", "0", "no"}


# Lee un CSV como texto. Si no existe, está vacío o le faltan columnas, apunta una incidencia bloqueante
def leer_tabla(tabla, carpeta, registro):
    ruta = Path(carpeta) / config.FICHEROS[tabla]

    if not ruta.exists():
        registro.anadir(tabla, "-", "01", BLOQUEANTE, "No existe el fichero " + ruta.name, "Carga abortada")
        return None, ruta

    try:
        datos = pd.read_csv(ruta, sep=config.SEPARADOR, encoding=config.CODIFICACION, dtype=str,
                            keep_default_na=False, na_values=config.VALORES_NULOS)
    except pd.errors.EmptyDataError:
        registro.anadir(tabla, "-", "01", BLOQUEANTE, "Fichero vacío", "Carga abortada")
        return None, ruta

    datos.columns = datos.columns.str.strip()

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
    texto = columna.str.strip().str.lower()
    resultado = pd.Series(pd.NA, index=columna.index, dtype="boolean")
    resultado[texto.isin(VALORES_VERDADERO)] = True
    resultado[texto.isin(VALORES_FALSO)] = False
    return resultado


# Quita espacios y convierte números, fechas y booleanos según config.
# Lo que no se puede convertir se queda vacío y se avisa
def convertir_tipos(tabla, datos, registro):
    datos = datos.copy()

    # Fuera los espacios de todas las columnas de texto
    for columna in datos.columns:
        if datos[columna].dtype == object or pd.api.types.is_string_dtype(datos[columna]):
            datos[columna] = datos[columna].str.strip()

    numericas = config.COLUMNAS_NUMERICAS[tabla]
    fechas = config.COLUMNAS_FECHA[tabla]
    booleanas = config.COLUMNAS_BOOLEANAS[tabla]

    for columna in numericas + fechas + booleanas:
        original = datos[columna]
        if columna in numericas:
            convertido = pd.to_numeric(original, errors="coerce")
        elif columna in fechas:
            convertido = pd.to_datetime(original, errors="coerce", format="ISO8601")
        else:
            convertido = convertir_a_booleano(original)

        # Tenía algo escrito pero no se ha podido convertir
        no_convertidos = original.notna() & convertido.isna()
        clave = config.CLAVES[tabla][0]
        for fila in datos.index[no_convertidos]:
            registro.anadir(tabla, datos.at[fila, clave], "CONV", ADVERTENCIA,
                            f"{columna}: no se pudo convertir '{original[fila]}'", "Valor tratado como nulo")
        datos[columna] = convertido

    return datos


# Carga las cinco tablas y devuelve las tablas, el manifiesto y el registro de incidencias
def cargar_datos(carpeta, origen):
    logger = crear_logger("pipeline", config.LOGS / "pipeline.log")
    registro = RegistroIncidencias()
    tablas = {}
    manifiesto = []

    logger.info(f"Inicio de carga | origen={origen} | carpeta={carpeta}")

    for tabla in config.FICHEROS:
        datos, ruta = leer_tabla(tabla, carpeta, registro)
        if datos is None:
            logger.error(f"{tabla}: carga abortada")
            continue

        fila = fila_manifiesto(tabla, ruta, datos)
        fila["origen"] = origen
        manifiesto.append(fila)

        tablas[tabla] = convertir_tipos(tabla, datos, registro)
        logger.info(f"{tabla}: {len(datos)} filas leídas")

    logger.info(f"Fin de carga | incidencias al leer los ficheros={len(registro.incidencias)}")
    return tablas, pd.DataFrame(manifiesto), registro


# Apunta una incidencia por cada fila marcada (se identifica por su clave unida con guiones)
# y devuelve qué filas se han marcado
def marcar(tabla, datos, filas_marcadas, regla, gravedad, descripcion, tratamiento, registro):
    filas_marcadas = filas_marcadas.fillna(False).astype(bool)
    for fila in datos.index[filas_marcadas]:
        partes_clave = []
        for columna in config.CLAVES[tabla]:
            partes_clave.append(str(datos.at[fila, columna]))
        clave = "-".join(partes_clave)
        registro.anadir(tabla, clave, regla, gravedad, descripcion, tratamiento)
    return filas_marcadas


# Avisa de las columnas opcionales que vienen vacías (la fila se conserva)
def avisar_vacios(tabla, datos, registro):
    for columna in config.COLUMNAS_AVISO_SI_VACIO[tabla]:
        marcar(tabla, datos, datos[columna].isna(), "NULO", ADVERTENCIA, f"{columna} vacío",
                "Se conserva vacío", registro)


# Claves repetidas: si la fila es idéntica se queda una copia y si tiene datos distintos se rechazan todas
def duplicados_clave(tabla, datos, registro, regla="02"):
    claves = config.CLAVES[tabla]
    clave_repetida = datos.duplicated(subset=claves, keep=False)
    if not clave_repetida.any():
        return clave_repetida

    # Copias exactas: se quitan todas menos la primera
    copias_exactas = datos.duplicated(keep="first")
    marcar(tabla, datos, copias_exactas, regla, RECUPERABLE, "Fila repetida idéntica", "Se conserva una sola copia",
            registro)

    # Misma clave pero datos distintos: no se sabe cuál es la buena, se quitan todas
    fila_repetida = datos.duplicated(keep=False)
    con_datos_distintos = clave_repetida & ~fila_repetida
    marcar(tabla, datos, con_datos_distintos, regla, RECUPERABLE, "Clave repetida con datos distintos",
            "Se rechazan todas las copias", registro)

    return copias_exactas | con_datos_distintos


# Reglas de clientes: duplicados, sin id, tipo y fecha de alta
def validar_clientes(clientes, registro):
    rechazados = duplicados_clave("clientes", clientes, registro)

    sin_id = clientes["id_cliente"].isna()
    rechazados = rechazados | marcar("clientes", clientes, sin_id, "09", RECUPERABLE, "Cliente sin identificador",
                                    "Registro rechazado", registro)

    tipo_raro = ~clientes["tipo"].isin(config.TIPOS_CLIENTE)
    marcar("clientes", clientes, tipo_raro, "07", ADVERTENCIA, f"Tipo de cliente fuera de {config.TIPOS_CLIENTE}",
            "Se conserva", registro)

    sin_fecha = clientes["fecha_alta"].isna()
    marcar("clientes", clientes, sin_fecha, "04", ADVERTENCIA, "Fecha de alta nula o imposible", "Se conserva",
            registro)
    avisar_vacios("clientes", clientes, registro)
    return clientes[~rechazados]


# Reglas de modelos: duplicados, sin id, precio base y categoría
def validar_modelos(modelos, registro):
    rechazados = duplicados_clave("modelos", modelos, registro)

    sin_id = modelos["id_modelo"].isna()
    rechazados = rechazados | marcar("modelos", modelos, sin_id, "09", RECUPERABLE, "Modelo sin identificador",
                                    "Registro rechazado", registro)

    precio_mal = modelos["precio_base"].isna() | (modelos["precio_base"] <= 0)
    rechazados = rechazados | marcar("modelos", modelos, precio_mal, "06", RECUPERABLE,
                                    "Precio base nulo, no numérico o no positivo", "Registro rechazado", registro)

    categoria_rara = ~modelos["categoria"].isin(config.CATEGORIAS_MODELO)
    marcar("modelos", modelos, categoria_rara, "07", ADVERTENCIA, f"Categoría fuera de {config.CATEGORIAS_MODELO}",
            "Se conserva", registro)
    avisar_vacios("modelos", modelos, registro)
    return modelos[~rechazados]


# Talla dentro del rango y entera o media talla (40 o 40.5, pero no 40.3)
def talla_valida(tallas):
    dentro_del_rango = tallas.between(config.TALLA_MIN, config.TALLA_MAX)
    entera_o_media = (tallas * 2) % 1 == 0
    return dentro_del_rango & entera_o_media


# Dice qué filas de la tabla tienen su valor en la otra tabla
def esta_en(tabla, otra_tabla, columnas):
    otros_valores = otra_tabla[columnas].drop_duplicates()
    cruce = tabla[columnas].merge(otros_valores, on=columnas, how="left", indicator=True)
    encontrado = (cruce["_merge"] == "both").to_numpy()
    return pd.Series(encontrado, index=tabla.index)


# Clave ajena: si no existe en el CSV es bloqueante y si existe pero se rechazó es recuperable
def comprobar_referencia(tabla, datos, pendientes, columnas, destino_csv, destino_valido, fichero, registro):
    tiene_valor = datos[columnas].notna().all(axis=1)
    en_el_csv = esta_en(datos, destino_csv, columnas)
    en_los_validos = esta_en(datos, destino_valido, columnas)
    referencia = " y ".join(columnas)

    no_existe = pendientes & tiene_valor & ~en_el_csv
    no_existe = marcar(tabla, datos, no_existe, "03", BLOQUEANTE, f"{referencia} no existe en {fichero}",
                        "Registro rechazado", registro)

    fue_rechazada = pendientes & tiene_valor & en_el_csv & ~en_los_validos
    fue_rechazada = marcar(tabla, datos, fue_rechazada, "03", RECUPERABLE, f"{referencia} fue rechazado en {fichero}",
                            "Registro rechazado", registro)
    return no_existe | fue_rechazada


# Reglas de stock: duplicados, talla, cantidad y modelo
def validar_stock(stock, modelos_csv, modelos, registro):
    rechazados = duplicados_clave("stock", stock, registro, regla="11")

    sin_variante = stock["id_variante"].isna()
    rechazados = rechazados | marcar("stock", stock, sin_variante, "09", RECUPERABLE, "Stock sin variante",
                                    "Registro rechazado", registro)

    talla_mal = ~talla_valida(stock["talla"])
    rechazados = rechazados | marcar("stock", stock, talla_mal, "08", RECUPERABLE,
                                    f"Talla fuera de {config.TALLA_MIN}-{config.TALLA_MAX}", "Registro rechazado",
                                    registro)

    cantidad_mal = stock["cantidad"].isna() | (stock["cantidad"] < 0)
    rechazados = rechazados | marcar("stock", stock, cantidad_mal, "11", RECUPERABLE, "Stock nulo o negativo",
                                    "Registro rechazado", registro)

    sin_modelo = stock["id_modelo"].isna()
    rechazados = rechazados | marcar("stock", stock, sin_modelo, "09", RECUPERABLE, "Stock sin modelo",
                                    "Registro rechazado", registro)

    rechazados = rechazados | comprobar_referencia("stock", stock, ~rechazados, ["id_modelo"], modelos_csv, modelos,
                                                    "modelos.csv", registro)
    avisar_vacios("stock", stock, registro)

    # Si falta el stock mínimo se usa el de config para poder calcular las alertas
    stock = stock.copy()
    stock["stock_minimo"] = stock["stock_minimo"].fillna(config.STOCK_MINIMO_POR_DEFECTO)
    return stock[~rechazados]


# Reglas de pedidos: fecha, estado, tipo y cliente. Las fechas que no cuadran solo avisan
def validar_pedidos(pedidos, clientes_csv, clientes, registro, ahora):
    rechazados = duplicados_clave("pedidos", pedidos, registro)

    fecha_mal = pedidos["fecha_pedido"].isna() | (pedidos["fecha_pedido"] > ahora)
    rechazados = rechazados | marcar("pedidos", pedidos, fecha_mal, "04", RECUPERABLE,
                                    "Fecha de pedido nula, imposible o futura", "Registro rechazado", registro)

    estado_mal = ~pedidos["estado"].isin(config.ESTADOS_PEDIDO)
    rechazados = rechazados | marcar("pedidos", pedidos, estado_mal, "07", RECUPERABLE,
                                    f"Estado fuera de {config.ESTADOS_PEDIDO}", "Registro rechazado", registro)

    tipo_mal = ~pedidos["tipo"].isin(config.TIPOS_PEDIDO)
    rechazados = rechazados | marcar("pedidos", pedidos, tipo_mal, "07", RECUPERABLE,
                                    f"Tipo fuera de {config.TIPOS_PEDIDO}", "Registro rechazado", registro)

    sin_id = pedidos["id_pedido"].isna()
    rechazados = rechazados | marcar("pedidos", pedidos, sin_id, "09", RECUPERABLE, "Pedido sin identificador",
                                    "Registro rechazado", registro)

    sin_cliente = pedidos["id_cliente"].isna()
    rechazados = rechazados | marcar("pedidos", pedidos, sin_cliente, "09", RECUPERABLE, "Pedido sin cliente",
                                    "Registro rechazado", registro)

    rechazados = rechazados | comprobar_referencia("pedidos", pedidos, ~rechazados, ["id_cliente"], clientes_csv,
                                                    clientes, "clientes.csv", registro)

    # Avisos de fechas que no tienen sentido (el pedido se conserva)
    cancelado = pedidos["estado"] == "CANCELADO"
    confirmado = pedidos["estado"] == "CONFIRMADO"
    marcar("pedidos", pedidos, pedidos["fecha_confirmacion"] < pedidos["fecha_pedido"], "12", ADVERTENCIA,
            "Confirmación anterior a la fecha de pedido", "Se conserva", registro)
    marcar("pedidos", pedidos, pedidos["fecha_entrega_prevista"] < pedidos["fecha_pedido"].dt.normalize(), "12",
            ADVERTENCIA, "Entrega prevista anterior al pedido", "Se conserva", registro)
    marcar("pedidos", pedidos, cancelado & pedidos["fecha_cancelacion"].isna(), "12", ADVERTENCIA,
            "Pedido cancelado sin fecha de cancelación", "Se conserva", registro)
    marcar("pedidos", pedidos, ~cancelado & pedidos["fecha_cancelacion"].notna(), "12", ADVERTENCIA,
            "Fecha de cancelación en un pedido no cancelado", "Se conserva", registro)
    marcar("pedidos", pedidos, confirmado & pedidos["fecha_confirmacion"].isna(), "12", ADVERTENCIA,
            "Pedido confirmado sin fecha de confirmación", "Se conserva", registro)
    marcar("pedidos", pedidos, confirmado & pedidos["fecha_entrega_prevista"].isna(), "12", ADVERTENCIA,
            "Pedido confirmado sin fecha de entrega prevista", "Se conserva", registro)
    avisar_vacios("pedidos", pedidos, registro)
    return pedidos[~rechazados]


# Reglas de líneas: cantidad, precio, talla y referencias a pedido, modelo y stock
def validar_lineas(lineas, tablas, validas, registro):
    rechazadas = duplicados_clave("lineas", lineas, registro)

    cantidad_mal = lineas["cantidad"].isna() | (lineas["cantidad"] <= 0)
    rechazadas = rechazadas | marcar("lineas", lineas, cantidad_mal, "05", RECUPERABLE,
                                    "Cantidad nula, cero o negativa", "Registro rechazado", registro)

    precio_mal = lineas["precio_unitario"].isna() | (lineas["precio_unitario"] < 0)
    rechazadas = rechazadas | marcar("lineas", lineas, precio_mal, "06", RECUPERABLE,
                                    "Precio unitario nulo, no numérico o negativo", "Registro rechazado", registro)

    talla_mal = ~talla_valida(lineas["talla"])
    rechazadas = rechazadas | marcar("lineas", lineas, talla_mal, "08", RECUPERABLE,
                                    f"Talla fuera de {config.TALLA_MIN}-{config.TALLA_MAX}", "Registro rechazado",
                                    registro)

    sin_identificadores = (lineas["id_linea"].isna() | lineas["id_pedido"].isna() | lineas["id_modelo"].isna()
                            | lineas["id_variante"].isna())
    rechazadas = rechazadas | marcar("lineas", lineas, sin_identificadores, "09", RECUPERABLE,
                                    "Línea sin identificador, pedido, modelo o variante", "Registro rechazado",
                                    registro)

    # Que existan su pedido, su modelo y su variante en stock
    rechazadas = rechazadas | comprobar_referencia("lineas", lineas, ~rechazadas, ["id_pedido"], tablas["pedidos"],
                                                    validas["pedidos"], "pedidos.csv", registro)
    rechazadas = rechazadas | comprobar_referencia("lineas", lineas, ~rechazadas, ["id_modelo"], tablas["modelos"],
                                                    validas["modelos"], "modelos.csv", registro)
    rechazadas = rechazadas | comprobar_referencia("lineas", lineas, ~rechazadas, ["id_variante", "talla"],
                                                    tablas["stock"], validas["stock"], "stock.csv", registro)

    # Aviso si el modelo de la línea no es el mismo que el de su variante en stock
    variantes = validas["stock"][["id_variante", "talla", "id_modelo"]]
    con_stock = lineas.merge(variantes, on=["id_variante", "talla"], how="left", suffixes=("", "_stock"),
                            validate="many_to_one")
    con_stock.index = lineas.index
    otro_modelo = con_stock["id_modelo_stock"].notna() & (con_stock["id_modelo"] != con_stock["id_modelo_stock"])
    marcar("lineas", lineas, ~rechazadas & otro_modelo, "12", ADVERTENCIA,
            "El modelo no coincide con el de la variante en stock", "Se conserva", registro)

    # Aviso si un pedido tiene la misma variante y talla en varias líneas
    aceptadas = lineas[~rechazadas]
    repetidas = aceptadas.duplicated(subset=["id_pedido", "id_variante", "talla"], keep=False)
    repetidas = repetidas.reindex(lineas.index, fill_value=False)
    marcar("lineas", lineas, repetidas, "10", ADVERTENCIA, "Varias líneas con el mismo pedido, variante y talla",
            "Se conservan", registro)
    avisar_vacios("lineas", lineas, registro)
    return lineas[~rechazadas]


# Compara el total de cada pedido con la suma de sus líneas
def comprobar_totales(pedidos, lineas, registro):
    importe_de_cada_linea = lineas["cantidad"] * lineas["precio_unitario"]
    suma_por_pedido = importe_de_cada_linea.groupby(lineas["id_pedido"]).sum()
    total_calculado = pedidos["id_pedido"].map(suma_por_pedido).fillna(0).round(config.DECIMALES_IMPORTE)

    sin_lineas = ~pedidos["id_pedido"].isin(lineas["id_pedido"])
    no_cuadra = ~sin_lineas & ((total_calculado - pedidos["total"]).abs() >= config.TOLERANCIA_IMPORTE)
    marcar("pedidos", pedidos, no_cuadra, "12", ADVERTENCIA, "El total no coincide con la suma de sus líneas",
            "Se usa la suma de las líneas", registro)
    marcar("pedidos", pedidos, sin_lineas, "12", ADVERTENCIA, "Pedido sin líneas válidas", "Se conserva en actividad",
            registro)


# Filas de entrada, válidas, rechazadas e incidencias de cada tabla
def resumen_calidad(tablas, validas, registro):
    incidencias = registro.a_dataframe()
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
            celdas_nulas = int(tablas[tabla].isna().sum().sum())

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
    for tabla, datos in tablas.items():
        for columna in datos.columns:
            nulos = int(datos[columna].isna().sum())
            if len(datos):
                porcentaje = round(nulos / len(datos) * 100, 2)
            else:
                porcentaje = 0.0
            filas.append({"tabla": tabla, "columna": columna, "nulos": nulos, "porcentaje_nulos": porcentaje})
    return pd.DataFrame(filas, columns=["tabla", "columna", "nulos", "porcentaje_nulos"])


# Valida todas las tablas en orden, porque las líneas dependen de pedidos, modelos y stock.
# Al terminar escribe en el log un WARNING por cada incidencia recuperable
def validar_datos(tablas, registro):
    # Si alguna tabla no se pudo cargar no se valida nada
    if len(tablas) < len(config.FICHEROS):
        return {}, resumen_calidad(tablas, {}, registro)

    ahora = pd.Timestamp.now()
    validas = {}
    validas["clientes"] = validar_clientes(tablas["clientes"], registro)
    validas["modelos"] = validar_modelos(tablas["modelos"], registro)
    validas["stock"] = validar_stock(tablas["stock"], tablas["modelos"], validas["modelos"], registro)
    validas["pedidos"] = validar_pedidos(tablas["pedidos"], tablas["clientes"], validas["clientes"], registro, ahora)
    validas["lineas"] = validar_lineas(tablas["lineas"], tablas, validas, registro)
    comprobar_totales(validas["pedidos"], validas["lineas"], registro)

    return validas, resumen_calidad(tablas, validas, registro)


# Escribe en logs/pipeline.log una línea por cada incidencia y al final el total por gravedad.
# Las bloqueantes van como ERROR y las recuperables y advertencias como WARNING.
# Se llama al terminar la carga, la validación y los cruces, así el log tiene las mismas incidencias que incidencias.csv
def escribir_incidencias_en_log(registro, origen):
    logger = crear_logger("pipeline", config.LOGS / "pipeline.log")
    bloqueantes = 0
    recuperables = 0
    advertencias = 0

    for incidencia in registro.incidencias:
        linea = (f"{incidencia['tabla']}: incidencia {incidencia['gravedad'].lower()} | "
                f"registro={incidencia['registro']} | regla={incidencia['regla']} | "
                f"{incidencia['descripcion']} | {incidencia['tratamiento']}")
        if incidencia["gravedad"] == BLOQUEANTE:
            logger.error(linea)
            bloqueantes += 1
        elif incidencia["gravedad"] == RECUPERABLE:
            logger.warning(linea)
            recuperables += 1
        else:
            logger.warning(linea)
            advertencias += 1

    logger.info(f"Incidencias | origen={origen} | total={len(registro.incidencias)} | bloqueantes={bloqueantes} | "
                f"recuperables={recuperables} | advertencias={advertencias}")


# Une dos tablas con cuidado: si cambia el número de filas o faltan parejas,
# apunta un bloqueante y devuelve None.
# El nombre es "tabla-otra" (por ejemplo "lineas-pedidos"); la incidencia se apunta en la primera tabla
# para que cuente en su fila del resumen de calidad
def unir(nombre, izquierda, derecha, clave, validacion, registro, exigir_pareja=True):
    tabla = nombre.split("-")[0]
    try:
        unidas = izquierda.merge(derecha, on=clave, how="left", validate=validacion, indicator=True)
    except pd.errors.MergeError as error:
        primera_linea_error = str(error).splitlines()[0]
        registro.anadir(tabla, nombre, "CRUCE", BLOQUEANTE, "Cardinalidad incorrecta: " + primera_linea_error,
                        "Cruce abortado")
        return None

    if len(unidas) != len(izquierda):
        registro.anadir(tabla, nombre, "CRUCE", BLOQUEANTE,
                        f"El cruce pasa de {len(izquierda)} a {len(unidas)} filas", "Cruce abortado")
        return None

    sin_pareja = int((unidas["_merge"] == "left_only").sum())
    if sin_pareja and exigir_pareja:
        registro.anadir(tabla, nombre, "CRUCE", BLOQUEANTE, f"{sin_pareja} filas sin correspondencia en {clave}",
                        "Cruce abortado")
        return None

    return unidas.drop(columns="_merge")


# Suma pares, importe, líneas y modelos de cada pedido
def resumir_por_pedido(lineas):
    resumen = lineas.groupby("id_pedido").agg(
        pares=("cantidad", "sum"),
        importe=("importe_linea", "sum"),
        num_lineas=("id_linea", "nunique"),
        num_modelos=("id_modelo", "nunique"),
    )
    return resumen.reset_index()


# Construye las dos vistas de trabajo: líneas enriquecidas y pedidos únicos
def integrar_datos(validas, registro):
    if not validas:
        return None, None

    # Líneas enriquecidas: cada línea con los datos de su pedido, su cliente y su modelo
    columnas_pedido = ["id_pedido", "tipo", "estado", "fecha_pedido", "fecha_confirmacion", "fecha_cancelacion",
                        "id_cliente"]
    pedidos = validas["pedidos"][columnas_pedido].rename(columns={"tipo": "tipo_pedido"})
    clientes = validas["clientes"][["id_cliente", "tipo", "ciudad"]].rename(columns={"tipo": "tipo_cliente"})
    modelos = validas["modelos"][["id_modelo", "nombre", "categoria", "precio_base"]].rename(
        columns={"nombre": "modelo"})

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
    lineas["es_venta"] = lineas["estado"].isin(config.ESTADOS_VENTA)

    # Pedidos únicos: una fila por pedido con sus totales
    totales = resumir_por_pedido(lineas)
    pedidos = validas["pedidos"].drop(columns=["ref_odoo", "total"]).rename(columns={"tipo": "tipo_pedido"})
    clientes = validas["clientes"][["id_cliente", "tipo"]].rename(columns={"tipo": "tipo_cliente"})

    pedidos = unir("pedidos-lineas", pedidos, totales, "id_pedido", "one_to_one", registro, exigir_pareja=False)
    if pedidos is None:
        return lineas, None
    pedidos = unir("pedidos-clientes", pedidos, clientes, "id_cliente", "many_to_one", registro)
    if pedidos is None:
        return lineas, None

    # Los pedidos sin líneas se quedan a 0
    for columna in ["pares", "num_lineas", "num_modelos"]:
        pedidos[columna] = pedidos[columna].fillna(0).astype(int)
    pedidos["importe"] = pedidos["importe"].fillna(0).round(2)
    pedidos["es_venta"] = pedidos["estado"].isin(config.ESTADOS_VENTA)

    # Comprobación final: el importe de los pedidos tiene que ser igual al de las líneas
    suma_pedidos = round(pedidos["importe"].sum(), config.DECIMALES_IMPORTE)
    suma_lineas = round(lineas["importe_linea"].sum(), config.DECIMALES_IMPORTE)
    if suma_pedidos != suma_lineas:
        registro.anadir("pedidos", "pedidos-unicos", "CRUCE", BLOQUEANTE,
                        "La suma de importes no coincide con la de las líneas", "Vista descartada")
        return lineas, None
    return lineas, pedidos


# Prueba rápida del pipeline con los datos reales
if __name__ == "__main__":
    tablas, manifiesto, registro = cargar_datos(config.ENTRADA_REAL, "REAL")
    validas, resumen = validar_datos(tablas, registro)
    lineas_enriquecidas, pedidos_unicos = integrar_datos(validas, registro)
    resumen = resumen_calidad(tablas, validas, registro)
    escribir_incidencias_en_log(registro, "REAL")
    incidencias = registro.a_dataframe()

    print(resumen.to_string(index=False))
    print()
    print(f"Incidencias: {len(incidencias)} | Bloqueantes: {registro.hay_bloqueantes()}")
    if not incidencias.empty:
        print(incidencias.to_string(index=False))

    if pedidos_unicos is not None:
        print()
        print(f"Líneas: {len(lineas_enriquecidas)} | Pedidos únicos: {len(pedidos_unicos)}")
        columnas = ["id_pedido", "tipo_pedido", "estado", "num_lineas", "pares", "importe"]
        print(pedidos_unicos[columnas].to_string(index=False))

    carpeta = config.SALIDA / "real" / "csv"
    guardar_csv(manifiesto, carpeta / "manifiesto.csv")
    guardar_csv(resumen, carpeta / "resumen_calidad.csv")
    guardar_csv(incidencias, carpeta / "incidencias.csv")
