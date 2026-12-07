# Lista de las ocho figuras con el nombre de su fichero y la función que las genera y guarda todas en PNG

import matplotlib.pyplot as plt
import pandas as pd

from utils.trazas import guardar_csv
from visualizaciones.figuras_ventas import boxplot_pares_tipo, comparativa_tipos, histograma_ticket, serie_ingresos
from visualizaciones.figuras_productos import mapa_calor_tallas, pareto_modelos, ranking_modelos
from visualizaciones.figuras_clientes import dispersion_rfm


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
    carpeta.mkdir(parents=True, exist_ok=True) #mkdir crea la carpeta; parents=True crea también las de arriba y exist_ok=True no falla si ya existe
    lecturas = []
    for nombre, funcion in FIGURAS.items(): #items recorre el diccionario sacando el nombre y la función de cada figura
        figura, tabla_figura, lectura = funcion(datos) #llama a la función de la figura que toque
        figura.tight_layout() #tight_layout ajusta los márgenes para que no se corte nada
        figura.savefig(carpeta / (nombre + ".png"), bbox_inches="tight") #savefig guarda la figura en PNG; bbox_inches="tight" quita el borde blanco que sobra
        plt.close(figura) #close cierra la figura para no gastar memoria
        lecturas.append({"figura": nombre + ".png", "lectura": lectura})
    tabla = pd.DataFrame(lecturas)
    guardar_csv(tabla, carpeta / "lecturas.csv")
    return tabla
