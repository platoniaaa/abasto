"""Batería de catálogo, estructura: cada regla se ve pasar sobre el esquema vigente y fallar sobre un objeto roto a propósito."""

from pathlib import Path

import pytest
from catalogo_bd import (
    Hallazgo,
    columnas_id_sin_fk,
    columnas_jsonb_de_modelos,
    disparadores_que_cambian_empresa_id,
    empresa_id_mal_definida,
    fks_sin_empresa,
    listas_en_texto,
    nombres_invalidos,
    politicas_de_empresa_faltantes,
    tablas_de_estado_sin_validar_transicion,
    tablas_sin_empresa_no_listadas,
    tablas_sin_rls_forzada,
    tipos_invalidos,
)
from utiles_especificacion import entidades_canonicas

from infra.rutas import RAIZ_REPO, RUTA_00

LISTA_PLATAFORMA = RAIZ_REPO / "infra" / "sql" / "tablas_plataforma.txt"
LISTA_EXTERNOS = RAIZ_REPO / "infra" / "sql" / "ids_externos.txt"
CONFTEST_AISLAMIENTO = RAIZ_REPO / "apps" / "api" / "pruebas" / "aislamiento" / "conftest.py"
# Las tablas reales con `empresa_id` (Tareas 3 y 4 de B1) se borran antes que `empresa`, para que sus claves foráneas no cuenten.
_SIN_TABLAS_DE_EMPRESA = (
    "DROP TABLE abasto.conector_ejecucion, abasto.conector, abasto.carga_parte, abasto.carga_previa, abasto.mapeo_columna, "
    "abasto.aviso_canal, abasto.canal_persona, abasto.canal_preferido, abasto.pregunta_compra, abasto.matutino_persona, "
    "abasto.mensaje, abasto.consumo_ia, abasto.reserva_ia, abasto.conversacion, abasto.recepcion_linea, abasto.recepcion, "
    "abasto.integracion_plan_pago, abasto.resumen_empresa, abasto.traslado_recepcion, abasto.traslado_linea, abasto.traslado, "
    "abasto.resultado_traslado, abasto.comprometido, abasto.producto_equivalencia, abasto.politica_asignada, "
    "abasto.configuracion_motor, abasto.reunion, abasto.suscripcion_push, abasto.cobro, "
    "abasto.onboarding, abasto.orden_compra_pregunta_recepcion, abasto.compra_calzada, abasto.solicitud_sucursal, "
    "abasto.orden_compra_linea, abasto.orden_compra, abasto.ajuste_manual, abasto.resultado_motor, "
    "abasto.corrida_motor, abasto.foto_stock, abasto.venta, abasto.producto_proveedor, abasto.producto, abasto.proveedor, "
    "abasto.envio_correo, abasto.clave_idempotencia, abasto.notificacion, abasto.auditoria, "
    "abasto.alerta_plataforma, abasto.acceso_soporte, abasto.plan_asignado, abasto.solicitud_plan_pago, "
    "abasto.invitacion, abasto.membresia_sucursal, abasto.membresia, abasto.sucursal CASCADE;"
)


def pares(hallazgos: list[Hallazgo]) -> list[tuple[str, str]]:
    return [(h.regla, h.objeto) for h in hallazgos]


# ---------------------------------------------------------------- esquema vigente


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-PRU-001.CA1", "RNF-BD-002.CA1", "RF-BD-003.CA8")
def test_tablas_sin_rls_forzada_esquema_vigente(conexion_migrada) -> None:
    assert tablas_sin_rls_forzada(conexion_migrada) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-PRU-001.CA2", "RNF-BD-002.CA1")
def test_tablas_sin_empresa_no_listadas_esquema_vigente(conexion_migrada) -> None:
    assert tablas_sin_empresa_no_listadas(conexion_migrada, LISTA_PLATAFORMA) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-PRU-001.CA3")
def test_empresa_id_mal_definida_esquema_vigente(conexion_migrada) -> None:
    assert empresa_id_mal_definida(conexion_migrada) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-PRU-001.CA1", "RF-PRU-001.CA7")
def test_politicas_de_empresa_faltantes_esquema_vigente(conexion_migrada) -> None:
    assert politicas_de_empresa_faltantes(conexion_migrada) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-PRU-001.CA7", "RNF-BD-002.CA1")
def test_fks_sin_empresa_esquema_vigente(conexion_migrada) -> None:
    assert fks_sin_empresa(conexion_migrada) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-PRU-001.CA7")
