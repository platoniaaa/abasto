### Task 6: Batería de aislamiento de datos con dos empresas

**Revisión de Alembic (D43):** solo si su Step 10 encuentra diferencias que no son de forma (`politicas_b1_correccion`). Es la última de la cadena: empieza con la Tarea 16 unida; `down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43).

Cumple 06 RF-PRU-002.CA1 a CA8; 06 RF-PRU-001.CA1 (texto de las políticas: cierra la fila de D14 de B0 y la decisión 6 de B0); 06 RF-PRU-003.CA7 (cierra el adelanto de la Tarea 5 de B0); 06 RF-SEG-002.CA1 a CA6 (cierra los adelantos de las Tareas 6 y 8 de B0 sobre el esquema de B1, con `better_auth` poblado y la matriz de grants que dejaron las Tareas 1 a 5; de CA4 queda fuera solo su última frase, la comprobación en Supabase de que `postgres` crea roles con `BYPASSRLS`, que va a la fase nube de B1 por D18).

Sin "Requiere del fundador": todo corre en el PC con el PostgreSQL 17 local y datos sintéticos.

Corre al final de la cadena de revisiones (D43), con las Tareas 1 a 5 y 7a a 16 unidas. La batería lee los privilegios y las políticas reales de la base, así que las revisiones de las Tareas 7a a 16 (que no crean tablas) no cambian sus conteos; si uno cambia, se ajusta el Expected y se anota en el commit.

**Decisiones de esta tarea** (el controlador las copia a "Desviaciones y decisiones del plan" al unir las partes):

- Decisión del plan: 07 describe en prosa las políticas Pl, Pl-L, G, Pu y Esp, así que no hay texto con qué comparar (RF-PRU-001.CA1). La Tarea 6 agrega a 07 la sección normativa §3.3.6 "Texto de las políticas de plataforma y especiales" con el SQL de la Step 9, y la comparación lee E, Sp, S, H y U de las plantillas de RF-BD-005 y todo lo demás de §3.3.6 — por qué: es la única forma de que una expresión distinta haga fallar la prueba — costo si me equivoco: si el dueño de 07 cambia un texto, una revisión nueva al final de la cadena (las Tareas 2 a 5 ya están unidas) y la fila en "Desviaciones".
- Decisión del plan: la comparación no compara cadenas. Crea cada política esperada con un nombre de prueba sobre la misma tabla, en una transacción que se deshace, y compara lo que el propio Postgres deja en `pg_policies` (`permissive`, `roles`, `cmd`, `qual`, `with_check`) — por qué: Postgres reescribe los paréntesis, los espacios y los `AS` de los `SELECT`, y un normalizador propio se equivocaría — costo si me equivoco: ninguno funcional; si un `qual` cambia de forma entre versiones menores de Postgres 17, las dos políticas cambian igual.
- Decisión del plan: `membresia_sucursal` lleva la política S, y la Tarea 6 corrige su fila de 07 §3.3.5 a "E, Sp, S" — por qué: 06 RF-SEG-001.CA4 y RF-PRU-001.CA7 exigen S en toda tabla con `sucursal_id`, y la regla `politicas_de_empresa_faltantes` de B0 ya en `main` no deja unir la Tarea 3 sin ella — costo si me equivoco: si el dueño de 07 prefiere E y Sp, una revisión que borra la política y una línea en la regla de B0.
- Decisión del plan: la rama (a) de `app.soporte_vigente()` se lee "el contexto no trae acceso de soporte y su usuario no es super-admin, o su rol es `sistema` o `plataforma`", y la Tarea 6 corrige así la fila de 07 §3.2 — por qué: con el texto literal, en contexto de plataforma la política restrictiva Sp anula las permisivas Pl y Pl-L, y RF-PRU-002.CA4 y 07 RF-BD-006.CA3 no se pueden cumplir; el rol `plataforma` solo se fija con `p_es_plataforma` y sin empresa (RF-BD-004.CA4), así que no abre filas comerciales — costo si me equivoco: una revisión que cambia el cuerpo de la función.
- Decisión del plan: `empresa` lleva, además de su permisiva Esp, la restrictiva `empresa_soporte` del patrón Sp (sin `_soporte_borra`, porque ningún rol en ejecución tiene `DELETE` sobre `empresa`) — por qué: RF-PRU-002.CA8 (a) pide que un super-admin con rol de empresa y sin acceso vea 0 filas, también de `empresa` — costo si me equivoco: una revisión que borra la política.
- Decisión del plan: en RF-PRU-002.CA5 ("con rol `soporte_lectura`, toda escritura falla") la inserción en `auditoria` queda fuera y debe funcionar — por qué: 07 RF-BD-021.CA8 y 06 RF-SEG-007.CA4 exigen que el soporte de lectura escriba `soporte.lectura`; por eso la Sp de `auditoria` no lleva `app.puede_escribir()` en `WITH CHECK` (§3.3.6) — costo si me equivoco: ninguno, la actualización y el borrado de `auditoria` siguen rechazados.
- Decisión del plan: las fábricas y el conjunto `dos_empresas` viven en `apps/api/pruebas/datos/` (paquete con `__init__.py`) y `infra/seeds/cargar.py` los importa al correr, agregando esa carpeta a `sys.path` — por qué: el mismo conjunto sirve a las pruebas y a la demo (Tarea 18), y la regla de 07 RF-BD-029.CA4 deja los datos de prueba en esa carpeta (decisión 1 de B0) — costo si me equivoco: mover dos archivos.
- Decisión del plan: `dos_empresas` no se carga solo con `levantar`: se carga a pedido con `uv run --env-file .env python -m infra.seeds.cargar dos_empresas` — por qué: la demo de B1 registra sus dos pymes por la web y no debe encontrar otras dos ya creadas sin pedirlo — costo si me equivoco: una línea en `levantar`.
- Decisión del plan: toda prueba marcada con un CA de RF-PRU-001, RF-PRU-002 o RF-PRU-003 debe vivir en `apps/api/pruebas/aislamiento/`, y una prueba lo exige (RF-PRU-003.CA7) — por qué: solo esa carpeta corre como `aislamiento` y solo ahí rige la regla sin saltos — costo si me equivoco: las Tareas 7 y 13 deben dejar ahí sus pruebas de RF-PRU-003.CA4 y CA1 (la 13 ya lo hace); si la 7 se une antes con la suya en otra carpeta, la Tarea 6 la mueve.

**Files:**
- Create: `apps/api/pruebas/datos/__init__.py` (vacío), `apps/api/pruebas/datos/fabricas.py`, `apps/api/pruebas/datos/dos_empresas.py`
- Create: `apps/api/pruebas/utiles_aislamiento.py`
- Create: `apps/api/pruebas/aislamiento/test_fabricas.py`, `apps/api/pruebas/aislamiento/test_comportamiento.py`, `apps/api/pruebas/aislamiento/test_texto_politicas.py`, `apps/api/pruebas/aislamiento/test_cobertura_de_aislamiento.py`
- Create: `apps/api/pruebas/calidad/test_roles_por_pieza.py`
- Modify: `apps/api/pruebas/conftest.py` (fixtures de dos empresas), `apps/api/pruebas/catalogo_bd.py` (`tablas_sin_fabrica`, `tablas_con_politica_sucursal`, `politicas_con_texto_distinto`), `apps/api/pruebas/utiles_especificacion.py` (`PoliticaEsperada`, `ResumenPoliticas`, `politicas_esperadas`), `apps/api/pruebas/aislamiento/test_roles_y_privilegios.py` (CA3 efectivo y CA4), `apps/api/pruebas/datos/README.md` (la excepción de `dos_empresas`)
- Modify: `infra/ci/importaciones.py` (`marcas_criterio_fuera_de`), `infra/ci/pruebas/test_flujos.py` (agrega `"RF-SEG-002.CA4"` a la marca de `test_secretos_de_despliegue_solo_en_principal`), `infra/seeds/cargar.py` (registro y CLI), `infra/seeds/pruebas/test_sinteticos.py` y `infra/seeds/pruebas/test_cargar.py`
- Modify: `docs/requerimientos/07-modelo-de-datos-y-api.md`: §3.2, fila de `app.soporte_vigente()` (rama (a) con `plataforma`); §3.3.5, filas `membresia_sucursal` ("E, Sp, S") y `alembic_version` nueva ("No · Esp · decisión 11 del plan B0"); §3.3.6 nueva (Step 9). Se citan esta tarea y 06 RF-SEG-001.CA4
- Create solo si la Step 10 encuentra diferencias que no son de forma: `apps/api/migraciones/versions/<AAAAMMDD_HHMM>_<hash>_politicas_b1_correccion.py` (revisión al final de la cadena, con la fila en "Desviaciones"; `down_revision` = la cabeza que da `uv run alembic -c apps/api/alembic.ini heads` justo antes de unir; si cambió al rebasar, se vuelve a apuntar `down_revision` (D43))
- Test: los cuatro archivos nuevos de `aislamiento/`, `calidad/test_roles_por_pieza.py`, `infra/seeds/pruebas/test_cargar.py`

**Interfaces:**
- Consumes:
  - Tarea 2: `@dataclass(frozen=True) class ContextoC7` (`empresa_id`, `usuario_id`, `rol`, `sucursal_ids`, `acceso_soporte_id`, `es_plataforma`, `actor_tipo`, `solicitud_id`), `sesion_de_empresa(motor: AsyncEngine, contexto: ContextoC7)` y `sesion_de_plataforma(motor: AsyncEngine, contexto: ContextoC7)` de `abasto_api/bd/adaptador.py`, que deshacen la transacción si el bloque lanza; `app.fijar_contexto` con sus 8 parámetros y `CONTEXTO_INVALIDO` (07 RF-BD-004.CA4); las variables `app.empresa_id`, `app.usuario_id`, `app.rol`, `app.sucursal_ids`, `app.acceso_soporte_id` y `app.es_plataforma`.
  - Tareas 2 a 5: las tablas de `abasto` con `empresa_id` (`empresa` como raíz, `sucursal`, `membresia`, `membresia_sucursal`, `invitacion`, `plan_asignado`, `solicitud_plan_pago`, `acceso_soporte`, `auditoria`, `notificacion`, `alerta_plataforma`, `clave_idempotencia`, `envio_correo`), sus modelos registrados en `Base.metadata` (se leen por nombre de tabla, `Base.metadata.tables["abasto.<t>"]`, nunca por nombre de clase), sus políticas, sus disparadores (`app.validar_transicion`, `app.validar_autorizacion_soporte`, `app.exigir_administrador`, `app.prohibir_cambio`) y la matriz `infra/sql/matriz_grants.csv`; los espejos `app.espejo_usuario`, `app.espejo_organizacion` y `app.espejo_miembro`.
  - Tarea 1: las 10 tablas de `better_auth` (`user`, `session`, `account`, `verification`, `organization`, `member`, `invitation`, `jwks`, `rateLimit`, `bloqueo_ingreso`).
  - B0: `crear_motores`, `Motores`, `ClavesPlataforma.por_defecto()`, `revision_actual`, `cabeza_esperada`; las fixtures `conexion_admin`, `base_migrada`, `base_desechable`, `conexion_migrada`, `conexion_desechable`, `config_migrada` y el ayudante `_config_hacia`; `crear_base`, `borrar_base`, `urls_base`, `UrlsBase` (con `admin`, `migraciones`, `api`, `trabajador`, `auth`); `Hallazgo`, `politicas_de_empresa_faltantes`, `ROLES_ESPERADOS`, `ESQUEMAS_ABASTO`; `tabla_markdown`, `RUTA_07`, `RAIZ_REPO`; `correo_sintetico`, `generar_rut`; `CONJUNTOS`, `cargar`; `SEMILLA_DATOS_LOCALES` (20261101) de `infra/local/levantar.py`; `ordenes_de` y `Orden` de `infra/ci/verificar_local.py`.
- Produces:
  - `apps/api/pruebas/datos/fabricas.py`:
    - `@dataclass(frozen=True) class ContextoFabrica: empresa_id: UUID; sucursales: Mapping[str, UUID]; usuarios: Mapping[str, UUID]; filas: Mapping[str, tuple[Mapping[str, object], ...]]; super_admin_id: UUID` (las filas ya creadas de esa empresa, por tabla, con todas sus columnas).
    - `@dataclass(frozen=True) class Fabrica: tabla: str; crear: Callable[[ContextoFabrica, random.Random], list[dict[str, object]]]` (solo las columnas que el generador no sabe inventar: enums, CHECK y claves foráneas). Una fábrica de una tabla con columna de sucursal (`^sucursal(_[a-z]+)?_id$`) devuelve al menos una fila por sucursal de la empresa.
    - `FABRICAS: dict[str, Fabrica]`, una por tabla con `empresa_id` más `empresa`.
    - `fila_generada(tabla: Table, fijos: Mapping[str, object], azar: random.Random) -> dict[str, object]`: copia `fijos` y completa cada columna `NOT NULL` sin `server_default` por su tipo (`UUID` → `uuid.UUID(int=azar.getrandbits(128), version=4)`; texto → `f"{tabla}.{columna} {azar.randint(1, 9999):04d}"`; dominio `correo` → `correo_sintetico(azar.randint(100, 9999))`; dominio `rut` → `generar_rut(azar)`; booleano → `False`; entero → `1`; `numeric` y dominios numéricos → `Decimal("1")`; `timestamptz` → `datetime.now(UTC)`; `date` → `date.today()`; `JSONB` → `{}`; `ARRAY` → `[]`). Con cualquier otro tipo lanza `TypeError(f"{tabla.name}.{columna}: tipo {tipo} sin regla; dale un valor en su fábrica")`.
    - `insertar(con: psycopg.Connection[Any], tabla: str, fila: Mapping[str, object]) -> dict[str, object]`: `INSERT ... RETURNING *` con identificadores de `psycopg.sql` y `Jsonb` para las columnas `JSONB`; devuelve la fila completa.
  - `apps/api/pruebas/datos/dos_empresas.py`:
    - `@dataclass(frozen=True) class EmpresaSintetica: id: UUID; nombre_fantasia: str; sucursales: Mapping[str, UUID]; usuarios: Mapping[str, UUID]; filas: Mapping[str, tuple[Mapping[str, object], ...]]; fabrica: ContextoFabrica`.
    - `@dataclass(frozen=True) class DosEmpresas: a: EmpresaSintetica; b: EmpresaSintetica; super_admin_id: UUID; acceso_soporte_a: UUID; acceso_soporte_b: UUID`.
    - `construir_dos_empresas(con: psycopg.Connection[Any], azar: random.Random) -> DosEmpresas` (con la URL de `abasto_migraciones`; no confirma: lo hace quien la llama) y `cargar_dos_empresas(con: psycopg.Connection[Any], azar: random.Random) -> int` (la firma de `CONJUNTOS`: devuelve las filas escritas, o 0 si la empresa A ya existe).
    - Constantes: `NOMBRE_A = "Ferretería Prueba Uno SpA"`, `NOMBRE_B = "Distribuidora Prueba Dos SpA"`, `FILAS_POR_EMPRESA: Mapping[str, tuple[int, int]]` (la tabla de la Step 3).
  - `apps/api/pruebas/utiles_aislamiento.py`: `ROLES_EN_EJECUCION = ("abasto_api", "abasto_worker")`; `TABLAS_CON_EMPRESA: tuple[str, ...]` (`"empresa"` más las tablas de `Base.metadata` con `empresa_id`, en orden alfabético); `@dataclass(frozen=True) class Resultado: valor: object | None; fila: tuple[object, ...] | None; filas: int | None; sqlstate: str | None; mensaje: str` (`valor` y `fila` son la primera columna y la primera fila de un `SELECT`; `filas`, el `rowcount` de una escritura); `contexto(empresa_id: UUID | None, usuario_id: UUID | None, rol: str, sucursales: Literal["todas"] | Sequence[UUID] = "todas", acceso_soporte_id: UUID | None = None, es_plataforma: bool = False, actor_tipo: str = "usuario") -> ContextoC7` (el único lugar de las pruebas que arma un `ContextoC7`); `Abrir = Callable[[], AbstractAsyncContextManager[Any]]`; `de_empresa(motor, ctx) -> Abrir`; `de_plataforma(motor, ctx) -> Abrir`; `sin_contexto(motor) -> Abrir` (abre `motor.connect()` y `begin()` sin fijar nada); `con_variables_sueltas(motor, variables: Mapping[str, str]) -> Abrir` (fija `set_config(<clave>, <valor>, true)`, como lo haría un error de la API que salta `app.fijar_contexto`); `async def intentar(abrir: Abrir, sentencia: Executable) -> Resultado` (siempre deshace: lanza una excepción propia dentro del bloque y la atrapa afuera; un `DBAPIError` se devuelve con `sqlstate` y `mensaje` de `orig.diag.message_primary`); `motor_de_rol(motores: Motores, rol_bd: str) -> AsyncEngine`; `tabla_sa(nombre: str) -> Table`; `filtro_empresa(tabla: str, empresa_id: UUID) -> ColumnElement[bool]` (`id` en `empresa`, `empresa_id` en las demás); `filtro_clave(tabla: str, fila: Mapping[str, object]) -> ColumnElement[bool]` (por la clave primaria del modelo); `fila_nueva(tabla: str, ctx: ContextoFabrica, azar: random.Random) -> dict[str, object]` (la primera fila de la fábrica, con `id` nuevo si la tabla lo tiene).
  - `apps/api/pruebas/catalogo_bd.py`: `tablas_sin_fabrica(con, fabricas: Mapping[str, object]) -> list[Hallazgo]` (regla `tabla_sin_fabrica`; mira el catálogo, no los modelos); `tablas_con_politica_sucursal(con) -> list[str]` (las que tienen una política restrictiva `<t>_sucursal`); `politicas_con_texto_distinto(con_admin, esperadas: Mapping[str, ResumenPoliticas]) -> list[Hallazgo]` (reglas `politica_distinta`, `politica_faltante`, `politica_no_especificada`, `tabla_sin_resumen_en_07` y `esp_sin_texto`; `con_admin` es una conexión de superusuario a una copia desechable).
  - `apps/api/pruebas/utiles_especificacion.py`: `@dataclass(frozen=True) class PoliticaEsperada: tabla: str; nombre: str; sentencia: str`; `@dataclass(frozen=True) class ResumenPoliticas: tabla: str; codigos: tuple[str, ...]; politicas: tuple[PoliticaEsperada, ...]`; `politicas_esperadas(ruta_07: Path, tablas: Iterable[str]) -> dict[str, ResumenPoliticas]` (las tablas que no están en §3.3.5 no aparecen; una variante entre paréntesis sin plantilla lanza `NotImplementedError(f"{tabla}: variante {codigo} de 07 §3.3.5 sin plantilla")`).
  - `infra/ci/importaciones.py`: `marcas_criterio_fuera_de(raiz: Path, prefijos: Sequence[str], carpeta: Path) -> list[tuple[str, str]]` (archivo relativo a `raiz` y nombre de la prueba con una marca `criterio` que empieza con alguno de `prefijos`, fuera de `carpeta`).
  - `infra/seeds/cargar.py`: `CONJUNTOS["dos_empresas"]` y la CLI `uv run --env-file .env python -m infra.seeds.cargar <conjunto> [--semilla N]`, que lee `BD_MIGRACIONES_URL`, usa por defecto `SEMILLA_DATOS_LOCALES` y escribe `Conjunto dos_empresas: <n> filas escritas` (sale con 1 y `Conjunto desconocido: <nombre>` si no está registrado).
  - Fixtures de `apps/api/pruebas/conftest.py`: `plantilla_dos_empresas` (sesión; copia de `base_migrada` donde `construir_dos_empresas` escribe y confirma con `abasto_migraciones`; nadie más se conecta a ella; entrega `(UrlsBase, DosEmpresas)`); `dos_empresas` (sesión, el `DosEmpresas`); `base_dos_empresas` (sesión, copia de la plantilla para todas las pruebas que solo leen o deshacen); `motores_dos_empresas` (sesión, async: `crear_motores(_config_hacia(config_migrada, base_dos_empresas), ClavesPlataforma.por_defecto())`); `base_dos_empresas_desechable` y `motores_dos_empresas_desechable` (por prueba, para las que confirman cambios); `privilegios` (sesión: `Callable[[str, str, str], bool]` con `has_table_privilege(rol, 'abasto.<t>', priv)` leído una vez de `base_dos_empresas`).

- [ ] **Step 1: Escribir las pruebas que fallan de fábricas y conjunto**

```python
# apps/api/pruebas/aislamiento/test_fabricas.py
@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-PRU-002.CA1")
def test_cada_tabla_con_empresa_tiene_fabrica(conexion_migrada) -> None:
    assert tablas_sin_fabrica(conexion_migrada, FABRICAS) == []
    assert set(FABRICAS) == set(TABLAS_CON_EMPRESA)

