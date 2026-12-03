-- Datos iniciales para poder probar la aplicación
-- Se lanza después de creacion_tablas_daca.sql
-- Los tres roles que vamos a usar
INSERT INTO rol (nombre, descripcion) VALUES
('Administrador', 'Acceso completo, incluida la gestión de usuarios, roles y permisos'),
('Comercial', 'Gestiona clientes y pedidos: los crea, modifica, confirma y cancela'),
('Almacen', 'Consulta pedidos y existencias para preparar la producción y los envíos');

-- Permisos. Ojo con el orden, que en rol_permiso tiro directamente de los ids (del 1 al 12)
INSERT INTO permiso (codigo, descripcion) VALUES
('PEDIDO_VER', 'Consultar pedidos y sus líneas'),
('PEDIDO_CREAR', 'Crear pedidos y añadir líneas'),
('PEDIDO_EDITAR', 'Modificar pedidos en borrador'),
('PEDIDO_CONFIRMAR', 'Confirmar pedidos'),
('PEDIDO_CANCELAR', 'Cancelar pedidos'),
('STOCK_VER', 'Consultar existencias'),
('INDICADORES_VER', 'Ver el panel de indicadores'),
('EXPORTAR_CSV', 'Exportar consultas a CSV'),
('AUDITORIA_VER', 'Consultar la tabla log_eventos'),
('USUARIOS_GESTIONAR', 'Crear, modificar y desactivar usuarios'),
('USUARIOS_EXPORTAR', 'Exportar los usuarios a JSON'),
('STOCK_REPONER', 'Añadir pares a las existencias');

-- El administrador tiene todos
INSERT INTO rol_permiso (id_rol, id_permiso) VALUES
(1, 1), (1, 2), (1, 3), (1, 4), (1, 5), (1, 6),
(1, 7), (1, 8), (1, 9), (1, 10), (1, 11), (1, 12);

-- El comercial todo menos la auditoría, lo de usuarios y reponer stock
INSERT INTO rol_permiso (id_rol, id_permiso) VALUES
(2, 1), (2, 2), (2, 3), (2, 4), (2, 5), (2, 6), (2, 7), (2, 8);

-- Almacén solo ve pedidos y stock, y puede exportar a CSV
INSERT INTO rol_permiso (id_rol, id_permiso) VALUES
(3, 1), (3, 6), (3, 8);

-- Un usuario de prueba por cada rol. Las contraseñas se guardan cifradas con bcrypt
INSERT INTO usuario (username, password_hash, nombre_completo, id_rol) VALUES
('admin', crypt('admin1234', gen_salt('bf')), 'Administrador del sistema', 1),
('comercial', crypt('comercial1234', gen_salt('bf')), 'Usuario comercial de prueba', 2),
('almacen', crypt('almacen1234', gen_salt('bf')), 'Usuario de almacén de prueba', 3);

