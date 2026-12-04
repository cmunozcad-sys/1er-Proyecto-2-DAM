# Gráficos PNG del análisis con matplotlib

import matplotlib

# Backend sin ventana para guardar los gráficos en fichero
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, MaxNLocator, PercentFormatter

import analiticas
import config
from utils.trazas import guardar_csv

# Colores de los gráficos
COLOR_PRINCIPAL = (0.93, 0.27, 0.45)
COLOR_SECUNDARIO = (0.15, 0.17, 0.25)
COLOR_APOYO = (0.98, 0.65, 0.20)
COLOR_SUAVE = (0.80, 0.82, 0.86)
PALETA = [COLOR_PRINCIPAL, COLOR_SECUNDARIO, COLOR_APOYO, (0.30, 0.65, 0.80), (0.45, 0.75, 0.45), (0.60, 0.45, 0.80), (0.55, 0.55, 0.55)]

# Estilo común de todas las figuras
plt.rcParams.update({
    "figure.figsize": (11, 6),
    "figure.dpi": 110,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titlesize": 15,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.labelsize": 11,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "legend.frameon": False,
})


# Formato de euros para los ejes: 1500 pasa a "1.500 €"
def euros(valor, posicion=None):
    texto = f"{valor:,.0f} €"
    return texto.replace(",", ".")


# Texto con los filtros aplicados, por ejemplo "tipos=CUSTOM; tallas=41,42" o "sin filtros"
def texto_filtros(datos):
    filtros = datos.get("filtros", {})
    partes = []
    for nombre, valor in filtros.items():
        if valor is None or valor == []:
            continue
        if isinstance(valor, (list, tuple)):
            textos = []
            for elemento in valor:
                textos.append(str(elemento))
            valor = ",".join(textos)
        partes.append(f"{nombre}={valor}")
    if partes:
        return "; ".join(partes)
    return "sin filtros"


# Crea la figura con el título y un subtítulo con el origen, el primer y el último mes y la fecha de corte.
# Abajo pone la hora de ejecución y los filtros, para saber de qué datos sale cada gráfico
def preparar_figura(titulo, datos, nota=""):
    figura, eje = plt.subplots()
    eje.set_title(titulo, pad=28)
    fechas = datos["pedidos"]["fecha_pedido"]
    primer_mes = fechas.min().strftime("%Y-%m")
    ultimo_mes = fechas.max().strftime("%Y-%m")
    corte = datos["fecha_corte"].strftime("%Y-%m-%d")
    subtitulo = f"Datos {datos['origen']} · {primer_mes} a {ultimo_mes} · corte {corte}"
    if nota:
        subtitulo = subtitulo + " · " + nota
    eje.text(0, 1.02, subtitulo, transform=eje.transAxes, fontsize=10, color="0.4")
    ejecucion = datos.get("ejecucion")
    if ejecucion is None:
        ejecucion = pd.Timestamp.now()
    pie = f"Ejecución {ejecucion:%Y-%m-%d %H:%M:%S} · Filtros: {texto_filtros(datos)}"
    figura.text(0.01, 0.005, pie, fontsize=8, color="0.45")
    return figura, eje


# Figura 01: ingresos válidos por mes
def serie_ingresos(datos):
    por_mes = analiticas.ventas_por_periodo(datos)
    figura, eje = preparar_figura("Ingresos válidos por mes", datos, "solo pedidos CONFIRMADOS")
    completos = por_mes[por_mes["mes_completo"]]
    incompletos = por_mes[~por_mes["mes_completo"]]

    eje.plot(completos["mes"], completos["ingresos"], marker="o", color=COLOR_PRINCIPAL, linewidth=2.5, label="Ingresos del mes")
    eje.plot(por_mes["mes"], por_mes["media_movil_3_previos"], linestyle="--", color=COLOR_SECUNDARIO, label="Media de los 3 meses previos")
    if not incompletos.empty:
        eje.scatter(incompletos["mes"], incompletos["ingresos"], color=COLOR_SUAVE, zorder=3,
                    label="Mes en curso (incompleto)")
    eje.yaxis.set_major_formatter(FuncFormatter(euros))
    eje.set_ylabel("Ingresos (EUR)")
    eje.set_xlabel("Mes")
    eje.tick_params(axis="x", rotation=45)
    eje.legend()

    if completos.empty:
        lectura = "No hay meses completos con ventas."
    else:
        mejor_mes = completos.loc[completos["ingresos"].idxmax()]
        lectura = (f"El mes con más ingresos fue {mejor_mes['mes']} con {euros(mejor_mes['ingresos'])}. " "La línea discontinua usa solo meses anteriores, sin incluir el propio mes.")
    return figura, por_mes, lectura


