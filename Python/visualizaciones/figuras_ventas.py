# Gráficos de ventas y pedidos: ingresos por mes (01), importe por pedido (04),
# pares por pedido según el tipo (05) y peso de Custom frente a estándar (08)

import numpy as np
from matplotlib.ticker import FuncFormatter, PercentFormatter

import analiticas
import config
from visualizaciones.estilo import COLOR_APOYO, COLOR_PRINCIPAL, COLOR_SECUNDARIO, COLOR_SUAVE, PALETA, euros, preparar_figura


# Figura 01: ingresos válidos por mes
def serie_ingresos(datos):
    por_mes = analiticas.ventas_por_periodo(datos)
    figura, eje = preparar_figura("Ingresos válidos por mes", datos, "solo pedidos CONFIRMADOS")
    completos = por_mes[por_mes["mes_completo"]]
    incompletos = por_mes[~por_mes["mes_completo"]] #el ~ niega: los meses que NO están completos

    eje.plot(completos["mes"], completos["ingresos"], marker="o", color=COLOR_PRINCIPAL, linewidth=2.5, label="Ingresos del mes") #plot dibuja una línea con un punto en cada mes
    eje.plot(por_mes["mes"], por_mes["media_movil_3_previos"], linestyle="--", color=COLOR_SECUNDARIO, label="Media de los 3 meses previos")
    if not incompletos.empty:
        eje.scatter(incompletos["mes"], incompletos["ingresos"], color=COLOR_SUAVE, zorder=3, label="Mes en curso (incompleto)") #scatter dibuja puntos sueltos; zorder=3 los pone por encima
    eje.yaxis.set_major_formatter(FuncFormatter(euros)) #FuncFormatter usa la función euros para escribir los números del eje
    eje.set_ylabel("Ingresos (EUR)")
    eje.set_xlabel("Mes")
    eje.tick_params(axis="x", rotation=45) #gira 45 grados los textos del eje X
    eje.legend() #legend pinta la leyenda con los label de cada línea

    if completos.empty:
        lectura = "No hay meses completos con ventas."
    else:
        mejor_mes = completos.loc[completos["ingresos"].idxmax()] #idxmax da la fila con más ingresos y loc la coge entera
        lectura = (f"El mes con más ingresos fue {mejor_mes['mes']} con {euros(mejor_mes['ingresos'])}. " "La línea discontinua usa solo meses anteriores, sin incluir el propio mes.")
    return figura, por_mes, lectura


# Figura 04: histograma del importe por pedido
def histograma_ticket(datos):
    pedidos, lineas = analiticas.ventas(datos)
    figura, eje = preparar_figura("Distribución del importe por pedido", datos, "solo pedidos CONFIRMADOS · eje X logarítmico")

    importes = pedidos.loc[pedidos["importe"] > 0, "importe"] #loc filtra las filas con importe mayor que 0 y coge solo la columna importe
    # Las barras se reparten en escala logarítmica porque hay pedidos muy grandes
    if len(importes) > 1:
        bordes = np.logspace(np.log10(importes.min()), np.log10(importes.max()), 30) #logspace crea 30 bordes repartidos en escala logarítmica
    else:
        bordes = 10

    for tipo, color in zip(config.TIPOS_PEDIDO, PALETA): #zip recorre los tipos y los colores a la vez
        del_tipo = pedidos.loc[(pedidos["tipo_pedido"] == tipo) & (pedidos["importe"] > 0), "importe"]
        if not del_tipo.empty:
            eje.hist(del_tipo, bins=bordes, color=color, alpha=0.75, edgecolor="white", label=tipo) #hist dibuja el histograma con esos bordes; alpha es la transparencia

    media = pedidos["importe"].mean()
    mediana = pedidos["importe"].median()
    eje.axvline(media, color=COLOR_APOYO, linestyle="--", linewidth=2, label="Media: " + euros(media)) #axvline dibuja una línea vertical en la media
    eje.axvline(mediana, color=COLOR_APOYO, linewidth=2.5, label="Mediana: " + euros(mediana))
    eje.set_xscale("log") #pone el eje X en escala logarítmica
    eje.xaxis.set_major_formatter(FuncFormatter(euros))
    eje.set_xlabel("Importe del pedido (EUR, escala logarítmica)")
    eje.set_ylabel("Número de pedidos")
    eje.legend()

    if media > mediana:
        lectura = (f"La media ({euros(media)}) es mayor que la mediana ({euros(mediana)}) porque unos pocos pedidos " "grandes estiran la distribución hacia la derecha; la mediana representa mejor el pedido típico.")
    else:
        lectura = (f"Media ({euros(media)}) y mediana ({euros(mediana)}) están próximas: la distribución es " "simétrica.")
    return figura, pedidos[["id_pedido", "tipo_pedido", "importe"]], lectura


