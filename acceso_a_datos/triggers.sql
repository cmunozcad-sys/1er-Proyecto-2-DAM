-- 1. Importes
-- Cada vez que se mete, cambia o borra una línea, se recalcula el total del pedido.
-- Además solo deja tocar líneas si el pedido sigue en borrador.
CREATE OR REPLACE FUNCTION fn_recalcular_importe()
RETURNS TRIGGER AS $$
DECLARE
    v_id_pedido INTEGER;
    v_estado VARCHAR(12);
BEGIN
    -- En un DELETE no hay NEW, así que el pedido lo saco de OLD
    IF TG_OP = 'DELETE' THEN
        v_id_pedido := OLD.id_pedido;
    ELSE
        v_id_pedido := NEW.id_pedido;
    END IF;

    -- No dejo pasar una línea a otro pedido, si no habría que recalcular los dos
    IF TG_OP = 'UPDATE' AND NEW.id_pedido <> OLD.id_pedido THEN
        RAISE EXCEPTION 'No se puede mover una línea a otro pedido';
    END IF;

    -- Si el pedido ya no está en borrador no se puede tocar
    SELECT estado INTO v_estado FROM pedido WHERE id_pedido = v_id_pedido;
    IF v_estado <> 'BORRADOR' THEN
        RAISE EXCEPTION 'No se pueden modificar las líneas de un pedido %', v_estado;
    END IF;

    -- Vuelvo a sumar todas las líneas (el COALESCE es por si se han borrado todas)
    UPDATE pedido
    SET total = COALESCE((SELECT SUM(cantidad * precio_unitario)
                        FROM linea_pedido
                        WHERE id_pedido = v_id_pedido), 0)
    WHERE id_pedido = v_id_pedido;

    -- Es AFTER, así que da igual lo que devuelva
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_importe ON linea_pedido;
CREATE TRIGGER trg_importe
AFTER INSERT OR UPDATE OR DELETE ON linea_pedido
FOR EACH ROW
EXECUTE FUNCTION fn_recalcular_importe();

-- 2. Stock
-- Al confirmar un pedido se quita el stock y si se cancela un confirmado se devuelve.
-- Va en BEFORE para poder poner las fechas directamente en NEW.
CREATE OR REPLACE FUNCTION fn_gestionar_stock()
RETURNS TRIGGER AS $$
BEGIN
    -- Si el estado no cambia no hay nada que hacer
    IF NEW.estado = OLD.estado THEN
        RETURN NEW;
    END IF;

    -- Confirmar: BORRADOR -> CONFIRMADO
    IF OLD.estado = 'BORRADOR' AND NEW.estado = 'CONFIRMADO' THEN
        -- Un pedido vacío no se puede confirmar
        IF NOT EXISTS (SELECT 1 FROM linea_pedido WHERE id_pedido = NEW.id_pedido) THEN
            RAISE EXCEPTION 'No se puede confirmar el pedido % porque no tiene líneas', NEW.ref_odoo;
        END IF;

        -- Agrupo por variante y talla por si la misma talla sale en varias líneas,
        -- y miro si en alguna no llega el stock
        IF EXISTS (
            SELECT 1
            FROM (SELECT id_variante, talla, SUM(cantidad) AS pedidas
                FROM linea_pedido
                WHERE id_pedido = NEW.id_pedido
                GROUP BY id_variante, talla) l
            JOIN stock s ON s.id_variante = l.id_variante AND s.talla = l.talla
            WHERE s.cantidad < l.pedidas
        ) THEN
            RAISE EXCEPTION 'Stock insuficiente para confirmar el pedido %', NEW.ref_odoo;
        END IF;

        -- Hay de todo, así que lo descuento
        UPDATE stock s
        SET cantidad = s.cantidad - l.pedidas, ultima_actualizacion = now()
        FROM (SELECT id_variante, talla, SUM(cantidad) AS pedidas
            FROM linea_pedido
            WHERE id_pedido = NEW.id_pedido
            GROUP BY id_variante, talla) l
        WHERE s.id_variante = l.id_variante AND s.talla = l.talla;

        NEW.fecha_confirmacion := now();

    -- Cancelar: CONFIRMADO -> CANCELADO
    ELSIF OLD.estado = 'CONFIRMADO' AND NEW.estado = 'CANCELADO' THEN
        -- Devuelvo al stock lo que se había quitado al confirmar
        UPDATE stock s
        SET cantidad = s.cantidad + l.pedidas,
            ultima_actualizacion = now()
        FROM (SELECT id_variante, talla, SUM(cantidad) AS pedidas
            FROM linea_pedido
            WHERE id_pedido = NEW.id_pedido
            GROUP BY id_variante, talla) l
        WHERE s.id_variante = l.id_variante AND s.talla = l.talla;

        NEW.fecha_cancelacion := now();

    -- Cancelar: BORRADOR -> CANCELADO
    -- Aquí no se había tocado el stock, solo pongo la fecha
    ELSIF OLD.estado = 'BORRADOR' AND NEW.estado = 'CANCELADO' THEN
        NEW.fecha_cancelacion := now();

    -- Cualquier otro cambio (volver a borrador, reconfirmar un cancelado...) no se permite
    ELSE
        RAISE EXCEPTION 'Cambio de estado no permitido: de % a %', OLD.estado, NEW.estado;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_stock ON pedido;
