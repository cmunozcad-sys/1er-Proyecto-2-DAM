# Predicción de demanda por modelo y mes: RandomForest comparado con repetir el mes anterior

import matplotlib

# Backend sin ventana para guardar los gráficos en fichero
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

import analiticas
import config

# Variables de entrada y variable a predecir
PREDICTORES_NUMERICOS = ["demanda_mes_anterior", "media_3_meses_previos", "mes_seno", "mes_coseno"]
PREDICTOR_MODELO = ["id_modelo"]
OBJETIVO = "unidades_modelo_mes"


# Pares vendidos antes de cada mes (sin contar el propio mes)
def vendido_antes(unidades):
    return unidades.shift(1).cumsum() #shift(1) baja los datos un mes y cumsum va sumando lo vendido hasta el mes anterior


# Dataset de meses completos con la demanda anterior y el mes codificado con seno y coseno
def construir_dataset(datos):
    demanda = analiticas.demanda_modelo_mes(datos)

    # Solo meses completos
    fin_de_mes = pd.PeriodIndex(demanda["mes"], freq="M").end_time #convierte cada texto en mes y end_time saca su último instante
    demanda = demanda[fin_de_mes < datos["fecha_corte"]].copy() #copy hace una copia para no modificar la tabla original

    # Solo desde que el modelo empezó a vender y con datos de meses anteriores
    ventas_previas = demanda.groupby("id_modelo")[OBJETIVO].transform(vendido_antes) #transform aplica la función a cada modelo y devuelve un valor por cada fila
    demanda = demanda[ventas_previas > 0]
    demanda = demanda.dropna(subset=["demanda_mes_anterior", "media_3_meses_previos"]) #dropna quita las filas sin datos de meses anteriores

    # El mes como seno y coseno para que diciembre quede al lado de enero
    demanda["mes_seno"] = np.sin(2 * np.pi * demanda["mes_del_anio"] / 12) #sin y cos colocan los 12 meses en un círculo
    demanda["mes_coseno"] = np.cos(2 * np.pi * demanda["mes_del_anio"] / 12)

    nombres = datos["modelos"].set_index("id_modelo")["nombre"] #set_index usa el id como índice para buscar el nombre del modelo
    demanda["modelo"] = demanda["id_modelo"].map(nombres) #map cambia cada id por su nombre
    return demanda.sort_values(["mes", "id_modelo"]).reset_index(drop=True) #ordena por mes y modelo; drop=True tira el índice viejo


# Los últimos 3 meses son la prueba y el resto el entrenamiento, sin mezclar el orden temporal
def separar_por_fecha(dataset):
    meses = sorted(dataset["mes"].unique()) #unique saca los meses sin repetir y sorted los ordena
    meses_prueba = meses[-config.MESES_PRUEBA:] #con número negativo se cuenta desde el final: los últimos 3 meses
    es_prueba = dataset["mes"].isin(meses_prueba) #isin es True si el mes es de prueba
    entrenamiento = dataset[~es_prueba] #el ~ niega: los que NO son de prueba
    prueba = dataset[es_prueba]
    return entrenamiento, prueba


# MAE y RMSE
def errores(real, estimado):
    mae = mean_absolute_error(real, estimado) #MAE: de media, cuántos pares se equivoca
    rmse = float(np.sqrt(mean_squared_error(real, estimado))) #RMSE: raíz del error al cuadrado, castiga más los errores grandes
    return mae, rmse


# Añade los metadatos a cada tabla de la predicción
def con_metadatos(resultado, datos, filas_origen):
    for nombre in ("metricas", "por_modelo", "serie", "detalle"):
        analiticas.con_metadatos(resultado[nombre], "prediccion_" + nombre, datos, datos.get("filtros", {}), filas_origen, "evaluar_prediccion")
    return resultado


