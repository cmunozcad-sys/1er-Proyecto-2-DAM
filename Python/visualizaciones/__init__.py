# Gráficos PNG del análisis con matplotlib
#
# Antes todo estaba en un único visualizaciones.py. Ahora está separado así:
#   estilo.py             colores, estilo de matplotlib, formato de euros y figura base
#   figuras_ventas.py     figuras 01, 04, 05 y 08: ingresos, importe y pares por pedido, Custom frente a estándar
#   figuras_productos.py  figuras 02, 03 y 06: ranking de modelos, Pareto y mapa de calor de tallas
#   figuras_clientes.py   figura 07: dispersión de clientes por segmento RFM
#   guardado.py           lista de las figuras y guardar_figuras, que las genera todas
#
# estilo.py va el primero porque pone el backend "Agg" antes de dibujar nada.
# Aquí se importa todo para que el resto del proyecto siga usando "import visualizaciones"
# y "visualizaciones.guardar_figuras(...)" igual que antes

from visualizaciones.estilo import (
    COLOR_PRINCIPAL,
    COLOR_SECUNDARIO,
    COLOR_APOYO,
    COLOR_SUAVE,
    PALETA,
    euros,
    texto_filtros,
    preparar_figura,
)
from visualizaciones.figuras_ventas import (
    serie_ingresos,
    histograma_ticket,
    boxplot_pares_tipo,
    comparativa_tipos,
)
from visualizaciones.figuras_productos import (
    color_de_clase,
    ranking_modelos,
    pareto_modelos,
    mapa_calor_tallas,
)
from visualizaciones.figuras_clientes import (
    dispersion_rfm,
)
from visualizaciones.guardado import (
    FIGURAS,
    guardar_figuras,
)