CREATE TRIGGER trg_stock
BEFORE UPDATE OF estado ON pedido
FOR EACH ROW
EXECUTE FUNCTION fn_gestionar_stock();

-- 3. Auditoría
-- Guarda en log_eventos todo lo que pasa en pedido y linea_pedido, con quién lo ha hecho.
-- La misma función sirve para las dos tablas.
CREATE OR REPLACE FUNCTION fn_auditoria()
RETURNS TRIGGER AS $$
DECLARE
    v_id INTEGER;
    v_accion VARCHAR(50);
    v_resumen JSONB;
    v_usuario INTEGER;
BEGIN
    -- El usuario lo pasa la aplicación con set_config('app.id_usuario', ...).
    -- Si no lo ha puesto nadie se queda a NULL
    v_usuario := NULLIF(current_setting('app.id_usuario', true), '')::INTEGER;

    -- En las modificaciones guardo cómo estaba antes y cómo queda después
    IF TG_OP = 'INSERT' THEN
        v_accion := 'ALTA';
        v_resumen := to_jsonb(NEW);
    ELSIF TG_OP = 'UPDATE' THEN
        v_accion := 'MODIFICACION';
        v_resumen := jsonb_build_object('antes', to_jsonb(OLD), 'despues', to_jsonb(NEW));
    ELSE
        v_accion := 'BAJA';
        v_resumen := to_jsonb(OLD);
    END IF;

    -- El id se llama distinto en cada tabla, y en pedido además apunto los cambios de estado
    IF TG_TABLE_NAME = 'pedido' THEN
        IF TG_OP = 'DELETE' THEN
            v_id := OLD.id_pedido;
        ELSE
            v_id := NEW.id_pedido;
        END IF;
        IF TG_OP = 'UPDATE' AND NEW.estado <> OLD.estado THEN
            v_accion := 'CAMBIO ESTADO: ' || NEW.estado;
        END IF;
    ELSE
        IF TG_OP = 'DELETE' THEN
            v_id := OLD.id_linea;
        ELSE
            v_id := NEW.id_linea;
        END IF;
    END IF;

    INSERT INTO log_eventos (tabla, operacion, registro_id, accion, resumen, id_usuario)
    VALUES (TG_TABLE_NAME, TG_OP, v_id, v_accion, v_resumen, v_usuario);

    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- En pedido solo salta con los campos que importan, así no se llena el log
-- cada vez que el trigger de importes actualiza el total
DROP TRIGGER IF EXISTS trg_auditoria_ped ON pedido;
CREATE TRIGGER trg_auditoria_ped
AFTER INSERT OR DELETE
OR UPDATE OF estado, id_cliente, fecha_entrega_prevista, observaciones
ON pedido
FOR EACH ROW
EXECUTE FUNCTION fn_auditoria();

DROP TRIGGER IF EXISTS trg_auditoria_lin ON linea_pedido;
CREATE TRIGGER trg_auditoria_lin
AFTER INSERT OR UPDATE OR DELETE ON linea_pedido
FOR EACH ROW
EXECUTE FUNCTION fn_auditoria();
