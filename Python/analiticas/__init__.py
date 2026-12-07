# Cálculos del análisis: filtros, KPIs, ABC, RFM, stock, anomalías, hipótesis, clustering y conciliación con SQL
#
# Antes todo estaba en un único analiticas.py. Ahora cada tema tiene su archivo:
#   base.py            piezas comunes: filtros vacíos, dividir, metadatos de cada resultado y ventas()
#   preparacion.py     prepara los datos (fecha de corte, calendario) y aplica los filtros
#   resumen_ventas.py  pedidos, ventas por mes, Custom frente a estándar, KPIs y periodo anterior
#   productos.py       rankings, modelos ABC, matriz modelo x talla y margen
#   demanda.py         pares por modelo y mes, productos estacionales y cambios de tallas
#   clientes.py        RFM de clientes y cohortes
#   clustering.py      grupos de clientes con KMeans
#   stock.py           stock, cobertura y alertas
#   calidad.py         calidad de los datos, anomalías y conciliación con SQL
#   estadistica.py     estadísticos, hipótesis y limitaciones
#
# Aquí se importa todo para que el resto del proyecto siga usando "import analiticas"
# y "analiticas.calcular_kpis(...)" igual que antes

from analiticas.base import (
    FILTROS_VACIOS,
    MESES_DEL_ANIO,
    dividir,
    completar_filtros,
    filtros_usados,
    nombre_del_mes,
    con_metadatos,
    ventas,
)
from analiticas.preparacion import (
    preparar_datos,
    aplicar_filtros,
    anadir_calendario,
    anadir_variables_pedido,
    catalogo_variables,
)
from analiticas.resumen_ventas import (
    KPIS_COMPARABLES,
    pedidos_unicos,
    ventas_por_periodo,
    custom_vs_estandar,
    participacion_top,
    calcular_kpis,
    importes_por_pedido,
    comparar_periodo_anterior,
)
from analiticas.productos import (
    talla_mas_solicitada,
    ranking,
    modelos_abc,
    ranking_tallas,
    ranking_clientes,
    matriz_modelo_talla,
    margen,
)
from analiticas.demanda import (
    media_3_meses_anteriores,
    demanda_modelo_mes,
    matriz_modelo_mes,
    productos_estacionales,
    tipo_de_cambio,
    cambios_mezcla_tallas,
)
from analiticas.clientes import (
    puntuar,
    segmento_rfm,
    clientes_rfm,
    resumen_segmentos_rfm,
    numero_de_meses,
    cohortes,
)
from analiticas.clustering import (
    VARIABLES_CLUSTER,
    nombrar_cluster,
    marcar_tablas_cluster,
    clustering_clientes,
)
from analiticas.stock import (
    ORDEN_ALERTAS,
    alerta_stock,
    texto_cobertura,
    stock_cobertura,
    stock_por_modelo,
)
from analiticas.calidad import (
    estado_calidad,
    contar_por_tabla,
    calidad_datos,
    incidencias_por_regla,
    limites_iqr,
    anomalias,
    reconciliacion_sql,
)
from analiticas.estadistica import (
    describir,
    estadisticos,
    bootstrap_diferencia,
    contrastar,
    hipotesis,
    limitaciones,
)