@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-002.CA1")
def test_tablas_sin_fabrica_detecta_tabla_nueva(conexion_desechable) -> None:
    conexion_desechable.execute("CREATE TABLE abasto.demo_sin_fabrica (id uuid PRIMARY KEY, empresa_id uuid NOT NULL REFERENCES abasto.empresa (id))")
    assert [(h.regla, h.objeto) for h in tablas_sin_fabrica(conexion_desechable, FABRICAS)] == [("tabla_sin_fabrica", "abasto.demo_sin_fabrica")]

@pytest.mark.criterio("RF-PRU-002.CA1")
def test_tipo_sin_regla_pide_fabrica() -> None:
    tabla = Table("demo", MetaData(), Column("id", Uuid, primary_key=True), Column("plazo", postgresql.INTERVAL, nullable=False))
    with pytest.raises(TypeError, match=r"demo\.plazo: tipo INTERVAL sin regla; dale un valor en su fábrica"):
        fila_generada(tabla, {}, random.Random(1))

@pytest.mark.criterio("RF-PRU-002.CA1")
def test_misma_semilla_mismas_filas() -> None:
    fijos = {"rol": "comprador", "vence_en": datetime(2026, 11, 9, 12, tzinfo=UTC)}  # el único timestamptz NOT NULL sin defecto
    assert fila_generada(tabla_sa("invitacion"), fijos, random.Random(7)) == fila_generada(tabla_sa("invitacion"), fijos, random.Random(7))

