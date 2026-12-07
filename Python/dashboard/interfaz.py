# Componentes visuales del dashboard: estilos, formatos, tarjetas, avisos y gráficos

import base64
import html
from pathlib import Path

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# Carpeta con el CSS y el logo
RECURSOS = Path(__file__).resolve().parent #__file__ es este archivo; resolve da su ruta completa y parent su carpeta

# Paleta del dashboard
COLORES = {
    "fondo": "rgb(10, 10, 12)",
    "superficie": "rgb(22, 22, 26)",
    "rejilla": "rgb(40, 40, 46)",
    "texto": "rgb(235, 235, 240)",
    "suave": "rgb(150, 150, 160)",
    "plata": "rgb(219, 219, 219)",
    "naranja": "rgb(255, 165, 0)",
    "exito": "rgb(110, 200, 120)",
    "error": "rgb(240, 90, 90)",
    "azul": "rgb(90, 160, 255)",
}
# Colores de las series de los gráficos
SERIE = [COLORES["naranja"], COLORES["plata"], COLORES["azul"], COLORES["exito"], "rgb(190, 120, 255)",
        COLORES["error"], "rgb(120, 120, 130)"]

# Plantilla de Plotly con el estilo oscuro del panel
pio.templates["sneaker"] = go.layout.Template(layout=go.Layout( #guarda una plantilla de estilo con el nombre sneaker para usarla en todos los gráficos
    font={"family": "Inter, sans-serif", "color": COLORES["texto"], "size": 13},
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    colorway=SERIE,
    separators=",.",
    margin={"l": 10, "r": 10, "t": 50, "b": 10},
    hoverlabel={"bgcolor": COLORES["superficie"], "bordercolor": COLORES["naranja"],
                "font": {"color": COLORES["texto"]}},
    xaxis={"gridcolor": COLORES["rejilla"], "linecolor": COLORES["rejilla"], "zeroline": False},
    yaxis={"gridcolor": COLORES["rejilla"], "linecolor": COLORES["rejilla"], "zeroline": False},
    legend={"orientation": "h", "y": -0.18, "x": 0, "bgcolor": "rgba(0,0,0,0)"},
    title={"font": {"family": "Montserrat, sans-serif", "size": 15, "color": COLORES["plata"]}, "x": 0},
))


# True si no hay dato. Un NaN es el único valor que no es igual a sí mismo
def sin_dato(valor):
    return valor is None or valor != valor


# Pasa un número escrito en inglés (1,234.5) a español (1.234,5)
def a_formato_espanol(texto):
    texto = texto.replace(",", "X")
    texto = texto.replace(".", ",")
    texto = texto.replace("X", ".")
    return texto


# Número en formato español (1.234,5); una raya si no hay dato
def numero(valor, decimales=0):
    if sin_dato(valor):
        return "—"
    texto = f"{valor:,.{decimales}f}" #pone separador de miles y los decimales pedidos (en formato inglés)
    return a_formato_espanol(texto)


# Importe en formato español (1.234 €); una raya si no hay dato
def euros(valor, decimales=0):
    if sin_dato(valor):
        return "—"
    return numero(valor, decimales) + " €"


# Porcentaje en formato español; una raya si no hay dato
def porcentaje(valor, decimales=1):
    if sin_dato(valor):
        return "—"
    return numero(valor, decimales) + " %"


# Carga dashboard.css en la página
def cargar_estilos():
    estilos = (RECURSOS / "dashboard.css").read_text(encoding="utf-8") #read_text lee el fichero entero como texto
    st.html(f"<style>{estilos}</style>") #st.html mete ese HTML en la página


