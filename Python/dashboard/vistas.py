# Las seis vistas del dashboard y la barra de estado del refresco

import plotly.graph_objects as go
import streamlit as st

import analiticas
import config
import refresco
from dashboard import interfaz

# Nombres y formatos de los KPIs que se comparan
ETIQUETAS_KPI = {
    "ingresos_validos": "Ingresos válidos",
    "pares_vendidos": "Pares vendidos",
    "pedidos_confirmados": "Pedidos confirmados",
    "ticket_medio": "Ticket medio",
}
FORMATOS_KPI = {"ingresos_validos": interfaz.euros, "ticket_medio": interfaz.euros}
# Color del semáforo de calidad y tipo de aviso según el estado del refresco
ESTADO_CALIDAD = {"CORRECTO": "correcto", "CON RECHAZOS": "alerta", "BLOQUEADO": "error"}
AVISO_REFRESCO = {
    refresco.CORRECTO: "info",
    refresco.SIN_CAMBIOS: "info",
    refresco.DATOS_INVALIDOS: "error",
    refresco.ERROR_CARGA: "error",
}


# Barra de arriba con el estado del último ciclo y la última actualización válida
def barra_refresco(ultimo, valido):
    if valido:
        actualizado = valido["comprobado"].strftime("%d/%m/%Y %H:%M:%S") #strftime pasa la fecha a texto día/mes/año hora
        filas = interfaz.numero(valido["filas_validas"])
    else:
        actualizado = "ninguna"
        filas = "0"
    comprobado = ultimo["comprobado"].strftime("%d/%m/%Y %H:%M:%S")
    segundos = interfaz.numero(ultimo["duracion"], 2)
    titulo = f"Refresco cada {config.INTERVALO_REFRESCO} · estado: {ultimo['estado']}"
    texto = (f"Última comprobación {comprobado} · Última actualización válida {actualizado} · {filas} filas "
            f"válidas · {ultimo['procedencia']} · procesado en {segundos} s")
    interfaz.aviso(titulo, texto, AVISO_REFRESCO[ultimo["estado"]])


# Aviso cuando un ciclo falla; si había datos válidos se marcan como desactualizados
def ciclo_fallido(ultimo, valido):
    interfaz.aviso("No se publican resultados de este ciclo",
                    f"{ultimo['estado'].capitalize()}: {ultimo['explicacion']}. Revisa la tabla de incidencias.",
                    "error")
    st.dataframe(ultimo["incidencias"], width="stretch", hide_index=True) #dataframe enseña la tabla en la página; hide_index oculta el índice
    if valido:
        fecha_datos = valido["comprobado"].strftime("%d/%m/%Y %H:%M:%S")
        interfaz.aviso("DESACTUALIZADO · datos de " + fecha_datos, "Se sigue mostrando el último resultado válido. El panel se recupera solo en cuanto los CSV " "vuelvan a estar bien.", "error")


# Interruptor para enseñar la tabla de datos de un gráfico
def ver_datos(tabla, clave):
    if st.toggle("Ver los datos de este gráfico", key="ver_" + clave): #toggle es un interruptor de sí o no
        st.dataframe(tabla, width="stretch", hide_index=True)