@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA1")
def test_dos_empresas_llena_cada_tabla(base_dos_empresas, dos_empresas) -> None:
    with psycopg.connect(base_dos_empresas.migraciones) as con:  # abasto_migraciones salta RLS: solo cuenta lo sembrado
        for tabla, (en_a, en_b) in FILAS_POR_EMPRESA.items():
            columna = "id" if tabla == "empresa" else "empresa_id"
            contar = lambda e: con.execute(f"SELECT count(*) FROM abasto.{tabla} WHERE {columna} = %s", (e,)).fetchone()[0]
            assert (contar(dos_empresas.a.id), contar(dos_empresas.b.id)) == (en_a, en_b), tabla
    assert set(FILAS_POR_EMPRESA) == set(TABLAS_CON_EMPRESA)

@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA1")
def test_a_tiene_a1_a2_y_un_encargado_solo_de_a1(base_dos_empresas, dos_empresas) -> None:
    a = dos_empresas.a
    assert set(a.sucursales) == {"A1", "A2"} and set(dos_empresas.b.sucursales) == {"B1"}
    with psycopg.connect(base_dos_empresas.migraciones) as con:
        filas = con.execute(
            "SELECT m.rol, array_agg(ms.sucursal_id) FROM abasto.membresia m JOIN abasto.membresia_sucursal ms ON ms.membresia_id = m.id "
            "WHERE m.usuario_id = %s GROUP BY m.rol", (a.usuarios["encargado_a1"],)).fetchall()
    assert filas == [("encargado_sucursal", [a.sucursales["A1"]])]

@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-002.CA1")
def test_dos_empresas_es_idempotente(base_desechable) -> None:
    with psycopg.connect(base_desechable.migraciones) as con:
        primera = cargar_dos_empresas(con, random.Random(SEMILLA_DATOS_LOCALES))
    with psycopg.connect(base_desechable.migraciones) as con:
        assert cargar_dos_empresas(con, random.Random(SEMILLA_DATOS_LOCALES)) == 0
        assert con.execute("SELECT count(*) FROM abasto.empresa").fetchone() == (2,)
    assert primera == sum(a + b for a, b in FILAS_POR_EMPRESA.values()) + 7 == 39  # 32 filas más los 7 de better_auth."user"
```

```python
# infra/seeds/pruebas/test_cargar.py (nueva) y test_sinteticos.py (cambia la de B0)
@pytest.mark.criterio("RF-ARQ-011.CA3", "RF-PRU-002.CA1")
def test_dos_empresas_registrado() -> None:
    assert set(CONJUNTOS) == {"dos_empresas"}

@pytest.mark.criterio("RF-ARQ-011.CA3")
def test_cargar_sin_conjuntos_devuelve_0() -> None:  # antes exigía CONJUNTOS == {}
    assert "local" not in CONJUNTOS and cargar("postgresql://x@127.0.0.1:1/x", "local", 20261101) == 0
```

`test_misma_semilla_mismas_filas` fija `vence_en` porque `fila_generada` toma `datetime.now(UTC)` en un `timestamptz` sin valor; `creado_en` y `actualizado_en` tienen defecto en la base y el generador no las toca.

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/aislamiento/test_fabricas.py infra/seeds/pruebas -v`
Expected: `ModuleNotFoundError: No module named 'datos.fabricas'` en `test_fabricas.py` y `AssertionError` en `test_dos_empresas_registrado`.

- [ ] **Step 3: Implementar las fábricas, el conjunto y su registro**

`tablas_sin_fabrica` lee `pg_attribute` (las tablas de `abasto` con `empresa_id`, más `empresa`) y devuelve, ordenados, los `Hallazgo("tabla_sin_fabrica", "abasto.<t>", "no tiene fábrica en apps/api/pruebas/datos/fabricas.py")` de las que no están en `fabricas`. `fila_generada` se rige por el tipo de cada `Column` del modelo; nunca escribe `empresa_id` por su cuenta: si la tabla la tiene y no viene en `fijos`, la deja fuera (así la toma `app.empresa_actual()`).

`construir_dos_empresas` hace, en una sola transacción de `abasto_migraciones`:

1. Los 7 usuarios por `better_auth."user"` (`id` texto, `name`, `email`, `"emailVerified" = true`, `"createdAt"`, `"updatedAt"`, `role`), para que `app.espejo_usuario` cree sus filas de `abasto.usuario`: `usuario0001` a `usuario0004@abasto.test` (A: administrador, comprador, encargado de A1, encargado de A2), `usuario0005` y `usuario0006` (B: administrador, encargado de B1) y `usuario0007` (super-admin, `role = 'admin'`). Lee los `usuario.id` por `auth_user_id`.
2. Por empresa, `SELECT app.fijar_contexto(<empresa>, <su administrador>, 'administrador', 'todas', NULL, false, 'usuario', 'dos_empresas')` y luego, en el orden de `Base.metadata.sorted_tables` (que pone `empresa` primero), cada fábrica de `FABRICAS` con `insertar`. Los disparadores corren de verdad (transiciones desde `_nueva`, espejos de `organization` y `member`, `membresia_sucursal` solo para Encargados).
3. El acceso de soporte de A nace `solicitado` (`solicitado_por` = super-admin) y pasa a `autorizado` con un `UPDATE` en el mismo contexto de su Administrador (`autorizado_por` y `autorizado_en` = ahora, `alcance = 'lectura_escritura'`, `duracion_horas = 8`, `vence_en = now() + interval '8 hours'`), que es el camino que acepta `app.validar_autorizacion_soporte`. El de B queda `solicitado`.

Los ids salen del `azar` (misma semilla, mismos ids), y `cargar_dos_empresas` devuelve 0 sin escribir si la empresa A ya existe. Las filas, exactas:

| Tabla | A | B | Fábrica (lo que no inventa el generador) |
|---|---|---|---|
| `empresa` | 1 | 1 | `nombre_fantasia` = `NOMBRE_A` o `NOMBRE_B`; `rut` con `generar_rut` |
| `sucursal` | 2 | 1 | `codigo` y `nombre` `A1`/"Sucursal A1", `A2`/"Sucursal A2", `B1`/"Sucursal B1"; `rol = 'sucursal'`; `region_codigo = 'CL-RM'` |
| `membresia` | 4 | 2 | A: `administrador`, `comprador`, `encargado_sucursal` × 2; B: `administrador`, `encargado_sucursal` |
| `membresia_sucursal` | 2 | 1 | Una por sucursal, con el Encargado de esa sucursal |
| `invitacion` | 1 | 1 | `usuario0008` (A) y `usuario0009` (B), `rol = 'comprador'`, `sucursal_ids = []`, `vence_en = now() + 7 días`, `token_hash` = SHA-256 hexadecimal de 32 bytes del azar, `invitada_por` = su Administrador |
| `plan_asignado` | 1 | 1 | `plan_id` = la versión vigente de `gratis`; `desde = now()` |
| `solicitud_plan_pago` | 1 | 1 | `estado = 'solicitada'`, `origen = 'desde_abasto'`, `contacto_correo` = el de su Administrador |
| `acceso_soporte` | 1 | 1 | `motivo = "Revisión de prueba del aislamiento"`, `alcance = 'lectura'`, `duracion_horas = 8`, `solicitado_por` = super-admin |
| `auditoria` | 1 | 1 | `accion = 'empresa.creada'`, `entidad = 'empresa'`, `entidad_id` = la empresa, `actor_tipo = 'usuario'`, `actor_usuario_id` = su Administrador, `canal = 'web'` |
| `notificacion` | 1 | 1 | `usuario_id` = su Administrador, `evento = 'invitacion.aceptada'`, `texto = "Aviso de prueba"`, `requiere_correo = false` |
| `alerta_plataforma` | 1 | 1 | `tipo = 'limite_alcanzado'`, `estado = 'abierta'`, `detalle = {}` |
| `clave_idempotencia` | 1 | 1 | `usuario_id` = su Administrador, `metodo = 'POST'`, `ruta = '/api/v1/invitaciones'`, `hash_cuerpo` = SHA-256 de `b"{}"`, `estado = 'completada'`, `vence_en = now() + 24 h` |
| `envio_correo` | 1 | 1 | `plantilla = 'invitacion'`, `destinatario` = el correo de su invitación, `estado = 'suprimido_en_pruebas'` |