-- El catálogo: 40 modelos, 10 de cada categoría (correr, botas, fútbol y baloncesto)
INSERT INTO modelo (ref_odoo, nombre, categoria, descripcion, precio_base, imagen, destacado) VALUES
('SF-001', 'Cometa', 'correr', 'Ligera y con amortiguación equilibrada para entrenar a diario. El modelo base más pedido para clubes de atletismo.', 69.99, 'img/cometa.png', true),
('SF-002', 'Relámpago', 'correr', 'Placa de rigidez y espuma reactiva para competir en asfalto, de 10 km a maratón.', 119.99, 'img/relampago.png', true),
('SF-003', 'Impulso', 'correr', 'Nuestra zapatilla de running más asequible. Ideal para empezar a correr.', 49.99, 'img/impulso.png', false),
('SF-004', 'Lince', 'correr', 'Suela con tacos de 4 mm y puntera reforzada para correr por caminos y montaña.', 84.99, 'img/lince.png', false),
('SF-005', 'Ráfaga', 'correr', 'Malla transpirable y amortiguación extra para tiradas largas en verano.', 74.99, 'img/rafaga.png', false),
('SF-006', 'Guepardo', 'correr', 'Muy ligera y de perfil bajo, pensada para series y entrenamientos de velocidad.', 89.99, 'img/guepardo.png', false),
('SF-007', 'Bólido', 'correr', 'Cómoda y resistente, para rodajes suaves y uso diario.', 59.99, 'img/bolido.png', false),
('SF-008', 'Centella', 'correr', 'Clavos intercambiables para pista de atletismo.', 94.99, 'img/centella.png', false),
('SF-009', 'Destello', 'correr', 'Detalles reflectantes en toda la zapatilla para correr de noche con seguridad.', 79.99, 'img/destello.png', false),
('SF-010', 'Chispa', 'correr', 'Versión infantil de la Cometa, ligera y con cierre de velcro.', 39.99, 'img/chispa.png', false),
('SF-011', 'Coloso', 'botas', 'Bota de montaña impermeable con suela de alto agarre para rutas exigentes.', 99.99, 'img/coloso.png', true),
('SF-012', 'Granito', 'botas', 'Bota de caña media, resistente y versátil para el día a día y los días de frío.', 74.99, 'img/granito.png', true),
('SF-013', 'Titán', 'botas', 'Bota técnica de caña alta con protección de tobillo para alta montaña.', 119.99, 'img/titan.png', false),
('SF-014', 'Volcán', 'botas', 'Bota con forro térmico de borreguito para mantener los pies calientes en invierno.', 64.99, 'img/volcan.png', false),
('SF-015', 'Coyote', 'botas', 'Bota ligera de senderismo para excursiones de un día.', 79.99, 'img/coyote.png', false),
('SF-016', 'Tormenta', 'botas', 'Totalmente impermeable, con costuras selladas para lluvia y barro.', 89.99, 'img/tormenta.png', false),
('SF-017', 'Escorpión', 'botas', 'Bota de montaña con refuerzos laterales, pensada para terrenos secos y pedregosos.', 69.99, 'img/escorpion.png', false),
('SF-018', 'Acero', 'botas', 'Puntera reforzada y suela antideslizante para jornadas largas de trabajo.', 84.99, 'img/acero.png', false),
('SF-019', 'Glaciar', 'botas', 'Aislamiento térmico y suela especial para nieve, pensada para temperaturas bajo cero.', 109.99, 'img/glaciar.png', false),
('SF-020', 'Osezno', 'botas', 'Bota infantil de montaña, resistente y fácil de calzar.', 44.99, 'img/osezno.png', false),
('SF-021', 'Furia FG', 'futbol', 'Bota de tacos para césped natural con empeine fino para un mejor toque de balón.', 89.99, 'img/furia-fg.png', true),
('SF-022', 'Huracán AG', 'futbol', 'Tacos cortos para césped artificial. El modelo más pedido por los clubes de fútbol base.', 74.99, 'img/huracan-ag.png', true),
('SF-023', 'Remolino IC', 'futbol', 'Suela lisa de goma para fútbol sala y pista cubierta.', 59.99, 'img/remolino-ic.png', false),
('SF-024', 'Tornado TF', 'futbol', 'Suela multitaco para entrenar en tierra y césped artificial.', 54.99, 'img/tornado-tf.png', false),
('SF-025', 'Campeón Élite', 'futbol', 'Bota de gama alta ultraligera, con acabados dorados y suela multitaco de máximo agarre.', 119.99, 'img/campeon-elite.png', false),
('SF-026', 'Mago 10', 'futbol', 'Empeine texturizado para mejorar el control del balón y el pase.', 94.99, 'img/mago-10.png', false),
('SF-027', 'Rayo X', 'futbol', 'Ligera y de perfil bajo, pensada para jugadores rápidos.', 99.99, 'img/rayo-x.png', false),
('SF-028', 'Pantera GK', 'futbol', 'Diseñada para porteros, con suela de mayor agarre lateral.', 84.99, 'img/pantera-gk.png', false),
('SF-029', 'Capitán 82', 'futbol', 'Bota de diseño elegante en negro y dorado, cómoda desde el primer día.', 69.99, 'img/capitan-82.png', false),
('SF-030', 'Cachorro Jr', 'futbol', 'Bota infantil para escuelas de fútbol, con tacos para césped artificial.', 39.99, 'img/cachorro-jr.png', false),
('SF-031', 'Cóndor 1', 'baloncesto', 'Caña alta con sujeción de tobillo y buena amortiguación en los saltos.', 99.99, 'img/condor-1.png', true),
('SF-032', 'Jaguar Low', 'baloncesto', 'Caña baja, más ligera, para jugadores rápidos.', 84.99, 'img/jaguar-low.png', true),
('SF-033', 'Trueno Pro', 'baloncesto', 'Nuestro modelo de gama alta, con máxima amortiguación y estabilidad.', 119.99, 'img/trueno-pro.png', false),
('SF-034', 'Vértigo Street', 'baloncesto', 'Pensada para jugar en pistas exteriores, con suela más resistente.', 59.99, 'img/vertigo-street.png', false),
('SF-035', 'Ciclón Mid', 'baloncesto', 'Caña media, equilibrio entre sujeción y libertad de movimiento.', 79.99, 'img/ciclon-mid.png', false),
('SF-036', 'Saeta 3', 'baloncesto', 'Suela de gran agarre para cambios de dirección rápidos. Pensada para bases.', 94.99, 'img/saeta-3.png', false),
('SF-037', 'Gigante XL', 'baloncesto', 'Refuerzos laterales y amortiguación extra para pívots.', 109.99, 'img/gigante-xl.png', false),
('SF-038', 'Leyenda 92', 'baloncesto', 'Inspirada en el baloncesto de los años 90, con una estética atrevida en negro y morado.', 74.99, 'img/leyenda-92.png', false),
('SF-039', 'Amazona W', 'baloncesto', 'Horma diseñada para el pie femenino, ligera y estable.', 89.99, 'img/amazona-w.png', false),
('SF-040', 'Canguro Jr', 'baloncesto', 'Zapatilla infantil de baloncesto, ligera y con cierre de velcro.', 44.99, 'img/canguro-jr.png', false);

