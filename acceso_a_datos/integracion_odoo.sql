-- Columnas para controlar la sincronización de los pedidos con Odoo
-- estado_odoo: si está pendiente de mandar, ya mandado o si ha fallado
-- odoo_id: el id que le da Odoo al pedido
-- error_odoo e intentos_odoo: para saber qué ha fallado y cuántas veces se ha reintentado
ALTER TABLE pedido
    ADD COLUMN estado_odoo VARCHAR(12) NOT NULL DEFAULT 'PENDIENTE'
        CHECK (estado_odoo IN ('PENDIENTE', 'SINCRONIZADO', 'ERROR')),
    ADD COLUMN odoo_id INTEGER,
    ADD COLUMN error_odoo VARCHAR(300),
    ADD COLUMN intentos_odoo INTEGER NOT NULL DEFAULT 0;

-- Los pedidos que ya estaban cargados los doy por sincronizados
UPDATE pedido SET estado_odoo = 'SINCRONIZADO';

-- Índice para encontrar rápido los pedidos que quedan por mandar
CREATE INDEX idx_pedido_estado_odoo ON pedido(estado, estado_odoo);