def test_columnas_id_sin_fk_esquema_vigente(conexion_migrada) -> None:
    assert columnas_id_sin_fk(conexion_migrada, entidades_canonicas(RUTA_00), LISTA_EXTERNOS) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-001.CA1", "RNF-BD-002.CA3")
def test_nombres_invalidos_esquema_vigente(conexion_migrada) -> None:
    assert nombres_invalidos(conexion_migrada) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-001.CA3", "RF-BD-001.CA7", "RNF-BD-002.CA3")
def test_tipos_invalidos_esquema_vigente(conexion_migrada) -> None:
    assert tipos_invalidos(conexion_migrada) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-001.CA8", "RNF-BD-002.CA3")
def test_listas_en_texto_esquema_vigente(conexion_migrada) -> None:
    assert listas_en_texto(conexion_migrada, columnas_jsonb_de_modelos()) == []


@pytest.mark.criterio("RF-BD-001.CA8")
def test_columnas_jsonb_de_modelos_lee_los_modelos_registrados() -> None:
    declaradas = columnas_jsonb_de_modelos()
    assert "configuracion_plataforma.valor" in declaradas
    assert all(len(d.split(".")) == 2 for d in declaradas)


@pytest.mark.criterio("RF-PRU-001.CA7")
def test_ids_externos_solo_el_id_del_proveedor_de_correo() -> None:
    # Reemplaza a `test_ids_externos_parte_sin_filas`.
    lineas = [x for x in LISTA_EXTERNOS.read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]
    assert [linea.split("\t")[0] for linea in lineas] == [
        "envio_correo.proveedor_mensaje_id",
        "mensaje.mensaje_cliente_id",
    ] and all("\t" in linea for linea in lineas)


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-BD-002.CA2", "RF-BD-002.CA4")
def test_tablas_de_estado_sin_validar_transicion_esquema_vigente(conexion_migrada) -> None:
    assert tablas_de_estado_sin_validar_transicion(conexion_migrada) == []


@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-SEG-004.CA5")
def test_disparadores_que_cambian_empresa_id_esquema_vigente(conexion_migrada) -> None:
    assert disparadores_que_cambian_empresa_id(conexion_migrada) == []


# ---------------------------------------------------------------- objetos rotos


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA1", "RNF-BD-002.CA1", "RF-BD-003.CA8")
def test_tablas_sin_rls_forzada_detecta_tabla_solo_activada(conexion_desechable) -> None:
    conexion_desechable.execute(
        "CREATE TABLE abasto.demo_sin_rls (id uuid PRIMARY KEY); ALTER TABLE abasto.demo_sin_rls ENABLE ROW LEVEL SECURITY"
    )
    assert pares(tablas_sin_rls_forzada(conexion_desechable)) == [("rls_forzada", "abasto.demo_sin_rls")]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA2", "RNF-BD-002.CA1")