-- De momento una sola variante (color) por modelo, así el id de la variante coincide con el del modelo
INSERT INTO variante (sku, color, id_modelo) VALUES
('SF-001-01', 'negro y blanco', 1),
('SF-002-01', 'negro y naranja', 2),
('SF-003-01', 'gris y blanco', 3),
('SF-004-01', 'negro y naranja', 4),
('SF-005-01', 'blanco y azul', 5),
('SF-006-01', 'negro y amarillo', 6),
('SF-007-01', 'negro y gris', 7),
('SF-008-01', 'rojo y blanco', 8),
('SF-009-01', 'negro y plata', 9),
('SF-010-01', 'negro y blanco', 10),
('SF-011-01', 'verde y marrón', 11),
('SF-012-01', 'gris y negro', 12),
('SF-013-01', 'marrón, negro y naranja', 13),
('SF-014-01', 'negro y rojo', 14),
('SF-015-01', 'arena y marrón', 15),
('SF-016-01', 'negro y azul', 16),
('SF-017-01', 'negro y amarillo', 17),
('SF-018-01', 'negro', 18),
('SF-019-01', 'blanco, gris y azul', 19),
('SF-020-01', 'rosa y negro', 20),
('SF-021-01', 'negro y azul', 21),
('SF-022-01', 'negro y verde', 22),
('SF-023-01', 'negro y azul', 23),
('SF-024-01', 'negro y naranja', 24),
('SF-025-01', 'negro y dorado', 25),
('SF-026-01', 'negro y morado', 26),
('SF-027-01', 'negro y azul', 27),
('SF-028-01', 'negro y verde', 28),
('SF-029-01', 'negro y dorado', 29),
('SF-030-01', 'negro y azul', 30),
('SF-031-01', 'negro y dorado', 31),
('SF-032-01', 'negro y verde', 32),
('SF-033-01', 'negro y dorado', 33),
('SF-034-01', 'negro, blanco y azul', 34),
('SF-035-01', 'negro y azul', 35),
('SF-036-01', 'negro y rojo', 36),
('SF-037-01', 'negro y gris', 37),
('SF-038-01', 'negro y morado', 38),
('SF-039-01', 'negro y rosa', 39),
('SF-040-01', 'negro, azul y amarillo', 40);

