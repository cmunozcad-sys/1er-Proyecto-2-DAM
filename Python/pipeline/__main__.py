# Prueba rápida del pipeline con los datos reales. Se lanza desde la carpeta Python con: python -m pipeline

import config
from utils.trazas import guardar_csv
from pipeline import cargar_datos, escribir_incidencias_en_log, integrar_datos, resumen_calidad, validar_datos


# Prueba rápida del pipeline con los datos reales
if __name__ == "__main__":
    tablas, manifiesto, registro = cargar_datos(config.ENTRADA_REAL, "REAL")
    validas, resumen = validar_datos(tablas, registro)
    lineas_enriquecidas, pedidos_unicos = integrar_datos(validas, registro)
    resumen = resumen_calidad(tablas, validas, registro)
    escribir_incidencias_en_log(registro, "REAL")
    incidencias = registro.a_dataframe()

    print(resumen.to_string(index=False)) #to_string pasa la tabla a texto sin el índice
    print()
    print(f"Incidencias: {len(incidencias)} | Bloqueantes: {registro.hay_bloqueantes()}")
    if not incidencias.empty:
        print(incidencias.to_string(index=False))

    if pedidos_unicos is not None:
        print()
        print(f"Líneas: {len(lineas_enriquecidas)} | Pedidos únicos: {len(pedidos_unicos)}")
        columnas = ["id_pedido", "tipo_pedido", "estado", "num_lineas", "pares", "importe"]
        print(pedidos_unicos[columnas].to_string(index=False))

    carpeta = config.SALIDA / "real" / "csv"
    guardar_csv(manifiesto, carpeta / "manifiesto.csv")
    guardar_csv(resumen, carpeta / "resumen_calidad.csv")
    guardar_csv(incidencias, carpeta / "incidencias.csv")