# Vista 01 Dirección: KPIs, evolución mensual y comparación con el periodo anterior
def direccion(datos, filtrados, filtros):
    kpis = analiticas.calcular_kpis(filtrados).set_index("kpi")["valor"] #set_index usa el nombre del kpi como índice para poder hacer kpis["ticket_medio"]
    interfaz.seccion("Resumen del periodo", "Ventas válidas = pedidos CONFIRMADOS. Borradores y cancelados solo " "cuentan como actividad. Importes en euros, netos sin IVA.")
    interfaz.tarjetas_kpi([
        {"etiqueta": "Ingresos válidos", "valor": interfaz.euros(kpis["ingresos_validos"]),
        "detalle": "Σ cantidad x precio de pedidos confirmados", "destacado": True},
        {"etiqueta": "Pedidos confirmados", "valor": interfaz.numero(kpis["pedidos_confirmados"]),
        "detalle": f"de {interfaz.numero(kpis['pedidos_totales'])} pedidos en total"},
        {"etiqueta": "Ticket medio", "valor": interfaz.euros(kpis["ticket_medio"], 2),
        "detalle": "ingresos / pedidos confirmados"},
        {"etiqueta": "Pares vendidos", "valor": interfaz.numero(kpis["pares_vendidos"]),
        "detalle": f"{interfaz.numero(kpis['pares_por_pedido'], 1)} pares por pedido"},
        {"etiqueta": "Peso Custom", "valor": interfaz.porcentaje(kpis["peso_custom_ingresos_pct"]),
        "detalle": "de los ingresos válidos"},
        {"etiqueta": "Cancelación", "valor": interfaz.porcentaje(kpis["tasa_cancelacion_pct"]),
        "detalle": f"{interfaz.numero(kpis['pedidos_cancelados'])} pedidos cancelados"},
    ])

    mensual = analiticas.ventas_por_periodo(filtrados)
    columna_grafico, columna_comparacion = st.columns([1.6, 1], gap="large") #columns divide la página en dos columnas, la primera más ancha
    with columna_grafico: #todo lo que va dentro sale en la primera columna
        interfaz.seccion("Evolución mensual", "Barras grises: mes en curso, todavía incompleto.")
        # Los meses completos en naranja y el mes en curso en gris
        colores = []
        for completo in mensual["mes_completo"]:
            if completo:
                colores.append(interfaz.COLORES["naranja"])
            else:
                colores.append(interfaz.COLORES["rejilla"])
        figura = go.Figure() #Figure crea un gráfico vacío de Plotly
        figura.add_bar(x=mensual["mes"], y=mensual["ingresos"], marker_color=colores, name="Ingresos del mes", hovertemplate="%{x}<br>%{y:,.0f} €<extra></extra>") #add_bar añade barras al gráfico
        figura.add_scatter(x=mensual["mes"], y=mensual["media_movil_3_previos"], mode="lines+markers", line={"color": interfaz.COLORES["plata"], "dash": "dot"}, name="Media de los 3 meses previos", hovertemplate="%{y:,.0f} €<extra></extra>") #add_scatter añade una línea con puntos
        figura.update_yaxes(title="EUR", tickformat=",.0f") #cambia el título y el formato de los números del eje Y
        figura.update_xaxes(type="category") #type="category" trata los meses como texto y no como fechas
        interfaz.grafico(figura, "Ingresos válidos por mes")
        ver_datos(mensual, "mensual")

    with columna_comparacion:
        comparacion = analiticas.comparar_periodo_anterior(datos, filtros)
        interfaz.seccion("Frente al periodo anterior", "Sin periodo elegido se compara el último mes completo.")
        interfaz.comparativa(comparacion, ETIQUETAS_KPI, FORMATOS_KPI)