-- Stock por talla. Los infantiles van de la 30 a la 37 y en baloncesto se llega a la 47.
-- Las variantes 19, 25 y 33 las dejo con muy poco para poder probar lo del stock bajo
INSERT INTO stock (id_variante, talla, cantidad) VALUES
(1, 38, 30), (1, 39, 30), (1, 40, 30), (1, 41, 30), (1, 42, 30), (1, 43, 30), (1, 44, 30), (1, 45, 30), (1, 46, 30),
(2, 38, 20), (2, 39, 20), (2, 40, 20), (2, 41, 20), (2, 42, 20), (2, 43, 20), (2, 44, 20), (2, 45, 20), (2, 46, 20),
(3, 37, 20), (3, 38, 20), (3, 39, 20), (3, 40, 20), (3, 41, 20), (3, 42, 20), (3, 43, 20), (3, 44, 20), (3, 45, 20), (3, 46, 20),
(4, 38, 20), (4, 39, 20), (4, 40, 20), (4, 41, 20), (4, 42, 20), (4, 43, 20), (4, 44, 20), (4, 45, 20), (4, 46, 20),
(5, 38, 20), (5, 39, 20), (5, 40, 20), (5, 41, 20), (5, 42, 20), (5, 43, 20), (5, 44, 20), (5, 45, 20), (5, 46, 20),
(6, 38, 20), (6, 39, 20), (6, 40, 20), (6, 41, 20), (6, 42, 20), (6, 43, 20), (6, 44, 20), (6, 45, 20), (6, 46, 20),
(7, 37, 20), (7, 38, 20), (7, 39, 20), (7, 40, 20), (7, 41, 20), (7, 42, 20), (7, 43, 20), (7, 44, 20), (7, 45, 20), (7, 46, 20),
(8, 38, 20), (8, 39, 20), (8, 40, 20), (8, 41, 20), (8, 42, 20), (8, 43, 20), (8, 44, 20), (8, 45, 20), (8, 46, 20),
(9, 38, 20), (9, 39, 20), (9, 40, 20), (9, 41, 20), (9, 42, 20), (9, 43, 20), (9, 44, 20), (9, 45, 20), (9, 46, 20),
(10, 30, 20), (10, 31, 20), (10, 32, 20), (10, 33, 20), (10, 34, 20), (10, 35, 20), (10, 36, 20), (10, 37, 20),
(11, 38, 20), (11, 39, 20), (11, 40, 20), (11, 41, 20), (11, 42, 20), (11, 43, 20), (11, 44, 20), (11, 45, 20), (11, 46, 20),
(12, 37, 20), (12, 38, 20), (12, 39, 20), (12, 40, 20), (12, 41, 20), (12, 42, 20), (12, 43, 20), (12, 44, 20), (12, 45, 20),
(13, 38, 20), (13, 39, 20), (13, 40, 20), (13, 41, 20), (13, 42, 20), (13, 43, 20), (13, 44, 20), (13, 45, 20), (13, 46, 20),
(14, 37, 20), (14, 38, 20), (14, 39, 20), (14, 40, 20), (14, 41, 20), (14, 42, 20), (14, 43, 20), (14, 44, 20), (14, 45, 20),
(15, 38, 20), (15, 39, 20), (15, 40, 20), (15, 41, 20), (15, 42, 20), (15, 43, 20), (15, 44, 20), (15, 45, 20), (15, 46, 20),
(16, 38, 20), (16, 39, 20), (16, 40, 20), (16, 41, 20), (16, 42, 20), (16, 43, 20), (16, 44, 20), (16, 45, 20), (16, 46, 20),
(17, 37, 20), (17, 38, 20), (17, 39, 20), (17, 40, 20), (17, 41, 20), (17, 42, 20), (17, 43, 20), (17, 44, 20), (17, 45, 20),
(18, 38, 20), (18, 39, 20), (18, 40, 20), (18, 41, 20), (18, 42, 20), (18, 43, 20), (18, 44, 20), (18, 45, 20), (18, 46, 20),
(19, 38, 3), (19, 39, 3), (19, 40, 3), (19, 41, 3), (19, 42, 3), (19, 43, 3), (19, 44, 3), (19, 45, 3), (19, 46, 3),
(20, 30, 20), (20, 31, 20), (20, 32, 20), (20, 33, 20), (20, 34, 20), (20, 35, 20), (20, 36, 20), (20, 37, 20),
(21, 38, 20), (21, 39, 20), (21, 40, 20), (21, 41, 20), (21, 42, 20), (21, 43, 20), (21, 44, 20), (21, 45, 20), (21, 46, 20),
(22, 38, 20), (22, 39, 20), (22, 40, 20), (22, 41, 20), (22, 42, 20), (22, 43, 20), (22, 44, 20), (22, 45, 20), (22, 46, 20),
(23, 38, 20), (23, 39, 20), (23, 40, 20), (23, 41, 20), (23, 42, 20), (23, 43, 20), (23, 44, 20), (23, 45, 20), (23, 46, 20),
(24, 38, 20), (24, 39, 20), (24, 40, 20), (24, 41, 20), (24, 42, 20), (24, 43, 20), (24, 44, 20), (24, 45, 20), (24, 46, 20),
(25, 38, 3), (25, 39, 3), (25, 40, 3), (25, 41, 3), (25, 42, 3), (25, 43, 3), (25, 44, 3), (25, 45, 3), (25, 46, 3),
(26, 38, 20), (26, 39, 20), (26, 40, 20), (26, 41, 20), (26, 42, 20), (26, 43, 20), (26, 44, 20), (26, 45, 20), (26, 46, 20),
(27, 38, 20), (27, 39, 20), (27, 40, 20), (27, 41, 20), (27, 42, 20), (27, 43, 20), (27, 44, 20), (27, 45, 20), (27, 46, 20),
(28, 38, 20), (28, 39, 20), (28, 40, 20), (28, 41, 20), (28, 42, 20), (28, 43, 20), (28, 44, 20), (28, 45, 20), (28, 46, 20),
(29, 38, 20), (29, 39, 20), (29, 40, 20), (29, 41, 20), (29, 42, 20), (29, 43, 20), (29, 44, 20), (29, 45, 20), (29, 46, 20),
(30, 30, 20), (30, 31, 20), (30, 32, 20), (30, 33, 20), (30, 34, 20), (30, 35, 20), (30, 36, 20), (30, 37, 20),
(31, 39, 20), (31, 40, 20), (31, 41, 20), (31, 42, 20), (31, 43, 20), (31, 44, 20), (31, 45, 20), (31, 46, 20), (31, 47, 20),
(32, 39, 20), (32, 40, 20), (32, 41, 20), (32, 42, 20), (32, 43, 20), (32, 44, 20), (32, 45, 20), (32, 46, 20), (32, 47, 20),
(33, 39, 4), (33, 40, 4), (33, 41, 4), (33, 42, 4), (33, 43, 4), (33, 44, 4), (33, 45, 4), (33, 46, 4), (33, 47, 4),
(34, 38, 20), (34, 39, 20), (34, 40, 20), (34, 41, 20), (34, 42, 20), (34, 43, 20), (34, 44, 20), (34, 45, 20), (34, 46, 20),
(35, 39, 20), (35, 40, 20), (35, 41, 20), (35, 42, 20), (35, 43, 20), (35, 44, 20), (35, 45, 20), (35, 46, 20), (35, 47, 20),
(36, 39, 20), (36, 40, 20), (36, 41, 20), (36, 42, 20), (36, 43, 20), (36, 44, 20), (36, 45, 20), (36, 46, 20), (36, 47, 20),
(37, 39, 20), (37, 40, 20), (37, 41, 20), (37, 42, 20), (37, 43, 20), (37, 44, 20), (37, 45, 20), (37, 46, 20), (37, 47, 20),
(38, 38, 20), (38, 39, 20), (38, 40, 20), (38, 41, 20), (38, 42, 20), (38, 43, 20), (38, 44, 20), (38, 45, 20), (38, 46, 20),
(39, 37, 20), (39, 38, 20), (39, 39, 20), (39, 40, 20), (39, 41, 20), (39, 42, 20), (39, 43, 20), (39, 44, 20), (39, 45, 20),
(40, 30, 20), (40, 31, 20), (40, 32, 20), (40, 33, 20), (40, 34, 20), (40, 35, 20), (40, 36, 20), (40, 37, 20);