# Color de la barra según la clase ABC del modelo
def color_de_clase(clase):
    if clase == "A":
        return COLOR_PRINCIPAL
    if clase == "B":
        return COLOR_SECUNDARIO
    return COLOR_SUAVE


# Figura 02: modelos con más pares vendidos
def ranking_modelos(datos, maximo=12):
    modelos = analiticas.modelos_abc(datos)
    con_ventas = modelos[modelos["pares"] > 0]
    mejores = con_ventas.sort_values("pares", ascending=False).head(maximo)
    # Se da la vuelta para que el primero salga arriba en el gráfico
    mejores = mejores.iloc[::-1]
    figura, eje = preparar_figura(f"Top {len(mejores)} modelos por pares vendidos", datos, "solo pedidos CONFIRMADOS")

    colores = []
    for clase in mejores["clase_abc"]:
        colores.append(color_de_clase(clase))
    barras = eje.barh(mejores["modelo"], mejores["pares"], color=colores)
    eje.bar_label(barras, padding=4, fontsize=9)
    eje.set_xlabel("Pares vendidos")
    eje.grid(axis="y", visible=False)

    leyenda = [
        Patch(color=COLOR_PRINCIPAL, label="Clase A"),
        Patch(color=COLOR_SECUNDARIO, label="Clase B"),
        Patch(color=COLOR_SUAVE, label="Clase C"),
    ]
    eje.legend(handles=leyenda, loc="lower right")

    if mejores.empty:
        lectura = "No hay ventas en el periodo."
    else:
        lider = mejores.iloc[-1]
        lectura = (f"{lider['modelo']} es el modelo con más pares vendidos ({int(lider['pares'])}). " "El color indica la clase ABC calculada por ingresos, no por pares.")
    return figura, mejores.iloc[::-1], lectura


# Figura 03: Pareto de ingresos por modelo
def pareto_modelos(datos):
    modelos = analiticas.modelos_abc(datos)
    modelos = modelos[modelos["ingresos"] > 0]
    figura, eje = preparar_figura("Pareto de ingresos por modelo", datos, "solo pedidos CONFIRMADOS")

    eje.bar(modelos["modelo"], modelos["ingresos"], color=COLOR_PRINCIPAL, label="Ingresos del modelo")
    eje.yaxis.set_major_formatter(FuncFormatter(euros))
    eje.set_ylabel("Ingresos (EUR)")
    eje.tick_params(axis="x", rotation=60)

    # Segundo eje a la derecha con el % acumulado
    eje_acumulado = eje.twinx()
    eje_acumulado.plot(modelos["modelo"], modelos["acumulado_pct"], color=COLOR_SECUNDARIO, marker="o", label="% acumulado")
    eje_acumulado.axhline(config.UMBRAL_ABC_A * 100, color=COLOR_APOYO, linestyle="--", label=f"Límite clase A ({config.UMBRAL_ABC_A:.0%})")
    eje_acumulado.set_ylim(0, 105)
    eje_acumulado.yaxis.set_major_formatter(PercentFormatter())
    eje_acumulado.set_ylabel("% acumulado de ingresos")
    eje_acumulado.grid(False)

    # Una sola leyenda con lo de los dos ejes
    lineas_eje, textos_eje = eje.get_legend_handles_labels()
    lineas_acumulado, textos_acumulado = eje_acumulado.get_legend_handles_labels()
    eje.legend(lineas_eje + lineas_acumulado, textos_eje + textos_acumulado, loc="center right")

    clase_a = int((modelos["clase_abc"] == "A").sum())
    lectura = (f"{clase_a} de {len(modelos)} modelos con ventas generan hasta el {config.UMBRAL_ABC_A:.0%} de los " "ingresos (clase A): son los que no deben quedarse sin stock.")
    return figura, modelos, lectura