`infra/seeds/cargar.py` registra `CONJUNTOS["dos_empresas"]` con una función que agrega `RAIZ_REPO / "apps/api/pruebas"` a `sys.path` si falta e importa `datos.dos_empresas.cargar_dos_empresas` al llamarse, no al importar el módulo. `apps/api/pruebas/datos/README.md` dice que `dos_empresas` es la excepción a "los conjuntos del ambiente local no son de esta carpeta" y cómo cargarlo. Las fixtures de `conftest.py` siguen el patrón de `base_migrada` y `base_de_lectura`: la plantilla solo se copia y declara `conexion_admin` para desmontarse antes que ella.

- [ ] **Step 4: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/aislamiento/test_fabricas.py infra/seeds/pruebas -v`
Expected: `7 passed` en `test_fabricas.py` y las de `infra/seeds/pruebas` en verde (`test_dos_empresas_registrado` incluida).

Run: `uv run --env-file .env python -m infra.local.levantar && uv run --env-file .env python -m infra.seeds.cargar dos_empresas && uv run --env-file .env python -m infra.seeds.cargar dos_empresas`
Expected: `Conjunto dos_empresas: 39 filas escritas` y después `Conjunto dos_empresas: 0 filas escritas` (las 32 inserciones de la tabla más los 7 usuarios de `better_auth."user"`; las filas que escriben los espejos y el `UPDATE` que autoriza el acceso de A no se cuentan).

- [ ] **Step 5: Commit**

```bash
git add apps/api/pruebas/datos apps/api/pruebas/utiles_aislamiento.py apps/api/pruebas/conftest.py apps/api/pruebas/catalogo_bd.py apps/api/pruebas/aislamiento/test_fabricas.py infra/seeds
git commit -m "test(aislamiento): fábricas desde los modelos y conjunto sintético dos_empresas"
```

- [ ] **Step 6: Escribir la batería de comportamiento**

`apps/api/pruebas/aislamiento/test_comportamiento.py`. Todas llevan `@pytest.mark.bd`; `rol_bd` recorre `ROLES_EN_EJECUCION` y `tabla` recorre `TABLAS_CON_EMPRESA`. Cada intento corre en su propia transacción y se deshace (`intentar`), así que `base_dos_empresas` nunca cambia; las que confirman cambios usan la base desechable. Donde el rol no tiene el privilegio en la matriz, el resultado esperado es `42501` con "permission denied" en lugar del de RLS: los dos son rechazos de la base, y la prueba dice cuál espera.

```python
def contexto_de_a(d: DosEmpresas, como: str) -> ContextoC7:
    actor = "sistema" if como == "sistema" else "usuario"
    return contexto(d.a.id, d.a.usuarios["administrador"], como, actor_tipo=actor)

def de_soporte(d: DosEmpresas, rol: str = "soporte_lectura", acceso: UUID | None = None) -> ContextoC7:
    return contexto(d.a.id, d.super_admin_id, rol, acceso_soporte_id=acceso or d.acceso_soporte_a, actor_tipo="super_admin")

def contar_de(tabla: str, empresa_id: UUID):
    return select(func.count()).select_from(tabla_sa(tabla)).where(filtro_empresa(tabla, empresa_id))

def rechazo(r: Resultado, con_privilegio: bool) -> None:
    assert r.sqlstate == "42501", r
    assert ("row-level security" if con_privilegio else "permission denied") in r.mensaje, r.mensaje  # clúster con --locale=C

# ---------------------------------------------------------------- CA2: contexto de A
@pytest.mark.criterio("RF-PRU-002.CA2")
@pytest.mark.parametrize("como", ["administrador", "sistema"])
async def test_con_contexto_de_a_no_ve_b(tabla, rol_bd, como, motores_dos_empresas, dos_empresas, privilegios) -> None:
    r = await intentar(de_empresa(motor_de_rol(motores_dos_empresas, rol_bd), contexto_de_a(dos_empresas, como)), contar_de(tabla, dos_empresas.b.id))
    if privilegios(rol_bd, tabla, "SELECT"):
        assert (r.valor, r.sqlstate) == (0, None)
    else:
        rechazo(r, False)

@pytest.mark.criterio("RF-PRU-002.CA2")
async def test_con_contexto_sistema_de_a_ve_lo_sembrado_de_a(tabla, rol_bd, motores_dos_empresas, dos_empresas, privilegios) -> None:
    # Prueba que el 0 de la anterior no es vacío: con rol sistema, A ve todas sus filas sembradas (o el rol no lee la tabla).
    r = await intentar(de_empresa(motor_de_rol(motores_dos_empresas, rol_bd), contexto_de_a(dos_empresas, "sistema")), contar_de(tabla, dos_empresas.a.id))
    if privilegios(rol_bd, tabla, "SELECT"):
        assert r.valor == FILAS_POR_EMPRESA[tabla][0]
    else:
        rechazo(r, False)

@pytest.mark.criterio("RF-PRU-002.CA2")
@pytest.mark.parametrize("como", ["administrador", "sistema"])
async def test_insertar_con_empresa_b_falla(tabla, rol_bd, como, motores_dos_empresas, dos_empresas, privilegios) -> None:
    fila = fila_nueva(tabla, dos_empresas.b.fabrica, random.Random(11))
    r = await intentar(de_empresa(motor_de_rol(motores_dos_empresas, rol_bd), contexto_de_a(dos_empresas, como)), insert(tabla_sa(tabla)).values(fila))
    rechazo(r, privilegios(rol_bd, tabla, "INSERT"))

@pytest.mark.criterio("RF-PRU-002.CA2")
@pytest.mark.parametrize("como", ["administrador", "sistema"])
async def test_actualizar_o_borrar_b_afecta_0_filas(tabla, rol_bd, como, motores_dos_empresas, dos_empresas, privilegios) -> None:
    abrir = de_empresa(motor_de_rol(motores_dos_empresas, rol_bd), contexto_de_a(dos_empresas, como))
    t, columna = tabla_sa(tabla), ("id" if tabla == "empresa" else "empresa_id")
    for fila in dos_empresas.b.filas[tabla]:
        for accion, sentencia in (("UPDATE", update(t).where(filtro_clave(tabla, fila)).values({columna: t.c[columna]})),
                                  ("DELETE", delete(t).where(filtro_clave(tabla, fila)))):
            r = await intentar(abrir, sentencia)
            if privilegios(rol_bd, tabla, accion):
                assert (r.filas, r.sqlstate) == (0, None), (accion, r)
            else:
                rechazo(r, False)

@pytest.mark.criterio("RF-PRU-002.CA2")
@pytest.mark.parametrize("como", ["administrador", "sistema"])
async def test_mover_una_fila_de_a_a_b_falla(tabla, rol_bd, como, motores_dos_empresas, dos_empresas, privilegios) -> None:
    t, columna = tabla_sa(tabla), ("id" if tabla == "empresa" else "empresa_id")
    fila = dos_empresas.a.filas[tabla][0]
    r = await intentar(de_empresa(motor_de_rol(motores_dos_empresas, rol_bd), contexto_de_a(dos_empresas, como)),
                       update(t).where(filtro_clave(tabla, fila)).values({columna: dos_empresas.b.id}))
    if tabla in TABLAS_SOLO_INSERCION and privilegios(rol_bd, tabla, "UPDATE"):
        assert (r.sqlstate, r.mensaje) == ("P0001", "TABLA_SOLO_INSERCION")  # el BEFORE ROW de la Tarea 4 corre antes del WITH CHECK
    else:
        rechazo(r, privilegios(rol_bd, tabla, "UPDATE"))

# ---------------------------------------------------------------- CA3: sin contexto
@pytest.mark.criterio("RF-PRU-002.CA3")
async def test_sin_contexto_0_filas_e_insertar_falla(tabla, rol_bd, motores_dos_empresas, dos_empresas, privilegios) -> None:
    motor = motor_de_rol(motores_dos_empresas, rol_bd)
    r = await intentar(sin_contexto(motor), select(func.count()).select_from(tabla_sa(tabla)))
    assert (r.valor, r.sqlstate) == (0, None)
    fila = {k: v for k, v in fila_nueva(tabla, dos_empresas.a.fabrica, random.Random(12)).items() if k != "empresa_id"}
    rechazo(await intentar(sin_contexto(motor), insert(tabla_sa(tabla)).values(fila)), privilegios(rol_bd, tabla, "INSERT"))
    # El WITH CHECK de RLS corre antes del NOT NULL, así que el rechazo es 42501 y no 23502 (07 RF-BD-004.CA3 dice "falla").

# ---------------------------------------------------------------- CA4: plataforma
VISTA_EN_PLATAFORMA: dict[str, str] = {
    "empresa": "a_y_b", "membresia": "a_y_b", "plan_asignado": "a_y_b", "solicitud_plan_pago": "a_y_b",
    "acceso_soporte": "a_y_b", "alerta_plataforma": "a_y_b",
    "sucursal": "ninguna", "membresia_sucursal": "ninguna", "invitacion": "ninguna",
    "auditoria": "ninguna",            # en plataforma solo las filas con empresa_id nulo (RF-BD-006.CA6)
    "envio_correo": "ninguna",         # ídem (§3.3.5)
    "notificacion": "ninguna",         # solo la bandeja propia del super-admin
    "clave_idempotencia": "ninguna",   # solo las claves del usuario del contexto
}

@pytest.mark.criterio("RF-PRU-002.CA4")
def test_cada_tabla_tiene_su_vista_en_plataforma() -> None:
    assert set(VISTA_EN_PLATAFORMA) == set(TABLAS_CON_EMPRESA)  # una tabla nueva obliga a decir qué ve la plataforma

