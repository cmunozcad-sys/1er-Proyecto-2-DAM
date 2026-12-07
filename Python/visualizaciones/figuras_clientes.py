# Gráfico de clientes: dispersión de pedidos frente a gasto, coloreada por segmento RFM (07)

import numpy as np
from matplotlib.ticker import FuncFormatter, MaxNLocator

import analiticas
from visualizaciones.estilo import PALETA, euros, preparar_figura


# Figura 07: clientes por pedidos y gasto
def dispersion_rfm(datos):
    clientes = analiticas.clientes_rfm(datos)
    figura, eje = preparar_figura("Clientes: frecuencia frente a gasto", datos, "segmentos RFM")

    for segmento, color in zip(sorted(clientes["segmento"].unique()), PALETA): #zip recorre los segmentos (sin repetir y ordenados) y los colores a la vez
        del_segmento = clientes[clientes["segmento"] == segmento]
        eje.scatter(del_segmento["frequency"], del_segmento["monetary"], s=70, color=color, alpha=0.85, label=segmento, edgecolor="white") #scatter dibuja un punto por cliente; s es el tamaño del punto
    eje.yaxis.set_major_formatter(FuncFormatter(euros)) #FuncFormatter usa la función euros para escribir los números del eje
    eje.xaxis.set_major_locator(MaxNLocator(integer=True)) #MaxNLocator hace que el eje X solo tenga números enteros
    eje.set_xlabel("Pedidos confirmados del cliente (frequency)")
    eje.set_ylabel("Gasto total (EUR)")
    eje.legend(title="Segmento RFM")

    # La correlación solo tiene sentido si hay clientes suficientes y con valores distintos
    se_puede_calcular = (len(clientes) > 2 and clientes["frequency"].nunique() > 1 and clientes["monetary"].nunique() > 1)
    if se_puede_calcular:
        correlacion = clientes["frequency"].corr(clientes["monetary"]) #corr calcula la correlación entre pedidos y gasto (de -1 a 1)
    else:
        correlacion = np.nan

    if np.isnan(correlacion): #isnan es True si la correlación no se ha podido calcular
        lectura = ("Hay muy pocos clientes o todos tienen el mismo número de pedidos: no se puede calcular una " "correlación fiable.")
    else:
        lectura = (f"Correlación entre pedidos y gasto: {correlacion:.2f} (de -1 a 1). Los puntos alejados de la " "nube son clientes que gastan mucho con pocos pedidos o al revés.")
    return figura, clientes[["id_cliente", "frequency", "monetary", "recency_dias", "segmento"]], lectura