# Entrena, predice los meses de prueba y compara con el baseline. Sin 12 meses no se calcula
def evaluar_prediccion(datos):
    dataset = construir_dataset(datos)
    meses = dataset["mes"].nunique() #nunique cuenta los meses distintos

    if meses < config.MESES_MINIMOS_PREDICCION:
        vacio = {
            "metricas": pd.DataFrame(),
            "por_modelo": pd.DataFrame(),
            "serie": pd.DataFrame(),
            "detalle": pd.DataFrame(),
            "estado": (f"NO CALCULABLE: hay {meses} meses completos con demanda previa y hacen falta al menos " f"{config.MESES_MINIMOS_PREDICCION}. Usar el histórico sintético para demostrar el método."),
        }
        return con_metadatos(vacio, datos, len(dataset))

    # Entrenar y predecir: las numéricas tal cual, el modelo en one-hot y RandomForest
    entrenamiento, prueba = separar_por_fecha(dataset)
    preparacion = ColumnTransformer([ #ColumnTransformer prepara cada columna de una forma distinta
        ("numericas", "passthrough", PREDICTORES_NUMERICOS), #passthrough deja las numéricas tal cual
        ("modelo", OneHotEncoder(handle_unknown="ignore"), PREDICTOR_MODELO), #OneHotEncoder crea una columna de 0 y 1 por modelo; ignore evita fallos con modelos nuevos
    ])
    bosque = RandomForestRegressor(n_estimators=300, max_depth=6, min_samples_leaf=3, random_state=config.SEMILLA) #bosque de 300 árboles de decisión; random_state hace que salga siempre igual
    regresor = Pipeline([("preparacion", preparacion), ("bosque", bosque)]) #Pipeline junta la preparación y el modelo en un solo paso
    columnas_entrada = PREDICTORES_NUMERICOS + PREDICTOR_MODELO
    regresor.fit(entrenamiento[columnas_entrada], entrenamiento[OBJETIVO]) #fit entrena el modelo con los meses de entrenamiento

    prueba = prueba.copy()
    prueba["baseline"] = prueba["demanda_mes_anterior"]
    prueba["prediccion"] = regresor.predict(prueba[columnas_entrada]).round(1) #predict calcula la predicción de los meses de prueba

    # Métricas generales
    mae_base, rmse_base = errores(prueba[OBJETIVO], prueba["baseline"])
    mae_modelo, rmse_modelo = errores(prueba[OBJETIVO], prueba["prediccion"])
    metricas = pd.DataFrame([ {"modelo": "baseline", "descripcion": "repite las unidades del mes anterior", "mae": mae_base, "rmse": rmse_base}, {"modelo": "RandomForestRegressor", "descripcion": "300 árboles, profundidad máxima 6", "mae": mae_modelo, "rmse": rmse_modelo},
    ])
    if mae_base:
        metricas["mejora_mae_pct"] = (mae_base - metricas["mae"]) / mae_base * 100
    else:
        metricas["mejora_mae_pct"] = np.nan
    metricas = metricas.round(2)

    # Error de cada modelo de zapatilla
    filas = []
    for (id_modelo, nombre_modelo), meses_del_modelo in prueba.groupby(["id_modelo", "modelo"]): #recorre cada modelo con sus meses de prueba
        real = meses_del_modelo[OBJETIVO]
        filas.append({"id_modelo": id_modelo, "modelo": nombre_modelo, "unidades_reales": int(real.sum()), "mae_baseline": mean_absolute_error(real, meses_del_modelo["baseline"]), "mae_modelo": mean_absolute_error(real, meses_del_modelo["prediccion"]),
        })
    por_modelo = pd.DataFrame(filas).round(2)

    mejor = []
    for _, fila in por_modelo.iterrows(): #recorrer un DataFrame fila a fila.
        if fila["mae_modelo"] < fila["mae_baseline"]:
            mejor.append("modelo")
        else:
            mejor.append("baseline")
    por_modelo["mejor"] = mejor
    por_modelo = por_modelo.sort_values("mae_modelo", ascending=False).reset_index(drop=True)

    # Serie mensual real y prevista para el gráfico
    historico = dataset.groupby("mes")[OBJETIVO].sum().rename("real")
    previsto = prueba.groupby("mes")[["baseline", "prediccion"]].sum()
    serie = historico.to_frame().join(previsto).reset_index() #to_frame pasa la serie a tabla y join le une la predicción por mes
    meses_prueba = list(prueba["mes"].unique())
    conjunto = []
    for mes in serie["mes"]:
        if mes in meses_prueba:
            conjunto.append("prueba")
        else:
            conjunto.append("entrenamiento")
    serie["conjunto"] = conjunto

    # Texto de estado con el resultado
    peor = por_modelo.iloc[0]
    if mae_modelo < mae_base:
        resumen = (f"El modelo mejora al baseline: MAE {mae_modelo:.1f} frente a {mae_base:.1f} pares por modelo y " "mes.")
    else:
        resumen = (f"El modelo NO mejora al baseline (MAE {mae_modelo:.1f} frente a {mae_base:.1f}): con este " "histórico, repetir el mes anterior es igual de útil y más sencillo.")
    estado = (f"CALCULADO con datos {datos['origen']}: entrenamiento {entrenamiento['mes'].min()} a " f"{entrenamiento['mes'].max()} ({len(entrenamiento)} filas), prueba {prueba['mes'].min()} a " f"{prueba['mes'].max()} ({len(prueba)} filas). {resumen} Mayor error: {peor['modelo']} " f"(MAE {peor['mae_modelo']:.1f}).")

    detalle = prueba[["mes", "id_modelo", "modelo", OBJETIVO, "baseline", "prediccion"]]
    detalle = detalle.rename(columns={OBJETIVO: "real"})
    resultado = {
        "estado": estado,
        "metricas": metricas,
        "por_modelo": por_modelo,
        "serie": serie,
        "detalle": detalle,
    }
    return con_metadatos(resultado, datos, len(dataset))


