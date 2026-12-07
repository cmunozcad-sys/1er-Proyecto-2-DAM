# Genera un histórico SINTÉTICO de Sneaker Factory para probar los análisis.
# Lo que simula (no es la demanda real):
# - 24 meses seguidos con un crecimiento suave y temporadas por categoría: fútbol y botas suben en
#   septiembre-octubre y enero, correr en primavera y baloncesto en otoño.
# - Black Friday: más pedidos la última semana de noviembre y descuento en los estándar. Rebajas la primera
#   quincena de enero. Cada enero los precios suben un 3 %.
# - Algunos modelos salen a mitad del periodo y otro se deja de vender.
# - Parte de los clientes están desde el principio y el resto se van dando de alta; algunos dejan de comprar.
# - Unos pocos modelos y unos pocos clientes se llevan gran parte de las ventas.
# - Clubes y equipos piden sobre todo Custom con muchos pares en varias tallas y recargo por personalizar;
#   los particulares, pedidos estándar de uno o dos pares. A veces hay pedidos de club muy grandes (atípicos).
# - Las tallas giran alrededor de la 41 y los modelos de correr tienen medias tallas.
# - En las últimas semanas hay más borradores pendientes.

import argparse

import numpy as np
import pandas as pd

import config
from utils.trazas import guardar_csv

# Parámetros del histórico: periodo, clientes, pedidos por mes, recargo Custom y subida de precios
FECHA_INICIO = pd.Timestamp("2024-11-01")
MESES = 24
NUM_CLIENTES = 60
CLIENTES_INICIALES = 35
PEDIDOS_POR_MES = 55
FECHA_STOCK = "2026-11-01 08:00:00"
RECARGO_CUSTOM = 12.00
SUBIDA_ANUAL = 0.03
PROB_PEDIDO_GRANDE = 0.03

# Modelos: nombre, categoría, precio, mes de lanzamiento y mes de retirada
MODELOS = [
    ("Cometa", "correr", 69.99, None, None),
    ("Relámpago", "correr", 119.99, None, None),
    ("Impulso", "correr", 49.99, None, "2026-03"),
    ("Lince", "correr", 84.99, None, None),
    ("Nova Run", "correr", 99.99, "2025-09", None),
    ("Titán", "botas", 99.99, None, None),
    ("Granito", "botas", 89.99, None, None),
    ("Ventisca", "botas", 114.99, "2026-02", None),
    ("Pantera GK", "futbol", 79.99, None, None),
    ("Furia FG", "futbol", 109.99, None, None),
    ("Saeta 3", "futbol", 64.99, None, None),
    ("Halcón SG", "futbol", 94.99, None, None),
    ("Coloso", "baloncesto", 129.99, None, None),
    ("Rayo X", "baloncesto", 94.99, None, None),
    ("Ciclón Mid", "baloncesto", 74.99, None, None),
    ("Vértigo", "baloncesto", 89.99, None, None),
]
COLORES = ["negro", "blanco"]

# Peso de cada mes, de enero a diciembre, por categoría
ESTACIONALIDAD = {
    "correr": [1.0, 0.9, 1.0, 1.2, 1.4, 1.3, 1.0, 0.8, 0.8, 0.9, 0.9, 0.8],
    "botas": [1.3, 0.9, 0.8, 0.7, 0.7, 0.6, 0.6, 0.7, 1.5, 1.4, 1.1, 1.0],
    "futbol": [1.3, 0.9, 0.8, 0.7, 0.7, 0.6, 0.6, 0.7, 1.5, 1.4, 1.1, 1.0],
    "baloncesto": [0.9, 0.9, 0.9, 0.8, 0.8, 0.7, 0.7, 0.9, 1.2, 1.4, 1.3, 1.2],
}
# Black Friday en noviembre y rebajas en enero
FACTOR_CAMPANA = {11: 1.35, 1: 1.15}
# Reparto de tipos de cliente y probabilidad de pedido Custom y de cancelación
TIPOS_CLIENTE = {"CLUB": 0.30, "EQUIPO": 0.20, "EMPRESA": 0.15, "PARTICULAR": 0.35}
PROB_CUSTOM = {"CLUB": 0.70, "EQUIPO": 0.60, "EMPRESA": 0.40, "PARTICULAR": 0.05}
PROB_CANCELACION = {"CUSTOM": 0.12, "ESTANDAR": 0.08}
# Ciudades de los clientes
CIUDADES = ["Madrid", "Getafe", "Alcalá de Henares", "Toledo", "Segovia", "Guadalajara", "Leganés", "Móstoles", "Fuenlabrada", "Ávila"]