@pytest.mark.criterio("RF-PRU-002.CA4")
async def test_plataforma_ve_solo_las_tablas_de_plataforma(tabla, rol_bd, motores_dos_empresas, dos_empresas, privilegios) -> None:
    abrir = de_plataforma(motor_de_rol(motores_dos_empresas, rol_bd), contexto(None, dos_empresas.super_admin_id, "plataforma", es_plataforma=True, actor_tipo="super_admin"))
    vistas = [(await intentar(abrir, contar_de(tabla, e))).valor for e in (dos_empresas.a.id, dos_empresas.b.id)]
    esperado = list(FILAS_POR_EMPRESA[tabla]) if VISTA_EN_PLATAFORMA[tabla] == "a_y_b" else [0, 0]
    assert vistas == (esperado if privilegios(rol_bd, tabla, "SELECT") else [None, None])

@pytest.mark.criterio("RF-PRU-002.CA4")
@pytest.mark.parametrize("compartida", ["plan", "configuracion_plataforma", "feriado"])
async def test_compartidas_solo_se_escriben_en_plataforma(compartida, motores_dos_empresas, dos_empresas) -> None:
    fila = FILAS_COMPARTIDAS[compartida]  # plan: copia de la versión vigente de gratis con vigente_desde = mañana y motivo "prueba";
    # configuracion_plataforma: api_pagina_max = 500 con vigente_desde = mañana; feriado: 2099-12-31 "Feriado de prueba" nacional
    api, d = motores_dos_empresas.api, dos_empresas
    en_plataforma = await intentar(de_plataforma(api, contexto(None, d.super_admin_id, "plataforma", es_plataforma=True, actor_tipo="super_admin")), insert(tabla_sa(compartida)).values(fila))
    assert (en_plataforma.filas, en_plataforma.sqlstate) == (1, None)
    for ctx in (contexto_de_a(d, "administrador"), contexto_de_a(d, "sistema")):
        rechazo(await intentar(de_empresa(api, ctx), insert(tabla_sa(compartida)).values(fila)), True)
    rechazo(await intentar(sin_contexto(api), insert(tabla_sa(compartida)).values(fila)), True)

# ---------------------------------------------------------------- CA5: soporte
@pytest.mark.criterio("RF-PRU-002.CA5")
async def test_soporte_vigente_ve_solo_a(tabla, rol_bd, motores_dos_empresas, dos_empresas, privilegios) -> None:
    abrir = de_empresa(motor_de_rol(motores_dos_empresas, rol_bd), de_soporte(dos_empresas))
    r = await intentar(abrir, contar_de(tabla, dos_empresas.b.id))
    if not privilegios(rol_bd, tabla, "SELECT"):
        rechazo(r, False)
        return
    assert (r.valor, r.sqlstate) == (0, None)
    if tabla in ("empresa", "sucursal", "membresia"):  # y sí ve A
        assert (await intentar(abrir, contar_de(tabla, dos_empresas.a.id))).valor == {"empresa": 1, "sucursal": 2, "membresia": 4}[tabla]

@pytest.mark.criterio("RF-PRU-002.CA5")
async def test_soporte_lectura_no_escribe(tabla, rol_bd, motores_dos_empresas, dos_empresas, privilegios) -> None:
    abrir = de_empresa(motor_de_rol(motores_dos_empresas, rol_bd), de_soporte(dos_empresas))
    t, fila = tabla_sa(tabla), dos_empresas.a.filas[tabla][0]
    insercion = await intentar(abrir, insert(t).values(fila_nueva(tabla, dos_empresas.a.fabrica, random.Random(13))))
    if tabla == "auditoria" and privilegios(rol_bd, tabla, "INSERT"):
        assert (insercion.filas, insercion.sqlstate) == (1, None)  # soporte.lectura (RF-BD-021.CA8): decisión de esta tarea
    else:
        rechazo(insercion, privilegios(rol_bd, tabla, "INSERT"))
    columna = "id" if tabla == "empresa" else "empresa_id"
    for sentencia in (update(t).where(filtro_clave(tabla, fila)).values({columna: t.c[columna]}), delete(t).where(filtro_clave(tabla, fila))):
        r = await intentar(abrir, sentencia)
        assert r.filas == 0 or r.sqlstate in ("42501", "P0001"), r  # RF-BD-005.CA5: "fallar o afectar 0 filas"

@pytest.mark.criterio("RF-PRU-002.CA5")
async def test_soporte_vencido_dentro_de_una_transaccion_empezada(rol_bd, base_dos_empresas_desechable, motores_dos_empresas_desechable, dos_empresas) -> None:
    d, motor = dos_empresas, motor_de_rol(motores_dos_empresas_desechable, rol_bd)
    async with sesion_de_empresa(motor, de_soporte(d, "soporte_escritura")) as s:
        assert (await s.execute(contar_de("sucursal", d.a.id))).scalar() == 2
        with psycopg.connect(base_dos_empresas_desechable.migraciones) as otra:   # confirma al salir
            otra.execute("SELECT app.fijar_contexto(%s, %s, 'administrador', 'todas', NULL, false, 'usuario', 'prueba')", (d.a.id, d.a.usuarios["administrador"]))
            otra.execute("UPDATE abasto.acceso_soporte SET vence_en = clock_timestamp() + interval '1 second' WHERE id = %s", (d.acceso_soporte_a,))
        assert (await s.execute(contar_de("sucursal", d.a.id))).scalar() == 2      # aún vigente: se lee en cada sentencia
        await s.execute(text("SELECT pg_sleep(1.2)"))                              # now() de la transacción sigue antes de vence_en
        for tabla in TABLAS_CON_EMPRESA:
            assert (await s.execute(contar_de(tabla, d.a.id))).scalar() == 0, tabla  # clock_timestamp() ya pasó vence_en
    # La base es desechable: que el bloque confirme al salir no afecta a ninguna otra prueba.

# ---------------------------------------------------------------- CA6: Encargado de A1
@pytest.mark.criterio("RF-PRU-002.CA6")
async def test_encargado_de_a1_ve_solo_a1(rol_bd, motores_dos_empresas, dos_empresas, conexion_migrada_dos_empresas) -> None:
    d = dos_empresas
    tablas = tablas_con_politica_sucursal(conexion_migrada_dos_empresas)
    assert "membresia_sucursal" in tablas  # decisión de esta tarea; una tabla S nueva entra sola
    abrir = de_empresa(motor_de_rol(motores_dos_empresas, rol_bd), contexto(d.a.id, d.a.usuarios["encargado_a1"], "encargado_sucursal", [d.a.sucursales["A1"]]))
    for tabla in tablas:
        t, a1 = tabla_sa(tabla), d.a.sucursales["A1"]
        fuera = or_(*[t.c[c].is_not(None) & (t.c[c] != a1) for c in columnas_de_sucursal(t)])
        assert (await intentar(abrir, select(func.count()).select_from(t).where(fuera))).valor == 0, tabla
        dentro = or_(*[t.c[c] == a1 for c in columnas_de_sucursal(t)])
        assert (await intentar(abrir, select(func.count()).select_from(t).where(dentro))).valor >= 1, tabla
    assert (await intentar(abrir, select(func.count()).select_from(tabla_sa("membresia_sucursal")))).valor == 1

@pytest.mark.criterio("RF-PRU-002.CA6")
async def test_encargado_con_lista_vacia_ve_0(rol_bd, motores_dos_empresas, dos_empresas, conexion_migrada_dos_empresas) -> None:
    d = dos_empresas
    abrir = de_empresa(motor_de_rol(motores_dos_empresas, rol_bd), contexto(d.a.id, d.a.usuarios["encargado_a1"], "encargado_sucursal", []))
    for tabla in tablas_con_politica_sucursal(conexion_migrada_dos_empresas):
        assert (await intentar(abrir, select(func.count()).select_from(tabla_sa(tabla)))).valor == 0, tabla

# ---------------------------------------------------------------- CA7: Postgres 17 y roles reales
@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-PRU-002.CA7")
async def test_corre_con_los_roles_reales_y_postgres_17(rol_bd, motores_dos_empresas, dos_empresas) -> None:
    motor = motor_de_rol(motores_dos_empresas, rol_bd)
    r = await intentar(de_empresa(motor, contexto_de_a(dos_empresas, "sistema")), text(
        "SELECT current_user, r.rolbypassrls, r.rolsuper, current_setting('server_version_num')::int / 10000, "
        "(SELECT count(*) FROM pg_tables WHERE schemaname = 'abasto' AND tableowner = current_user) "
        "FROM pg_roles r WHERE r.rolname = current_user"))
    assert r.fila == (rol_bd, False, False, 17, 0)
    assert await revision_actual(motor) == cabeza_esperada()

# ---------------------------------------------------------------- CA8: tres casos del soporte
@pytest.mark.criterio("RF-PRU-002.CA8")
async def test_super_admin_con_rol_de_empresa_y_sin_acceso_no_ve_nada(rol_bd, motores_dos_empresas, dos_empresas) -> None:
    d, motor = dos_empresas, motor_de_rol(motores_dos_empresas, rol_bd)
    r = await intentar(de_empresa(motor, contexto(d.a.id, d.super_admin_id, "administrador", actor_tipo="super_admin")), text("SELECT 1"))
    assert (r.sqlstate, r.mensaje) == ("P0001", "CONTEXTO_INVALIDO")  # (a) primera defensa: fijar_contexto
    sueltas = {"app.empresa_id": str(d.a.id), "app.usuario_id": str(d.super_admin_id), "app.rol": "administrador", "app.sucursal_ids": "todas"}
    for tabla in TABLAS_CON_EMPRESA:                                   # (a) segunda defensa: app.soporte_vigente() en Sp
        assert (await intentar(con_variables_sueltas(motor, sueltas), contar_de(tabla, d.a.id))).valor == 0, tabla

@pytest.mark.criterio("RF-PRU-002.CA8")
async def test_plataforma_no_deja_un_acceso_autorizado(motores_dos_empresas, dos_empresas) -> None:
    d, t = dos_empresas, tabla_sa("acceso_soporte")
    r = await intentar(de_plataforma(motores_dos_empresas.api, contexto(None, d.super_admin_id, "plataforma", es_plataforma=True, actor_tipo="super_admin")),
                       update(t).where(t.c.id == d.acceso_soporte_b).values(estado="autorizado", autorizado_por=d.super_admin_id,
                                                                             autorizado_en=func.now(), vence_en=func.now() + timedelta(hours=1)))
    assert r.sqlstate in ("P0001", "42501"), r  # (b) el disparador (BEFORE) o, si no corre antes, el WITH CHECK de la política de plataforma

