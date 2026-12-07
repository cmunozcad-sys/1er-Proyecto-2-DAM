# Aspecto común de todos los gráficos: colores, estilo de matplotlib, formato de euros
# y la figura base con título, subtítulo (origen, meses y fecha de corte) y pie con los filtros

import matplotlib

# Backend sin ventana para guardar los gráficos en fichero
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

# Colores de los gráficos
COLOR_PRINCIPAL = (0.93, 0.27, 0.45)
COLOR_SECUNDARIO = (0.15, 0.17, 0.25)
COLOR_APOYO = (0.98, 0.65, 0.20)
COLOR_SUAVE = (0.80, 0.82, 0.86)
PALETA = [COLOR_PRINCIPAL, COLOR_SECUNDARIO, COLOR_APOYO, (0.30, 0.65, 0.80), (0.45, 0.75, 0.45), (0.60, 0.45, 0.80), (0.55, 0.55, 0.55)]

# Estilo común de todas las figuras
plt.rcParams.update({ #rcParams cambia el estilo por defecto de todas las figuras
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
    texto = f"{valor:,.0f} €" #,.0f pone separador de miles y quita los decimales
    return texto.replace(",", ".") #cambia la coma de los miles por un punto


# Texto con los filtros aplicados, por ejemplo "tipos=CUSTOM; tallas=41,42" o "sin filtros"
def texto_filtros(datos):
    filtros = datos.get("filtros", {})
    partes = []
    for nombre, valor in filtros.items():
        if valor is None or valor == []:
            continue
        if isinstance(valor, (list, tuple)): #isinstance mira si el valor es una lista o una tupla
            textos = []
            for elemento in valor:
                textos.append(str(elemento))
            valor = ",".join(textos)
        partes.append(f"{nombre}={valor}")
    if partes:
        return "; ".join(partes) #join une todas las partes separadas por ;
    return "sin filtros"


# Crea la figura con el título y un subtítulo con el origen, el primer y el último mes y la fecha de corte.
# Abajo pone la hora de ejecución y los filtros, para saber de qué datos sale cada gráfico
def preparar_figura(titulo, datos, nota=""):
    figura, eje = plt.subplots() #subplots crea la figura y el eje donde se dibuja
    eje.set_title(titulo, pad=28) #pad separa el título del gráfico
    fechas = datos["pedidos"]["fecha_pedido"]
    primer_mes = fechas.min().strftime("%Y-%m") #strftime pasa la fecha a texto con ese formato
    ultimo_mes = fechas.max().strftime("%Y-%m")
    corte = datos["fecha_corte"].strftime("%Y-%m-%d")
    subtitulo = f"Datos {datos['origen']} · {primer_mes} a {ultimo_mes} · corte {corte}"
    if nota:
        subtitulo = subtitulo + " · " + nota
    eje.text(0, 1.02, subtitulo, transform=eje.transAxes, fontsize=10, color="0.4") #transAxes coloca el texto según el eje (de 0 a 1) y no según los datos
    ejecucion = datos.get("ejecucion")
    if ejecucion is None:
        ejecucion = pd.Timestamp.now()
    pie = f"Ejecución {ejecucion:%Y-%m-%d %H:%M:%S} · Filtros: {texto_filtros(datos)}"
    figura.text(0.01, 0.005, pie, fontsize=8, color="0.45")
    return figura, eje