# Número de mes desde el inicio del histórico
def indice_mes(texto):
    if texto is None:
        return None
    periodo = pd.Period(texto, freq="M") #Period representa un mes entero
    return (periodo - pd.Period(FECHA_INICIO, freq="M")).n #.n da el número de meses entre los dos


# Tallas de cada categoría (correr tiene medias tallas)
def tallas_de(categoria):
    if categoria == "correr":
        return np.arange(35, 46.5, 0.5) #arange crea las tallas de 35 a 46 de media en media
    return np.arange(35, 47, 1.0)


# Tabla de modelos con una popularidad al azar
def generar_modelos(azar):
    filas = []
    id_modelo = 1
    for nombre, categoria, precio, lanzamiento, retirada in MODELOS:
        # Si no tiene fecha de lanzamiento está desde el mes 0, y si no se retira llega hasta el final
        mes_alta = 0
        if lanzamiento:
            mes_alta = indice_mes(lanzamiento)
        mes_baja = MESES
        if retirada:
            mes_baja = indice_mes(retirada)

        filas.append({
            "id_modelo": id_modelo,
            "ref_odoo": f"SF-{id_modelo:03d}",
            "nombre": nombre,
            "categoria": categoria,
            "precio_base": precio,
            "personalizable": categoria != "correr",
            "activo": retirada is None,
            "mes_alta": mes_alta,
            "mes_baja": mes_baja,
        })
        id_modelo += 1
    modelos = pd.DataFrame(filas)
    # Reparte la popularidad entre los modelos (todas suman 1)
    modelos["popularidad"] = azar.dirichlet(np.full(len(modelos), 1.5)) #dirichlet reparte números al azar que entre todos suman 1
    return modelos


# Una variante negra y otra blanca por modelo
def generar_variantes(modelos):
    filas = []
    for _, modelo in modelos.iterrows(): #recorrer un DataFrame fila a fila.
        for color in COLORES:
            filas.append({
                "id_variante": len(filas) + 1,
                "id_modelo": modelo["id_modelo"],
                "color": color,
                "categoria": modelo["categoria"],
            })
    return pd.DataFrame(filas)


# Clientes con alta escalonada, abandono y un peso de compra desigual
def generar_clientes(azar):
    tipos = azar.choice(list(TIPOS_CLIENTE), size=NUM_CLIENTES, p=list(TIPOS_CLIENTE.values())) #choice elige un tipo al azar para cada cliente; p son las probabilidades

    # Los primeros clientes están desde el mes 0 y el resto se dan de alta más tarde
    mes_alta = np.zeros(NUM_CLIENTES, dtype=int) #zeros crea un array lleno de ceros
    clientes_nuevos = NUM_CLIENTES - CLIENTES_INICIALES
    mes_alta[CLIENTES_INICIALES:] = np.sort(azar.integers(1, MESES - 2, clientes_nuevos)) #integers saca enteros al azar y sort los ordena

    # Un 20 % deja de comprar entre 6 y 14 meses después de darse de alta
    abandona = azar.random(NUM_CLIENTES) < 0.20 #random da números al azar entre 0 y 1
    meses_que_dura = azar.integers(6, 15, NUM_CLIENTES)
    mes_baja = np.where(abandona, np.minimum(mes_alta + meses_que_dura, MESES), MESES) #where elige un valor u otro según la condición y minimum se queda con el más pequeño

    referencias = []
    for numero in range(1, NUM_CLIENTES + 1):
        referencias.append(f"CLI-{numero:03d}")

    clientes = pd.DataFrame({
        "id_cliente": np.arange(1, NUM_CLIENTES + 1),
        "ref_odoo": referencias,
        "tipo": tipos,
        "ciudad": azar.choice(CIUDADES, size=NUM_CLIENTES),
        "activo": mes_baja == MESES,
        "mes_alta": mes_alta,
        "mes_baja": mes_baja,
    })
    # Cuánto compra cada cliente: unos pocos compran mucho más que el resto
    clientes["peso"] = azar.pareto(2.5, NUM_CLIENTES) + 0.3 #pareto da muchos valores bajos y unos pocos muy altos
    return clientes