# Vista 02 Producto y ventas: ABC, tallas por modelo y Custom frente a estándar
def producto(filtrados):
    abc = analiticas.modelos_abc(filtrados)
    con_ventas = abc[abc["ingresos"] > 0]
    tallas = analiticas.matriz_modelo_talla(filtrados).set_index("modelo")
    tipos = analiticas.custom_vs_estandar(filtrados)

    if tallas.empty:
        talla_top = "—"
        pares_talla_top = ""
    else:
        talla_top = tallas.sum().idxmax() #suma los pares de cada talla e idxmax da la talla con más
        pares_talla_top = interfaz.numero(tallas[talla_top].sum()) + " pares"

    if con_ventas.empty:
        modelo_lider = "—"
        ingresos_lider = ""
    else:
        modelo_lider = con_ventas["modelo"].iloc[0]
        ingresos_lider = interfaz.euros(con_ventas["ingresos"].iloc[0])

    modelos_clase_a = (con_ventas["clase_abc"] == "A").sum()
    interfaz.tarjetas_kpi([
        {"etiqueta": "Modelos con ventas", "valor": interfaz.numero(len(con_ventas)),
        "detalle": f"de {interfaz.numero(len(abc))} modelos del catálogo"},
        {"etiqueta": "Modelos clase A", "valor": interfaz.numero(modelos_clase_a),
        "detalle": f"generan hasta el {config.UMBRAL_ABC_A:.0%} de los ingresos", "destacado": True},
        {"etiqueta": "Modelo líder", "valor": modelo_lider, "detalle": ingresos_lider},
        {"etiqueta": "Talla más vendida", "valor": talla_top, "detalle": pares_talla_top},
    ])

    interfaz.seccion("Ranking ABC de modelos", "Barras: ingresos de cada modelo. Línea: % acumulado. A = hasta el " f"{config.UMBRAL_ABC_A:.0%}, B = hasta el {config.UMBRAL_ABC_B:.0%}.")
    color_de_clase = {"A": interfaz.COLORES["naranja"], "B": interfaz.COLORES["plata"], "C": interfaz.COLORES["rejilla"]}
    colores = []
    for clase in con_ventas["clase_abc"]:
        colores.append(color_de_clase[clase])
    figura = go.Figure()
    figura.add_bar(x=con_ventas["modelo"], y=con_ventas["ingresos"], name="Ingresos", marker_color=colores, customdata=con_ventas[["clase_abc", "pares"]], hovertemplate="%{x}<br>%{y:,.0f} € · clase %{customdata[0]}<br>%{customdata[1]} pares" "<extra></extra>") #customdata pasa datos extra para enseñarlos al pasar el ratón
    figura.add_scatter(x=con_ventas["modelo"], y=con_ventas["acumulado_pct"], yaxis="y2", mode="lines+markers", name="% acumulado", line={"color": interfaz.COLORES["azul"]}, hovertemplate="%{y:.1f} % acumulado<extra></extra>") #yaxis="y2" dibuja la línea en el segundo eje Y
    figura.add_hline(y=config.UMBRAL_ABC_A * 100, yref="y2", line_dash="dash", line_color=interfaz.COLORES["naranja"]) #add_hline dibuja una línea horizontal en el límite de la clase A
    figura.update_layout(yaxis={"title": "EUR", "tickformat": ",.0f"}, yaxis2={"title": "% acumulado", "overlaying": "y", "side": "right", "range": [0, 105], "dtick": 20, "ticksuffix": " %", "showgrid": False}) #overlaying pone el segundo eje encima del primero y side lo coloca a la derecha
    figura.update_xaxes(type="category")
    interfaz.grafico(figura, "Pareto de ingresos por modelo")
    ver_datos(abc, "abc")

    columna_tallas, columna_tipos = st.columns([1.3, 1], gap="large")
    with columna_tallas:
        interfaz.seccion("Tallas dentro de cada modelo", "Cada fila suma 100 %: compara tallas, no modelos.")
        porcentaje = analiticas.matriz_modelo_talla(filtrados, proporcion=True).set_index("modelo")
        interfaz.mapa_calor(porcentaje, "% de pares por talla", "Talla (EU)", "% del modelo")
        ver_datos(tallas.reset_index(), "tallas")

    with columna_tipos:
        interfaz.seccion("Custom frente a estándar", "Peso de cada tipo sobre el total de ventas válidas.")
        figura = go.Figure()
        for numero_fila, fila in tipos.iterrows(): #recorrer un DataFrame fila a fila.
            pesos = [fila["peso_pedidos_venta_pct"], fila["peso_pares_pct"], fila["peso_ingresos_pct"]]
            figura.add_bar(x=["Pedidos", "Pares", "Ingresos"], name=fila["tipo_pedido"], y=pesos, marker_color=interfaz.SERIE[numero_fila], texttemplate="%{y:.1f} %", textangle=0, textposition="outside", hovertemplate="%{x}: %{y:.1f} %<extra></extra>")
        figura.update_layout(barmode="group", yaxis={"title": "% del total", "range": [0, 105]}) #barmode="group" pone las barras de cada tipo una al lado de la otra
        interfaz.grafico(figura, "Peso de cada tipo de pedido")
        columnas = ["tipo_pedido", "pedidos_venta", "pares", "ingresos", "ticket_medio", "precio_medio_par",
                    "tasa_cancelacion_pct"]
        st.dataframe(tipos[columnas], width="stretch", hide_index=True)

    # Distribución del importe de los pedidos, separada por tipo, con la media y la mediana
    interfaz.seccion("Distribución del importe por pedido",
                    "Cuántos pedidos confirmados hay en cada tramo de importe. Si la media queda muy por encima de "
                    "la mediana, unos pocos pedidos grandes tiran de ella y la mediana representa mejor el pedido "
                    "típico.")
    importes = analiticas.importes_por_pedido(filtrados)
    figura = go.Figure()
    numero_color = 0
    for tipo in config.TIPOS_PEDIDO:
        del_tipo = importes[importes["tipo_pedido"] == tipo]
        if not del_tipo.empty:
            figura.add_histogram(x=del_tipo["importe"], name=tipo, nbinsx=20, opacity=0.8, marker_color=interfaz.SERIE[numero_color], hovertemplate="%{x} €<br>%{y} pedidos<extra></extra>") #add_histogram dibuja un histograma de unas 20 barras
        numero_color += 1
    if not importes.empty:
        media = importes["importe"].mean()
        mediana = importes["importe"].median()
        figura.add_vline(x=media, line_dash="dash", line_color=interfaz.COLORES["naranja"], annotation_text="Media " + interfaz.euros(media), annotation_position="top right") #add_vline dibuja una línea vertical en la media
        figura.add_vline(x=mediana, line_color=interfaz.COLORES["plata"], annotation_text="Mediana " + interfaz.euros(mediana), annotation_position="top left")
    figura.update_layout(barmode="overlay") #barmode="overlay" pone los histogramas uno encima del otro
    figura.update_xaxes(title="Importe del pedido (EUR, neto sin IVA)", tickformat=",.0f")
    figura.update_yaxes(title="Número de pedidos")
    interfaz.grafico(figura, "Importe por pedido confirmado")
    ver_datos(importes, "importes")