# Cabecera con logo, insignia de datos reales o sintéticos, fecha de corte y última carga
def cabecera(origen, fecha_corte, ultima_carga):
    if origen == "REAL":
        clase = "insignia--real"
        texto = "Datos reales"
    else:
        clase = "insignia--sintetico"
        texto = "Datos sintéticos"
    # El logo va dentro del HTML como texto en base64
    imagen = (RECURSOS / "logo.png").read_bytes() #read_bytes lee la imagen en bytes
    logo = base64.b64encode(imagen).decode() #b64encode pasa la imagen a texto base64 y decode la deja como str
    st.html(f"""
    <header class="cabecera">
        <img class="cabecera__logo" src="data:image/png;base64,{logo}" alt="Sneaker Factory">
        <div class="cabecera__textos">
            <h1 class="cabecera__titulo">Sneaker Factory</h1>
            <p class="cabecera__subtitulo">Panel de datos de producción y ventas</p>
        </div>
        <div class="cabecera__estado">
            <span class="insignia {clase}"><span class="insignia__punto"></span>{texto}</span>
            <span class="cabecera__dato">Fecha de corte {fecha_corte:%d/%m/%Y} · cargado {ultima_carga:%H:%M:%S}</span>
        </div>
    </header>
    """)


# Título y subtítulo de una sección
def seccion(titulo, subtitulo=""):
    detalle = ""
    if subtitulo:
        detalle = f'<p class="seccion__subtitulo">{html.escape(subtitulo)}</p>' #escape cambia < > & por su código HTML para que no rompan la página
    st.html(f'<div class="seccion"><h2 class="seccion__titulo">{html.escape(titulo)}</h2>{detalle}</div>')


# Rejilla de tarjetas con los KPIs
def tarjetas_kpi(tarjetas):
    bloques = []
    for tarjeta in tarjetas:
        clase = "kpi"
        if tarjeta.get("destacado"):
            clase = "kpi kpi--destacado"
        if tarjeta.get("estado"):
            clase = "kpi kpi--" + tarjeta["estado"]
        bloques.append(f"""
        <article class="{clase}">
            <p class="kpi__etiqueta">{html.escape(tarjeta['etiqueta'])}</p>
            <p class="kpi__valor">{html.escape(tarjeta['valor'])}</p>
            <p class="kpi__detalle">{html.escape(tarjeta.get('detalle', ''))}</p>
        </article>""")
    st.html(f'<section class="rejilla-kpi">{"".join(bloques)}</section>') #join une todos los bloques en un solo texto


# Tabla del periodo actual frente al anterior, con flecha y % de cambio en verde, rojo o neutro
def comparativa(tabla, etiquetas, formatos):
    filas = []
    for _, fila in tabla.iterrows():
        formato = formatos.get(fila["kpi"], numero) #get da la función de formato del kpi y, si no tiene, usa numero
        cambio = fila["variacion_pct"]
        if sin_dato(cambio):
            variacion = '<span class="variacion variacion--neutra">sin dato</span>'
        else:
            # Verde y flecha arriba si sube, rojo y flecha abajo si baja
            if cambio > 0:
                clase = "variacion--sube"
                flecha = "▲"
            elif cambio < 0:
                clase = "variacion--baja"
                flecha = "▼"
            else:
                clase = "variacion--neutra"
                flecha = "="
            texto = numero(abs(cambio), 1) #abs quita el signo porque ya lo indica la flecha
            variacion = f'<span class="variacion {clase}">{flecha} {texto} %</span>'
        filas.append(f"""
        <div class="comparativa__fila">
            <span>{html.escape(etiquetas.get(fila['kpi'], fila['kpi']))}</span>
            <span class="comparativa__numero">{formato(fila['actual'])}</span>
            <span class="comparativa__numero">{formato(fila['anterior'])}</span>
            {variacion}
        </div>""")
    st.html(f"""
    <section class="comparativa">
        <p class="comparativa__periodos">Actual: {tabla['periodo_actual'].iloc[0]}<br>
        Anterior: {tabla['periodo_anterior'].iloc[0]}</p>
        <div class="comparativa__fila comparativa__fila--cabecera">
            <span>Indicador</span><span class="comparativa__numero">Actual</span>
            <span class="comparativa__numero">Anterior</span><span class="comparativa__numero">Cambio</span>
        </div>
        {"".join(filas)}
    </section>
    """)