# Genera los pedidos y sus líneas mes a mes
def generar_pedidos(azar, clientes, modelos, variantes):
    pedidos = []
    lineas = []
    fin = FECHA_INICIO + pd.DateOffset(months=MESES) #DateOffset suma meses de calendario

    for mes in range(MESES):
        inicio = FECHA_INICIO + pd.DateOffset(months=mes)
        disponibles = modelos[(modelos["mes_alta"] <= mes) & (modelos["mes_baja"] > mes)]
        activos = clientes[(clientes["mes_alta"] <= mes) & (clientes["mes_baja"] > mes)]

        # Número de pedidos del mes según estacionalidad, campaña, tendencia y clientes activos
        pesos_del_mes = []
        for categoria in disponibles["categoria"]:
            pesos_del_mes.append(ESTACIONALIDAD[categoria][inicio.month - 1])
        factor_mes = np.mean(pesos_del_mes)
        factor_mes = factor_mes * FACTOR_CAMPANA.get(inicio.month, 1.0) #get da el factor de campaña del mes y 1.0 si no hay campaña
        tendencia = 1 + 0.015 * mes
        pedidos_esperados = PEDIDOS_POR_MES * factor_mes * tendencia * len(activos) / CLIENTES_INICIALES
        num_pedidos = azar.poisson(pedidos_esperados) #poisson saca al azar un número de pedidos alrededor del esperado

        # Probabilidad de cada modelo y de cada cliente este mes
        peso_modelos = (disponibles["popularidad"] * pesos_del_mes).to_numpy() #to_numpy pasa la columna a un array de numpy
        peso_modelos = peso_modelos / peso_modelos.sum()
        peso_clientes = (activos["peso"] / activos["peso"].sum()).to_numpy()

        # Momento de cada pedido dentro del mes, con más pedidos en la semana de Black Friday
        dias = inicio.days_in_month #days_in_month da los días que tiene el mes
        minutos_del_mes = dias * 24 * 60
        minutos = azar.integers(0, minutos_del_mes, num_pedidos)
        if inicio.month == 11:
            black_friday = azar.random(num_pedidos) < 0.35
            minutos[black_friday] = azar.integers(23 * 24 * 60, minutos_del_mes, black_friday.sum()) #cambia solo los pedidos marcados como Black Friday

        # Cada pedido: cliente, tipo, modelos, tallas y cantidades
        for minuto in np.sort(minutos):
            id_pedido = len(pedidos) + 1
            posicion_cliente = azar.choice(len(activos), p=peso_clientes)
            cliente = activos.iloc[posicion_cliente] #iloc coge el cliente por su posición
            custom = azar.random() < PROB_CUSTOM[cliente["tipo"]]
            fecha = inicio + pd.Timedelta(minutes=int(minuto)) #Timedelta es una cantidad de tiempo, aquí minutos
            grande = custom and cliente["tipo"] == "CLUB" and azar.random() < PROB_PEDIDO_GRANDE

            # Un Custom es de un solo modelo en varias tallas; un estándar, de 1 a 3 modelos en una talla
            if custom:
                elegidos = azar.choice(disponibles.index, size=1, p=peso_modelos) #choice elige un modelo al azar según su peso
                if grande:
                    num_tallas = int(azar.integers(8, 11))
                else:
                    num_tallas = int(azar.integers(3, 9))
            else:
                cuantos_modelos = int(azar.integers(1, 4))
                elegidos = azar.choice(disponibles.index, size=cuantos_modelos, p=peso_modelos)
                num_tallas = 1

            usadas = set() #set guarda valores sin repetir
            for indice in elegidos:
                modelo = disponibles.loc[indice] #loc coge el modelo por su índice
                variantes_del_modelo = variantes[variantes["id_modelo"] == modelo["id_modelo"]]
                id_variante = int(azar.choice(variantes_del_modelo["id_variante"].to_numpy()))

                # Precio: más barato en años anteriores, descuentos en campañas y recargo si es Custom
                anios_antes = 2026 - fecha.year
                precio = modelo["precio_base"] / (1 + SUBIDA_ANUAL) ** anios_antes #** es la potencia: se quita la subida de cada año
                if not custom and fecha.month == 11 and fecha.day >= 24:
                    precio = precio * 0.75
                elif not custom and fecha.month == 1 and fecha.day <= 15:
                    precio = precio * 0.80
                if custom:
                    precio = precio + RECARGO_CUSTOM
                precio = round(precio, 2)

                # Las tallas cercanas a la 41 tienen más probabilidad (forma de campana)
                tallas = tallas_de(modelo["categoria"])
                probabilidades = np.exp(-0.5 * ((tallas - 41) / 2.2) ** 2) #exp con esta fórmula da forma de campana alrededor de la talla 41
                probabilidades = probabilidades / probabilidades.sum()
                cuantas_tallas = min(num_tallas, len(tallas))
                elegidas = azar.choice(tallas, size=cuantas_tallas, replace=not custom, p=probabilidades) #replace=not custom: en un Custom no se repite la talla

                for talla in elegidas:
                    # No se repite la misma variante y talla en un pedido
                    if (id_variante, talla) in usadas:
                        continue
                    usadas.add((id_variante, talla))
                    if grande:
                        cantidad = int(azar.integers(10, 21))
                    elif custom:
                        cantidad = int(azar.integers(2, 11))
                    else:
                        cantidad = int(azar.choice([1, 1, 1, 2]))
                    lineas.append({
                        "id_linea": len(lineas) + 1,
                        "id_pedido": id_pedido,
                        "id_variante": id_variante,
                        "id_modelo": int(modelo["id_modelo"]),
                        "color": COLORES[(id_variante - 1) % len(COLORES)], #% es el resto de la división: va alternando negro y blanco
                        "talla": float(talla),
                        "cantidad": cantidad,
                        "precio_unitario": precio,
                        "logo_club": custom and cliente["tipo"] in ("CLUB", "EQUIPO"),
                        "personalizada": custom,
                    })

            # Estado y fechas del pedido
            if custom:
                tipo = "CUSTOM"
                prefijo = "CUS"
            else:
                tipo = "ESTANDAR"
                prefijo = "PED"

            # Los pedidos de las últimas 3 semanas tienen más probabilidad de seguir en borrador
            reciente = (fin - fecha).days <= 21
            if reciente:
                prob_borrador = 0.35
            else:
                prob_borrador = 0.06
            prob_cancelado = PROB_CANCELACION[tipo]
            prob_confirmado = 1 - prob_borrador - prob_cancelado
            estado = azar.choice(["CONFIRMADO", "CANCELADO", "BORRADOR"], p=[prob_confirmado, prob_cancelado, prob_borrador])

            confirmacion = fecha + pd.Timedelta(hours=int(azar.integers(1, 48)))
            if custom:
                dias_entrega = int(azar.integers(20, 36))
            else:
                dias_entrega = int(azar.integers(3, 13))

            # Un borrador todavía no tiene fechas de entrega ni de confirmación
            fecha_entrega = None
            fecha_confirmacion = None
            if estado != "BORRADOR":
                fecha_entrega = (fecha + pd.Timedelta(days=dias_entrega)).normalize() #normalize quita la hora y deja la fecha a las 00:00
                fecha_confirmacion = confirmacion
            fecha_cancelacion = None
            if estado == "CANCELADO":
                fecha_cancelacion = confirmacion + pd.Timedelta(days=int(azar.integers(1, 10)))

            pedidos.append({
                "id_pedido": id_pedido,
                "ref_odoo": f"{prefijo}-{id_pedido:04d}",
                "tipo": tipo,
                "estado": estado,
                "fecha_pedido": fecha,
                "fecha_entrega_prevista": fecha_entrega,
                "fecha_confirmacion": fecha_confirmacion,
                "fecha_cancelacion": fecha_cancelacion,
                "id_cliente": int(cliente["id_cliente"]),
            })

    # El total de cada pedido es la suma de sus líneas
    pedidos = pd.DataFrame(pedidos)
    lineas = pd.DataFrame(lineas)
    importe_lineas = lineas["cantidad"] * lineas["precio_unitario"]
    total_por_pedido = importe_lineas.groupby(lineas["id_pedido"]).sum().round(2) #groupby suma el importe de las líneas de cada pedido
    pedidos["total"] = pedidos["id_pedido"].map(total_por_pedido) #map busca el total de cada pedido
    return pedidos, lineas