# Vista 03 Clientes: los que más compran, RFM, cohortes y KMeans
def clientes(datos, filtrados):
    rfm = analiticas.clientes_rfm(filtrados)
    compradores = rfm[rfm["frequency"] > 0]
    kpis = analiticas.calcular_kpis(filtrados).set_index("kpi")["valor"]

    interfaz.tarjetas_kpi([
        {"etiqueta": "Clientes con compras", "valor": interfaz.numero(len(compradores)),
        "detalle": f"{interfaz.numero(len(rfm) - len(compradores))} sin compras válidas"},
        {"etiqueta": "Concentración", "valor": interfaz.porcentaje(kpis["pareto_top20_clientes_pct"]),
        "detalle": "de los ingresos viene del 20 % de clientes", "destacado": True},
        {"etiqueta": "Gasto medio", "valor": interfaz.euros(compradores["monetary"].mean()),
        "detalle": "por cliente con compras"},
        {"etiqueta": "Pedidos por cliente", "valor": interfaz.numero(compradores["frequency"].mean(), 1),
        "detalle": "media de pedidos confirmados"},
    ])

    columna_ranking, columna_segmentos = st.columns(2, gap="large")
    with columna_ranking:
        interfaz.seccion("Clientes que más compran", "Top 10 por gasto en pedidos confirmados.")
        # Los 10 primeros, al revés para que el que más gasta salga arriba
        top = compradores.head(10).iloc[::-1] #head(10) coge los 10 primeros e iloc[::-1] les da la vuelta
        nombres = []
        for id_cliente in top["id_cliente"]:
            nombres.append(f"Cliente {id_cliente}")
        figura = go.Figure(go.Bar(x=top["monetary"], y=nombres, orientation="h", marker_color=interfaz.COLORES["naranja"], customdata=top[["frequency", "segmento"]], hovertemplate="%{y}<br>%{x:,.0f} € · %{customdata[0]} pedidos<br>" "%{customdata[1]}<extra></extra>")) #Bar crea un gráfico de barras y orientation="h" las pone en horizontal
        figura.update_xaxes(title="EUR", tickformat=",.0f")
        interfaz.grafico(figura, "Gasto por cliente")
        ver_datos(compradores, "ranking_clientes")

    with columna_segmentos:
        interfaz.seccion("Segmentos RFM", "Recency, frequency y monetary puntuados del 1 al 5.")
        segmentos = analiticas.resumen_segmentos_rfm(rfm)
        figura = go.Figure(go.Bar(x=segmentos["clientes"], y=segmentos["segmento"], orientation="h", marker_color=interfaz.COLORES["plata"], customdata=segmentos["peso_gasto_pct"], hovertemplate="%{y}: %{x} clientes<br>%{customdata:.1f} % del gasto" "<extra></extra>"))
        figura.update_xaxes(title="Clientes")
        interfaz.grafico(figura, "Clientes por segmento")
        ver_datos(segmentos, "segmentos")

    interfaz.seccion("Frecuencia frente a gasto", "Cada punto es un cliente, coloreado por su segmento RFM.")
    figura = go.Figure()
    numero_color = 0
    for segmento, del_segmento in compradores.groupby("segmento"): #recorre cada segmento con sus clientes
        # Si hay más segmentos que colores se vuelve a empezar
        color = interfaz.SERIE[numero_color % len(interfaz.SERIE)] #% es el resto de la división: al pasarse del último color vuelve al primero
        figura.add_scatter(x=del_segmento["frequency"], y=del_segmento["monetary"], mode="markers", name=segmento, marker={"size": 11, "color": color, "line": {"width": 1, "color": interfaz.COLORES["fondo"]}}, text=del_segmento["id_cliente"], hovertemplate="Cliente %{text}<br>%{x} pedidos · %{y:,.0f} €<extra></extra>")
        numero_color += 1
    figura.update_xaxes(title="Pedidos confirmados")
    figura.update_yaxes(title="Gasto (EUR)", tickformat=",.0f")
    interfaz.grafico(figura, "Clientes por pedidos y gasto")
    ver_datos(compradores[["id_cliente", "tipo_cliente", "segmento", "frequency", "monetary"]], "dispersion")

    interfaz.seccion("Cohortes de compra", "% de clientes de cada mes de primera compra que vuelve a comprar.")
    tabla = analiticas.cohortes(filtrados)
    if tabla.empty:
        interfaz.aviso("Cohortes no calculables", tabla.attrs["estado"], "atencion")
    else:
        tabla = tabla.set_index("cohorte")
        interfaz.mapa_calor(tabla.drop(columns="clientes"), "Retención por cohorte", "Meses desde la primera compra", "% que compra") #drop quita la columna clientes para dibujar solo los %
        ver_datos(tabla.reset_index(), "cohortes")

    interfaz.seccion("Agrupación automática (KMeans)", "Se calcula sobre todos los datos del origen, sin filtros.")
    agrupacion = analiticas.clustering_clientes(datos)
    if agrupacion["perfil"].empty:
        interfaz.aviso("Agrupación no calculable", agrupacion["estado"], "atencion")
        return
    st.caption(agrupacion["estado"]) #caption escribe un texto pequeño en gris
    columna_perfil, columna_k = st.columns([2, 1], gap="large")
    with columna_perfil:
        st.dataframe(agrupacion["perfil"], width="stretch", hide_index=True)
        st.dataframe(agrupacion["comparacion_rfm"], width="stretch", hide_index=True)
    with columna_k:
        evaluacion = agrupacion["evaluacion"]
        # El k elegido en naranja
        colores = []
        for elegido in evaluacion["elegido"]:
            if elegido:
                colores.append(interfaz.COLORES["naranja"])
            else:
                colores.append(interfaz.COLORES["rejilla"])
        figura = go.Figure(go.Bar(x=evaluacion["k"].astype(str), y=evaluacion["silhouette"], marker_color=colores, hovertemplate="k = %{x}<br>silhouette %{y:.3f}<extra></extra>")) #astype(str) pasa k a texto para que cada barra sea una categoría
        figura.update_xaxes(title="Número de grupos (k)")
        figura.update_yaxes(title="Silhouette")
        interfaz.grafico(figura, "Calidad de cada k", "Todos los datos del origen, sin filtros")
        ver_datos(evaluacion, "evaluacion_k")


