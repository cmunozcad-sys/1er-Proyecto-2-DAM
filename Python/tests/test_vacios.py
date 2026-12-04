import pipeline
from tests.conftest import escribir, leer


def validar(carpeta):
    tablas, manifiesto, registro = pipeline.cargar_datos(carpeta, "PRUEBA")
    validas, resumen = pipeline.validar_datos(tablas, registro)
    return validas, registro.a_dataframe()


def test_ciudad_vacia_avisa_y_conserva_el_cliente(carpeta):
    clientes = leer(carpeta, "clientes")
    clientes.loc[0, "ciudad"] = ""
    escribir(carpeta, "clientes", clientes)

    validas, incidencias = validar(carpeta)
    aviso = incidencias[(incidencias["regla"] == "NULO") & (incidencias["tabla"] == "clientes")]

    assert aviso["gravedad"].tolist() == ["ADVERTENCIA"]
    assert len(validas["clientes"]) == 2


def test_stock_minimo_vacio_usa_el_de_config(carpeta):
    stock = leer(carpeta, "stock")
    stock.loc[0, "stock_minimo"] = ""
    escribir(carpeta, "stock", stock)

    validas, incidencias = validar(carpeta)

    assert validas["stock"]["stock_minimo"].iloc[0] == 5
    assert ((incidencias["regla"] == "NULO") & (incidencias["tabla"] == "stock")).sum() == 1


def test_linea_sin_variante_se_rechaza(carpeta):
    lineas = leer(carpeta, "lineas")
    lineas.loc[0, "id_variante"] = ""
    escribir(carpeta, "lineas", lineas)

    validas, incidencias = validar(carpeta)

    assert "1" not in validas["lineas"]["id_linea"].tolist()
    assert ((incidencias["regla"] == "09") & (incidencias["tabla"] == "lineas")).sum() == 1


def test_pedido_sin_identificador_se_rechaza(carpeta):
    pedidos = leer(carpeta, "pedidos")
    pedidos.loc[1, "id_pedido"] = ""
    escribir(carpeta, "pedidos", pedidos)

    validas, incidencias = validar(carpeta)

    assert len(validas["pedidos"]) == 1
    assert ((incidencias["regla"] == "09") & (incidencias["tabla"] == "pedidos")).sum() == 1
