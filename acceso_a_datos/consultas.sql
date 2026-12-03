-- Consultas de la base de datos
-- Los valores fijos (el cliente, las fechas, el modelo...) son de ejemplo,
-- en la aplicación van como parámetros.

-- PARTE 1. Búsquedas
-- Consulta 1. Todos los pedidos de un cliente
SELECT p.ref_odoo, p.tipo, p.estado, p.fecha_pedido, p.total
FROM pedido p
JOIN cliente c ON c.id_cliente = p.id_cliente
WHERE c.nombre = 'Club Atletismo Halcones'
ORDER BY p.fecha_pedido;

-- Consulta 2. Pedidos en un estado concreto (aquí los confirmados)
SELECT p.ref_odoo, c.nombre AS cliente, p.tipo, p.fecha_confirmacion, p.total
FROM pedido p
JOIN cliente c ON c.id_cliente = p.id_cliente
WHERE p.estado = 'CONFIRMADO'
ORDER BY p.fecha_confirmacion;

-- Consulta 3. Pedidos de un periodo, en este caso octubre
SELECT p.ref_odoo, c.nombre AS cliente, p.estado, p.fecha_pedido, p.total
FROM pedido p
JOIN cliente c ON c.id_cliente = p.id_cliente
WHERE p.fecha_pedido >= '2026-10-01'
  AND p.fecha_pedido < '2026-11-01'
ORDER BY p.fecha_pedido;

-- Consulta 4. Pedidos que llevan un modelo
-- El DISTINCT es porque un pedido puede tener ese modelo en varias líneas
SELECT DISTINCT p.ref_odoo, c.nombre AS cliente, p.estado
FROM pedido p
JOIN cliente c ON c.id_cliente = p.id_cliente
JOIN linea_pedido l ON l.id_pedido = p.id_pedido
JOIN variante v ON v.id_variante = l.id_variante
JOIN modelo m ON m.id_modelo = v.id_modelo
WHERE m.nombre = 'Cometa'
ORDER BY p.ref_odoo;

-- PARTE 2. Consultas con varias tablas
-- Consulta 5. Un pedido entero, línea a línea y con el subtotal de cada una
SELECT p.ref_odoo, c.nombre AS cliente, m.nombre AS modelo, v.color, l.talla, l.cantidad, l.precio_unitario, l.cantidad * l.precio_unitario AS subtotal
FROM pedido p
JOIN cliente c ON c.id_cliente = p.id_cliente
JOIN linea_pedido l ON l.id_pedido = p.id_pedido
JOIN variante v ON v.id_variante = l.id_variante
JOIN modelo m ON m.id_modelo = v.id_modelo
WHERE p.ref_odoo = 'CUS-0001'
ORDER BY l.talla;

-- Consulta 6. Ficha de fabricación de los pedidos Custom
-- Lo que necesita fábrica: modelo, color, personalización y cuántos pares de cada talla
SELECT p.ref_odoo AS referencia, c.nombre AS cliente, m.nombre AS modelo, v.color, l.personalizacion, l.texto_bordado, l.logo_club, l.talla, l.cantidad
FROM pedido p
JOIN cliente c ON c.id_cliente = p.id_cliente
JOIN linea_pedido l ON l.id_pedido = p.id_pedido
JOIN variante v ON v.id_variante = l.id_variante
JOIN modelo m ON m.id_modelo = v.id_modelo
WHERE p.tipo = 'CUSTOM' AND p.estado = 'CONFIRMADO'
ORDER BY p.ref_odoo, l.talla;

-- PARTE 3. Agrupaciones
-- En todas quito los cancelados, que no cuentan
-- Consulta 7. Pares pedidos de cada talla
-- Sirve para saber qué tallas salen más y repartir mejor la fabricación y el stock,
-- así no nos quedamos sin las que más se piden ni llenamos el almacén de las que no
SELECT l.talla, SUM(l.cantidad) AS pares
FROM linea_pedido l
JOIN pedido p ON p.id_pedido = l.id_pedido
WHERE p.estado <> 'CANCELADO'
GROUP BY l.talla
ORDER BY l.talla;

-- Consulta 8. Pares y ventas de cada modelo, de más vendido a menos
-- Con esto se ve qué modelos tiran del negocio y cuáles apenas se venden,
-- para decidir cuáles reponer o promocionar y cuáles replantearse
SELECT m.nombre AS modelo, SUM(l.cantidad) AS pares, SUM(l.cantidad * l.precio_unitario) AS ventas
FROM linea_pedido l
JOIN pedido p ON p.id_pedido = l.id_pedido
JOIN variante v ON v.id_variante = l.id_variante
JOIN modelo m ON m.id_modelo = v.id_modelo
WHERE p.estado <> 'CANCELADO'
GROUP BY m.nombre
ORDER BY pares DESC;

-- Consulta 9. Cuántos pedidos ha hecho cada cliente y cuánto suman
SELECT c.nombre AS cliente, COUNT(p.id_pedido) AS num_pedidos, SUM(p.total) AS importe_total
FROM cliente c
JOIN pedido p ON p.id_cliente = c.id_cliente
WHERE p.estado <> 'CANCELADO'
GROUP BY c.nombre
ORDER BY importe_total DESC;