# Vista 04 Almacén: stock frente a demanda y alertas
def almacen(datos, filtrados):
    stock = analiticas.stock_cobertura(filtrados)
    fecha_stock = f"{stock['ultima_actualizacion'].max():%d/%m/%Y %H:%M}" #escribe la fecha más reciente como día/mes/año hora:minuto
    interfaz.aviso("El stock es una foto, no un histórico", f"Cantidades a fecha {fecha_stock}. La demanda es la de los últimos " f"{config.DIAS_DEMANDA_RECIENTE} días; sin demanda la cobertura es N/D.")

    # Cuántas variantes y tallas hay de cada alerta
    conteo = stock["alerta"].value_counts() #value_counts cuenta cuántas filas hay de cada alerta
    bajo_minimo = conteo.get("BAJO MÍNIMO", 0) #get devuelve 0 si no hay ninguna de esa alerta
    riesgo = conteo.get("RIESGO DE ROTURA", 0)
    sin_demanda = conteo.get("SIN DEMANDA", 0)
    if bajo_minimo:
        estado_bajo_minimo = "error"
    else:
        estado_bajo_minimo = "correcto"
    if riesgo:
        estado_riesgo = "alerta"
    else:
        estado_riesgo = "correcto"

    interfaz.tarjetas_kpi([
        {"etiqueta": "Bajo mínimo", "valor": interfaz.numero(bajo_minimo),
        "detalle": "variantes y tallas por debajo del stock mínimo", "estado": estado_bajo_minimo},
        {"etiqueta": "Riesgo de rotura", "valor": interfaz.numero(riesgo),
        "detalle": f"cobertura menor de {config.DIAS_COBERTURA_RIESGO} días", "estado": estado_riesgo},
        {"etiqueta": "Sin demanda", "valor": interfaz.numero(sin_demanda),
        "detalle": f"con stock y sin ventas en {config.DIAS_DEMANDA_RECIENTE} días"},
        {"etiqueta": "Pares en almacén", "valor": interfaz.numero(stock["stock"].sum()),
        "detalle": f"en {interfaz.numero(len(stock))} combinaciones de variante y talla"},
    ])

    por_modelo = analiticas.stock_por_modelo(stock)
    interfaz.seccion("Stock y demanda reciente por modelo", f"Demanda = pares vendidos en los últimos {config.DIAS_DEMANDA_RECIENTE} días.")
    figura = go.Figure()
    figura.add_bar(x=por_modelo["modelo"], y=por_modelo["stock"], name="Stock actual", marker_color=interfaz.COLORES["rejilla"], hovertemplate="%{x}<br>%{y} pares en stock<extra></extra>")
    figura.add_bar(x=por_modelo["modelo"], y=por_modelo["demanda"], name=f"Demanda {config.DIAS_DEMANDA_RECIENTE} días", marker_color=interfaz.COLORES["naranja"], hovertemplate="%{x}<br>%{y} pares vendidos<extra></extra>")
    figura.update_layout(barmode="group")
    figura.update_xaxes(type="category")
    figura.update_yaxes(title="Pares")
    interfaz.grafico(figura, "Stock frente a demanda")
    ver_datos(por_modelo, "stock_modelo")

    interfaz.seccion("Alertas por variante y talla")
    # Por defecto se enseñan las alertas graves que haya
    por_defecto = []
    for alerta in ("BAJO MÍNIMO", "RIESGO DE ROTURA"):
        if alerta in conteo:
            por_defecto.append(alerta)
    alertas = st.multiselect("Mostrar alertas", analiticas.ORDEN_ALERTAS, default=por_defecto, placeholder="Todas", key="alertas_almacen") #multiselect es un desplegable de varias opciones; default son las que salen marcadas
    if alertas:
        tabla = stock[stock["alerta"].isin(alertas)] #isin se queda con las filas de las alertas elegidas
    else:
        tabla = stock
    columnas = ["modelo", "color", "talla", "stock", "stock_minimo", "demanda_reciente", "cobertura_texto", "alerta"]
    st.dataframe(tabla[columnas], width="stretch", hide_index=True)


