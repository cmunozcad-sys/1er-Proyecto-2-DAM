# Dashboard de Streamlit: origen de los datos, filtros, vistas, descargas y refresco automático

import streamlit as st

import analiticas
import config
import refresco
from dashboard import interfaz, vistas
from utils.trazas import con_linaje

# Si todavía no existe prediccion.py, el dashboard funciona igual
try:
    import prediccion
except ImportError:
    prediccion = None

# Título, icono y ancho de la página
st.set_page_config(page_title="Sneaker Factory · Panel de datos", page_icon=str(interfaz.RECURSOS / "logo.png"), layout="wide")

# Orígenes de datos, vistas y filtros del panel
ORIGENES = {
    "Datos reales": (config.ENTRADA_REAL, "REAL"),
    "Histórico sintético": (config.ENTRADA_SINTETICA, "SINTETICO"),
}
VISTAS = ["01 · Dirección", "02 · Producto y ventas", "03 · Clientes", "04 · Almacén", "05 · Calidad y auditoría", "06 · Modelos predictivos"]
FILTROS = ["periodo", "modelos", "tallas", "tipos", "estados", "clientes"]


# La predicción se recalcula en cada ciclo con los datos de ese ciclo (sin caché), igual que el resto
def predecir(ciclo):
    return prediccion.evaluar_prediccion(ciclo["datos"])


# Clave del filtro en session_state, distinta para cada origen
def clave(filtro):
    return f"filtro_{filtro}_{st.session_state.get('origen', '')}"


# Borra todos los filtros
def restablecer_filtros():
    for filtro in FILTROS + ["periodo_elegido"]:
        st.session_state.pop(clave(filtro), None)


# Marca que se ha cambiado el periodo; si no, no se filtra por fechas
def marcar_periodo():
    st.session_state[clave("periodo_elegido")] = True


# Botón Actualizar ahora: fuerza un ciclo
def actualizar_ahora():
    st.session_state["actualizar_ahora"] = True


# Lee los filtros elegidos en la barra lateral
def filtros_guardados():
    filtros = {}
    for filtro in FILTROS:
        if filtro != "periodo":
            filtros[filtro] = st.session_state.get(clave(filtro), [])

    # El periodo solo cuenta si el usuario lo ha cambiado y ha elegido las dos fechas
    periodo = st.session_state.get(clave("periodo"), ())
    if st.session_state.get(clave("periodo_elegido")) and len(periodo) == 2:
        filtros["fecha_desde"] = periodo[0]
        filtros["fecha_hasta"] = periodo[1]
    return filtros


# Pinta los filtros de la barra lateral
def filtros_laterales(datos):
    pedidos = datos["pedidos"]
    lineas = datos["lineas"]
    nombres_modelo = datos["modelos"].set_index("id_modelo")["nombre"]
    nombres_cliente = datos["clientes"].set_index("id_cliente")["ref_odoo"]
    primera = pedidos["fecha_pedido"].min().date()
    ultima = pedidos["fecha_pedido"].max().date()

    # Funciones para que en los desplegables salga el nombre en vez del id
    def nombre_modelo(id_modelo):
        return nombres_modelo[id_modelo]

    def nombre_cliente(id_cliente):
        return nombres_cliente[id_cliente]

    def texto_talla(talla):
        return f"{talla:g}"

    modelos = sorted(lineas["id_modelo"].unique(), key=nombre_modelo)
    tallas = sorted(lineas["talla"].unique())
    clientes = sorted(pedidos["id_cliente"].unique(), key=nombre_cliente)

    interfaz.titulo_lateral("Filtros", "Se aplican a todas las vistas. Vacío = sin restricción. Los KPIs se " "calculan solo con los pedidos que cumplen los filtros, así que el " "denominador (pedidos o pares) también baja. Con modelo o talla, cada " "pedido cuenta solo sus líneas de ese modelo o talla.")
    st.date_input("Periodo del pedido", value=(primera, ultima), min_value=primera, max_value=ultima, format="DD/MM/YYYY", key=clave("periodo"), on_change=marcar_periodo)
    st.multiselect("Modelo", modelos, format_func=nombre_modelo, placeholder="Todos", key=clave("modelos"))
    st.multiselect("Talla", tallas, format_func=texto_talla, placeholder="Todas", key=clave("tallas"))
    st.multiselect("Tipo de pedido", config.TIPOS_PEDIDO, placeholder="Todos", key=clave("tipos"))
    st.multiselect("Estado", config.ESTADOS_PEDIDO, placeholder="Todos", key=clave("estados"))
    st.multiselect("Cliente", clientes, format_func=nombre_cliente, placeholder="Todos", key=clave("clientes"))
    st.button("Restablecer filtros", on_click=restablecer_filtros, width="stretch")


