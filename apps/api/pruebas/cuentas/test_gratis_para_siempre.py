"""Gratis para siempre y límites que no bloquean (T2 de confianza, decisión del fundador del 25-11-2026), por HTTP.

La empresa nueva parte en Gratis sin término; ninguna queda en solo lectura; `pasar-prueba-a-gratis` mueve a las de la prueba sin
quitarles sucursales ni usuarios; la quinta carga del mes espera sin perderse; el mensaje 101 no llama a la IA; lo ya cerrado
se ve 3 meses pero la base guarda todo; en Gratis Abasto no envía el pedido. Solo datos sintéticos.
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from cuentas.test_abastin import _falso
from cuentas.test_ciclo_orden import _calcular
from cuentas.test_ciclo_orden import _empresa as _empresa_con_ordenes
from cuentas.test_datos_empresa import _csvs
from cuentas.test_flujo_compra import _subir, _xlsx

from abasto_api.admin.comando import principal
from abasto_api.planes import primero_del_mes_siguiente

PRODUCTOS = ["SKU", "Glosa", "Costo", "Proveedor"]
STOCK = ["Producto", "Existencia", "Fecha"]
VENTAS = ["Producto", "Local", "Fecha", "Unidades"]
AYER = date.today() - timedelta(days=1)
DALE = {"confirmacion": "dale"}


def _empresa(cuentas: Any, correo: str, nombre: str, *, dias_desde_el_alta: int = 30) -> tuple[dict[str, str], UUID]:
    """Una empresa en Gratis con un proveedor, dada de alta hace `dias_desde_el_alta` días (fuera de la puesta en marcha)."""
    persona = cuentas.persona(correo)
    empresa = cuentas.empresa(persona, nombre)
    cab = cuentas.cabeceras(persona, empresa)
    cuentas.ejecutar(
        "UPDATE abasto.empresa SET creado_en = now() - make_interval(days => %(d)s) WHERE id = %(e)s",
        d=dias_desde_el_alta,
        e=empresa,
    )
    proveedores = _xlsx(["Código proveedor", "Razón social", "Lead time"], [["PV1", "Proveedor Uno", 5]])
    assert _subir(cuentas, cab, "proveedores", proveedores)["aceptada"]
    return cab, empresa


def _previa(cuentas: Any, cab: dict[str, str], tipo: str, contenido: bytes) -> str:
    """Sube el archivo por partes y lo deja revisado (`lista`)."""
    r = cuentas.cliente.post(
        "/api/v1/cargas/previas",
        json={"tipo": tipo, "nombre_archivo": f"{tipo}.xlsx", "tamano_bytes": len(contenido)},
        headers=cab,
    )
    assert r.status_code == 201, r.text
    creada = r.json()
    assert creada["partes"] == 1
    assert (
        cuentas.cliente.post(f"/api/v1/cargas/previas/{creada['id']}/partes/0", content=contenido, headers=cab).status_code == 200
    )
    r = cuentas.cliente.post(f"/api/v1/cargas/previas/{creada['id']}/analizar", json={}, headers=cab)
    assert r.status_code == 200 and r.json()["estado"] == "lista", r.text
    return str(creada["id"])


def _confirmar(cuentas: Any, cab: dict[str, str], carga: str) -> dict[str, Any]:
    r = cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/confirmar", json={}, headers=cab)
    assert r.status_code == 200, r.text
    datos: dict[str, Any] = r.json()
    return datos


def _productos(n: int) -> bytes:
    return _xlsx(PRODUCTOS, [[f"P{n}", f"Producto {n}", 1000, "PV1"]])


@pytest.mark.bd
def test_el_alta_queda_en_gratis_sin_termino_y_muestra_los_cupos(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Demo", plan=None)  # tal como la deja el registro
    plan, vence = cuentas.fila(
        "SELECT p.codigo, pa.vence_en FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
        "WHERE pa.empresa_id = %(e)s AND pa.hasta IS NULL",
        e=a,
    )
    assert (plan, vence) == ("gratis", None)
    sesion = cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(ana, a, con_clave=False)).json()["empresa_activa"]
    assert (sesion["plan_codigo"], sesion["prueba_vencida"], sesion["prueba_vence_en"]) == ("gratis", False, None)
    assert sesion["funciones"]["abastin_permanente"] and not sesion["funciones"]["envio_pedidos_proveedor"]
    cupos = {c["clave"]: (c["limite"], c["usado"], c["alcanzado"]) for c in sesion["cupos"]}
    assert cupos == {
        "limite_sucursales": (1, 1, True),
        "limite_usuarios": (2, 1, False),
        "limite_productos": (5000, 0, False),
        "limite_proveedores": (10, 0, False),
        "limite_cargas_mes": (4, 0, False),
        "limite_mensajes_abastin_mes": (100, 0, False),
        "historial_meses": (3, 0, False),
    }
    plan_ruta = cuentas.cliente.get("/api/v1/plan", headers=cuentas.cabeceras(ana, a, con_clave=False)).json()
    assert [c["clave"] for c in plan_ruta["cupos"]] == list(cupos)
    assert plan_ruta["prueba_vencida"] is False


@pytest.mark.bd
def test_una_empresa_en_la_prueba_vencida_ya_no_queda_en_solo_lectura(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Demo", plan=None)
    cuentas.cambiar_plan(a, "prueba", vence_en=(datetime.now(UTC) - timedelta(days=3)).isoformat())
    r = cuentas.cliente.post(
        "/api/v1/sucursales", json={"codigo": "S2", "nombre": "Sucursal Dos"}, headers=cuentas.cabeceras(ana, a)
    )
    assert r.status_code == 201, r.text


@pytest.mark.bd
def test_pasar_prueba_a_gratis_conserva_sucursales_y_usuarios(cuentas: Any, capsys: pytest.CaptureFixture[str]) -> None:
    ana, beto, carla = (cuentas.persona(f"{n}@abasto.test") for n in ("ana", "beto", "carla"))
    a = cuentas.empresa(ana, "Ferretería Demo", plan=None)
    cuentas.cambiar_plan(a, "prueba", vence_en=(datetime.now(UTC) - timedelta(days=1)).isoformat())
    for i in (2, 3):
        cuentas.sucursal(a, f"S{i}", f"Sucursal {i}")
    for n in ("dani", "eli", "fran"):
        cuentas.miembro(a, cuentas.persona(f"{n}@abasto.test"), "comprador")
    b = cuentas.empresa(beto, "Bodega Demo", plan=None)
    cuentas.cambiar_plan(b, "prueba", vence_en=(datetime.now(UTC) + timedelta(days=9)).isoformat())
    c = cuentas.empresa(carla, "Almacén Demo", plan="pago")
    entorno = {"BD_MIGRACIONES_URL": cuentas.base.migraciones}
    capsys.readouterr()

    assert principal(["pasar-prueba-a-gratis", "--simular"], entorno) == 0
    simulado = capsys.readouterr().out
    assert simulado.startswith("Hay 2 empresas en la prueba. No cambié nada (--simular).")
    assert f"- {a}: limite_sucursales=3, limite_usuarios=4" in simulado
    assert f"- {b}: sin límites propios nuevos" in simulado
    assert cuentas.valor("SELECT count(*) FROM abasto.plan_asignado WHERE empresa_id = %(e)s", e=a) == 1

    assert principal(["pasar-prueba-a-gratis"], entorno) == 0
    assert capsys.readouterr().out.strip() == "Listo: 2 empresas pasaron a Gratis para siempre."
    vigentes = {
        f[0]: f[1:]
        for f in cuentas.filas(
            "SELECT pa.empresa_id, p.codigo, pa.vence_en, pa.limites_propios FROM abasto.plan_asignado pa "
            "JOIN abasto.plan p ON p.id = pa.plan_id WHERE pa.hasta IS NULL"
        )
    }
    assert vigentes[a] == ("gratis", None, {"limite_sucursales": 3, "limite_usuarios": 4})
    assert vigentes[b] == ("gratis", None, {})
    assert vigentes[c][0] == "pago"
    auditadas = cuentas.filas(
        "SELECT actor_tipo, canal, detalle->>'empresa_id' FROM abasto.auditoria WHERE accion = 'plan_asignado.creado' "
        "AND detalle->>'desde' = 'prueba'"
    )
    assert sorted(auditadas) == sorted([("sistema", "script", str(a)), ("sistema", "script", str(b))])
    assert cuentas.valor("SELECT count(*) FROM abasto.sucursal WHERE empresa_id = %(e)s AND activa", e=a) == 3
    # Nadie pierde nada; solo no se puede agregar más: la cuarta sucursal se detiene con el 409 de siempre.
    r = cuentas.cliente.post(
        "/api/v1/sucursales", json={"codigo": "S4", "nombre": "Sucursal 4"}, headers=cuentas.cabeceras(ana, a)
    )
    assert (r.status_code, r.json()["error"]["codigo"]) == (409, "LIMITE_PLAN_EXCEDIDO")

    capsys.readouterr()
    assert principal(["pasar-prueba-a-gratis"], entorno) == 0  # idempotente
    assert capsys.readouterr().out.strip() == "No quedan empresas en la prueba. No cambié nada."
    assert principal(["pasar-gratis-a-prueba"], entorno) == 2  # retirado
    assert "ya no existe" in capsys.readouterr().err


@pytest.mark.bd
def test_la_quinta_carga_del_mes_espera_sin_perderse(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "cargas@abasto.test", "Cargas Demo")
    socia = cuentas.persona("socia.cargas@abasto.test")  # el aviso no le llega a quien lo causa: va a la otra Administradora
    cuentas.miembro(empresa, socia, "administrador")
    for n in range(4):
        assert _confirmar(cuentas, cab, _previa(cuentas, cab, "productos", _productos(n)))["confirmada"] is True
    quinta = _previa(cuentas, cab, "productos", _productos(4))
    respuesta = _confirmar(cuentas, cab, quinta)
    fecha = primero_del_mes_siguiente()
    assert respuesta["confirmada"] is False
    assert respuesta["confirmable_desde"] == fecha.isoformat()
    assert respuesta["aviso"] == (
        f"Ya usaste tus 4 cargas de este mes. Guardé el archivo: puedes confirmarlo desde el {fecha:%d-%m-%Y}, o antes si pasas "
        "a Premium. Tu stock lo puedes seguir subiendo sin límite."
    )
    # La carga queda guardada y lista: no se borra ni se confirma sola, y el producto no entró.
    estado = cuentas.cliente.get(f"/api/v1/cargas/previas/{quinta}", headers=cab).json()
    assert (estado["estado"], estado["resultado"]) == ("lista", None)
    assert cuentas.valor("SELECT count(*) FROM abasto.producto WHERE empresa_id = %(e)s AND codigo = 'P4'", e=empresa) == 0
    # El stock sigue sin límite (lo esencial), y las de proveedores tampoco cuentan.
    stock = _previa(cuentas, cab, "stock", _xlsx(STOCK, [["P0", 5, AYER]]))
    assert _confirmar(cuentas, cab, stock)["confirmada"] is True
    proveedores = _xlsx(["Código proveedor", "Razón social", "Lead time"], [["PV2", "Proveedor Dos", 3]])
    assert _confirmar(cuentas, cab, _previa(cuentas, cab, "proveedores", proveedores))["confirmada"] is True
    # El aviso del límite quedó una sola vez en la bandeja de la otra Administradora (y nunca como nuevo otra vez).
    avisos = cuentas.filas(
        "SELECT usuario_id, cantidad_agrupada FROM abasto.notificacion WHERE empresa_id = %(e)s "
        "AND evento = 'empresa.limite_alcanzado'",
        e=empresa,
    )
    assert avisos == [(socia.usuario_id, 1)]
    # El mes siguiente (aquí: las cuatro cargas pasan al mes anterior) la persona la confirma.
    cuentas.ejecutar("SET session_replication_role = replica")  # sin el disparador que pone `actualizado_en = now()`
    cuentas.ejecutar(
        "UPDATE abasto.carga_previa SET actualizado_en = actualizado_en - interval '40 days' "
        "WHERE empresa_id = %(e)s AND estado = 'confirmada'",
        e=empresa,
    )
    cuentas.ejecutar("SET session_replication_role = origin")
    assert _confirmar(cuentas, cab, quinta)["confirmada"] is True


@pytest.mark.bd
def test_en_la_puesta_en_marcha_las_cargas_no_gastan_el_cupo(cuentas: Any) -> None:
    cab, _ = _empresa(cuentas, "marcha@abasto.test", "Marcha Demo", dias_desde_el_alta=0)
    for n in range(6):
        assert _confirmar(cuentas, cab, _previa(cuentas, cab, "productos", _productos(n)))["confirmada"] is True
    plan = cuentas.cliente.get("/api/v1/plan", headers=cab).json()
    cupo = next(c for c in plan["cupos"] if c["clave"] == "limite_cargas_mes")
    assert (cupo["usado"], cupo["alcanzado"]) == (0, False)


def _conversacion(cuentas: Any, empresa: UUID, tipo: str, mensajes: int, usuario: UUID | None = None) -> UUID:
    """Una conversación de `usuario` (el Administrador si no se indica) con `mensajes` preguntas de este mes (sembradas en
    la base, sin IA)."""
    if usuario is None:
        usuario = cuentas.valor(
            "SELECT usuario_id FROM abasto.membresia WHERE empresa_id = %(e)s AND rol = 'administrador' LIMIT 1", e=empresa
        )
    conversacion: UUID = cuentas.valor(
        "INSERT INTO abasto.conversacion (empresa_id, usuario_id, tipo, titulo, instrucciones_version, herramientas_version) "
        "VALUES (%(e)s, %(u)s, %(t)s, 'Sembrada', 'x', 'x') RETURNING id",
        e=empresa,
        u=usuario,
        t=tipo,
    )
    cuentas.ejecutar(
        "INSERT INTO abasto.mensaje (empresa_id, conversacion_id, rol, contenido) "
        "SELECT %(e)s, %(c)s, 'usuario', 'Pregunta ' || g FROM generate_series(1, %(n)s) g",
        e=empresa,
        c=conversacion,
        n=mensajes,
    )
    return conversacion


@pytest.mark.bd
def test_el_mensaje_101_se_guarda_y_no_llama_a_la_ia(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "mensajes@abasto.test", "Mensajes Demo")
    _conversacion(cuentas, empresa, "asesor", 100)
    falso = _falso(cuentas, "ver_tablero")
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "¿Qué compro hoy?"}, headers=cab)
    assert r.status_code == 200, r.text
    datos = r.json()
    fecha = primero_del_mes_siguiente()
    assert falso.llamadas == []  # la IA no se llamó
    assert datos["mensajes_del_mes_alcanzado"] is True
    assert datos["texto"] == (
        "Llegamos a los 100 mensajes de este mes en el plan gratis. Tus sugerencias, órdenes y datos siguen funcionando igual. "
        f"El {fecha:%d-%m-%Y} vuelvo a conversar, o antes con Premium."
    )
    guardados = cuentas.filas(
        "SELECT rol, contenido FROM abasto.mensaje WHERE conversacion_id = %(c)s ORDER BY creado_en, rol DESC",
        c=UUID(datos["conversacion_id"]),
    )
    assert guardados == [("usuario", "¿Qué compro hoy?"), ("sistema", datos["texto"])]
    assert cuentas.valor("SELECT count(*) FROM abasto.consumo_ia WHERE empresa_id = %(e)s", e=empresa) == 0
    # Lo esencial sigue: las pantallas no dependen de Abasto.
    assert cuentas.cliente.get("/api/v1/sugerencias", headers=cab).status_code == 200


@pytest.mark.bd
def test_el_cupo_de_mensajes_es_de_la_empresa_y_no_de_cada_persona(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "equipo@abasto.test", "Equipo Demo")
    compradora = cuentas.persona("compradora.equipo@abasto.test")
    cuentas.miembro(empresa, compradora, "comprador")
    _conversacion(cuentas, empresa, "asesor", 60)  # los del Administrador
    _conversacion(cuentas, empresa, "asesor", 60, usuario=compradora.usuario_id)
    cab_compradora = cuentas.cabeceras(compradora, empresa)
    # Cada persona ve el uso de toda la empresa, no solo el suyo.
    for cabeceras in (cab, cab_compradora):
        cupos = cuentas.cliente.get("/api/v1/sesion", headers=cabeceras).json()["empresa_activa"]["cupos"]
        mensajes = next(c for c in cupos if c["clave"] == "limite_mensajes_abastin_mes")
        assert (mensajes["usado"], mensajes["alcanzado"]) == (120, True)
    falso = _falso(cuentas, "ver_tablero")
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "¿Qué compro hoy?"}, headers=cab_compradora)
    assert r.status_code == 200, r.text
    assert r.json()["mensajes_del_mes_alcanzado"] is True
    assert falso.llamadas == []  # la IA no se llamó


@pytest.mark.bd
def test_los_mensajes_de_puesta_en_marcha_y_de_carga_no_cuentan(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "onboarding@abasto.test", "Onboarding Demo")
    _conversacion(cuentas, empresa, "onboarding", 80)
    _conversacion(cuentas, empresa, "carga", 80)
    falso = _falso(cuentas, "ver_tablero")
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "¿Qué compro hoy?"}, headers=cab)
    assert r.status_code == 200, r.text
    assert r.json()["mensajes_del_mes_alcanzado"] is False
    assert falso.llamadas  # sí conversó con la IA


@pytest.mark.bd
def test_el_historial_muestra_tres_meses_de_lo_cerrado_y_la_base_guarda_todo(cuentas: Any) -> None:
    empresa, cab = _empresa_con_ordenes(cuentas, "Historial Demo", "historial@abasto.test")
    # Gratis tal cual, sin el historial completo que le da el ayudante.
    cuentas.ejecutar("UPDATE abasto.plan_asignado SET limites_propios = '{}' WHERE empresa_id = %(e)s", e=empresa)
    r = cuentas.cliente.post("/api/v1/ordenes", json={}, headers=cab)
    assert r.status_code == 200, r.text
    ordenes = [UUID(o) for o in r.json()["ordenes"]]
    assert len(ordenes) == 2
    vieja_cerrada, vieja_abierta = ordenes
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET estado = 'anulada', cerrada_en = now() - interval '150 days', "
        "creado_en = now() - interval '150 days' WHERE id = %(o)s",
        o=vieja_cerrada,
    )
    cuentas.ejecutar("UPDATE abasto.orden_compra SET creado_en = now() - interval '150 days' WHERE id = %(o)s", o=vieja_abierta)
    visibles = {UUID(o["id"]) for o in cuentas.cliente.get("/api/v1/ordenes", headers=cab).json()}
    assert visibles == {vieja_abierta}  # el borrador se ve aunque sea viejo; la anulada hace 5 meses, no
    assert cuentas.valor("SELECT count(*) FROM abasto.orden_compra WHERE empresa_id = %(e)s", e=empresa) == 2
    # La exportación trae todo, también lo que la vista ya no muestra.
    r = cuentas.cliente.post("/api/v1/empresa/exportar", headers=cab)
    assert r.status_code == 200, r.text
    assert {UUID(f["id"]) for f in _csvs(r.content)["orden_compra.csv"]} == {vieja_cerrada, vieja_abierta}
    # Con Premium se ve completo.
    cuentas.cambiar_plan(empresa, "pago")
    visibles = {UUID(o["id"]) for o in cuentas.cliente.get("/api/v1/ordenes", headers=cab).json()}
    assert visibles == {vieja_cerrada, vieja_abierta}


@pytest.mark.bd
def test_el_motor_usa_toda_la_historia_aunque_el_detalle_muestre_tres_meses(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from abasto_api.compras import motor_entrada

    empresa, cab = _empresa_con_ordenes(cuentas, "Detalle Demo", "detalle@abasto.test")
    cuentas.ejecutar("UPDATE abasto.plan_asignado SET limites_propios = '{}' WHERE empresa_id = %(e)s", e=empresa)
    primera = cuentas.valor("SELECT min(fecha) FROM abasto.venta WHERE empresa_id = %(e)s", e=empresa)
    # Unos 8 meses atrás (fuera de los 3 que muestra Gratis) y antes de las ventas de ejemplo, que tienen fecha fija.
    vieja = min(date.today().replace(day=1) - timedelta(days=240), primera - timedelta(days=1))
    cuentas.ejecutar(
        "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad) "
        "SELECT empresa_id, %(s)s, id, %(f)s, 7 FROM abasto.producto WHERE empresa_id = %(e)s AND codigo = 'A1'",
        s=cuentas.sucursal_principal(empresa),
        f=vieja,
        e=empresa,
    )
    entradas: list[Any] = []
    original = motor_entrada.leer_entrada

    async def espia(*argumentos: Any, **opciones: Any) -> Any:
        entrada = await original(*argumentos, **opciones)
        entradas.append(entrada)
        return entrada

    monkeypatch.setattr(motor_entrada, "leer_entrada", espia)
    _calcular(cuentas, cab)
    assert entradas and entradas[-1].inicio_historia == vieja  # el motor recibe toda la historia guardada
    # Una venta de este mes (después del cálculo, para no moverlo): la vista la muestra, pero no la de hace 8 meses.
    cuentas.ejecutar(
        "INSERT INTO abasto.venta (empresa_id, sucursal_id, producto_id, fecha, cantidad) "
        "SELECT empresa_id, %(s)s, id, %(f)s, 2 FROM abasto.producto WHERE empresa_id = %(e)s AND codigo = 'A1'",
        s=cuentas.sucursal_principal(empresa),
        f=date.today(),
        e=empresa,
    )
    sugerencias = cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"]
    a1 = next(x for x in sugerencias if x["codigo"] == "A1")
    meses = {v["mes"] for v in cuentas.cliente.get(f"/api/v1/sugerencias/{a1['id']}", headers=cab).json()["ventas"]}
    assert f"{date.today():%Y-%m}" in meses and f"{vieja:%Y-%m}" not in meses  # la vista recorta a 3 meses
    cuentas.cambiar_plan(empresa, "pago")
    meses = {v["mes"] for v in cuentas.cliente.get(f"/api/v1/sugerencias/{a1['id']}", headers=cab).json()["ventas"]}
    assert f"{vieja:%Y-%m}" in meses  # con Premium se ve completo


@pytest.mark.bd
def test_el_producto_que_pasa_del_plan_se_sugiere_en_cero(cuentas: Any) -> None:
    """De punta a punta por `leer_entrada`, con un tope de 1 producto (como el 5001 con el tope de 5000): A1 vende más."""
    empresa, cab = _empresa_con_ordenes(cuentas, "Tope Demo", "tope.productos@abasto.test")
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET limites_propios = limites_propios || '{\"limite_productos\": 1}'::jsonb "
        "WHERE empresa_id = %(e)s AND hasta IS NULL",
        e=empresa,
    )
    _calcular(cuentas, cab)
    sugerencias = {x["codigo"]: x for x in cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"]}
    assert (sugerencias["B1"]["motivo"], sugerencias["B1"]["sugerido"]) == ("FUERA_DEL_PLAN", 0)
    assert sugerencias["A1"]["motivo"] != "FUERA_DEL_PLAN"


@pytest.mark.bd
def test_en_gratis_aprobar_una_propuesta_no_encola_el_envio(cuentas: Any) -> None:
    from utiles_correo import EncoladorFalso

    from abasto_api.trabajos.encolado import configurar_encolador, encolador_configurado

    anterior = encolador_configurado()
    encolador = EncoladorFalso()
    configurar_encolador(encolador)
    try:
        empresa, cab = _empresa_con_ordenes(cuentas, "Propuesta Demo", "propuesta@abasto.test")
        cuentas.ejecutar(
            "UPDATE abasto.proveedor SET correo_pedidos = 'pedidos.pv1@abasto.test' WHERE codigo = 'PV1' AND empresa_id = %(e)s",
            e=empresa,
        )
        assert cuentas.cliente.post("/api/v1/abastin/revision", headers=cab).status_code == 200
        propuestas = cuentas.cliente.get("/api/v1/abastin/propuestas", headers=cab).json()["propuestas"]
        uno = next(p for p in propuestas if p["proveedor"] == "Proveedor Uno")
        r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=cab)
        assert r.status_code == 200, r.text
        assert r.json() == {
            "estado": "sin_envio_en_plan",
            "numero": uno["numero"],
            "mensaje": "Quedó aprobada. Envíala tú desde Órdenes; con Premium Abasto la envía por ti.",
        }
        assert encolador.llamadas == []
        orden = cuentas.cliente.get(f"/api/v1/ordenes/{uno['id']}", headers=cab).json()["orden"]
        assert (orden["estado"], orden["correo_estado"]) == ("aprobada", None)
        # El botón de la orden tampoco envía: en Gratis la persona la descarga, la manda ella y la marca como enviada.
        r = cuentas.cliente.post(f"/api/v1/ordenes/{uno['id']}/enviar_correo", headers=cab)
        assert r.status_code == 403, r.text
        assert "FUNCION_NO_HABILITADA" in r.text
        assert encolador.llamadas == []
    finally:
        configurar_encolador(anterior)