-- PARTE 4. HAVING y subconsultas
-- Consulta 10. Clientes que repiten (más de un pedido)
-- El HAVING filtra después de agrupar, porque hasta no contar los pedidos no sé quién repite.
-- Son los clientes fieles: a los que conviene cuidar con descuentos o un trato preferente
SELECT c.nombre AS cliente, COUNT(p.id_pedido) AS num_pedidos
FROM cliente c
JOIN pedido p ON p.id_cliente = c.id_cliente
WHERE p.estado <> 'CANCELADO'
GROUP BY c.nombre
HAVING COUNT(p.id_pedido) > 1
ORDER BY num_pedidos DESC;

-- Consulta 11. Pedidos que están por encima del importe medio
-- La media la saco con una subconsulta, también sin contar los cancelados
SELECT p.ref_odoo, c.nombre AS cliente, p.total
FROM pedido p
JOIN cliente c ON c.id_cliente = p.id_cliente
WHERE p.estado <> 'CANCELADO' AND p.total > (SELECT AVG(total) FROM pedido WHERE estado <> 'CANCELADO')
ORDER BY p.total DESC;

-- Consulta 12. Tallas que se han quedado por debajo de su stock mínimo
SELECT m.nombre AS modelo, s.talla, s.cantidad, s.stock_minimo
FROM stock s
JOIN variante v ON v.id_variante = s.id_variante
JOIN modelo m ON m.id_modelo = v.id_modelo
WHERE s.cantidad < s.stock_minimo
ORDER BY s.cantidad, m.nombre, s.talla;

-- PARTE 5. Indicadores
-- Consulta 13. Los números del panel, todo en una fila
-- Para el importe de ventas solo cuento los confirmados, los borradores todavía no son ventas
SELECT (SELECT COUNT(*) FROM pedido) AS total_pedidos, (SELECT COALESCE(SUM(l.cantidad), 0)
FROM linea_pedido l
JOIN pedido p ON p.id_pedido = l.id_pedido
WHERE p.estado <> 'CANCELADO') AS pares_solicitados, (SELECT COALESCE(SUM(total), 0)
FROM pedido
WHERE estado = 'CONFIRMADO') AS importe_ventas;

-- Consulta 14. Cuántos pedidos hay en cada estado y su importe
SELECT estado, COUNT(*) AS num_pedidos, SUM(total) AS importe
FROM pedido
GROUP BY estado
ORDER BY estado;

-- Consulta 15. Tallas con menos de 10 pares
-- El 10 lo he puesto yo a mano; si se quiere otro límite hay que cambiarlo aquí
SELECT m.nombre AS modelo, s.talla, s.cantidad
FROM stock s
JOIN variante v ON v.id_variante = s.id_variante
JOIN modelo m ON m.id_modelo = v.id_modelo
WHERE s.cantidad < 10
ORDER BY s.cantidad, m.nombre, s.talla;

-- PARTE 6. Transacciones
-- Ejemplo A. Con COMMIT los cambios se quedan guardados
-- (solo una vez, si no se mete la línea repetida)
BEGIN;

INSERT INTO linea_pedido (id_pedido, id_variante, talla, cantidad, precio_unitario)
VALUES ((SELECT id_pedido FROM pedido WHERE ref_odoo = 'PED-0003'), 5, 43, 1, 74.99);

COMMIT;

-- Compruebo que la línea está y que el total se ha actualizado solo
SELECT p.ref_odoo, SUM(l.cantidad) AS pares, p.total
FROM pedido p JOIN linea_pedido l ON l.id_pedido = p.id_pedido
WHERE p.ref_odoo = 'PED-0003'
GROUP BY p.ref_odoo, p.total;

-- Ejemplo B. Con ROLLBACK se deshace todo
BEGIN;

UPDATE pedido
SET estado = 'CANCELADO', fecha_cancelacion = now()
WHERE ref_odoo = 'CUS-0001';

-- Dentro de la transacción sale como cancelado...
SELECT ref_odoo, estado FROM pedido WHERE ref_odoo = 'CUS-0001';

ROLLBACK;

-- ...pero después del ROLLBACK vuelve a estar confirmado
SELECT ref_odoo, estado FROM pedido WHERE ref_odoo = 'CUS-0001';

-- Ejemplo C. Si algo falla dentro de la transacción no se guarda nada
-- La línea con cantidad negativa da error, así que el UPDATE de antes tampoco se queda
BEGIN;

UPDATE pedido SET observaciones = 'Revisado' WHERE ref_odoo = 'PED-0006';

INSERT INTO linea_pedido (id_pedido, id_variante, talla, cantidad, precio_unitario)
VALUES ((SELECT id_pedido FROM pedido WHERE ref_odoo = 'PED-0006'), 18, 44, -5, 84.99);

ROLLBACK;

-- Las observaciones tienen que seguir como estaban
SELECT ref_odoo, observaciones FROM pedido WHERE ref_odoo = 'PED-0006';