def test_tablas_sin_empresa_no_listadas_detecta_tabla_suelta_y_sin_justificar(conexion_desechable, tmp_path: Path) -> None:
    conexion_desechable.execute("CREATE TABLE abasto.demo_suelta (id uuid)")
    lista = tmp_path / "tablas_plataforma.txt"
    lineas = LISTA_PLATAFORMA.read_text(encoding="utf-8").splitlines()
    lista.write_text("\n".join("plan" if linea.startswith("plan\t") else linea for linea in lineas) + "\n", encoding="utf-8")
    assert pares(tablas_sin_empresa_no_listadas(conexion_desechable, lista)) == [
        ("tabla_sin_justificar", "abasto.demo_suelta"),
        ("tabla_sin_justificar", "abasto.plan"),
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA3")
def test_empresa_id_mal_definida_detecta_defecto_nulo_y_sin_fk(conexion_desechable) -> None:
    conexion_desechable.execute(
        _SIN_TABLAS_DE_EMPRESA + "DROP TABLE abasto.empresa CASCADE;"  # la prueba arma la suya
        "CREATE TABLE abasto.empresa (id uuid PRIMARY KEY);"
        "CREATE TABLE abasto.demo (id uuid PRIMARY KEY, empresa_id uuid DEFAULT gen_random_uuid())"
    )
    assert pares(empresa_id_mal_definida(conexion_desechable)) == [
        ("empresa_id_defecto", "abasto.demo"),
        ("empresa_id_nulo", "abasto.demo"),
        ("empresa_id_sin_fk", "abasto.demo"),
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA3")
def test_empresa_id_mal_definida_acepta_el_valor_de_contexto(conexion_desechable) -> None:
    conexion_desechable.execute(
        _SIN_TABLAS_DE_EMPRESA + "DROP TABLE abasto.empresa CASCADE;"  # la prueba arma la suya
        "CREATE TABLE abasto.empresa (id uuid PRIMARY KEY);"
        "CREATE TABLE abasto.demo (id uuid PRIMARY KEY, "
        "empresa_id uuid NOT NULL DEFAULT app.empresa_actual() REFERENCES abasto.empresa (id))"
    )
    assert empresa_id_mal_definida(conexion_desechable) == []


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA3")
def test_empresa_id_mal_definida_exige_que_la_fk_apunte_a_empresa_id(conexion_desechable) -> None:
    conexion_desechable.execute(
        _SIN_TABLAS_DE_EMPRESA + "DROP TABLE abasto.empresa CASCADE;"  # la prueba arma la suya
        "CREATE TABLE abasto.empresa (id uuid PRIMARY KEY, otra uuid UNIQUE);"
        "CREATE TABLE abasto.demo (id uuid PRIMARY KEY, "
        "empresa_id uuid NOT NULL DEFAULT app.empresa_actual() REFERENCES abasto.empresa (otra))"
    )
    assert pares(empresa_id_mal_definida(conexion_desechable)) == [("empresa_id_sin_fk", "abasto.demo")]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA3")
def test_empresa_id_mal_definida_admite_nulos_solo_en_auditoria_clave_idempotencia_y_envio_correo(conexion_desechable) -> None:
    # Reemplaza la prueba de B0: `auditoria`, `clave_idempotencia` y `envio_correo` ya existen con `empresa_id` nulo.
    conexion_desechable.execute("CREATE TABLE abasto.otra (empresa_id uuid REFERENCES abasto.empresa (id))")
    assert pares(empresa_id_mal_definida(conexion_desechable)) == [("empresa_id_nulo", "abasto.otra")]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA1")
def test_politicas_de_empresa_faltantes_usa_las_de_la_especificacion_en_las_tablas_esp(conexion_desechable) -> None:
    conexion_desechable.execute("DROP POLICY clave_idempotencia_usuario ON abasto.clave_idempotencia")
    assert politicas_de_empresa_faltantes(conexion_desechable) == [
        Hallazgo("politica_faltante", "abasto.clave_idempotencia.clave_idempotencia_usuario", "la tabla no la tiene")
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA1", "RF-PRU-001.CA7")
def test_politicas_de_empresa_faltantes_detecta_soporte_y_sucursal(conexion_desechable) -> None:
    conexion_desechable.execute(
        "CREATE TABLE abasto.demo (empresa_id uuid NOT NULL, sucursal_id uuid);"
        "ALTER TABLE abasto.demo ENABLE ROW LEVEL SECURITY; ALTER TABLE abasto.demo FORCE ROW LEVEL SECURITY;"
        "CREATE POLICY demo_empresa ON abasto.demo FOR ALL TO abasto_api, abasto_worker USING (true)"
    )
    assert pares(politicas_de_empresa_faltantes(conexion_desechable)) == [
        ("politica_faltante", "abasto.demo.demo_soporte"),
        ("politica_faltante", "abasto.demo.demo_soporte_borra"),
        ("politica_faltante", "abasto.demo.demo_sucursal"),
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA1", "RF-PRU-001.CA7")
def test_politicas_de_empresa_faltantes_detecta_sucursal_destino(conexion_desechable) -> None:
    conexion_desechable.execute(
        "CREATE TABLE abasto.demo (empresa_id uuid NOT NULL, sucursal_destino_id uuid);"
        "ALTER TABLE abasto.demo ENABLE ROW LEVEL SECURITY; ALTER TABLE abasto.demo FORCE ROW LEVEL SECURITY;"
        "CREATE POLICY demo_empresa ON abasto.demo FOR ALL TO abasto_api, abasto_worker USING (true);"
        "CREATE POLICY demo_soporte ON abasto.demo AS RESTRICTIVE FOR ALL TO abasto_api, abasto_worker USING (true);"
        "CREATE POLICY demo_soporte_borra ON abasto.demo AS RESTRICTIVE FOR DELETE TO abasto_api, abasto_worker USING (true)"
    )
    assert pares(politicas_de_empresa_faltantes(conexion_desechable)) == [("politica_faltante", "abasto.demo.demo_sucursal")]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA1", "RF-BD-006.CA4")
def test_politicas_de_empresa_faltantes_detecta_especial(conexion_desechable) -> None:
    conexion_desechable.execute("DROP POLICY alerta_plataforma_cambia ON abasto.alerta_plataforma")
    assert pares(politicas_de_empresa_faltantes(conexion_desechable)) == [
        ("politica_faltante", "abasto.alerta_plataforma.alerta_plataforma_cambia")
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA1", "RF-PRU-001.CA7")
def test_politicas_de_empresa_faltantes_exige_politicas_a_la_tabla_empresa(conexion_desechable) -> None:
    conexion_desechable.execute(
        _SIN_TABLAS_DE_EMPRESA + "DROP TABLE abasto.empresa CASCADE;"  # la prueba arma la suya
        "CREATE TABLE abasto.empresa (id uuid PRIMARY KEY);"
        "ALTER TABLE abasto.empresa ENABLE ROW LEVEL SECURITY; ALTER TABLE abasto.empresa FORCE ROW LEVEL SECURITY;"
        "CREATE POLICY empresa_empresa ON abasto.empresa FOR ALL TO abasto_api, abasto_worker USING (true)"
    )
    assert pares(politicas_de_empresa_faltantes(conexion_desechable)) == [
        ("politica_faltante", "abasto.empresa.empresa_plataforma")
    ]
    conexion_desechable.execute(
        "CREATE POLICY empresa_plataforma ON abasto.empresa FOR ALL TO abasto_api, abasto_worker USING (true)"
    )
    assert politicas_de_empresa_faltantes(conexion_desechable) == []


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA7", "RNF-BD-002.CA1")
def test_fks_sin_empresa_detecta_fk_que_no_incluye_empresa_id(conexion_desechable) -> None:
    conexion_desechable.execute(
        "CREATE TABLE abasto.a (id uuid PRIMARY KEY, empresa_id uuid NOT NULL);"
        "CREATE TABLE abasto.b (id uuid PRIMARY KEY, empresa_id uuid NOT NULL, a_id uuid REFERENCES abasto.a (id))"
    )
    assert pares(fks_sin_empresa(conexion_desechable)) == [("fk_sin_empresa", "abasto.b.b_a_id_fkey")]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA7", "RNF-BD-002.CA1")
def test_fks_sin_empresa_acepta_fk_compuesta_con_empresa_id(conexion_desechable) -> None:
    conexion_desechable.execute(
        "CREATE TABLE abasto.a (id uuid PRIMARY KEY, empresa_id uuid NOT NULL, UNIQUE (empresa_id, id));"
        "CREATE TABLE abasto.b (id uuid PRIMARY KEY, empresa_id uuid NOT NULL, a_id uuid, "
        "FOREIGN KEY (empresa_id, a_id) REFERENCES abasto.a (empresa_id, id))"
    )
    assert fks_sin_empresa(conexion_desechable) == []


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA7")
def test_columnas_id_sin_fk_detecta_columna_sin_clave_foranea(conexion_desechable, tmp_path: Path) -> None:
    conexion_desechable.execute("CREATE TABLE abasto.demo (sucursal_id uuid)")
    sin_externos = tmp_path / "sin_externos.txt"
    sin_externos.write_text("# vacío\n", encoding="utf-8")
    assert pares(columnas_id_sin_fk(conexion_desechable, {"sucursal"}, sin_externos)) == [
        ("id_sin_fk", "abasto.demo.sucursal_id")
    ]
    con_externo = tmp_path / "ids_externos.txt"
    con_externo.write_text("# id de otro sistema\ndemo.sucursal_id\tid que entrega un sistema externo\n", encoding="utf-8")
    assert columnas_id_sin_fk(conexion_desechable, {"sucursal"}, con_externo) == []


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA7")
def test_columnas_id_sin_fk_no_exime_una_fila_sin_justificacion(conexion_desechable, tmp_path: Path) -> None:
    conexion_desechable.execute("CREATE TABLE abasto.demo (sucursal_id uuid)")
    sin_justificar = tmp_path / "ids_externos.txt"
    sin_justificar.write_text("demo.sucursal_id\n", encoding="utf-8")
    assert pares(columnas_id_sin_fk(conexion_desechable, {"sucursal"}, sin_justificar)) == [
        ("exencion_sin_justificar", "demo.sucursal_id"),
        ("id_sin_fk", "abasto.demo.sucursal_id"),
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA7")
def test_columnas_id_sin_fk_ignora_lo_que_no_nombra_una_entidad(conexion_desechable, tmp_path: Path) -> None:
    conexion_desechable.execute("CREATE TABLE abasto.demo (id uuid, mensaje_id text, sucursal_destino_id uuid)")
    vacia = tmp_path / "vacia.txt"
    vacia.write_text("", encoding="utf-8")
    assert pares(columnas_id_sin_fk(conexion_desechable, {"sucursal"}, vacia)) == [
        ("id_sin_fk", "abasto.demo.sucursal_destino_id")
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-001.CA1", "RNF-BD-002.CA3")
def test_nombres_invalidos_detecta_mayusculas_y_dias_solo(conexion_desechable) -> None:
    conexion_desechable.execute(
        'CREATE TABLE abasto."Demo" (id uuid); CREATE TABLE abasto.demo (plazo_dias integer, "costoClp" integer)'
    )
    assert pares(nombres_invalidos(conexion_desechable)) == [
        ("nombre_invalido", "abasto.Demo"),
        ("nombre_invalido", "abasto.demo.costoClp"),
        ("sufijo_dias_solo", "abasto.demo.plazo_dias"),
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-001.CA3", "RF-BD-001.CA7", "RNF-BD-002.CA3")
def test_tipos_invalidos_detecta_monto_fecha_e_instante(conexion_desechable) -> None:
    conexion_desechable.execute("CREATE TABLE abasto.demo (costo_clp numeric, fecha_envio text, enviado_en timestamp)")
    assert pares(tipos_invalidos(conexion_desechable)) == [
        ("tipo_invalido", "abasto.demo.costo_clp"),
        ("tipo_invalido", "abasto.demo.enviado_en"),
        ("tipo_invalido", "abasto.demo.fecha_envio"),
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-001.CA3", "RF-BD-001.CA7")
def test_tipos_invalidos_acepta_los_tipos_correctos_y_rechaza_json(conexion_desechable) -> None:
    conexion_desechable.execute(
        "CREATE TABLE abasto.demo (costo_clp abasto.monto_clp, fecha_envio date, enviado_en timestamptz, "
        "plazo_dias_habiles abasto.dias_habiles, espera_dias_habiles integer, espera_dias_corridos integer, extra json)"
    )
    assert pares(tipos_invalidos(conexion_desechable)) == [("tipo_invalido", "abasto.demo.extra")]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-001.CA3")
def test_tipos_invalidos_detecta_dias_con_otro_tipo(conexion_desechable) -> None:
    conexion_desechable.execute("CREATE TABLE abasto.demo (espera_dias_habiles text, espera_dias_corridos numeric)")
    assert pares(tipos_invalidos(conexion_desechable)) == [
        ("tipo_invalido", "abasto.demo.espera_dias_corridos"),
        ("tipo_invalido", "abasto.demo.espera_dias_habiles"),
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-001.CA8", "RNF-BD-002.CA3")
def test_listas_en_texto_detecta_json_jsonb_no_declarado_y_mes(conexion_desechable) -> None:
    conexion_desechable.execute("CREATE TABLE abasto.demo (datos json, extra jsonb, ventas_enero integer)")
    assert pares(listas_en_texto(conexion_desechable, columnas_jsonb_de_modelos())) == [
        ("jsonb_no_declarado", "abasto.demo.extra"),
        ("lista_en_texto", "abasto.demo.datos"),
        ("nombre_con_mes", "abasto.demo.ventas_enero"),
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-001.CA8")
def test_listas_en_texto_acepta_jsonb_declarado_y_meses_dentro_de_otra_palabra(conexion_desechable) -> None:
    conexion_desechable.execute("CREATE TABLE abasto.demo (extra jsonb, enero_ventas integer, marzoleta integer)")
    declaradas = columnas_jsonb_de_modelos() | {"demo.extra"}
    assert pares(listas_en_texto(conexion_desechable, declaradas)) == [("nombre_con_mes", "abasto.demo.enero_ventas")]


# ---------------------------------------------------------------- aislamiento sin saltos


@pytest.mark.criterio("RF-PRU-003.CA7", "RNF-BD-002.CA4")
def test_aislamiento_no_admite_saltos(pytester) -> None:
    pytester.makeconftest(CONFTEST_AISLAMIENTO.read_text(encoding="utf-8"))
    pytester.makepyfile("import pytest\ndef test_x(): pytest.skip('x')\n")
    pytester.runpytest().assert_outcomes(failed=1)


@pytest.mark.criterio("RF-PRU-003.CA7")
@pytest.mark.parametrize(
    ("cuerpo", "fallas", "errores"),
    [
        # Una marca `skip` o `skipif` se resuelve al preparar la prueba: pytest la cuenta como error, no como falla.
        ("@pytest.mark.skip\ndef test_x(): pass", 0, 1),
        ("@pytest.mark.skipif(True, reason='x')\ndef test_x(): pass", 0, 1),
        ("@pytest.mark.xfail\ndef test_x(): assert False", 1, 0),
        ("@pytest.mark.xfail\ndef test_x(): pass", 1, 0),
        ("@pytest.mark.cuarentena('aviso', '2026-11-01', '2026-11-15')\ndef test_x(): pass", 1, 0),
        ("def test_x(): pytest.xfail('x')", 1, 0),
    ],
    ids=["skip", "skipif", "xfail_que_falla", "xfail_que_pasa", "cuarentena", "xfail_imperativo"],
)
def test_aislamiento_convierte_en_falla_skip_xfail_y_cuarentena(pytester, cuerpo: str, fallas: int, errores: int) -> None:
    pytester.makeconftest(CONFTEST_AISLAMIENTO.read_text(encoding="utf-8"))
    pytester.makepyfile(f"import pytest\n{cuerpo}\n")
    pytester.runpytest().assert_outcomes(failed=fallas, errors=errores)


@pytest.mark.criterio("RF-PRU-003.CA7")
def test_aislamiento_deja_pasar_una_prueba_normal(pytester) -> None:
    pytester.makeconftest(CONFTEST_AISLAMIENTO.read_text(encoding="utf-8"))
    pytester.makepyfile("def test_x(): assert True\n")
    pytester.runpytest().assert_outcomes(passed=1)


@pytest.mark.criterio("RF-PRU-003.CA7")
@pytest.mark.parametrize(
    "cuerpo",
    [
        "import pytest\npytest.skip('x', allow_module_level=True)\ndef test_x(): pass",
        "import pytest\npytest.importorskip('modulo_que_no_existe')\ndef test_x(): pass",
    ],
    ids=["skip_de_modulo", "importorskip_de_modulo"],
)
def test_aislamiento_convierte_en_error_un_salto_de_modulo(pytester, cuerpo: str) -> None:
    pytester.makeconftest(CONFTEST_AISLAMIENTO.read_text(encoding="utf-8"))
    pytester.makepyfile(cuerpo + "\n")
    pytester.runpytest().assert_outcomes(errors=1)


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-BD-002.CA2", "RF-BD-002.CA4")
def test_tablas_de_estado_sin_validar_transicion_detecta_tabla_sin_disparador_y_maquina_sin_sembrar(conexion_desechable) -> None:
    conexion_desechable.execute(
        "CREATE TABLE abasto.carga_archivo (id uuid PRIMARY KEY, estado text);"
        "CREATE TABLE abasto.demo_estado (id uuid PRIMARY KEY, estado text)"
    )
    assert pares(tablas_de_estado_sin_validar_transicion(conexion_desechable)) == [
        ("maquina_sin_sembrar", "abasto.demo_estado"),
        ("sin_validar_transicion", "abasto.carga_archivo"),
        ("sin_validar_transicion", "abasto.demo_estado"),
    ]


@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-SEG-004.CA5")
def test_disparadores_que_cambian_empresa_id_detecta_la_asignacion(conexion_desechable) -> None:
    conexion_desechable.execute(
        "CREATE TABLE abasto.demo (id uuid PRIMARY KEY, empresa_id uuid);"
        "CREATE FUNCTION app.demo_mueve() RETURNS trigger LANGUAGE plpgsql AS "
        "$cuerpo$ BEGIN NEW.empresa_id := gen_random_uuid(); RETURN NEW; END $cuerpo$;"
        "CREATE TRIGGER demo_mueve BEFORE UPDATE ON abasto.demo FOR EACH ROW EXECUTE FUNCTION app.demo_mueve()"
    )
    assert pares(disparadores_que_cambian_empresa_id(conexion_desechable)) == [("cambia_empresa_id", "abasto.demo.demo_mueve")]
