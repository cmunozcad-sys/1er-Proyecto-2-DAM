# Diccionario de datos

## Formato de los CSV

| Propiedad | Valor |
|---|---|
| Origen | Exportación a mano desde pgAdmin (base `sneaker_factory`) |
| Codificación | UTF-8 |
| Delimitador | `,` |
| Texto | Entre comillas dobles |
| Separador decimal | `.` |
| Cabecera | Primera fila |
| Fechas | `AAAA-MM-DD` |
| Fecha y hora | `AAAA-MM-DD HH:MM:SS` (puede incluir microsegundos) |
| Nulos | Texto `NULL` o celda vacía |
| Booleanos | `True` / `False` (como los exporta pgAdmin). También se aceptan `t`, `f`, `1`, `0`, `si` y `no`, en mayúsculas o minúsculas |
| Moneda | Euros (EUR), importes netos sin IVA (el IVA del 21 % se aplica después en la factura de Odoo) |

Los identificadores (`id_*`) se leen como texto. No se usan en cálculos numéricos.

La columna **Origen** indica de qué tabla y columna de PostgreSQL sale cada dato.

## Equivalencias con el contrato del enunciado

El enunciado da unos nombres orientativos para los campos mínimos. Estos son los que usamos nosotros:

| CSV | Campo del enunciado | Columna en nuestro CSV |
|---|---|---|
| clientes.csv | id_cliente | id_cliente |
| clientes.csv | nombre o alias | ref_odoo (hace de alias, el nombre no se exporta) |
| modelos.csv | id_modelo | id_modelo |
| modelos.csv | modelo | nombre |
| modelos.csv | categoría | categoria |
| pedidos.csv | id_pedido | id_pedido |
| pedidos.csv | fecha | fecha_pedido |
| pedidos.csv | id_cliente | id_cliente |
| pedidos.csv | estado | estado |
| pedidos.csv | tipo | tipo |
| lineas_pedido.csv | id_linea | id_linea |
| lineas_pedido.csv | id_pedido | id_pedido |
| lineas_pedido.csv | id_modelo | id_modelo |
| lineas_pedido.csv | talla | talla |
| lineas_pedido.csv | cantidad | cantidad |
| lineas_pedido.csv | precio_unitario | precio_unitario |
| stock.csv | id_modelo | id_modelo |
| stock.csv | talla | talla |
| stock.csv | stock_disponible | cantidad |
| stock.csv | fecha_corte | ultima_actualizacion |

## clientes.csv

| Columna | Significado | Origen | Tipo | Unidad | Valores permitidos | Si viene vacío |
|---|---|---|---|---|---|---|
| id_cliente | Identificador del cliente | cliente.id_cliente | texto | - | Único | Registro rechazado (regla 09) |
| ref_odoo | Referencia del cliente en Odoo. Hace de alias del cliente: el nombre no se exporta porque es un dato personal | cliente.ref_odoo | texto | - | `CLI-NNN` (carga inicial) o `CLI-<número>` (clientes creados desde la web) | Se conserva; advertencia NULO |
| tipo | Tipo de cliente | cliente.tipo | texto | - | CLUB, EQUIPO, EMPRESA, PARTICULAR | Fuera de catálogo o vacío: advertencia (regla 07), se conserva |
| ciudad | Ciudad del cliente | cliente.ciudad | texto | - | Libre | Se conserva; advertencia NULO. Los clientes que se dan de alta desde la web no la tienen porque el formulario de registro no la pide |
| activo | Cliente activo | cliente.activo | booleano | - | True, False | Se conserva; advertencia NULO |
| fecha_alta | Fecha de alta | cliente.fecha_alta | fecha | - | No posterior a la fecha de corte | Advertencia (regla 04), se conserva |

Sobre los clientes:
- El nombre no se exporta porque es un dato personal y para el análisis no hace falta. Para identificar al cliente se usa `ref_odoo`.
- Los clientes de la web (`CLI-WEB` y los `CLI-<número>`) vienen con la ciudad vacía. No se rellena con nada inventado: la fila se conserva y sale una advertencia NULO en `incidencias.csv`.
- Puede haber clientes sin ningún pedido, como `CLI-WEB`. No se borran: en `06_clientes_rfm.csv` salen en el segmento "Sin compras válidas", con frequency y monetary a 0.