# Figura 05: pares por pedido según el tipo
def boxplot_pares_tipo(datos):
    pedidos, lineas = analiticas.ventas(datos)
    figura, eje = preparar_figura("Pares por pedido según tipo de pedido", datos, "solo pedidos CONFIRMADOS")

    # Solo los tipos que tienen algún pedido
    tipos = []
    grupos = []
    for tipo in config.TIPOS_PEDIDO:
        pares_del_tipo = pedidos.loc[pedidos["tipo_pedido"] == tipo, "pares"]
        if not pares_del_tipo.empty:
            tipos.append(tipo)
            grupos.append(pares_del_tipo)

    caja = eje.boxplot(grupos, tick_labels=tipos, patch_artist=True, widths=0.5, medianprops={"color": "white", "linewidth": 2}) #boxplot dibuja una caja por tipo con la mediana y los cuartiles
    for parche, color in zip(caja["boxes"], PALETA):
        parche.set_facecolor(color) #set_facecolor pinta el relleno de cada caja
    eje.set_ylabel("Pares por pedido")
    eje.set_xlabel("Tipo de pedido")

    textos = []
    for tipo, pares in zip(tipos, grupos):
        textos.append(f"{tipo} {pares.median():g}") #:g quita los decimales que sobran
    lectura = ("Mediana de pares por pedido: " + ", ".join(textos) + ". Los puntos sueltos son atípicos según la " "regla IQR; se conservan, no se borran automáticamente.")
    return figura, pedidos[["id_pedido", "tipo_pedido", "pares"]], lectura


# Figura 08: Custom frente a estándar
def comparativa_tipos(datos):
    tipos = analiticas.custom_vs_estandar(datos)
    figura, eje = preparar_figura("Peso de Custom y estándar", datos, "% sobre el total de ventas válidas")

    medidas = ["peso_pedidos_venta_pct", "peso_pares_pct", "peso_ingresos_pct"]
    etiquetas = ["Pedidos", "Pares", "Ingresos"]
    posiciones = np.arange(len(medidas)) #arange da las posiciones 0, 1, 2 de cada grupo de barras
    ancho = 0.38
    # Una barra por tipo al lado de la otra
    numero = 0
    for _, fila in tipos.iterrows(): #recorrer un DataFrame fila a fila.
        desplazamiento = (numero - 0.5) * ancho
        barras = eje.bar(posiciones + desplazamiento, fila[medidas].astype(float), ancho, color=PALETA[numero], label=fila["tipo_pedido"]) #bar dibuja barras verticales, movidas a un lado para que no se pisen
        eje.bar_label(barras, fmt="%.1f %%", padding=3, fontsize=9) #bar_label escribe el valor encima de cada barra
        numero += 1
    eje.set_xticks(posiciones, etiquetas) #pone el nombre de cada grupo debajo de sus barras
    eje.yaxis.set_major_formatter(PercentFormatter()) #PercentFormatter añade el % a los números del eje
    eje.set_ylim(0, 110)
    eje.set_ylabel("% del total")
    eje.legend(title="Tipo de pedido")

    custom = tipos.set_index("tipo_pedido").loc["CUSTOM"] #set_index usa el tipo como índice y loc coge la fila CUSTOM
    lectura = (f"Los pedidos Custom son el {custom['peso_pedidos_venta_pct']:.1f} % de los pedidos y aportan el " f"{custom['peso_ingresos_pct']:.1f} % de los ingresos.")
    if custom["peso_ingresos_pct"] > custom["peso_pedidos_venta_pct"]:
        lectura = lectura + " Son menos pedidos, pero de mayor importe."
    return figura, tipos, lectura
