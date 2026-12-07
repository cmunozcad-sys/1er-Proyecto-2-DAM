# Análisis por consola: carga, valida, filtra, calcula la fase elegida y guarda los CSV y los gráficos

import argparse
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd

import analiticas
import config
import pipeline
import prediccion
import visualizaciones
from utils.trazas import con_linaje, crear_logger, guardar_csv

# Cada modo: carpeta de entrada, origen de los datos y subcarpeta de salida
MODOS = {
    "real": (config.ENTRADA_REAL, "REAL", "real"),
    "sintetico": (config.ENTRADA_SINTETICA, "SINTETICO", "sintetico"),
    "errores": (config.ENTRADA_SINTETICA_ERRORES, "SINTETICO", "sintetico_errores"),
}
# Fases que se pueden ejecutar con --fase
FASES = ["calidad", "descriptivo", "segmentacion", "prediccion", "completo"]


# Tabla de una fila con el estado de un análisis (calculado o no calculable)
def tabla_estado(estado, nombre, datos, funcion):
    tabla = pd.DataFrame({"estado": [estado]}) #tabla de una sola fila con el estado
    return analiticas.con_metadatos(tabla, nombre, datos, datos.get("filtros", {}), 1, funcion)


# Ejecución completa: devuelve True si se publican resultados y False si no
def ejecutar(carpeta_entrada, origen, carpeta_salida, figuras=True, filtros=None, fase="completo"):
    logger = crear_logger("pipeline", config.LOGS / "pipeline.log")
    inicio = time.perf_counter() #perf_counter da un tiempo exacto para medir cuánto tarda
    carpeta_csv = carpeta_salida / "csv"

    # Carga, validación e integración
    tablas, manifiesto, registro = pipeline.cargar_datos(carpeta_entrada, origen)
    validas, resumen = pipeline.validar_datos(tablas, registro)
    lineas, pedidos = pipeline.integrar_datos(validas, registro)
    # El resumen se vuelve a calcular después de los cruces para que cuente también sus incidencias
    resumen = pipeline.resumen_calidad(tablas, validas, registro)
    pipeline.escribir_incidencias_en_log(registro, origen)
    incidencias = registro.a_dataframe()

    contexto = {"origen": origen, "fecha_corte": None, "ejecucion": pd.Timestamp.now()}
    filas_entrada = int(resumen["filas_entrada"].sum())
    # Los CSV de calidad se guardan siempre, aunque luego haya bloqueantes
    calidad = {
        "manifiesto": (manifiesto, "cargar_datos"),
        "resumen_calidad": (resumen, "validar_datos"),
        "incidencias": (incidencias, "validar_datos"),
        "09_calidad_datos": (analiticas.calidad_datos(resumen, incidencias), "calidad_datos"),
        "09_incidencias_por_regla": (analiticas.incidencias_por_regla(incidencias), "incidencias_por_regla"),
        "09_nulos_por_columna": (pipeline.nulos_por_columna(tablas), "nulos_por_columna"),
    }
    for nombre, (tabla, funcion) in calidad.items(): #items recorre el diccionario y los paréntesis separan la tabla y la función
        analiticas.con_metadatos(tabla, nombre, contexto, {}, filas_entrada, funcion)
        guardar_csv(con_linaje(tabla), carpeta_csv / f"{nombre}.csv") #con_linaje añade las columnas de linaje antes de guardar el CSV

    print(resumen.to_string(index=False)) #to_string pasa la tabla a texto sin el índice
    print(f"\nIncidencias: {len(incidencias)}")

    # Con incidencias bloqueantes no se publica nada más
    if registro.hay_bloqueantes() or pedidos is None:
        logger.error(f"Ejecución bloqueada | origen={origen} | no se publican resultados")
        print("\nHay incidencias BLOQUEANTES: no se publican KPIs ni gráficos.")
        print(f"Revisa {carpeta_csv / 'incidencias.csv'}")
        return False

    # La fase calidad termina aquí
    if fase == "calidad":
        duracion = time.perf_counter() - inicio
        logger.info(f"Ejecución correcta | origen={origen} | fase=calidad | resultados={len(calidad)} | "
                    f"duracion={duracion:.2f}s")
        print(f"\nFase calidad: resultados guardados en {carpeta_csv} ({duracion:.1f} s)")
        return True

    # Preparar los datos y aplicar los filtros de la consola
    completos = analiticas.preparar_datos(validas, lineas, pedidos, origen, contexto["ejecucion"])
    datos = analiticas.aplicar_filtros(completos, filtros)
    if datos["pedidos"].empty:
        logger.warning(f"Ejecución sin resultados | origen={origen} | ningún pedido cumple los filtros")
        print("\nNingún pedido cumple los filtros elegidos: no se publican KPIs ni gráficos. " "Prueba a quitar alguno.")
        return False

    # Fase descriptiva. La conciliación usa los datos sin filtrar
    resultados = {}
    if fase in ("descriptivo", "completo"):
        catalogo = analiticas.catalogo_variables()
        analiticas.con_metadatos(catalogo, "catalogo_variables", datos, {}, 0, "catalogo_variables")
        resultados.update({ #update añade todos estos resultados al diccionario
            "01_pedidos_unicos": analiticas.pedidos_unicos(datos),
            "02_ventas_por_periodo": analiticas.ventas_por_periodo(datos),
            "03_modelos_abc": analiticas.modelos_abc(datos),
            "16_ranking_tallas": analiticas.ranking_tallas(datos),
            "17_ranking_clientes": analiticas.ranking_clientes(datos),
            "04_matriz_modelo_talla": analiticas.matriz_modelo_talla(datos),
            "04_matriz_modelo_talla_pct": analiticas.matriz_modelo_talla(datos, proporcion=True),
            "05_custom_vs_estandar": analiticas.custom_vs_estandar(datos),
            "06_clientes_rfm": analiticas.clientes_rfm(datos),
            "07_cohortes": analiticas.cohortes(datos),
            "08_stock_cobertura": analiticas.stock_cobertura(datos),
            "10_anomalias": analiticas.anomalias(datos),
            "11_margen": analiticas.margen(datos),
            "12_reconciliacion_sql": analiticas.reconciliacion_sql(completos, carpeta_entrada),
            "13_matriz_modelo_mes": analiticas.matriz_modelo_mes(datos),
            "14_productos_estacionales": analiticas.productos_estacionales(datos),
            "15_cambios_mezcla_tallas": analiticas.cambios_mezcla_tallas(datos),
            "kpis": analiticas.calcular_kpis(datos),
            "comparacion_periodo_anterior": analiticas.comparar_periodo_anterior(datos),
            "estadisticos": analiticas.estadisticos(datos),
            "hipotesis": analiticas.hipotesis(datos),
            "limitaciones": analiticas.limitaciones(datos),
            "demanda_modelo_mes": analiticas.demanda_modelo_mes(datos),
            "catalogo_variables": catalogo,
        })
        # Algunos análisis pueden no calcularse; su estado se guarda aparte
        estado_cohortes = resultados["07_cohortes"].attrs["estado"] #attrs["estado"] es el texto guardado dentro de la tabla
        estado_estacionales = resultados["14_productos_estacionales"].attrs["estado"]
        estado_tallas = resultados["15_cambios_mezcla_tallas"].attrs["estado"]
        resultados["cohortes_estado"] = tabla_estado(estado_cohortes, "cohortes_estado", datos, "cohortes")
        resultados["estacionales_estado"] = tabla_estado(estado_estacionales, "estacionales_estado", datos, "productos_estacionales")
        resultados["mezcla_tallas_estado"] = tabla_estado(estado_tallas, "mezcla_tallas_estado", datos, "cambios_mezcla_tallas")

    # Fase de segmentación: RFM y clustering
    if fase in ("segmentacion", "completo"):
        if "06_clientes_rfm" not in resultados:
            resultados["06_clientes_rfm"] = analiticas.clientes_rfm(datos)
        clusters = analiticas.clustering_clientes(datos)
        for nombre in ("evaluacion", "perfil", "asignacion", "comparacion_rfm"):
            resultados["clusters_" + nombre] = clusters[nombre]
        resultados["clusters_estado"] = tabla_estado(clusters["estado"], "clusters_estado", datos, "clustering_clientes")

    # Fase de predicción
    predicho = None
    if fase in ("prediccion", "completo"):
        if "demanda_modelo_mes" not in resultados:
            resultados["demanda_modelo_mes"] = analiticas.demanda_modelo_mes(datos)
        predicho = prediccion.evaluar_prediccion(datos)
        for nombre in ("metricas", "por_modelo", "serie", "detalle"):
            resultados["prediccion_" + nombre] = predicho[nombre]
        resultados["prediccion_estado"] = tabla_estado(predicho["estado"], "prediccion_estado", datos, "evaluar_prediccion")

    # Guardar cada resultado con su linaje y el índice de resultados
    indice = []
    fecha_corte = str(datos["fecha_corte"].date())
    for nombre, tabla in resultados.items():
        guardar_csv(con_linaje(tabla), carpeta_csv / f"{nombre}.csv")
        indice.append({
            "fichero": nombre + ".csv",
            "filas": len(tabla),
            "origen": origen,
            "fecha_corte": fecha_corte,
            "funcion": tabla.attrs.get("funcion", nombre), #get coge la función guardada en attrs y, si no hay, usa el nombre
        })
    guardar_csv(pd.DataFrame(indice), carpeta_csv / "indice_resultados.csv")

    # Gráficos PNG
    if figuras and fase in ("descriptivo", "completo"):
        visualizaciones.guardar_figuras(datos, carpeta_salida / "figuras")
    if figuras and predicho is not None and not predicho["serie"].empty:
        carpeta_figuras = carpeta_salida / "figuras"
        carpeta_figuras.mkdir(parents=True, exist_ok=True) #mkdir crea la carpeta; exist_ok=True no falla si ya existe
        figura = prediccion.figura_real_vs_prediccion(predicho, datos)
        figura.savefig(carpeta_figuras / "09_real_frente_prediccion.png", bbox_inches="tight") #savefig guarda la figura en PNG

    # Log y resumen por pantalla
    duracion = time.perf_counter() - inicio
    logger.info(f"Ejecución correcta | origen={origen} | fase={fase} | resultados={len(resultados)} | "
                f"duracion={duracion:.2f}s")

    if "kpis" in resultados:
        print("\n" + resultados["kpis"][["kpi", "valor", "unidad"]].to_string(index=False))
    for nombre in ("clusters_estado", "prediccion_estado"):
        if nombre in resultados and fase != "completo":
            print(f"\n{resultados[nombre]['estado'].iloc[0]}")
    if fase == "completo":
        prefijo = "Resultados"
    else:
        prefijo = f"Fase {fase}: resultados"
    print(f"\n{prefijo} guardados en {carpeta_salida} ({duracion:.1f} s)")
    return True