# Vista 05 Calidad y auditoría: semáforo, incidencias, conciliación con PostgreSQL y ficheros leídos
def calidad(carga, datos, carpeta):
    resumen = analiticas.calidad_datos(carga["resumen"], carga["incidencias"])
    interfaz.seccion("Semáforo por fichero", "Verde: todo válido · naranja: algún registro rechazado · rojo: " "incidencia bloqueante.")
    tarjetas = []
    for _, fila in resumen.iterrows():
        validas = interfaz.numero(fila["filas_validas"])
        entrada = interfaz.numero(fila["filas_entrada"])
        tarjetas.append({
            "etiqueta": fila["tabla"],
            "valor": interfaz.porcentaje(fila["porcentaje_calidad"]),
            "detalle": (f"{validas} de {entrada} filas · {fila['estado'].lower()} · " f"{fila['referencias_sin_resolver']} huérfanas · {fila['duplicados_clave']} duplicados"),
            "estado": ESTADO_CALIDAD[fila["estado"]],
        })
    interfaz.tarjetas_kpi(tarjetas)

    columna_reglas, columna_sql = st.columns(2, gap="large")
    with columna_reglas:
        interfaz.seccion("Incidencias por regla")
        reglas = analiticas.incidencias_por_regla(carga["incidencias"])
        if reglas.empty:
            interfaz.aviso("Sin incidencias", "Todos los registros cumplen las 12 reglas de validación.")
        else:
            st.dataframe(reglas, width="stretch", hide_index=True)
            ver_datos(carga["incidencias"], "incidencias")

    with columna_sql:
        interfaz.seccion("Conciliación con PostgreSQL", "Cifras de Python frente a referencia_sql.csv.")
        conciliacion = analiticas.reconciliacion_sql(datos, carpeta)
        correctos = (conciliacion["estado"] == "OK").sum()
        if (conciliacion["estado"] == "SIN REFERENCIA").all(): #all es True si todos los indicadores están SIN REFERENCIA
            interfaz.aviso("Sin referencia SQL", f"No hay {config.FICHERO_REFERENCIA_SQL} en la carpeta de este origen. Es lo normal con el " "histórico sintético, que no viene de PostgreSQL.")
        else:
            if correctos == len(conciliacion):
                tipo = "info"
            else:
                tipo = "atencion"
            interfaz.aviso(f"{correctos} de {len(conciliacion)} indicadores cuadran", "OK = diferencia menor de 1 céntimo. DIFERENCIA = revisar si los CSV y la referencia se " "exportaron a la vez.", tipo)
        st.dataframe(conciliacion, width="stretch", hide_index=True)

    ultima_ejecucion = carga["comprobado"].strftime("%d/%m/%Y %H:%M:%S")
    interfaz.seccion("Resumen por tabla", "Filas, celdas nulas, duplicados por clave, referencias sin resolver, " "importes no válidos e incidencias por gravedad.")
    st.dataframe(resumen, width="stretch", hide_index=True)

    interfaz.seccion("Nulos por columna", "Solo las columnas que tienen algún valor vacío en el CSV.")
    nulos = carga["nulos"]
    if nulos.empty or (nulos["nulos"] == 0).all():
        st.caption("Ninguna columna tiene valores vacíos.")
    else:
        st.dataframe(nulos[nulos["nulos"] > 0], width="stretch", hide_index=True)

    interfaz.seccion("Ficheros leídos", f"Última ejecución válida: {ultima_ejecucion}.")
    st.dataframe(carga["manifiesto"], width="stretch", hide_index=True)

    interfaz.seccion("Lo que estos datos no permiten afirmar")
    interfaz.lista_limitaciones(analiticas.limitaciones(datos)["no_puede_afirmarse"])


