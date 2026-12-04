import pandas as pd

import config
import main
from tests.conftest import escribir, leer


# Líneas nuevas que se han escrito en pipeline.log durante la prueba
def lineas_nuevas_del_log(tamano_antes):
    with open(config.LOGS / "pipeline.log", encoding="utf-8") as fichero:
        fichero.seek(tamano_antes)
        return fichero.read().splitlines()


def tamano_del_log():
    ruta = config.LOGS / "pipeline.log"
    if not ruta.exists():
        return 0
    return ruta.stat().st_size


def test_incidencias_coinciden_en_csv_resumen_y_log(carpeta, tmp_path):
    # Un duplicado (recuperable), una cantidad negativa (recuperable) y un pedido confirmado sin fecha de entrega (advertencia)
    pedidos = leer(carpeta, "pedidos")
    pedidos.loc[0, "fecha_entrega_prevista"] = "NULL"
    escribir(carpeta, "pedidos", pedidos)
    lineas = leer(carpeta, "lineas")
    lineas.loc[1, "cantidad"] = "-1"
    escribir(carpeta, "lineas", lineas)
    stock = leer(carpeta, "stock")
    escribir(carpeta, "stock", pd.concat([stock, stock.iloc[[0]]]))

    antes = tamano_del_log()
    main.ejecutar(carpeta, "PRUEBA", tmp_path / "salida", figuras=False)
    log = lineas_nuevas_del_log(antes)

    carpeta_csv = tmp_path / "salida" / "csv"
    incidencias = pd.read_csv(carpeta_csv / "incidencias.csv")
    resumen = pd.read_csv(carpeta_csv / "resumen_calidad.csv")
    calidad = pd.read_csv(carpeta_csv / "09_calidad_datos.csv")
    por_regla = pd.read_csv(carpeta_csv / "09_incidencias_por_regla.csv")

    total = len(incidencias)
    assert total == 4
    assert resumen["incidencias"].sum() == total
    assert por_regla["registros"].sum() == total
    assert calidad[["bloqueante", "recuperable", "advertencia"]].to_numpy().sum() == total

    # En el log hay una línea por incidencia y un resumen con el mismo total
    lineas_incidencia = [linea for linea in log if ": incidencia " in linea]
    assert len(lineas_incidencia) == total
    assert any("incidencia advertencia" in linea and "WARNING" in linea for linea in lineas_incidencia)
    assert any(f"total={total} " in linea for linea in log)