# Figura 04: histograma del importe por pedido
def histograma_ticket(datos):
    pedidos, lineas = analiticas.ventas(datos)
    figura, eje = preparar_figura("Distribución del importe por pedido", datos, "solo pedidos CONFIRMADOS · eje X logarítmico")

    importes = pedidos.loc[pedidos["importe"] > 0, "importe"]
    # Las barras se reparten en escala logarítmica porque hay pedidos muy grandes
    if len(importes) > 1:
        bordes = np.logspace(np.log10(importes.min()), np.log10(importes.max()), 30)
    else:
        bordes = 10

    for tipo, color in zip(config.TIPOS_PEDIDO, PALETA):
        del_tipo = pedidos.loc[(pedidos["tipo_pedido"] == tipo) & (pedidos["importe"] > 0), "importe"]
        if not del_tipo.empty:
            eje.hist(del_tipo, bins=bordes, color=color, alpha=0.75, edgecolor="white", label=tipo)

    media = pedidos["importe"].mean()
    mediana = pedidos["importe"].median()
    eje.axvline(media, color=COLOR_APOYO, linestyle="--", linewidth=2, label="Media: " + euros(media))
    eje.axvline(mediana, color=COLOR_APOYO, linewidth=2.5, label="Mediana: " + euros(mediana))
    eje.set_xscale("log")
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

    caja = eje.boxplot(grupos, tick_labels=tipos, patch_artist=True, widths=0.5, medianprops={"color": "white", "linewidth": 2})
    for parche, color in zip(caja["boxes"], PALETA):
        parche.set_facecolor(color)
    eje.set_ylabel("Pares por pedido")
    eje.set_xlabel("Tipo de pedido")

    textos = []
    for tipo, pares in zip(tipos, grupos):
        textos.append(f"{tipo} {pares.median():g}")
    lectura = ("Mediana de pares por pedido: " + ", ".join(textos) + ". Los puntos sueltos son atípicos según la " "regla IQR; se conservan, no se borran automáticamente.")
    return figura, pedidos[["id_pedido", "tipo_pedido", "pares"]], lectura


# Figura 06: mapa de calor modelo × talla
def mapa_calor_tallas(datos):
    matriz = analiticas.matriz_modelo_talla(datos, proporcion=True).set_index("modelo")
    figura, eje = preparar_figura("Reparto de tallas dentro de cada modelo", datos, "% de pares de cada modelo")
    alto = max(4, 0.45 * len(matriz) + 2)
    figura.set_size_inches(12, alto)

    imagen = eje.imshow(matriz.to_numpy(), aspect="auto", cmap="RdPu")
    # Si hay muchas tallas se giran los números para que no se pisen
    if len(matriz.columns) > 15:
        giro = 90
    else:
        giro = 0
    eje.set_xticks(range(len(matriz.columns)), matriz.columns, rotation=giro)
    eje.set_yticks(range(len(matriz.index)), matriz.index)
    eje.set_xlabel("Talla (EU)")
    eje.grid(False)
    barra = figura.colorbar(imagen, ax=eje)
    barra.set_label("% de pares del modelo")

    if matriz.empty:
        talla_principal = "-"
    else:
        talla_principal = matriz.mean().idxmax()
    lectura = (f"La talla {talla_principal} concentra de media la mayor parte de los pares. Cada fila suma 100 %, " "así que se comparan tallas dentro de un modelo, no volúmenes entre modelos.")
    return figura, matriz.reset_index(), lectura