# Comprueba que una fecha de --desde o --hasta tenga formato AAAA-MM-DD
def fecha(texto):
    try:
        date.fromisoformat(texto) #fromisoformat da error si el texto no es una fecha AAAA-MM-DD
    except ValueError:
        raise argparse.ArgumentTypeError(f"fecha no válida: '{texto}' (formato AAAA-MM-DD)") #raise lanza el error y argparse lo enseña como error de la opción
    return texto


# Opciones de la línea de comandos
def leer_argumentos(argv=None):
    argumentos = argparse.ArgumentParser(description="Análisis de datos de Sneaker Factory") #ArgumentParser lee las opciones que se escriben en la consola
    argumentos.add_argument("--modo", choices=MODOS, default="real", #choices solo deja elegir esos valores y default es el que se usa si no se pone
                            help="real: CSV de Acceso a Datos · sintetico: histórico simulado · " "errores: copia sintética con errores introducidos")
    argumentos.add_argument("--fase", choices=FASES, default="completo",
                            help="calidad: solo carga y validación · descriptivo: KPIs, análisis y gráficos · " "segmentacion: RFM y clustering · prediccion: predicción de demanda · " "completo: todo (por defecto)")
    argumentos.add_argument("--sin-figuras", action="store_true", help="no genera los PNG") #store_true: si se escribe la opción vale True
    argumentos.add_argument("--entrada", type=Path, help="carpeta con los CSV; por defecto la del modo") #type=Path convierte el texto en una ruta
    argumentos.add_argument("--salida", type=Path, help="carpeta de resultados; por defecto outputs/<modo>")
    argumentos.add_argument("--desde", type=fecha, help="fecha inicial AAAA-MM-DD")
    argumentos.add_argument("--hasta", type=fecha, help="fecha final AAAA-MM-DD")
    argumentos.add_argument("--modelo", nargs="+", default=[], help="id_modelo") #nargs="+" deja escribir uno o varios valores
    argumentos.add_argument("--talla", type=float, nargs="+", default=[])
    argumentos.add_argument("--tipo", choices=config.TIPOS_PEDIDO, nargs="+", default=[])
    argumentos.add_argument("--estado", choices=config.ESTADOS_PEDIDO, nargs="+", default=[])
    argumentos.add_argument("--cliente", nargs="+", default=[], help="id_cliente")
    return argumentos.parse_args(argv) #parse_args lee lo que se ha escrito en la consola