@pytest.mark.criterio("RF-PRU-002.CA8")
async def test_acceso_autorizado_por_un_comprador_no_entrega_filas(rol_bd, base_dos_empresas_desechable, motores_dos_empresas_desechable, dos_empresas) -> None:
    d, urls = dos_empresas, base_dos_empresas_desechable
    nuevo = preparar_acceso_solicitado_en_a(urls)  # revoca el de A y crea otro 'solicitado' por el super-admin (contexto del Administrador, abasto_migraciones)
    t, motor = tabla_sa("acceso_soporte"), motor_de_rol(motores_dos_empresas_desechable, rol_bd)
    como_comprador = contexto(d.a.id, d.a.usuarios["comprador"], "comprador")
    autorizar = update(t).where(t.c.id == nuevo).values(estado="autorizado", autorizado_por=d.a.usuarios["comprador"],
                                                        autorizado_en=func.now(), vence_en=func.now() + timedelta(hours=8))
    assert (await intentar(de_empresa(motor, como_comprador), autorizar)).sqlstate == "P0001"  # (c) el disparador lo rechaza
    with psycopg.connect(urls.admin, autocommit=True) as postgres:  # (c) y si la fila llegara igual, por ejemplo por un error futuro:
        postgres.execute("SET session_replication_role = replica")   # apaga los disparadores solo en esta conexión
        postgres.execute("UPDATE abasto.acceso_soporte SET estado = 'autorizado', autorizado_por = %s, autorizado_en = now(), "
                         "vence_en = now() + interval '8 hours' WHERE id = %s", (d.a.usuarios["comprador"], nuevo))
    for tabla in TABLAS_CON_EMPRESA:
        assert (await intentar(de_empresa(motor, de_soporte(d, acceso=nuevo)), contar_de(tabla, d.a.id))).valor == 0, tabla
```

Ayudantes que la Step 8 agrega a `utiles_aislamiento.py` para esta batería: `TABLAS_SOLO_INSERCION = frozenset({"auditoria"})`; `FILAS_COMPARTIDAS: dict[str, dict[str, object]]` (las tres filas del comentario, armadas con `fila_generada` y la versión vigente de `gratis` leída con `abasto_migraciones`); `columnas_de_sucursal(t: Table) -> list[str]` (las que calzan con `^sucursal(_[a-z]+)?_id$`); `preparar_acceso_solicitado_en_a(urls: UrlsBase) -> UUID` (con `abasto_migraciones` y el contexto del Administrador de A: pasa el acceso de A a `revocado` e inserta otro `solicitado` por el super-admin; devuelve su id); y la fixture `conexion_migrada_dos_empresas` (sesión: `abasto_migraciones` a `base_dos_empresas`, en autocommit y solo lectura, para leer el catálogo).

- [ ] **Step 7: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/aislamiento/test_comportamiento.py -v`
Expected: `ImportError: cannot import name 'tablas_con_politica_sucursal' from 'catalogo_bd'`.

- [ ] **Step 8: Implementar los ayudantes y corregir lo que la batería encuentre**

`tablas_con_politica_sucursal` lee `pg_policies` (`policyname = tablename || '_sucursal'` y `permissive = 'RESTRICTIVE'`) en el esquema `abasto`. Con los ayudantes listos, la batería corre contra lo que dejaron las Tareas 2 a 16 (D43). Lo que falle por política, por función o por grant no se arregla en la prueba: se arregla con la revisión de corrección de "Files" (una sola, al final de la cadena), cuyo texto de políticas es el de §3.3.6 (Step 9), y se anota en "Desviaciones". Las tres correcciones que esta tarea anticipa como posibles son las de sus decisiones: `app.soporte_vigente()` con `plataforma`, `empresa_soporte` y `membresia_sucursal_sucursal`.

- [ ] **Step 9: Escribir en 07 el texto de las políticas que no tienen plantilla**

Se agrega a 07, después de §3.3.5, "#### 3.3.6 Texto de las políticas de plataforma y especiales (normativa)", con este SQL. Las plantillas usan `t` como la de RF-BD-005; las demás nombran su tabla. Si una revisión de las Tareas 2 a 5 trae un texto distinto con el mismo efecto (lo dice la batería de la Step 6), en 07 queda el de la revisión y la diferencia se anota aquí; si el efecto es distinto, manda este texto y se corrige la revisión.

```sql
-- Pl: permisiva de plataforma (lectura y escritura). Pu usa el mismo texto (RF-BD-006.CA8)
CREATE POLICY t_plataforma ON abasto.t
  FOR ALL TO abasto_api, abasto_worker
  USING ((SELECT app.es_plataforma()))
  WITH CHECK ((SELECT app.es_plataforma()));

-- Pl-L: permisiva de plataforma solo de lectura
CREATE POLICY t_plataforma_lectura ON abasto.t
  FOR SELECT TO abasto_api, abasto_worker
  USING ((SELECT app.es_plataforma()));

-- G: lectura global (la escritura de cada tabla compartida va abajo)
CREATE POLICY t_lectura_global ON abasto.t
  FOR SELECT TO abasto_api, abasto_worker
  USING (true);

-- Tablas compartidas: solo se escriben en plataforma (RF-BD-006.CA1); plan y configuracion_plataforma solo insertan
CREATE POLICY plan_plataforma ON abasto.plan FOR INSERT TO abasto_api, abasto_worker WITH CHECK ((SELECT app.es_plataforma()));
CREATE POLICY configuracion_plataforma_plataforma ON abasto.configuracion_plataforma FOR INSERT TO abasto_api, abasto_worker WITH CHECK ((SELECT app.es_plataforma()));
CREATE POLICY feriado_plataforma ON abasto.feriado FOR ALL TO abasto_api, abasto_worker USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()));

-- empresa (RF-BD-006.CA2), con Sp para RF-PRU-002.CA8 (a); sin _soporte_borra: nadie tiene DELETE
CREATE POLICY empresa_empresa ON abasto.empresa
  FOR ALL TO abasto_api, abasto_worker
  USING (id = (SELECT app.empresa_actual()) OR (SELECT app.es_plataforma()))
  WITH CHECK (id = (SELECT app.empresa_actual()) OR (SELECT app.es_plataforma()));
CREATE POLICY empresa_soporte ON abasto.empresa AS RESTRICTIVE
  FOR ALL TO abasto_api, abasto_worker
  USING ((SELECT app.soporte_vigente()))
  WITH CHECK ((SELECT app.soporte_vigente()) AND (SELECT app.puede_escribir()));

-- usuario (RF-BD-006.CA5): el propio, el que tiene una membresía visible (el EXISTS respeta la RLS de membresia) o en plataforma
CREATE POLICY usuario_visible ON abasto.usuario
  FOR SELECT TO abasto_api, abasto_worker
  USING (id = (SELECT app.usuario_actual()) OR (SELECT app.es_plataforma())
         OR EXISTS (SELECT 1 FROM abasto.membresia m WHERE m.usuario_id = usuario.id));
CREATE POLICY usuario_propio ON abasto.usuario
  FOR UPDATE TO abasto_api
  USING (id = (SELECT app.usuario_actual()))
  WITH CHECK (id = (SELECT app.usuario_actual()));

-- preferencia_aviso (Up)
CREATE POLICY preferencia_aviso_usuario ON abasto.preferencia_aviso
  FOR ALL TO abasto_api, abasto_worker
  USING (usuario_id = (SELECT app.usuario_actual()))
  WITH CHECK (usuario_id = (SELECT app.usuario_actual()));

-- acceso_soporte (RF-BD-006.CA3), además de E y Sp: plataforma lee, solicita y revoca
CREATE POLICY acceso_soporte_plataforma_lectura ON abasto.acceso_soporte
  FOR SELECT TO abasto_api, abasto_worker USING ((SELECT app.es_plataforma()));
CREATE POLICY acceso_soporte_plataforma_solicita ON abasto.acceso_soporte
  FOR INSERT TO abasto_api
  WITH CHECK ((SELECT app.es_plataforma()) AND estado = 'solicitado' AND solicitado_por = (SELECT app.usuario_actual()));
CREATE POLICY acceso_soporte_plataforma_revoca ON abasto.acceso_soporte
  FOR UPDATE TO abasto_api
  USING ((SELECT app.es_plataforma()))
  WITH CHECK ((SELECT app.es_plataforma()) AND estado = 'revocado');

-- auditoria (RF-BD-006.CA6); la Sp no exige puede_escribir al insertar: el soporte de lectura registra soporte.lectura
CREATE POLICY auditoria_empresa ON abasto.auditoria
  FOR ALL TO abasto_api, abasto_worker
  USING (empresa_id = (SELECT app.empresa_actual()) OR (empresa_id IS NULL AND (SELECT app.es_plataforma())))
  WITH CHECK (empresa_id = (SELECT app.empresa_actual()) OR (empresa_id IS NULL AND (SELECT app.es_plataforma())));
CREATE POLICY auditoria_soporte ON abasto.auditoria AS RESTRICTIVE
  FOR ALL TO abasto_api, abasto_worker
  USING ((SELECT app.soporte_vigente()))
  WITH CHECK ((SELECT app.soporte_vigente()));
CREATE POLICY auditoria_soporte_borra ON abasto.auditoria AS RESTRICTIVE
  FOR DELETE TO abasto_api, abasto_worker
  USING ((SELECT app.puede_escribir()));

-- notificacion, además de E, Sp y U: la bandeja propia del super-admin
CREATE POLICY notificacion_plataforma ON abasto.notificacion
  FOR ALL TO abasto_api, abasto_worker
  USING ((SELECT app.es_plataforma()) AND usuario_id = (SELECT app.usuario_actual()))
  WITH CHECK ((SELECT app.es_plataforma()) AND usuario_id = (SELECT app.usuario_actual()));

-- alerta_plataforma (RF-BD-006.CA4), con Sp y _soporte_borra de la plantilla
CREATE POLICY alerta_plataforma_empresa ON abasto.alerta_plataforma
  FOR ALL TO abasto_api, abasto_worker
  USING ((SELECT app.es_plataforma()) OR (empresa_id = (SELECT app.empresa_actual()) AND (SELECT app.rol_actual()) = 'sistema'))
  WITH CHECK ((SELECT app.es_plataforma()) OR empresa_id = (SELECT app.empresa_actual()));

-- envio_correo: E, Sp y _soporte_borra de la plantilla para las filas con empresa; Pl-L solo para las de empresa nula
CREATE POLICY envio_correo_plataforma_lectura ON abasto.envio_correo
  FOR SELECT TO abasto_api, abasto_worker
  USING (empresa_id IS NULL AND (SELECT app.es_plataforma()));

-- clave_idempotencia, con Sp y _soporte_borra de la plantilla
CREATE POLICY clave_idempotencia_empresa ON abasto.clave_idempotencia
  FOR ALL TO abasto_api, abasto_worker
  USING (usuario_id = (SELECT app.usuario_actual()))
  WITH CHECK (usuario_id = (SELECT app.usuario_actual()) AND empresa_id IS NOT DISTINCT FROM (SELECT app.empresa_actual()));

-- cambio_correo: plataforma, y lectura para los Administradores de las empresas del usuario
CREATE POLICY cambio_correo_plataforma ON abasto.cambio_correo
  FOR ALL TO abasto_api, abasto_worker
  USING ((SELECT app.es_plataforma())) WITH CHECK ((SELECT app.es_plataforma()));
CREATE POLICY cambio_correo_administrador ON abasto.cambio_correo
  FOR SELECT TO abasto_api
  USING ((SELECT app.rol_actual()) = 'administrador' AND EXISTS (SELECT 1 FROM abasto.membresia m WHERE m.usuario_id = cambio_correo.usuario_id));

-- alembic_version (decisión 11 del plan B0)
CREATE POLICY alembic_version_migraciones ON abasto.alembic_version FOR ALL TO abasto_owner USING (true) WITH CHECK (true);
CREATE POLICY alembic_version_lectura ON abasto.alembic_version FOR SELECT TO abasto_api, abasto_worker USING (true);
```