# Caja de aviso de tipo info, error o atención
def aviso(titulo, texto, tipo="info"):
    clase = {"info": "aviso", "error": "aviso aviso--error", "atencion": "aviso aviso--atencion"}[tipo] #elige la clase CSS según el tipo de aviso
    st.html(f"""
    <div class="{clase}">
        <div>
            <p class="aviso__titulo">{html.escape(titulo)}</p>
            <p class="aviso__texto">{html.escape(texto)}</p>
        </div>
    </div>
    """)


# Título de un bloque de la barra lateral
def titulo_lateral(titulo, nota=""):
    detalle = ""
    if nota:
        detalle = f'<p class="lateral__nota">{html.escape(nota)}</p>'
    st.html(f'<p class="lateral__titulo">{html.escape(titulo)}</p>{detalle}')


# Periodo y origen de los datos que se están enseñando; sale debajo del título de cada gráfico
periodo_actual = ""


# Guarda el periodo de los pedidos filtrados, por ejemplo "Pedidos del 05/09/2026 al 18/11/2026 · REAL"
def fijar_periodo(datos):
    global periodo_actual #global permite cambiar la variable de fuera de la función
    fechas = datos["pedidos"]["fecha_pedido"]
    if fechas.empty:
        periodo_actual = "Sin pedidos · " + datos["origen"]
    else:
        periodo_actual = (f"Pedidos del {fechas.min():%d/%m/%Y} al {fechas.max():%d/%m/%Y} · " f"datos {datos['origen']}")


# Título con el periodo debajo, en pequeño
def titulo_con_periodo(titulo, periodo=None):
    if periodo is None:
        periodo = periodo_actual
    if not periodo:
        return titulo
    return f"{titulo}<br><sup>{html.escape(periodo)}</sup>" #<sup> pone el periodo en pequeño debajo del título


# Aplica la plantilla y pinta un gráfico de Plotly
def grafico(figura, titulo, periodo=None):
    figura.update_layout(template="sneaker", title=titulo_con_periodo(titulo, periodo), separators=",.") #template="sneaker" aplica la plantilla del panel; separators pone coma decimal y punto de miles
    st.plotly_chart(figura, width="stretch", config={"displaylogo": False}) #plotly_chart enseña el gráfico; displaylogo=False quita el logo de Plotly


# Aviso de Laboratorio sintético
def laboratorio(texto):
    st.html(f"""
    <div class="laboratorio">
        <span class="laboratorio__etiqueta">Laboratorio sintético</span>
        <p class="laboratorio__texto">{html.escape(texto)}</p>
    </div>
    """)


# Lista de limitaciones
def lista_limitaciones(frases):
    elementos = ""
    for frase in frases:
        elementos += f'<li class="lista-limitaciones__elemento">{html.escape(frase)}</li>' #+= va añadiendo cada frase al texto
    st.html(f'<ul class="lista-limitaciones">{elementos}</ul>')


# Mapa de calor con la escala naranja del panel
def mapa_calor(tabla, titulo, etiqueta_x, etiqueta_color, formato="%{z:.1f} %"):
    escala = [[0, COLORES["superficie"]], [0.5, "rgb(150, 95, 0)"], [1, COLORES["naranja"]]]
    texto_al_pasar = "%{y} · %{x}<br>" + formato + "<extra></extra>"
    figura = go.Figure(go.Heatmap( #Heatmap es un mapa de calor
        z=tabla.to_numpy(), #to_numpy pasa la tabla a un array de numpy
        x=list(tabla.columns),
        y=list(tabla.index),
        colorscale=escala,
        colorbar={"title": etiqueta_color},
        hovertemplate=texto_al_pasar,
        xgap=2,
        ygap=2,
    ))
    figura.update_xaxes(title=etiqueta_x, type="category", showgrid=False)
    figura.update_yaxes(type="category", showgrid=False, autorange="reversed") #autorange="reversed" pone la primera fila arriba
    # Cuantas más filas, más alto el gráfico
    alto = max(320, 32 * len(tabla) + 120)
    figura.update_layout(template="sneaker", title=titulo_con_periodo(titulo), separators=",.", height=alto)
    st.plotly_chart(figura, width="stretch", config={"displaylogo": False})