-- Clientes de ejemplo: cuatro clubes, una tienda y un particular (los datos son inventados)
INSERT INTO cliente (ref_odoo, nombre, tipo, cif, email, telefono, ciudad) VALUES
('CLI-001', 'Club Atletismo Halcones', 'CLUB', 'G00000001', 'halcones@ejemplo.com', '600000001', 'Madrid'),
('CLI-002', 'Escuela de Fútbol Villaverde', 'CLUB', 'G00000002', 'efvillaverde@ejemplo.com', '600000002', 'Madrid'),
('CLI-003', 'Club Baloncesto Alcor', 'CLUB', 'G00000003', 'cbalcor@ejemplo.com', '600000003', 'Getafe'),
('CLI-004', 'Club Montañero Cumbres', 'CLUB', 'G00000004', 'cumbres@ejemplo.com', '600000004', 'Segovia'),
('CLI-005', 'Deportes Meta S.L.', 'EMPRESA', 'B00000005', 'compras@deportesmeta.ejemplo.com', '600000005', 'Toledo'),
('CLI-006', 'Laura Gómez Ruiz', 'PARTICULAR', NULL, 'laura.gomez@ejemplo.com', '600000006', 'Madrid');

-- Pedidos Custom y estándar, con los tres estados para tener de todo.
-- Todos los ha metido el usuario comercial (id 2)
INSERT INTO pedido (ref_odoo, tipo, estado, fecha_pedido, fecha_entrega_prevista, fecha_confirmacion, fecha_cancelacion, id_cliente, id_usuario, observaciones) VALUES
('CUS-0001', 'CUSTOM', 'CONFIRMADO', '2026-10-01 10:00', '2026-10-29', '2026-10-02 09:30', NULL, 1, 2, 'Pedido Custom del caso de prueba: 40 pares para el club'),
('CUS-0002', 'CUSTOM', 'BORRADOR', '2026-10-15 12:00', '2026-11-20', NULL, NULL, 2, 2, 'Equipación de la escuela, pendiente de aprobar el boceto'),
('CUS-0003', 'CUSTOM', 'CANCELADO', '2026-09-10 17:00', '2026-10-15', '2026-09-11 10:00', '2026-09-20 11:00', 3, 2, 'Cancelado por el club'),
('CUS-0004', 'CUSTOM', 'CONFIRMADO', '2026-09-25 09:15', '2026-10-30', '2026-09-26 13:00', NULL, 4, 2, 'Botas para la sección de montaña'),
('PED-0001', 'ESTANDAR', 'CONFIRMADO', '2026-09-05 18:20', '2026-09-12', '2026-09-05 18:30', NULL, 6, 2, NULL),
('PED-0002', 'ESTANDAR', 'CONFIRMADO', '2026-09-18 11:00', '2026-09-30', '2026-09-18 12:00', NULL, 5, 2, 'Reposición de tienda'),
('PED-0003', 'ESTANDAR', 'BORRADOR', '2026-10-20 16:45', NULL, NULL, NULL, 1, 2, NULL),
('PED-0004', 'ESTANDAR', 'CANCELADO', '2026-10-03 20:10', NULL, '2026-10-04 09:00', '2026-10-06 10:00', 6, 2, 'El cliente cambió de talla'),
('PED-0005', 'ESTANDAR', 'CONFIRMADO', '2026-10-08 10:30', '2026-10-20', '2026-10-08 11:00', NULL, 2, 2, NULL),
('PED-0006', 'ESTANDAR', 'BORRADOR', '2026-10-22 13:00', '2026-11-10', NULL, NULL, 5, 2, 'Pendiente de confirmar cantidades');