Para las tablas cuya celda de §3.3.5 dice `Esp` sin códigos antes (por ejemplo `envio_correo`), las políticas de plantilla que lleve se escriben aquí con su nombre real (`envio_correo_empresa`, `envio_correo_soporte`, `envio_correo_soporte_borra`, `alerta_plataforma_soporte`, `alerta_plataforma_soporte_borra`, `clave_idempotencia_soporte` y `clave_idempotencia_soporte_borra`, con el texto de E y Sp de RF-BD-005), porque la prueba toma solo de §3.3.6 las de una tabla Esp.

- [ ] **Step 10: Escribir las pruebas que fallan del texto de las políticas**

```python
# apps/api/pruebas/aislamiento/test_texto_politicas.py
def esperadas_de(con) -> dict[str, ResumenPoliticas]:
    tablas = [n for (n,) in con.execute("SELECT relname FROM pg_class c JOIN pg_namespace s ON s.oid = c.relnamespace "
                                        "WHERE s.nspname = 'abasto' AND c.relkind IN ('r', 'p') ORDER BY 1").fetchall()]
    return politicas_esperadas(RUTA_07, tablas)

@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-001.CA1")
def test_politicas_iguales_a_07(conexion_desechable) -> None:
    assert politicas_con_texto_distinto(conexion_desechable, esperadas_de(conexion_desechable)) == []

@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA1")
def test_detecta_expresion_distinta(conexion_desechable) -> None:
    conexion_desechable.execute("DROP POLICY sucursal_empresa ON abasto.sucursal; CREATE POLICY sucursal_empresa ON abasto.sucursal "
                                "FOR ALL TO abasto_api, abasto_worker USING (true) WITH CHECK (true)")
    assert pares(politicas_con_texto_distinto(conexion_desechable, esperadas_de(conexion_desechable))) == [("politica_distinta", "abasto.sucursal.sucursal_empresa")]

@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA1")
def test_detecta_politica_de_mas_y_de_menos(conexion_desechable) -> None:
    conexion_desechable.execute("CREATE POLICY sucursal_extra ON abasto.sucursal FOR SELECT TO abasto_api USING (true); "
                                "DROP POLICY sucursal_soporte_borra ON abasto.sucursal")
    assert pares(politicas_con_texto_distinto(conexion_desechable, esperadas_de(conexion_desechable))) == [
        ("politica_faltante", "abasto.sucursal.sucursal_soporte_borra"), ("politica_no_especificada", "abasto.sucursal.sucursal_extra")]

@pytest.mark.bd
@pytest.mark.objetos_rotos
@pytest.mark.criterio("RF-PRU-001.CA1")
def test_detecta_tabla_sin_resumen_en_07(conexion_desechable) -> None:
    conexion_desechable.execute("CREATE TABLE abasto.demo_sin_resumen (id uuid PRIMARY KEY); ALTER TABLE abasto.demo_sin_resumen ENABLE ROW LEVEL SECURITY")
    assert ("tabla_sin_resumen_en_07", "abasto.demo_sin_resumen") in pares(politicas_con_texto_distinto(conexion_desechable, esperadas_de(conexion_desechable)))

@pytest.mark.bd
@pytest.mark.criterio("RF-PRU-001.CA1")
def test_la_forma_del_texto_no_cuenta(conexion_desechable) -> None:
    reescrita = PoliticaEsperada("sucursal", "sucursal_empresa", "create policy sucursal_empresa on abasto.sucursal for all\n to abasto_worker,abasto_api\n"
                                 "  using (empresa_id=(select app.empresa_actual())) with check (empresa_id = (SELECT app.empresa_actual()))")
    resumen = esperadas_de(conexion_desechable)["sucursal"]
    otras = tuple(p for p in resumen.politicas if p.nombre != "sucursal_empresa")
    assert politicas_con_texto_distinto(conexion_desechable, {"sucursal": replace(resumen, politicas=(reescrita, *otras))}) == []

@pytest.mark.criterio("RF-PRU-001.CA1")
def test_plantillas_de_rf_bd_005_por_codigo(tmp_path: Path) -> None:
    resumen = politicas_esperadas(RUTA_07, ["membresia_sucursal", "plan_asignado"])
    assert [p.nombre for p in resumen["membresia_sucursal"].politicas] == [
        "membresia_sucursal_empresa", "membresia_sucursal_soporte", "membresia_sucursal_soporte_borra", "membresia_sucursal_sucursal"]
    assert resumen["plan_asignado"].codigos == ("E", "Sp", "Pl") and resumen["plan_asignado"].politicas[-1].nombre == "plan_asignado_plataforma"
    assert "abasto.membresia_sucursal" in resumen["membresia_sucursal"].politicas[0].sentencia and " abasto.t " not in resumen["membresia_sucursal"].politicas[0].sentencia

@pytest.mark.criterio("RF-PRU-001.CA1")
def test_esp_sin_texto_es_hallazgo(tmp_path: Path) -> None:
    copia = tmp_path / "07.md"
    copia.write_text(RUTA_07.read_text(encoding="utf-8").replace("CREATE POLICY preferencia_aviso_usuario", "-- quitada"), encoding="utf-8")
    assert politicas_esperadas(copia, ["preferencia_aviso"])["preferencia_aviso"].politicas == ()
```

`test_esp_sin_texto_es_hallazgo` solo comprueba el lado de la lectura; el hallazgo `("esp_sin_texto", "abasto.preferencia_aviso")` lo produce `politicas_con_texto_distinto` cuando un resumen con el código `Esp` llega sin políticas, y lo cubre `test_politicas_iguales_a_07` mientras §3.3.6 esté completa. `pares` es el mismo ayudante de `test_roles_y_privilegios.py`, movido a `catalogo_bd.py`.