# Pares reales frente a baseline y predicción, con los meses de prueba sombreados
def figura_real_vs_prediccion(resultado, datos):
    serie = resultado["serie"]
    figura, eje = plt.subplots(figsize=(11, 6)) #subplots crea la figura y el eje donde se dibuja
    eje.set_title("Pares vendidos: real frente a predicción", loc="left", fontweight="bold", pad=28)
    subtitulo = (f"Datos {datos['origen']} · suma de todos los modelos · últimos {config.MESES_PRUEBA} meses " "reservados para prueba")
    eje.text(0, 1.02, subtitulo, transform=eje.transAxes, fontsize=10, color="0.4")
    ejecucion = datos.get("ejecucion")
    if ejecucion is None:
        ejecucion = pd.Timestamp.now()
    figura.text(0.01, 0.005, f"Ejecución {ejecucion:%Y-%m-%d %H:%M:%S}", fontsize=8, color="0.45")

    eje.plot(serie["mes"], serie["real"], marker="o", color=(0.15, 0.17, 0.25), label="Real")
    eje.plot(serie["mes"], serie["baseline"], marker="s", linestyle="--", color=(0.98, 0.65, 0.20),
            label="Baseline (mes anterior)")
    eje.plot(serie["mes"], serie["prediccion"], marker="D", color=(0.93, 0.27, 0.45), label="RandomForest")
    inicio_prueba = serie.index[serie["conjunto"] == "prueba"].min() #posición del primer mes de prueba
    eje.axvspan(inicio_prueba - 0.5, len(serie) - 0.5, color="0.9", zorder=0, label="Meses de prueba") #axvspan sombrea en gris los meses de prueba
    eje.set_ylabel("Pares vendidos")
    eje.set_xlabel("Mes")
    eje.tick_params(axis="x", rotation=45)
    eje.spines[["top", "right"]].set_visible(False) #spines son los bordes del gráfico; se quitan el de arriba y el de la derecha
    eje.grid(alpha=0.25)
    eje.legend(frameon=False)
    figura.tight_layout()
    return figura