# Vista 06 Modelos predictivos: real frente a predicción y error por modelo
def prediccion(resultado, origen):
    interfaz.laboratorio("La predicción necesita al menos un año de histórico. Con datos reales aún no hay meses " "suficientes, así que el método se demuestra con el histórico SINTÉTICO, que no representa " "clientes reales.")
    if resultado is None:
        interfaz.aviso("Predicción pendiente", "Todavía no existe prediccion.py en el proyecto.", "atencion")
        return
    if resultado["metricas"].empty:
        interfaz.aviso("Predicción no calculable", resultado["estado"], "atencion")
        if origen == "REAL":
            st.caption("Cambia el origen de los datos a «Histórico sintético» en el panel lateral.")
        return

    metricas = resultado["metricas"].set_index("modelo") #set_index usa el nombre del modelo como índice
    base = metricas.loc["baseline"] #loc coge la fila baseline por su nombre
    modelo = metricas.drop(index="baseline").iloc[0] #quita la fila baseline y coge la que queda
    mejora = modelo["mejora_mae_pct"]
    if mejora > 0:
        estado_mejora = "correcto"
    else:
        estado_mejora = "error"
    interfaz.tarjetas_kpi([
        {"etiqueta": "MAE baseline", "valor": interfaz.numero(base["mae"], 1),
        "detalle": "pares de error medio repitiendo el mes anterior"},
        {"etiqueta": "MAE modelo", "valor": interfaz.numero(modelo["mae"], 1),
        "detalle": metricas.index[1], "destacado": True},
        {"etiqueta": "Mejora sobre baseline", "valor": interfaz.porcentaje(mejora),
        "detalle": "reducción del MAE", "estado": estado_mejora},
        {"etiqueta": "RMSE modelo", "valor": interfaz.numero(modelo["rmse"], 1),
        "detalle": f"baseline {interfaz.numero(base['rmse'], 1)}"},
    ])
    st.caption(resultado["estado"])

    serie = resultado["serie"]
    interfaz.seccion("Real frente a predicción", f"Pares de todos los modelos. Los últimos {config.MESES_PRUEBA} " "meses no se usaron para entrenar.")
    figura = go.Figure()
    figura.add_scatter(x=serie["mes"], y=serie["real"], mode="lines+markers", name="Real", line={"color": interfaz.COLORES["plata"], "width": 3})
    figura.add_scatter(x=serie["mes"], y=serie["baseline"], mode="lines+markers", name="Baseline (mes anterior)", line={"color": interfaz.COLORES["azul"], "dash": "dash"})
    figura.add_scatter(x=serie["mes"], y=serie["prediccion"], mode="lines+markers", name="Modelo", line={"color": interfaz.COLORES["naranja"], "width": 3})
    prueba = serie[serie["conjunto"] == "prueba"]["mes"]
    if not prueba.empty:
        figura.add_vrect(x0=prueba.iloc[0], x1=prueba.iloc[-1], fillcolor=interfaz.COLORES["rejilla"], opacity=0.5, line_width=0, annotation_text="prueba", annotation_position="top left") #add_vrect sombrea los meses de prueba
    figura.update_xaxes(type="category")
    figura.update_yaxes(title="Pares")
    periodo = f"Meses {serie['mes'].iloc[0]} a {serie['mes'].iloc[-1]} · datos {origen}"
    interfaz.grafico(figura, "Pares vendidos por mes", periodo)
    ver_datos(serie, "serie_prediccion")

    interfaz.seccion("Error por modelo de zapatilla", "Ordenado de mayor a menor error del modelo.")
    st.dataframe(resultado["por_modelo"], width="stretch", hide_index=True)
    ver_datos(resultado["detalle"], "detalle_prediccion")