- [ ] **Step 11: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/aislamiento/test_texto_politicas.py -v`
Expected: `ImportError: cannot import name 'politicas_esperadas' from 'utiles_especificacion'`.

- [ ] **Step 12: Implementar la lectura de 07 y la comparación**

`politicas_esperadas` lee con `tabla_markdown(ruta_07, "3.3.5 Políticas por tabla (resumen normativo)")` la columna "Tabla" (una celda puede nombrar varias tablas entre comillas invertidas) y la columna "Políticas". Los códigos son los elementos separados por comas, desde el principio y mientras sean uno de `E`, `Sp`, `S`, `H`, `U`, `Uc`, `Ns`, `Pl`, `Pl-L`, `Pu`, `G` o `Esp`, quitando lo que sigue a un paréntesis o a dos puntos (`Esp (Up): …` y `Esp: E y Sp …` dan `Esp`); el primer elemento que no lo es (`más una permisiva …`) corta la lista. Las plantillas salen de los bloques `sql` de RF-BD-005 (E, Sp con `_soporte` y `_soporte_borra`, S, H, U y Ns, según el comentario `-- <código>:` que las precede) y de §3.3.6 (Pl, Pl-L, G; Pu toma la de Pl). Al instanciar se reemplaza `abasto.t` por `abasto.<tabla>`, `t_` al comienzo del nombre por `<tabla>_` y `t.` por `<tabla>.`. Las variantes entre paréntesis: `S (\`columna\`)` cambia `sucursal_id` por esa columna; `S (\`expresión\`)` usa la expresión en `USING` y `WITH CHECK`; `H (\`padre\`)` cambia `padre` y `padre_id`; cualquier otra lanza `NotImplementedError`. A la lista se suman, siempre, las sentencias de §3.3.6 cuyo `ON abasto.<tabla>` nombra esa tabla.

`politicas_con_texto_distinto` recibe una conexión de superusuario en autocommit. Por cada tabla de `abasto` con RLS: si no está en `esperadas`, `tabla_sin_resumen_en_07`; si tiene `Esp` y ninguna sentencia, `esp_sin_texto`; si no, en `with con.transaction(force_rollback=True)` ejecuta cada sentencia con el nombre cambiado a `<nombre>__esperada` y compara, en `pg_policies`, `permissive`, `sorted(roles)`, `cmd`, `qual` y `with_check` de la esperada con los de la real. Devuelve, ordenados, `politica_distinta` (con el campo que difiere en `detalle`), `politica_faltante` y `politica_no_especificada`.

Con la comparación en verde contra §3.3.6, cada diferencia que quede es una de dos: de forma (se deja en 07 el texto de la revisión, Step 9) o de efecto (revisión de corrección). Se corre `uv run alembic -c apps/api/alembic.ini check` después de una revisión de corrección.

- [ ] **Step 13: Ver que pasan**

Run: `uv run pytest apps/api/pruebas/aislamiento/test_comportamiento.py apps/api/pruebas/aislamiento/test_texto_politicas.py -v`
Expected: `355 passed` en `test_comportamiento.py` (con las 13 tablas de `TABLAS_CON_EMPRESA` y los 2 roles: 4 pruebas × 13 × 2 × 2 contextos = 208; 26 de `ve_lo_sembrado`; 26 sin contexto; 1 + 26 + 3 de plataforma; 26 + 26 + 2 de soporte; 2 + 2 del Encargado; 2 de CA7; 2 + 1 + 2 de CA8) y `7 passed` en `test_texto_politicas.py`. Si una tabla nueva llega antes de unir esta tarea, cada prueba por tabla suma 2 o 4 casos y `FILAS_POR_EMPRESA` y `VISTA_EN_PLATAFORMA` la nombran.

- [ ] **Step 14: Commit**

```bash
git add apps/api/pruebas docs/requerimientos/07-modelo-de-datos-y-api.md
git add apps/api/migraciones/versions  # solo si hubo revisión de corrección
git commit -m "test(aislamiento): batería de comportamiento con dos empresas y texto de las políticas contra 07"
```

- [ ] **Step 15: Escribir las pruebas que fallan de roles, pieza y cobertura**

```python
# apps/api/pruebas/aislamiento/test_roles_y_privilegios.py (se agregan)
TABLAS_BETTER_AUTH = {"user", "session", "account", "verification", "organization", "member", "invitation", "jwks", "rateLimit", "bloqueo_ingreso"}
PRIVILEGIOS_DE_TABLA = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER")

def privilegios_efectivos(con, rol: str, esquema: str) -> set[tuple[str, str]]:
    return set(con.execute(
        "SELECT c.relname, p FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace, unnest(%s::text[]) p "
        "WHERE n.nspname = %s AND c.relkind IN ('r', 'p', 'v', 'm') AND has_table_privilege(%s, c.oid, p)",
        (list(PRIVILEGIOS_DE_TABLA), esquema, rol)).fetchall())

@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-SEG-002.CA3")
def test_cada_rol_en_su_esquema_con_better_auth_poblado(conexion_migrada) -> None:
    tablas = {n for (n,) in conexion_migrada.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'better_auth'").fetchall()}
    assert tablas == TABLAS_BETTER_AUTH
    assert {t for t, p in privilegios_efectivos(conexion_migrada, "abasto_auth", "better_auth") if p == "SELECT"} == TABLAS_BETTER_AUTH
    for esquema in ("abasto", "app"):
        assert privilegios_efectivos(conexion_migrada, "abasto_auth", esquema) == set(), esquema
        assert conexion_migrada.execute("SELECT has_schema_privilege('abasto_auth', %s, 'USAGE')", (esquema,)).fetchone() == (False,)
    assert conexion_migrada.execute("SELECT count(*) FROM pg_proc f JOIN pg_namespace n ON n.oid = f.pronamespace "
                                    "WHERE n.nspname = 'app' AND has_function_privilege('abasto_auth', f.oid, 'EXECUTE')").fetchone() == (0,)
    for rol in ("abasto_api", "abasto_worker"):
        assert privilegios_efectivos(conexion_migrada, rol, "better_auth") == set(), rol
        assert conexion_migrada.execute("SELECT has_schema_privilege(%s, 'better_auth', 'USAGE')", (rol,)).fetchone() == (False,)

@pytest.mark.bd
@pytest.mark.esquema_vigente
@pytest.mark.criterio("RF-SEG-002.CA4")
def test_respaldo_solo_lee_y_los_duenos_no_inician_sesion(conexion_migrada) -> None:
    roles = dict(conexion_migrada.execute("SELECT rolname, rolcanlogin FROM pg_roles WHERE rolname IN ('abasto_owner', 'abasto_puerta', 'abasto_respaldo')").fetchall())
    assert roles == {"abasto_owner": False, "abasto_puerta": False, "abasto_respaldo": True}
    assert conexion_migrada.execute("SELECT 'default_transaction_read_only=on' = ANY(rolconfig) FROM pg_roles WHERE rolname = 'abasto_respaldo'").fetchone() == (True,)
    for esquema in ESQUEMAS_ABASTO:  # abasto, app, better_auth y procrastinate
        assert {p for _, p in privilegios_efectivos(conexion_migrada, "abasto_respaldo", esquema)} <= {"SELECT"}, esquema
    assert conexion_migrada.execute("SELECT count(*) FROM pg_class c JOIN pg_roles r ON r.oid = c.relowner "
                                    "WHERE r.rolname = 'abasto_puerta' AND c.relkind IN ('r', 'p', 'v', 'm', 'S')").fetchone() == (0,)
```

```python
# apps/api/pruebas/calidad/test_roles_por_pieza.py
@pytest.mark.criterio("RF-SEG-002.CA5")
def test_la_web_solo_conoce_su_url_de_base() -> None:
    textos = {r: r.read_text(encoding="utf-8") for r in (RAIZ_REPO / "apps/web/src").rglob("*.ts*")}
    variables = {v for t in textos.values() for v in re.findall(r"\bBD_[A-Z_]+_URL\b", t)}
    assert variables <= {"BD_WEB_URL"}
    prohibidos = re.compile(r"postgres(ql)?://|\b(service_role|abasto_api|abasto_worker|abasto_migraciones|abasto_respaldo|abasto_owner)\b")
    # anon y authenticated quedan fuera de la expresión: son palabras comunes en textos y tipos; los cubre RF-SEG-008.CA3 en la base.
    assert [str(r.relative_to(RAIZ_REPO)) for r, t in textos.items() if prohibidos.search(t)] == []
```

```python
# apps/api/pruebas/aislamiento/test_cobertura_de_aislamiento.py
@pytest.mark.criterio("RF-PRU-003.CA7")
def test_pruebas_de_aislamiento_viven_en_su_carpeta() -> None:
    assert marcas_criterio_fuera_de(RAIZ_REPO, ("RF-PRU-001.", "RF-PRU-002.", "RF-PRU-003."), RAIZ_REPO / "apps/api/pruebas/aislamiento") == [
        ("infra/ci/pruebas/test_flujos.py", "test_aislamiento_sin_tolerancia")]  # comprueba el flujo, no la base: es la única excepción

@pytest.mark.criterio("RF-PRU-003.CA7")
def test_aislamiento_corre_toda_la_carpeta_sin_filtros() -> None:
    assert [o.comando for o in ordenes_de("aislamiento", base="origin/main")] == [("uv", "run", "--frozen", "pytest", "apps/api/pruebas/aislamiento")]
    pasos = yaml.safe_load((RAIZ_REPO / ".github/workflows/verificaciones.yml").read_text(encoding="utf-8"))["jobs"]["aislamiento"]["steps"]
    assert [p["run"] for p in pasos if "pytest" in p.get("run", "")] == ["uv run pytest apps/api/pruebas/aislamiento"]
```

Las demás pruebas de RF-SEG-002 no cambian y se cierran porque corren sobre la cabeza de B1: CA1 (`test_roles_sql.py`), CA2 y CA6 (`test_roles_y_privilegios.py`), CA3 (las de la matriz) y CA5 (`test_cada_pieza_con_su_rol` de la API y el trabajador). `test_secretos_de_despliegue_solo_en_principal` suma `"RF-SEG-002.CA4"` a su marca: es la parte de CA4 que dice dónde viven las credenciales de `abasto_migraciones` y `abasto_respaldo`, ajustada por D5 de B0.

- [ ] **Step 16: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/aislamiento/test_roles_y_privilegios.py apps/api/pruebas/aislamiento/test_cobertura_de_aislamiento.py apps/api/pruebas/calidad/test_roles_por_pieza.py -v`
Expected: `ImportError: cannot import name 'marcas_criterio_fuera_de' from 'infra.ci.importaciones'`; con esa función escrita, las dos de roles pasan o muestran el privilegio que sobra (y entonces es un error de las Tareas 1 a 5 que se corrige con la revisión de corrección y su fila en `matriz_grants.csv`).

- [ ] **Step 17: Implementar `marcas_criterio_fuera_de`**

Recorre con `ast` los `test_*.py` bajo `raiz` (sin `.local`, `node_modules` ni `.venv`), busca en cada función `test_*` un decorador `pytest.mark.criterio(...)` con un argumento literal que empiece con alguno de `prefijos`, y devuelve `(archivo relativo, nombre)` de los que no están bajo `carpeta`, ordenados. Va junto a `llamadas_a`.

- [ ] **Step 18: Ver que pasan y correr todo**

Run: `uv run pytest apps/api/pruebas/aislamiento/test_roles_y_privilegios.py apps/api/pruebas/aislamiento/test_cobertura_de_aislamiento.py apps/api/pruebas/calidad/test_roles_por_pieza.py infra/ci/pruebas/test_flujos.py -v`
Expected: las 2 nuevas de roles, las 2 de cobertura y la de la web en verde, junto con las que ya había en esos archivos.

Run: `uv run pytest apps/api/pruebas/aislamiento && uv run python -m infra.ci.verificar_local`
Expected: la carpeta `aislamiento` entera en verde, con 0 `skipped`, 0 `xfailed` y 0 `deselected` en la línea final, y la última línea `Verificaciones locales en verde`.

- [ ] **Step 19: Commit**

```bash
git add apps/api/pruebas infra/ci/importaciones.py infra/ci/pruebas/test_flujos.py
git commit -m "test(aislamiento): cierra RF-SEG-002 sobre el esquema de B1 y exige que la batería corra completa"
```