# Figura 07: clientes por pedidos y gasto
def dispersion_rfm(datos):
    clientes = analiticas.clientes_rfm(datos)
    figura, eje = preparar_figura("Clientes: frecuencia frente a gasto", datos, "segmentos RFM")

    for segmento, color in zip(sorted(clientes["segmento"].unique()), PALETA):
        del_segmento = clientes[clientes["segmento"] == segmento]
        eje.scatter(del_segmento["frequency"], del_segmento["monetary"], s=70, color=color, alpha=0.85,
                    label=segmento, edgecolor="white")
    eje.yaxis.set_major_formatter(FuncFormatter(euros))
    eje.xaxis.set_major_locator(MaxNLocator(integer=True))
    eje.set_xlabel("Pedidos confirmados del cliente (frequency)")
    eje.set_ylabel("Gasto total (EUR)")
    eje.legend(title="Segmento RFM")

    # La correlación solo tiene sentido si hay clientes suficientes y con valores distintos
    se_puede_calcular = (len(clientes) > 2 and clientes["frequency"].nunique() > 1 and clientes["monetary"].nunique() > 1)
    if se_puede_calcular:
        correlacion = clientes["frequency"].corr(clientes["monetary"])
    else:
        correlacion = np.nan

    if np.isnan(correlacion):
        lectura = ("Hay muy pocos clientes o todos tienen el mismo número de pedidos: no se puede calcular una " "correlación fiable.")
    else:
        lectura = (f"Correlación entre pedidos y gasto: {correlacion:.2f} (de -1 a 1). Los puntos alejados de la " "nube son clientes que gastan mucho con pocos pedidos o al revés.")
    return figura, clientes[["id_cliente", "frequency", "monetary", "recency_dias", "segmento"]], lectura


# Figura 08: Custom frente a estándar
def comparativa_tipos(datos):
    tipos = analiticas.custom_vs_estandar(datos)
    figura, eje = preparar_figura("Peso de Custom y estándar", datos, "% sobre el total de ventas válidas")

    medidas = ["peso_pedidos_venta_pct", "peso_pares_pct", "peso_ingresos_pct"]
    etiquetas = ["Pedidos", "Pares", "Ingresos"]
    posiciones = np.arange(len(medidas))
    ancho = 0.38
    # Una barra por tipo al lado de la otra
    numero = 0
    for _, fila in tipos.iterrows():
        desplazamiento = (numero - 0.5) * ancho
        barras = eje.bar(posiciones + desplazamiento, fila[medidas].astype(float), ancho, color=PALETA[numero], label=fila["tipo_pedido"])
        eje.bar_label(barras, fmt="%.1f %%", padding=3, fontsize=9)
        numero += 1
    eje.set_xticks(posiciones, etiquetas)
    eje.yaxis.set_major_formatter(PercentFormatter())
    eje.set_ylim(0, 110)
    eje.set_ylabel("% del total")
    eje.legend(title="Tipo de pedido")

    custom = tipos.set_index("tipo_pedido").loc["CUSTOM"]
    lectura = (f"Los pedidos Custom son el {custom['peso_pedidos_venta_pct']:.1f} % de los pedidos y aportan el " f"{custom['peso_ingresos_pct']:.1f} % de los ingresos.")
    if custom["peso_ingresos_pct"] > custom["peso_pedidos_venta_pct"]:
        lectura = lectura + " Son menos pedidos, pero de mayor importe."
    return figura, tipos, lectura


# Nombre del fichero de cada figura y la función que la crea
FIGURAS = {
    "01_serie_ingresos_mensuales": serie_ingresos,
    "02_ranking_modelos_pares": ranking_modelos,
    "03_pareto_ingresos_modelos": pareto_modelos,
    "04_histograma_importe_pedido": histograma_ticket,
    "05_boxplot_pares_por_tipo": boxplot_pares_tipo,
    "06_mapa_calor_modelo_talla": mapa_calor_tallas,
    "07_dispersion_clientes_rfm": dispersion_rfm,
    "08_comparativa_custom_estandar": comparativa_tipos,
}


# Genera y guarda todas las figuras y un CSV con la lectura de cada una
def guardar_figuras(datos, carpeta):
    carpeta.mkdir(parents=True, exist_ok=True)
    lecturas = []
    for nombre, funcion in FIGURAS.items():
        figura, tabla_figura, lectura = funcion(datos)
        figura.tight_layout()
        figura.savefig(carpeta / (nombre + ".png"), bbox_inches="tight")
        plt.close(figura)
        lecturas.append({"figura": nombre + ".png", "lectura": lectura})
    tabla = pd.DataFrame(lecturas)
    guardar_csv(tabla, carpeta / "lecturas.csv")
    return tabla