# Stock por variante y talla; los modelos retirados se quedan a 0
def generar_stock(azar, modelos, variantes):
    filas = []
    modelos = modelos.set_index("id_modelo") #set_index usa el id como índice para buscar el modelo con loc
    for _, variante in variantes.iterrows():
        modelo = modelos.loc[variante["id_modelo"]]
        # Los modelos más populares tienen más stock
        if modelo["activo"]:
            media = 10 + 120 * modelo["popularidad"]
        else:
            media = 0
        for talla in tallas_de(variante["categoria"]):
            filas.append({
                "id_variante": variante["id_variante"],
                "id_modelo": variante["id_modelo"],
                "color": variante["color"],
                "talla": float(talla),
                "cantidad": int(azar.poisson(media)),
                "stock_minimo": 5,
                "ultima_actualizacion": FECHA_STOCK,
            })
    return pd.DataFrame(filas)


# Fecha del primer día de un mes contado desde el inicio del histórico
def fecha_del_mes(numero_mes):
    return FECHA_INICIO + pd.DateOffset(months=int(numero_mes))


# Genera todas las tablas con una semilla. La fecha de alta queda antes de la primera compra
def generar(semilla=config.SEMILLA):
    azar = np.random.default_rng(semilla) #default_rng crea un generador de números al azar con semilla, así sale siempre igual
    modelos = generar_modelos(azar)
    variantes = generar_variantes(modelos)
    clientes = generar_clientes(azar)
    pedidos, lineas = generar_pedidos(azar, clientes, modelos, variantes)
    stock = generar_stock(azar, modelos, variantes)

    # La fecha de alta es la más temprana entre la teórica y la primera compra, menos unos días
    alta_teorica = clientes["mes_alta"].map(fecha_del_mes)
    primera_compra_por_cliente = pedidos.groupby("id_cliente")["fecha_pedido"].min()
    primera_compra = clientes["id_cliente"].map(primera_compra_por_cliente)
    alta = primera_compra.fillna(alta_teorica).combine(alta_teorica, min) #rellenar los valores nulos con la fecha teórica; combine se queda con la más temprana
    dias_antes = pd.to_timedelta(azar.integers(1, 30, NUM_CLIENTES), unit="D") #to_timedelta convierte los números en días
    clientes["fecha_alta"] = (alta - dias_antes).dt.normalize() #normalize quita la hora

    return {
        "clientes": clientes[config.COLUMNAS_OBLIGATORIAS["clientes"]],
        "modelos": modelos[config.COLUMNAS_OBLIGATORIAS["modelos"]],
        "pedidos": pedidos[config.COLUMNAS_OBLIGATORIAS["pedidos"]],
        "lineas": lineas[config.COLUMNAS_OBLIGATORIAS["lineas"]],
        "stock": stock[config.COLUMNAS_OBLIGATORIAS["stock"]],
    }