# Botones para descargar en CSV los datos filtrados con su linaje
def descargas(filtrados, origen):
    interfaz.titulo_lateral("Descargas", "CSV con los filtros aplicados.")
    tablas = {
        "Pedidos": analiticas.pedidos_unicos(filtrados),
        "Ventas por mes": analiticas.ventas_por_periodo(filtrados),
        "Modelos ABC": analiticas.modelos_abc(filtrados),
        "Clientes RFM": analiticas.clientes_rfm(filtrados),
        "Stock y cobertura": analiticas.stock_cobertura(filtrados),
    }
    for nombre, tabla in tablas.items():
        fichero = f"{tabla.attrs.get('nombre', nombre)}_{origen.lower()}.csv"
        contenido = con_linaje(tabla).to_csv(index=False).encode("utf-8")
        st.download_button(nombre, contenido, file_name=fichero, mime="text/csv", width="stretch", key="descarga_" + nombre)


# Pinta la cabecera, la barra de estado y la vista elegida
def pintar(estado, carpeta, origen):
    ultimo = estado["ultimo"]
    valido = estado["valido"]
    if valido:
        interfaz.cabecera(origen, valido["datos"]["fecha_corte"], valido["comprobado"])
    vistas.barra_refresco(ultimo, valido)
    if ultimo is not valido:
        vistas.ciclo_fallido(ultimo, valido)
    if not valido:
        return

    datos = valido["datos"]
    vista = st.segmented_control("Vista", VISTAS, default=VISTAS[0], key="vista", label_visibility="collapsed")
    filtros = filtros_guardados()
    filtrados = analiticas.aplicar_filtros(datos, filtros)
    interfaz.fijar_periodo(filtrados)
    if filtrados["pedidos"].empty:
        interfaz.aviso("Sin resultados", "Ningún pedido cumple los filtros elegidos. Prueba a quitar alguno.", "atencion")
        return

    if vista == VISTAS[1]:
        vistas.producto(filtrados)
    elif vista == VISTAS[2]:
        vistas.clientes(datos, filtrados)
    elif vista == VISTAS[3]:
        vistas.almacen(datos, filtrados)
    elif vista == VISTAS[4]:
        vistas.calidad(valido, datos, carpeta)
    elif vista == VISTAS[5]:
        resultado = None
        if prediccion:
            resultado = predecir(valido)
        vistas.prediccion(resultado, origen)
    else:
        vistas.direccion(datos, filtrados, filtros)


# Fragmento que Streamlit vuelve a ejecutar cada INTERVALO_REFRESCO.
# Si toca, ejecuta un ciclo y guarda el último ciclo y el último válido
@st.fragment(run_every=config.INTERVALO_REFRESCO)
def panel(carpeta, origen):
    completa = st.session_state.pop("ejecucion_completa", False)
    pedido = st.session_state.pop("actualizar_ahora", False)
    estado = st.session_state.get("refresco_" + origen)

    ultima_comprobacion = None
    if estado:
        ultima_comprobacion = estado["ultimo"]["comprobado"]

    if pedido or refresco.toca_ciclo(ultima_comprobacion):
        ultimo = None
        valido_anterior = None
        if estado:
            ultimo = estado.get("ultimo")
            valido_anterior = estado.get("valido")
        huella_anterior = None
        if ultimo:
            huella_anterior = ultimo["huella"]

        ciclo = refresco.ejecutar_ciclo(carpeta, origen, huella_anterior)
        estado = {"ultimo": ciclo, "valido": refresco.publicar(ciclo, valido_anterior)}
        st.session_state["refresco_" + origen] = estado
        if not completa and estado["valido"] is estado["ultimo"]:
            st.rerun()
    pintar(estado, carpeta, origen)


# Página principal: origen en la barra lateral, panel, filtros y descargas
def main():
    interfaz.cargar_estilos()

    with st.sidebar:
        interfaz.titulo_lateral("Origen de los datos")
        eleccion = st.radio("Origen de los datos", list(ORIGENES), key="origen", label_visibility="collapsed")
        st.button("Actualizar ahora", on_click=actualizar_ahora, width="stretch")
    carpeta, origen = ORIGENES[eleccion]

    st.session_state["ejecucion_completa"] = True
    panel(carpeta, origen)

    valido = st.session_state["refresco_" + origen]["valido"]
    if not valido:
        return
    with st.sidebar:
        filtros_laterales(valido["datos"])
        filtrados = analiticas.aplicar_filtros(valido["datos"], filtros_guardados())
        if not filtrados["pedidos"].empty:
            descargas(filtrados, origen)


# Streamlit ejecuta el archivo entero en cada interacción
main()