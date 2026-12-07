"""Dos empresas con al menos una fila en cada tabla de `abasto` con `empresa_id` (Tarea 6 de B1, adaptada al prototipo).

Parte de `sembrar_dos_empresas` (usuarios, sucursales, membresías, plan, invitación, solicitud y accesos de soporte) y suma,
como `postgres` (salta la RLS; los disparadores corren igual), una fila por empresa en cada tabla del prototipo, y una
por sucursal en las tablas con columna de sucursal. A tiene dos sucursales (A1 y A2) y B una (B1). Todos los datos son sintéticos.

`FABRICAS` tiene una entrada por tabla con `empresa_id`: una tabla nueva sin fábrica hace fallar
`test_cada_tabla_con_empresa_tiene_fabrica`, y una fábrica que no deja filas de las dos empresas hace fallar
`test_el_conjunto_tiene_filas_de_las_dos_empresas`.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb
from utiles_bd import UrlsBase
from utiles_contexto import SemillaAB, sembrar_dos_empresas

from infra.seeds.sinteticos import correo_sintetico


@dataclass(frozen=True)
class EmpresaDelConjunto:
    """Los ids de una empresa del conjunto: su Administrador y sus sucursales, en orden."""

    id: UUID
    administrador: UUID
    sucursales: tuple[UUID, ...]


@dataclass(frozen=True)
class DosEmpresas:
    """La siembra base (`SemillaAB`) y las dos empresas tal como las ven las fábricas."""

    semilla: SemillaAB
    a: EmpresaDelConjunto
    b: EmpresaDelConjunto


Con = psycopg.Connection[Any]
Fabrica = Callable[[Con, EmpresaDelConjunto, int], None]


def _uno(con: Con, consulta: str, *parametros: object) -> Any:
    fila = con.execute(consulta, parametros).fetchone()
    assert fila is not None, consulta
    return fila[0]


def _ya_sembrada(_con: Con, _e: EmpresaDelConjunto, _n: int) -> None:
    """Las tablas que ya llena `sembrar_dos_empresas`."""


def _auditoria(con: Con, e: EmpresaDelConjunto, _n: int) -> None:
    con.execute(
        "INSERT INTO abasto.auditoria (empresa_id, actor_usuario_id, actor_tipo, accion, entidad, canal) "
        "VALUES (%s, %s, 'usuario', 'empresa.cambio', 'empresa', 'web')",
        (e.id, e.administrador),
    )


def _notificacion(con: Con, e: EmpresaDelConjunto, _n: int) -> None:
    con.execute(
        "INSERT INTO abasto.notificacion (empresa_id, usuario_id, evento, texto, requiere_correo) "
        "VALUES (%s, %s, 'oc.aprobada', 'Aviso de prueba', false)",
        (e.id, e.administrador),
    )


def _envio_correo(con: Con, e: EmpresaDelConjunto, n: int) -> None:
    con.execute(
        "INSERT INTO abasto.envio_correo (empresa_id, plantilla, destinatario, estado) VALUES (%s, 'invitacion', %s, 'en_cola')",
        (e.id, correo_sintetico(200 + n)),
    )


def _clave_idempotencia(con: Con, e: EmpresaDelConjunto, n: int) -> None:
    con.execute(
        "INSERT INTO abasto.clave_idempotencia (empresa_id, usuario_id, clave, metodo, ruta, hash_cuerpo, estado) "
        "VALUES (%s, %s, %s, 'POST', '/api/v1/productos', 'h', 'completada')",
        (e.id, e.administrador, f"clave-{n}"),
    )


def _alerta_plataforma(con: Con, e: EmpresaDelConjunto, _n: int) -> None:
    con.execute(
        "INSERT INTO abasto.alerta_plataforma (empresa_id, tipo, detalle) VALUES (%s, 'sin_carga', %s)", (e.id, Jsonb({}))
    )


def _integracion_plan_pago(con: Con, e: EmpresaDelConjunto, _n: int) -> None:
    con.execute("INSERT INTO abasto.integracion_plan_pago (empresa_id) VALUES (%s) ON CONFLICT DO NOTHING", (e.id,))


def _resumen_empresa(con: Con, e: EmpresaDelConjunto, _n: int) -> None:
    con.execute(
        "INSERT INTO abasto.resumen_empresa (empresa_id, plan_codigo, estado, limite_productos, limite_sucursales, "
        "limite_usuarios) VALUES (%s, 'prueba', 'activa', 100, 3, 5) ON CONFLICT DO NOTHING",
        (e.id,),
    )


def _onboarding(con: Con, e: EmpresaDelConjunto, _n: int) -> None:
    con.execute("INSERT INTO abasto.onboarding (empresa_id) VALUES (%s) ON CONFLICT DO NOTHING", (e.id,))


def _catalogo(con: Con, e: EmpresaDelConjunto, n: int) -> None:
    """Proveedor, producto y su relación: la base de las demás tablas de compras."""
    proveedor = _uno(
        con,
        "INSERT INTO abasto.proveedor (empresa_id, codigo, nombre, plazo_declarado_dias_corridos) "
        "VALUES (%s, %s, %s, 5) RETURNING id",
        e.id,
        f"PRV{n}",
        f"Proveedor {n:04d}",
    )
    producto = _uno(
        con,
        "INSERT INTO abasto.producto (empresa_id, codigo, descripcion, costo_unitario_clp) "
        "VALUES (%s, %s, 'Producto de prueba', 1000) RETURNING id",
        e.id,
        f"P{n:04d}",
    )
    con.execute(
        "INSERT INTO abasto.producto_proveedor (empresa_id, producto_id, proveedor_id, es_principal) VALUES (%s, %s, %s, true)",
        (e.id, producto, proveedor),
    )


def _producto(con: Con, e: EmpresaDelConjunto) -> UUID:
    return _uno(con, "SELECT id FROM abasto.producto WHERE empresa_id = %s ORDER BY codigo LIMIT 1", e.id)  # type: ignore[no-any-return]


def _proveedor(con: Con, e: EmpresaDelConjunto) -> UUID:
    return _uno(con, "SELECT id FROM abasto.proveedor WHERE empresa_id = %s ORDER BY codigo LIMIT 1", e.id)  # type: ignore[no-any-return]


def _movimientos(con: Con, e: EmpresaDelConjunto, _n: int) -> None:
    """Ventas y fotos de stock: una fila por sucursal."""
    producto = _producto(con, e)
    for sucursal in e.sucursales:
        con.execute(
            "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad) "
            "VALUES (%s, %s, %s, current_date, 2)",
            (e.id, sucursal, producto),
        )
        con.execute(
            "INSERT INTO abasto.foto_stock (empresa_id, sucursal_id, producto_id, fecha_datos, stock_fisico) "
            "VALUES (%s, %s, %s, current_date, 7)",
            (e.id, sucursal, producto),
        )


def _motor(con: Con, e: EmpresaDelConjunto, _n: int) -> None:
    """Corrida, sugerencias (una por sucursal), su ajuste y, si hay dos sucursales, un traslado."""
    producto = _producto(con, e)
    corrida = _uno(
        con,
        "INSERT INTO abasto.corrida_motor (empresa_id, fecha_corte, dias_ventana, nivel_servicio, dias_recientes, "
        "dias_cobertura) "
        "VALUES (%s, current_date, 90, 0.95, 28, 14) RETURNING id",
        e.id,
    )
    for sucursal in e.sucursales:
        resultado = _uno(
            con,
            "INSERT INTO abasto.resultado_motor (empresa_id, corrida_id, producto_id, sucursal_id, dd, sigma, transito, "
            "posicion_inventario, stock_seguridad, punto_pedido, nivel_objetivo, q_bruta, sugerido, moq, multiplo, "
            "es_riesgo_quiebre, exceso, motivo, explicacion) "
            "VALUES (%s, %s, %s, %s, 1, 1, 0, 0, 1, 1, 1, 1, 1, 1, 1, false, 0, 'reponer', ARRAY['prueba']) RETURNING id",
            e.id,
            corrida,
            producto,
            sucursal,
        )
        con.execute(
            "INSERT INTO abasto.ajuste_manual (empresa_id, resultado_motor_id, cantidad, motivo) VALUES (%s, %s, 2, 'Ajuste')",
            (e.id, resultado),
        )
    sucursales = e.sucursales if len(e.sucursales) > 1 else ()
    for origen, destino in zip(sucursales, sucursales[1:] + sucursales[:1], strict=True):
        con.execute(
            "INSERT INTO abasto.resultado_traslado (empresa_id, corrida_id, producto_id, sucursal_origen_id, "
            "sucursal_destino_id, tipo, cantidad, motivo) VALUES (%s, %s, %s, %s, %s, 'entre_sucursales', 1, 'exceso')",
            (e.id, corrida, producto, origen, destino),
        )
    if not sucursales:
        # B tiene una sola sucursal: el traslado nace de una segunda sucursal propia, solo para que la tabla tenga una fila de B.
        segunda = _uno(
            con,
            "INSERT INTO abasto.sucursal (empresa_id, codigo, nombre) VALUES (%s, 'B9', 'Bodega de traslado') RETURNING id",
            e.id,
        )
        con.execute(
            "INSERT INTO abasto.resultado_traslado (empresa_id, corrida_id, producto_id, sucursal_origen_id, "
            "sucursal_destino_id, tipo, cantidad, motivo) VALUES (%s, %s, %s, %s, %s, 'entre_sucursales', 1, 'exceso')",
            (e.id, corrida, producto, segunda, e.sucursales[0]),
        )


def _compras(con: Con, e: EmpresaDelConjunto, n: int) -> None:
    """Una OC enviada por sucursal, con su línea, su recepción, la línea de la recepción y su pregunta de recepción."""
    producto, proveedor = _producto(con, e), _proveedor(con, e)
    for i, sucursal in enumerate(e.sucursales, start=1):
        oc = _uno(
            con,
            "INSERT INTO abasto.orden_compra (empresa_id, numero, proveedor_id, sucursal_destino_id, estado, medio_envio, "
            "fecha_envio, enviada_en) VALUES (%s, %s, %s, %s, 'enviada', 'pdf', current_date, now()) RETURNING id",
            e.id,
            n * 100 + i,
            proveedor,
            sucursal,
        )
        linea = _uno(
            con,
            "INSERT INTO abasto.orden_compra_linea (empresa_id, orden_compra_id, producto_id, cantidad, costo_unitario_clp) "
            "VALUES (%s, %s, %s, 10, 1000) RETURNING id",
            e.id,
            oc,
            producto,
        )
        recepcion = _uno(
            con,
            "INSERT INTO abasto.recepcion (empresa_id, orden_compra_id, sucursal_id, fecha_recepcion, origen) "
            "VALUES (%s, %s, %s, current_date, 'marcada') RETURNING id",
            e.id,
            oc,
            sucursal,
        )
        con.execute(
            "INSERT INTO abasto.recepcion_linea (empresa_id, recepcion_id, orden_compra_linea_id, producto_id, cantidad) "
            "VALUES (%s, %s, %s, %s, 4)",
            (e.id, recepcion, linea, producto),
        )
        con.execute(
            "INSERT INTO abasto.orden_compra_pregunta_recepcion (empresa_id, orden_compra_id, sucursal_id, primera_pregunta_dia, "
            "ultimo_aviso_dia, avisos_enviados) VALUES (%s, %s, %s, current_date, current_date, 1)",
            (e.id, oc, sucursal),
        )


def _pedidos(con: Con, e: EmpresaDelConjunto, _n: int) -> None:
    """Por sucursal, una compra calzada en la línea de su OC y un pedido de sucursal fuera del catálogo (bloque 4)."""
    producto = _producto(con, e)
    for sucursal in e.sucursales:
        linea = _uno(
            con,
            "SELECT l.id FROM abasto.orden_compra_linea l JOIN abasto.orden_compra o ON o.id = l.orden_compra_id "
            "WHERE o.empresa_id = %s AND o.sucursal_destino_id = %s ORDER BY o.numero DESC LIMIT 1",
            e.id,
            sucursal,
        )
        con.execute(
            "INSERT INTO abasto.compra_calzada (empresa_id, sucursal_id, producto_id, cantidad, referencia_cliente, "
            "necesita_para, estado, orden_compra_linea_id) VALUES (%s, %s, %s, 2, 'COT-1', current_date + 7, 'en_orden', %s)",
            (e.id, sucursal, producto, linea),
        )
        con.execute(
            "INSERT INTO abasto.solicitud_sucursal (empresa_id, sucursal_id, texto_producto, cantidad, motivo) "
            "VALUES (%s, %s, 'Guante de nitrilo talla M', 5, 'Lo piden los clientes del barrio')",
            (e.id, sucursal),
        )


def _traslados(con: Con, e: EmpresaDelConjunto, n: int) -> None:
    """Un traslado enviado de la primera sucursal a otra de la empresa, con su línea y una recepción parcial."""
    producto = _producto(con, e)
    origen = e.sucursales[0]
    otra = con.execute(
        "SELECT id FROM abasto.sucursal WHERE empresa_id = %s AND id <> %s ORDER BY codigo LIMIT 1", (e.id, origen)
    ).fetchone()
    destino = (
        otra[0]
        if otra is not None
        else _uno(
            con,
            "INSERT INTO abasto.sucursal (empresa_id, codigo, nombre) VALUES (%s, 'B8', 'Destino de traslado') RETURNING id",
            e.id,
        )
    )
    traslado = _uno(
        con,
        "INSERT INTO abasto.traslado (empresa_id, numero, sucursal_origen_id, sucursal_destino_id, estado, tipo, fecha_envio) "
        "VALUES (%s, %s, %s, %s, 'borrador', 'entre_sucursales', current_date) RETURNING id",
        e.id,
        n * 100 + 1,
        origen,
        destino,
    )
    for estado in ("aprobado", "enviado", "recibido_parcial"):
        con.execute("UPDATE abasto.traslado SET estado = %s WHERE id = %s", (estado, traslado))
    linea = _uno(
        con,
        "INSERT INTO abasto.traslado_linea (empresa_id, traslado_id, producto_id, cantidad_sugerida, cantidad_enviada, "
        "cantidad_recibida, costo_unitario_clp) VALUES (%s, %s, %s, 5, 5, 2, 1000) RETURNING id",
        e.id,
        traslado,
        producto,
    )
    con.execute(
        "INSERT INTO abasto.traslado_recepcion (empresa_id, traslado_id, traslado_linea_id, producto_id, fecha_recepcion, "
        "cantidad) VALUES (%s, %s, %s, %s, current_date, 2)",
        (e.id, traslado, linea, producto),
    )


def _conversaciones(con: Con, e: EmpresaDelConjunto, _n: int) -> None:
    """Una conversación de Abasto del Administrador, con un mensaje y un consumo de IA."""
    conversacion = _uno(
        con,
        "INSERT INTO abasto.conversacion (empresa_id, usuario_id, tipo, instrucciones_version, herramientas_version) "
        "VALUES (%s, %s, 'asesor', 'v1', 'v1') RETURNING id",
        e.id,
        e.administrador,
    )
    con.execute(
        "INSERT INTO abasto.mensaje (empresa_id, conversacion_id, rol, contenido) VALUES (%s, %s, 'usuario', 'Hola')",
        (e.id, conversacion),
    )
    con.execute(
        "INSERT INTO abasto.consumo_ia (empresa_id, usuario_id, conversacion_id, funcion, modelo, tokens_entrada, "
        "tokens_salida, costo_usd_estimado) VALUES (%s, %s, %s, 'asesor', 'modelo-prueba', 10, 5, 0.001)",
        (e.id, e.administrador, conversacion),
    )
    con.execute(
        "INSERT INTO abasto.reserva_ia (empresa_id, monto_usd, vence_en) VALUES (%s, 0.1, now() + interval '1 day')", (e.id,)
    )


def _canales(con: Con, e: EmpresaDelConjunto, n: int) -> None:
    """El WhatsApp verificado del Administrador y un aviso de aprobación pendiente de una de sus OC."""
    destino = f"canal-{n}-{e.id.hex[:8]}"
    con.execute(
        "INSERT INTO abasto.canal_persona (empresa_id, usuario_id, canal, destino, destino_hash, verificado_en) "
        "VALUES (%s, %s, 'whatsapp', %s, %s, now())",
        (e.id, e.administrador, f"+5691234567{n}", destino),
    )
    oc = _uno(con, "SELECT id FROM abasto.orden_compra WHERE empresa_id = %s ORDER BY numero LIMIT 1", e.id)
    con.execute(
        "INSERT INTO abasto.aviso_canal (empresa_id, usuario_id, orden_compra_id, canal, destino_hash, referencia_hash, "
        "vence_en) VALUES (%s, %s, %s, 'whatsapp', %s, %s, now() + interval '1 day')",
        (e.id, e.administrador, oc, destino, f"ref-{destino}"),
    )


def _companero(con: Con, e: EmpresaDelConjunto, n: int) -> None:
    """Abasto como compañero: el canal preferido del Administrador, una pregunta por una de sus OC y su mensaje de la mañana."""
    con.execute(
        "INSERT INTO abasto.canal_preferido (empresa_id, usuario_id, canal) VALUES (%s, %s, 'correo')", (e.id, e.administrador)
    )
    oc = _uno(con, "SELECT id FROM abasto.orden_compra WHERE empresa_id = %s ORDER BY numero LIMIT 1", e.id)
    con.execute(
        "INSERT INTO abasto.pregunta_compra (empresa_id, orden_compra_id, usuario_id, dia, monto_clp, productos, canal, "
        "referencia_hash, vence_en) VALUES (%s, %s, %s, current_date, 10000, 1, 'correo', %s, now() + interval '1 day')",
        (e.id, oc, e.administrador, f"ahora-no-{n}-{e.id.hex[:8]}"),
    )
    con.execute(
        "INSERT INTO abasto.matutino_persona (empresa_id, usuario_id, dia, canal) VALUES (%s, %s, current_date, 'correo')",
        (e.id, e.administrador),
    )


def _cargas_previas(con: Con, e: EmpresaDelConjunto, n: int) -> None:
    """Cargas en dos pasos a medio subir, con una parte cada una, y un mapeo recordado por cada una."""
    for i in range(n):
        carga = _uno(
            con,
            "INSERT INTO abasto.carga_previa (empresa_id, tipo, nombre_archivo, tamano_bytes, partes_esperadas) "
            "VALUES (%s, 'productos', %s, 3, 1) RETURNING id",
            e.id,
            f"productos_{i}.csv",
        )
        con.execute(
            "INSERT INTO abasto.carga_parte (empresa_id, carga_previa_id, numero, contenido) VALUES (%s, %s, 0, 'a;b')",
            (e.id, carga),
        )
        con.execute(
            "INSERT INTO abasto.mapeo_columna (empresa_id, tipo, encabezado, campo) "
            "VALUES (%s, 'productos', %s, 'codigo_producto')",
            (e.id, f"columna{i}"),
        )


def _conectores(con: Con, e: EmpresaDelConjunto, n: int) -> None:
    """Un conector de archivo (sin credenciales reales: unos bytes cualquiera) con una ejecución en su bitácora."""
    conector = _uno(
        con,
        "INSERT INTO abasto.conector (empresa_id, tipo, nombre, credenciales_cifradas) VALUES (%s, 'archivo', %s, 'x') "
        "RETURNING id",
        e.id,
        f"Archivo {n}",
    )
    con.execute(
        "INSERT INTO abasto.conector_ejecucion (empresa_id, conector_id, disparo, resultado, clave_idempotencia) "
        "VALUES (%s, %s, 'manual', 'exitosa', %s)",
        (e.id, conector, f"clave-{n}"),
    )


# El orden importa: las fábricas de compras, motor y conversaciones leen lo que dejó `_catalogo`.
def _entradas_motor(con: Con, e: EmpresaDelConjunto, n: int) -> None:
    """Comprometido por sucursal, una equivalencia (con un segundo producto), una política y una versión de la configuración
    (la 1 si la empresa no nació por la API)."""
    producto = _producto(con, e)
    for sucursal in e.sucursales:
        con.execute(
            "INSERT INTO abasto.comprometido (empresa_id, sucursal_id, producto_id, fecha_datos, cantidad) "
            "VALUES (%s, %s, %s, current_date, 1)",
            (e.id, sucursal, producto),
        )
    nuevo = _uno(
        con,
        "INSERT INTO abasto.producto (empresa_id, codigo, descripcion) VALUES (%s, %s, 'Sucesor') RETURNING id",
        e.id,
        f"ZZ-NUEVO-{n}",
    )
    con.execute(
        "INSERT INTO abasto.producto_equivalencia (empresa_id, producto_antiguo_id, producto_nuevo_id, factor) "
        "VALUES (%s, %s, %s, 1)",
        (e.id, producto, nuevo),
    )
    for sucursal in e.sucursales:
        con.execute(
            "INSERT INTO abasto.politica_asignada (empresa_id, alcance, producto_id, sucursal_id, csl_objetivo, motivo) "
            "VALUES (%s, 'producto', %s, %s, 0.97, 'prueba')",
            (e.id, producto, sucursal),
        )
    con.execute(
        "INSERT INTO abasto.configuracion_motor (empresa_id, version, parametros, motivo) "
        "SELECT %s, coalesce(max(version), 0) + 1, '{}'::jsonb, 'prueba' FROM abasto.configuracion_motor WHERE empresa_id = %s",
        (e.id, e.id),
    )


def _reunion(con: Con, e: EmpresaDelConjunto, n: int) -> None:
    """Una reunión de puesta en marcha agendada, en una hora distinta por empresa (la exclusión ve todas las empresas)."""
    solicitud = con.execute("SELECT id FROM abasto.solicitud_plan_pago WHERE empresa_id = %s LIMIT 1", (e.id,)).fetchone()
    if solicitud is None:
        solicitud = con.execute(
            "INSERT INTO abasto.solicitud_plan_pago (empresa_id, estado, origen, contacto_nombre, contacto_correo) "
            "VALUES (%s, 'solicitada', 'desde_abasto', 'Contacto', 'contacto@abasto.test') RETURNING id",
            (e.id,),
        ).fetchone()
    assert solicitud is not None
    con.execute(
        "INSERT INTO abasto.reunion (empresa_id, solicitud_plan_pago_id, inicia_en, termina_en, bloqueo, persona_nombre, "
        "persona_correo) SELECT %s, %s, i, i + interval '45 minutes', tstzrange(i, i + interval '1 hour'), 'Persona', "
        "'persona@abasto.test' FROM (SELECT date_trunc('hour', now()) + make_interval(days => 3 + %s) AS i) x",
        (e.id, solicitud[0], n),
    )


def _cobro(con: Con, e: EmpresaDelConjunto, n: int) -> None:
    """Un cobro mensual pendiente sintético sobre el plan vigente (spec 2026-11-27-cobro), en un mes distinto por empresa."""
    con.execute(
        "INSERT INTO abasto.cobro (empresa_id, plan_asignado_id, periodo, plan_codigo, monto_lista_clp, monto_clp, vence_el) "
        "SELECT %s, pa.id, make_date(2026, 1 + %s %% 12, 1), 'pago', 50000, 50000, make_date(2026, 1 + %s %% 12, 11) "
        "FROM abasto.plan_asignado pa WHERE pa.empresa_id = %s AND pa.hasta IS NULL",
        (e.id, n, n, e.id),
    )


def _suscripcion_push(con: Con, e: EmpresaDelConjunto, n: int) -> None:
    """La suscripción push sintética del Administrador (proto/pwa): un endpoint distinto por empresa."""
    con.execute(
        "INSERT INTO abasto.suscripcion_push (empresa_id, usuario_id, endpoint, clave_p256dh, clave_auth) "
        "VALUES (%s, %s, %s, %s, %s)",
        (e.id, e.administrador, f"https://push.invalid/local/empresa-{n}", "B" + "A" * 86, "A" * 22),
    )


_ORDEN: tuple[Fabrica, ...] = (
    _catalogo,
    _movimientos,
    _motor,
    _entradas_motor,
    _compras,
    _pedidos,
    _traslados,
    _cargas_previas,
    _conectores,
    _reunion,
    _suscripcion_push,
    _cobro,
    _conversaciones,
    _canales,
    _companero,
    _auditoria,
    _notificacion,
    _envio_correo,
    _clave_idempotencia,
    _alerta_plataforma,
    _integracion_plan_pago,
    _resumen_empresa,
    _onboarding,
)
FABRICAS: dict[str, Fabrica] = {
    **dict.fromkeys(
        ("empresa", "sucursal", "membresia", "membresia_sucursal", "invitacion", "plan_asignado", "solicitud_plan_pago"),
        _ya_sembrada,
    ),
    "acceso_soporte": _ya_sembrada,
    "auditoria": _auditoria,
    "notificacion": _notificacion,
    "envio_correo": _envio_correo,
    "clave_idempotencia": _clave_idempotencia,
    "alerta_plataforma": _alerta_plataforma,
    "integracion_plan_pago": _integracion_plan_pago,
    "resumen_empresa": _resumen_empresa,
    "onboarding": _onboarding,
    **dict.fromkeys(("proveedor", "producto", "producto_proveedor"), _catalogo),
    **dict.fromkeys(("venta", "foto_stock"), _movimientos),
    **dict.fromkeys(("corrida_motor", "resultado_motor", "ajuste_manual", "resultado_traslado"), _motor),
    **dict.fromkeys(("comprometido", "producto_equivalencia", "politica_asignada", "configuracion_motor"), _entradas_motor),
    **dict.fromkeys(
        ("orden_compra", "orden_compra_linea", "recepcion", "recepcion_linea", "orden_compra_pregunta_recepcion"), _compras
    ),
    **dict.fromkeys(("compra_calzada", "solicitud_sucursal"), _pedidos),
    **dict.fromkeys(("conversacion", "mensaje", "consumo_ia", "reserva_ia"), _conversaciones),
    **dict.fromkeys(("traslado", "traslado_linea", "traslado_recepcion"), _traslados),
    **dict.fromkeys(("carga_previa", "carga_parte", "mapeo_columna"), _cargas_previas),
    **dict.fromkeys(("conector", "conector_ejecucion"), _conectores),
    **dict.fromkeys(("canal_persona", "aviso_canal"), _canales),
    **dict.fromkeys(("canal_preferido", "pregunta_compra", "matutino_persona"), _companero),
    "reunion": _reunion,
    "suscripcion_push": _suscripcion_push,
    "cobro": _cobro,
}
"""Qué fábrica deja las filas de cada tabla con `empresa_id` (más `empresa`)."""


def construir_dos_empresas(urls: UrlsBase) -> DosEmpresas:
    """Siembra las dos empresas en la base de `urls` y confirma; devuelve sus ids."""
    s = sembrar_dos_empresas(urls)
    a = EmpresaDelConjunto(s.empresa_a, s.admin_a, (s.sucursal_a1, s.sucursal_a2))
    b = EmpresaDelConjunto(s.empresa_b, s.admin_b, (s.sucursal_b1,))
    with psycopg.connect(urls.admin) as con:
        for numero, empresa in ((1, a), (2, b)):
            for fabrica in _ORDEN:
                fabrica(con, empresa, numero)
        con.commit()
    return DosEmpresas(semilla=s, a=a, b=b)