# Copia del histórico con un error de cada regla, apuntado en errores_introducidos.csv
def introducir_errores(tablas):
    copias = {}
    for nombre, tabla in tablas.items():
        copias[nombre] = tabla.copy().astype(object) #astype(object) deja meter cualquier valor en la tabla, también texto erróneo
    tablas = copias
    pedidos = tablas["pedidos"]
    lineas = tablas["lineas"]
    stock = tablas["stock"]
    errores = []

    # Apunta qué error se ha metido y dónde
    def anotar(tabla, registro, regla, texto):
        errores.append({"tabla": tabla, "registro": registro, "regla": regla, "error_introducido": texto})

    anotar("pedidos", pedidos.at[0, "id_pedido"], "03", "id_cliente inexistente (999)")
    pedidos.at[0, "id_cliente"] = 999 #at cambia una celda por su fila y su columna
    anotar("pedidos", pedidos.at[1, "id_pedido"], "04", "fecha_pedido imposible (2026-13-45)")
    pedidos.at[1, "fecha_pedido"] = "2026-13-45"
    anotar("pedidos", pedidos.at[2, "id_pedido"], "07", "estado fuera de catálogo (ENVIADO)")
    pedidos.at[2, "estado"] = "ENVIADO"
    anotar("pedidos", pedidos.at[3, "id_pedido"], "07", "tipo fuera de catálogo (MAYORISTA)")
    pedidos.at[3, "tipo"] = "MAYORISTA"
    anotar("pedidos", pedidos.at[4, "id_pedido"], "09", "id_cliente vacío")
    pedidos.at[4, "id_cliente"] = None
    anotar("pedidos", pedidos.at[5, "id_pedido"], "12", "total que no coincide con sus líneas")
    pedidos.at[5, "total"] = 1.0
    confirmado = pedidos.index[pedidos["estado"] == "CONFIRMADO"][10] #coge el pedido confirmado número 11 (se empieza a contar en 0)
    anotar("pedidos", pedidos.at[confirmado, "id_pedido"], "12", "fecha de cancelación en un pedido confirmado")
    pedidos.at[confirmado, "fecha_cancelacion"] = pedidos.at[confirmado, "fecha_confirmacion"]

    anotar("lineas", lineas.at[500, "id_linea"], "03", "id_pedido inexistente (99999)")
    lineas.at[500, "id_pedido"] = 99999
    anotar("lineas", lineas.at[600, "id_linea"], "05", "cantidad negativa (-3)")
    lineas.at[600, "cantidad"] = -3
    anotar("lineas", lineas.at[700, "id_linea"], "06", "precio_unitario no numérico (abc)")
    lineas.at[700, "precio_unitario"] = "abc"
    anotar("lineas", lineas.at[800, "id_linea"], "08", "talla fuera de rango (60)")
    lineas.at[800, "talla"] = 60.0
    anotar("lineas", lineas.at[900, "id_linea"], "09", "id_modelo vacío")
    lineas.at[900, "id_modelo"] = None
    anotar("lineas", lineas.at[1000, "id_linea"], "02", "id_linea duplicado con datos distintos")
    duplicada = lineas.loc[[1000]].assign(cantidad=99) #loc[[1000]] coge esa fila como tabla y assign le cambia la cantidad
    nuevo_id = int(lineas["id_linea"].max()) + 1
    anotar("lineas", nuevo_id, "10", "línea repetida con el mismo pedido, variante y talla")
    repetida = lineas.loc[[1100]].assign(id_linea=nuevo_id)
    tablas["lineas"] = pd.concat([lineas, duplicada, repetida], ignore_index=True) #concat pega las tablas una debajo de otra

    clave_0 = f"{stock.at[0, 'id_variante']}-{stock.at[0, 'talla']}"
    anotar("stock", clave_0, "11", "stock negativo (-4)")
    stock.at[0, "cantidad"] = -4
    clave_1 = f"{stock.at[1, 'id_variante']}-{stock.at[1, 'talla']}"
    anotar("stock", clave_1, "11", "variante y talla duplicadas con distinta cantidad")
    copia_distinta = stock.loc[[1]].assign(cantidad=1)
    tablas["stock"] = pd.concat([stock, copia_distinta], ignore_index=True)

    return tablas, pd.DataFrame(errores)