-- Líneas de cada pedido. Las del pedido 1 (CUS-0001) suman los 40 pares del club
INSERT INTO linea_pedido (id_pedido, id_variante, talla, cantidad, precio_unitario, personalizacion, texto_bordado, logo_club) VALUES
(1, 1, 38, 2, 69.99, 'Colores del club: rojo y blanco', 'HALCONES', true),
(1, 1, 39, 4, 69.99, 'Colores del club: rojo y blanco', 'HALCONES', true),
(1, 1, 40, 6, 69.99, 'Colores del club: rojo y blanco', 'HALCONES', true),
(1, 1, 41, 8, 69.99, 'Colores del club: rojo y blanco', 'HALCONES', true),
(1, 1, 42, 7, 69.99, 'Colores del club: rojo y blanco', 'HALCONES', true),
(1, 1, 43, 6, 69.99, 'Colores del club: rojo y blanco', 'HALCONES', true),
(1, 1, 44, 4, 69.99, 'Colores del club: rojo y blanco', 'HALCONES', true),
(1, 1, 45, 2, 69.99, 'Colores del club: rojo y blanco', 'HALCONES', true),
(1, 1, 46, 1, 69.99, 'Colores del club: rojo y blanco', 'HALCONES', true),
(2, 30, 31, 3, 39.99, 'Colores de la escuela: azul y amarillo', 'EF VILLAVERDE', true),
(2, 30, 32, 5, 39.99, 'Colores de la escuela: azul y amarillo', 'EF VILLAVERDE', true),
(2, 30, 33, 6, 39.99, 'Colores de la escuela: azul y amarillo', 'EF VILLAVERDE', true),
(2, 30, 34, 4, 39.99, 'Colores de la escuela: azul y amarillo', 'EF VILLAVERDE', true),
(3, 31, 43, 2, 99.99, 'Colores del club: verde y blanco', 'ALCOR', true),
(3, 31, 44, 3, 99.99, 'Colores del club: verde y blanco', 'ALCOR', true),
(3, 31, 45, 3, 99.99, 'Colores del club: verde y blanco', 'ALCOR', true),
(3, 31, 46, 2, 99.99, 'Colores del club: verde y blanco', 'ALCOR', true),
(4, 11, 40, 3, 99.99, 'Logotipo de la sección de montaña', 'CUMBRES', true),
(4, 11, 42, 4, 99.99, 'Logotipo de la sección de montaña', 'CUMBRES', true),
(4, 11, 44, 3, 99.99, 'Logotipo de la sección de montaña', 'CUMBRES', true),
(5, 2, 41, 1, 119.99, NULL, NULL, false),
(6, 3, 40, 4, 49.99, NULL, NULL, false),
(6, 3, 42, 4, 49.99, NULL, NULL, false),
(6, 7, 41, 3, 59.99, NULL, NULL, false),
(6, 12, 43, 2, 74.99, NULL, NULL, false),
(7, 5, 42, 2, 74.99, NULL, NULL, false),
(8, 9, 39, 1, 79.99, NULL, NULL, false),
(9, 23, 39, 2, 59.99, NULL, NULL, false),
(9, 23, 40, 3, 59.99, NULL, NULL, false),
(9, 23, 41, 2, 59.99, NULL, NULL, false),
(10, 18, 42, 5, 84.99, NULL, NULL, false),
(10, 18, 43, 5, 84.99, NULL, NULL, false);

-- Y por último calculo el total de cada pedido sumando sus líneas
UPDATE pedido
SET total = (SELECT SUM(l.cantidad * l.precio_unitario)
            FROM linea_pedido l
            WHERE l.id_pedido = pedido.id_pedido);