# Pasa las opciones de la consola al diccionario de filtros de analiticas.aplicar_filtros
def filtros_de(opciones):
    return {
        "fecha_desde": opciones.desde,
        "fecha_hasta": opciones.hasta,
        "modelos": opciones.modelo,
        "tallas": opciones.talla,
        "tipos": opciones.tipo,
        "estados": opciones.estado,
        "clientes": opciones.cliente,
    }


# Punto de entrada: lee las opciones, ejecuta y sale con 0 si todo va bien o 1 si no
if __name__ == "__main__":
    opciones = leer_argumentos()
    carpeta, origen, subcarpeta = MODOS[opciones.modo]
    if opciones.entrada:
        carpeta = opciones.entrada
    if opciones.salida:
        salida = opciones.salida
    else:
        salida = config.SALIDA / subcarpeta
    filtros = filtros_de(opciones)
    if opciones.fase == "completo":
        texto_fase = ""
    else:
        texto_fase = " · fase " + opciones.fase
    print(f"Modo {opciones.modo.upper()}{texto_fase} · datos {origen} · entrada {carpeta} · salida {salida}\n") #upper pasa el texto a mayúsculas
    correcto = ejecutar(carpeta, origen, salida, figuras=not opciones.sin_figuras, filtros=filtros,
                        fase=opciones.fase)
    if correcto:
        sys.exit(0) #sys.exit termina el programa con ese código (0 = bien, 1 = error)
    sys.exit(1)