# Guarda las tablas en CSV con las fechas en texto y NULL en los vacíos
def guardar(tablas, carpeta):
    for nombre, tabla in tablas.items():
        salida = tabla.copy()
        for columna in config.COLUMNAS_FECHA[nombre]:
            fechas = pd.to_datetime(salida[columna], errors="coerce") #to_datetime pasa a fecha; lo que no es fecha queda vacío
            # Estas dos columnas son solo día; el resto llevan también la hora
            if columna in ("fecha_alta", "fecha_entrega_prevista"):
                formato = "%Y-%m-%d"
            else:
                formato = "%Y-%m-%d %H:%M:%S"
            texto = fechas.dt.strftime(formato) #strftime pasa cada fecha a texto con ese formato
            # Si no era una fecha válida se deja lo que había
            salida[columna] = texto.where(fechas.notna(), salida[columna]) #where deja el texto nuevo donde hay fecha y el valor viejo donde no
        salida = salida.astype(object).where(salida.notna(), "NULL") #pone "NULL" en las celdas vacías
        guardar_csv(salida, carpeta / config.FICHEROS[nombre])


# Resumen de lo que se ha generado
def resumen(tablas, semilla):
    pedidos = tablas["pedidos"]
    lineas = tablas["lineas"]
    meses = pedidos["fecha_pedido"].dt.to_period("M")
    filas = [
        ("origen", "SINTETICO"),
        ("semilla", semilla),
        ("periodo", f"{meses.min()} a {meses.max()}"),
        ("meses", meses.nunique()),
        ("clientes", len(tablas["clientes"])),
        ("clientes_con_pedidos", pedidos["id_cliente"].nunique()),
        ("modelos", len(tablas["modelos"])),
        ("pedidos", len(pedidos)),
        ("pedidos_custom", int((pedidos["tipo"] == "CUSTOM").sum())),
        ("lineas", len(lineas)),
        ("pares", int(lineas["cantidad"].sum())),
        ("filas_stock", len(tablas["stock"])),
    ]
    return pd.DataFrame(filas, columns=["parametro", "valor"])


# Genera el histórico normal y la copia con errores
if __name__ == "__main__":
    argumentos = argparse.ArgumentParser(description="Genera el histórico sintético de Sneaker Factory") #ArgumentParser lee las opciones que se escriben en la consola
    argumentos.add_argument("--semilla", type=int, default=config.SEMILLA)
    semilla = argumentos.parse_args().semilla #parse_args lee lo escrito y .semilla coge esa opción

    tablas = generar(semilla)
    guardar(tablas, config.ENTRADA_SINTETICA)
    datos = resumen(tablas, semilla)
    guardar_csv(datos, config.ENTRADA_SINTETICA / "resumen_generacion.csv")

    con_errores, errores = introducir_errores(tablas)
    guardar(con_errores, config.ENTRADA_SINTETICA_ERRORES)
    guardar_csv(errores, config.ENTRADA_SINTETICA_ERRORES / "errores_introducidos.csv")

    print(datos.to_string(index=False))
    print(f"\nErrores introducidos en la copia: {len(errores)}")