## modelos.csv

| Columna | Significado | Origen | Tipo | Unidad | Valores permitidos | Si viene vacío |
|---|---|---|---|---|---|---|
| id_modelo | Identificador del modelo | modelo.id_modelo | texto | - | Único | Registro rechazado (regla 09) |
| ref_odoo | Referencia del modelo en Odoo | modelo.ref_odoo | texto | - | `SF-NNN` | Se conserva; advertencia NULO |
| nombre | Nombre comercial | modelo.nombre | texto | - | Libre | Se conserva; advertencia NULO |
| categoria | Categoría del modelo | modelo.categoria | texto | - | correr, botas, futbol, baloncesto | Fuera de catálogo o vacío: advertencia (regla 07), se conserva |
| precio_base | Precio de venta base | modelo.precio_base | decimal | EUR | Mayor que 0 | Registro rechazado (regla 06) |
| personalizable | Admite pedido Custom | modelo.personalizable | booleano | - | True, False | Se conserva; advertencia NULO |
| activo | Modelo a la venta | modelo.activo | booleano | - | True, False | Se conserva; advertencia NULO |

## pedidos.csv

| Columna | Significado | Origen | Tipo | Unidad | Valores permitidos | Si viene vacío |
|---|---|---|---|---|---|---|
| id_pedido | Identificador del pedido | pedido.id_pedido | texto | - | Único | Registro rechazado (regla 09) |
| ref_odoo | Referencia del pedido | pedido.ref_odoo | texto | - | `PED-NNNN` (estándar), `CUS-NNNN` (Custom), `WEB-<número>` (estándar de la web), `CUS-<número>` (Custom de la web) | Se conserva; advertencia NULO |
| tipo | Tipo de pedido | pedido.tipo | texto | - | ESTANDAR, CUSTOM | Registro rechazado (regla 07) |
| estado | Estado del pedido | pedido.estado | texto | - | BORRADOR, CONFIRMADO, CANCELADO | Registro rechazado (regla 07) |
| fecha_pedido | Fecha de creación | pedido.fecha_pedido | fecha y hora | - | Válida y no futura | Registro rechazado (regla 04) |
| fecha_entrega_prevista | Entrega prevista | pedido.fecha_entrega_prevista | fecha | - | Igual o posterior a fecha_pedido | Permitido en borradores y cancelados; en un confirmado, advertencia (regla 12) |
| fecha_confirmacion | Momento de confirmación | pedido.fecha_confirmacion | fecha y hora | - | Igual o posterior a fecha_pedido | Permitido en borradores; en un confirmado, advertencia (regla 12) |
| fecha_cancelacion | Momento de cancelación | pedido.fecha_cancelacion | fecha y hora | - | Solo si estado = CANCELADO | Permitido si no está cancelado; si está cancelado, advertencia (regla 12) |
| total | Importe total guardado en la base | pedido.total (lo calcula el trigger trg_importe) | decimal | EUR | Mayor o igual que 0 | No se usa: el importe se recalcula desde las líneas; si no cuadra, advertencia (regla 12) |
| id_cliente | Cliente que hace el pedido | pedido.id_cliente | texto | - | Debe existir en clientes.csv | Registro rechazado (regla 09) |

## lineas_pedido.csv

