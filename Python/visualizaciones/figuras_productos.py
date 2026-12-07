# Gráficos de modelos y tallas: ranking de modelos por pares (02), Pareto de ingresos (03)
# y mapa de calor del reparto de tallas dentro de cada modelo (06)

from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, PercentFormatter

import analiticas
import config
from visualizaciones.estilo import COLOR_APOYO, COLOR_PRINCIPAL, COLOR_SECUNDARIO, COLOR_SUAVE, euros, preparar_figura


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
    mejores = con_ventas.sort_values("pares", ascending=False).head(maximo) #ordena de más a menos pares y head se queda con los primeros
    # Se da la vuelta para que el primero salga arriba en el gráfico
    mejores = mejores.iloc[::-1] #iloc[::-1] da la vuelta a las filas
    figura, eje = preparar_figura(f"Top {len(mejores)} modelos por pares vendidos", datos, "solo pedidos CONFIRMADOS")

    colores = []
    for clase in mejores["clase_abc"]:
        colores.append(color_de_clase(clase))
    barras = eje.barh(mejores["modelo"], mejores["pares"], color=colores) #barh dibuja barras horizontales
    eje.bar_label(barras, padding=4, fontsize=9) #bar_label escribe el valor al lado de cada barra
    eje.set_xlabel("Pares vendidos")
    eje.grid(axis="y", visible=False) #quita las líneas de la rejilla del eje Y

    leyenda = [
        Patch(color=COLOR_PRINCIPAL, label="Clase A"), #Patch es un cuadrado de color para la leyenda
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
    eje_acumulado = eje.twinx() #twinx crea un segundo eje Y a la derecha que comparte el eje X
    eje_acumulado.plot(modelos["modelo"], modelos["acumulado_pct"], color=COLOR_SECUNDARIO, marker="o", label="% acumulado")
    eje_acumulado.axhline(config.UMBRAL_ABC_A * 100, color=COLOR_APOYO, linestyle="--", label=f"Límite clase A ({config.UMBRAL_ABC_A:.0%})") #axhline dibuja una línea horizontal en el límite de la clase A; :.0% escribe 0.8 como 80%
    eje_acumulado.set_ylim(0, 105)
    eje_acumulado.yaxis.set_major_formatter(PercentFormatter())
    eje_acumulado.set_ylabel("% acumulado de ingresos")
    eje_acumulado.grid(False)

    # Una sola leyenda con lo de los dos ejes
    lineas_eje, textos_eje = eje.get_legend_handles_labels() #saca las líneas y los textos de la leyenda de cada eje para juntarlos
    lineas_acumulado, textos_acumulado = eje_acumulado.get_legend_handles_labels()
    eje.legend(lineas_eje + lineas_acumulado, textos_eje + textos_acumulado, loc="center right")

    clase_a = int((modelos["clase_abc"] == "A").sum())
    lectura = (f"{clase_a} de {len(modelos)} modelos con ventas generan hasta el {config.UMBRAL_ABC_A:.0%} de los " "ingresos (clase A): son los que no deben quedarse sin stock.")
    return figura, modelos, lectura


# Figura 06: mapa de calor modelo × talla
def mapa_calor_tallas(datos):
    matriz = analiticas.matriz_modelo_talla(datos, proporcion=True).set_index("modelo") #set_index usa el modelo como índice de la tabla
    figura, eje = preparar_figura("Reparto de tallas dentro de cada modelo", datos, "% de pares de cada modelo")
    alto = max(4, 0.45 * len(matriz) + 2)
    figura.set_size_inches(12, alto) #cambia el tamaño de la figura según los modelos que haya

    imagen = eje.imshow(matriz.to_numpy(), aspect="auto", cmap="RdPu") #imshow pinta la tabla como una imagen de colores (mapa de calor)
    # Si hay muchas tallas se giran los números para que no se pisen
    if len(matriz.columns) > 15:
        giro = 90
    else:
        giro = 0
    eje.set_xticks(range(len(matriz.columns)), matriz.columns, rotation=giro) #pone una marca por talla con su nombre
    eje.set_yticks(range(len(matriz.index)), matriz.index)
    eje.set_xlabel("Talla (EU)")
    eje.grid(False)
    barra = figura.colorbar(imagen, ax=eje) #colorbar añade la barra que explica qué valor es cada color
    barra.set_label("% de pares del modelo")

    if matriz.empty:
        talla_principal = "-"
    else:
        talla_principal = matriz.mean().idxmax() #mean hace la media de cada talla e idxmax da la que más tiene
    lectura = (f"La talla {talla_principal} concentra de media la mayor parte de los pares. Cada fila suma 100 %, " "así que se comparan tallas dentro de un modelo, no volúmenes entre modelos.")
    return figura, matriz.reset_index(), lectura