| Columna | Significado | Origen | Tipo | Unidad | Valores permitidos | Si viene vacío |
|---|---|---|---|---|---|---|
| id_linea | Identificador de la línea | linea_pedido.id_linea | texto | - | Único | Registro rechazado (regla 09) |
| id_pedido | Pedido al que pertenece | linea_pedido.id_pedido | texto | - | Debe existir en pedidos.csv | Registro rechazado (regla 09) |
| id_variante | Variante (modelo y color) | linea_pedido.id_variante | texto | - | Debe existir en stock.csv | Registro rechazado (regla 09) |
| id_modelo | Modelo de la zapatilla | variante.id_modelo (cruce por id_variante) | texto | - | Debe existir en modelos.csv | Registro rechazado (regla 09) |
| color | Color de la variante | variante.color | texto | - | Libre | Se conserva; advertencia NULO |
| talla | Talla | linea_pedido.talla | decimal | EU | Entre 30 y 48 | Registro rechazado (regla 08) |
| cantidad | Pares de la línea | linea_pedido.cantidad | entero | pares | Mayor que 0 | Registro rechazado (regla 05) |
| precio_unitario | Precio por par | linea_pedido.precio_unitario | decimal | EUR | Mayor o igual que 0 | Registro rechazado (regla 06) |
| logo_club | Lleva logo de club | linea_pedido.logo_club | booleano | - | True, False | Se conserva; advertencia NULO |
| personalizada | Línea personalizada | calculada: personalizacion o texto_bordado no vacíos | booleano | - | True, False | Se conserva; advertencia NULO |

## stock.csv

| Columna | Significado | Origen | Tipo | Unidad | Valores permitidos | Si viene vacío |
|---|---|---|---|---|---|---|
| id_variante | Variante (modelo y color) | stock.id_variante | texto | - | Clave junto con talla | Registro rechazado (regla 09) |
| id_modelo | Modelo de la variante | variante.id_modelo (cruce por id_variante) | texto | - | Debe existir en modelos.csv | Registro rechazado (regla 09) |
| color | Color de la variante | variante.color | texto | - | Libre | Se conserva; advertencia NULO |
| talla | Talla | stock.talla | decimal | EU | Entre 30 y 48 | Registro rechazado (regla 08) |
| cantidad | Pares disponibles en la fecha de corte | stock.cantidad | entero | pares | Mayor o igual que 0 | Registro rechazado (regla 11) |
| stock_minimo | Umbral de alerta | stock.stock_minimo | entero | pares | Mayor o igual que 0 | Se usa 5 (STOCK_MINIMO_POR_DEFECTO); advertencia NULO |
| ultima_actualizacion | Fecha de corte del stock | stock.ultima_actualizacion | fecha y hora | - | Válida | Se conserva; advertencia NULO |

El stock es una foto del momento de la exportación, no un histórico de movimientos.

## Códigos de regla extra

Además de las 12 reglas (01 a 12), el pipeline usa tres códigos más:

| Código | Gravedad | Cuándo sale |
|---|---|---|
| CONV | Advertencia | Un número, fecha o booleano no se ha podido convertir; se trata como vacío. |
| NULO | Advertencia | Una columna opcional viene vacía; la fila se conserva. |
| CRUCE | Bloqueante | Un cruce entre tablas cambia el número de filas o deja filas sin pareja; no se publican resultados. |

## Relaciones

| Origen | Destino | Cardinalidad |
|---|---|---|
| pedidos.id_cliente | clientes.id_cliente | muchos a uno |
| lineas.id_pedido | pedidos.id_pedido | muchos a uno |
| lineas.id_modelo | modelos.id_modelo | muchos a uno |
| lineas.(id_variante, talla) | stock.(id_variante, talla) | muchos a uno |
| stock.id_modelo | modelos.id_modelo | muchos a uno |

## Reglas de negocio

- Venta válida: pedido con estado CONFIRMADO (`ESTADOS_VENTA` en `config.py`). En Acceso a Datos no existe el estado ENTREGADO, así que no se puede distinguir lo entregado de lo confirmado.
- Reconocimiento del ingreso: la venta cuenta en el mes de su `fecha_pedido` (`FECHA_RECONOCIMIENTO_INGRESO` en `config.py`).
- Redondeo: importes a 2 decimales; dos importes son iguales si se diferencian menos de 0,01 € (`DECIMALES_IMPORTE` y `TOLERANCIA_IMPORTE` en `config.py`).
- BORRADOR y CANCELADO cuentan en la actividad, no en las ventas.
- Importe de línea = cantidad × precio_unitario (importe neto, sin IVA).
- Un pedido con varias líneas cuenta como un solo pedido.
- No existe coste unitario, así que no se calcula beneficio ni margen.