# Confianza y versión gratuita — especificación técnica

- Fecha: 2026-11-25
- Rama: `cliente/confianza` (worktree `C:/dev/abasto-wt/confianza`), base `3c61125`.
- Cabeza de Alembic de partida: `a1c4e7b0d3f6` (20261124_1000_borrado_de_empresa).
- Alcance: las 7 decisiones del fundador del 25-11-2026, repartidas en 6 tareas que se hacen **en este orden**: T1 → T6.

## 0. Reglas que valen para todas las tareas

1. **Abasto calcula, Abastín conversa.** Todo número (cantidad, monto, cobertura, ahorro, quiebres, frecuencia) sale del motor
   (`packages/engine`) o de la BD. Abastín solo lo lee con herramientas y lo cuenta en palabras. Ninguna herramienta de Abastín
   calcula ni escribe sin confirmación de la persona.
2. **La persona siempre aprueba.** Nada se compra solo. Toda pantalla de sugerencias y de orden muestra la leyenda fija
   `Abasto sugiere, tú decides: nada se pide sin tu aprobación.`
3. **Aislamiento (RLS) intacto.** Las tablas nuevas o cambiadas llevan `empresa_id` y política RLS igual a la de sus vecinas.
   Toda consulta nueva corre con el contexto de empresa (`contexto.py`); las pruebas de `apps/api/pruebas/aislamiento` se
   amplían con cada ruta nueva (una empresa no ve ni cambia proveedores, simulaciones ni ahorros de otra).
4. **Compatibilidad con main.** El código de `main` debe seguir pasando contra el esquema nuevo:
   - Solo se **agregan** columnas, nulas o con `DEFAULT`; nada se borra ni se renombra; los `CHECK` solo se **amplían**.
   - Las reglas nuevas que podrían romper a main (p. ej. "rojo exige marcar provisional") se hacen cumplir en la aplicación,
     no en la BD.
   - `@pytest.mark.cabeza_propia` solo en pruebas que fijan deliberadamente la lista de revisiones o columnas.
5. **Una sola cabeza de Alembic, sin revisiones merge.** Cadena de esta rama:

   | Tarea | Archivo | revision | down_revision |
   |---|---|---|---|
   | T1 | `20261125_1000_c2e4a6b8d0f1_historia_minima.py` | `c2e4a6b8d0f1` | `a1c4e7b0d3f6` |
   | T2 | `20261125_1100_d3f5b7c9e1a2_gratis_para_siempre.py` | `d3f5b7c9e1a2` | `c2e4a6b8d0f1` |
   | T3 | `20261125_1200_e4a6c8e0f2b3_ficha_de_proveedor.py` | `e4a6c8e0f2b3` | `d3f5b7c9e1a2` |

   T4, T5 y T6 **no** llevan migración (usan tablas existentes y cálculos a pedido). Si alguna terminara necesitándola, se
   encadena desde `e4a6c8e0f2b3` con el mismo patrón.
6. **Datos sintéticos solamente.** Pruebas y semillas usan empresas, productos y proveedores inventados (p. ej. "Ferretería
   Demo", "Proveedor Uno"). Nunca nombres de clientes reales ni claves reales.
7. **Textos** en español de Chile, cortos, para dueños de pymes. Los textos de este documento son los definitivos salvo que
   digan "ejemplo".
8. **Pruebas.** Un proceso pesado a la vez. Python por carpeta: `sh infra/local/py.sh -m pytest <carpeta>`. mypy sobre todo
   (incluye pruebas), ruff. Web: `npm run prueba -w apps/web` del área tocada, lint y tipos; `npm run tipos:api` si cambia la API.
9. **Números elegidos por Claude.** Donde el fundador no dio un número, se fija uno y se marca **(elegido por Claude,
   ajustable)**. Todos los del motor viven en `Configuracion` (`arbol.py`) y se cambian con una nueva versión de
   `configuracion_motor` (`configuracion_desde` ya ignora claves desconocidas y usa el valor por defecto si falta la clave, así
   que main no se rompe).

---

## T1. Historia mínima y topes de seguridad

### Objetivo
Que el motor no sugiera cantidades con datos insuficientes, que en rojo sea conservador y exija "entiendo que es
provisional", que avise en amarillo que no ve la temporada, y que nunca sugiera compras desproporcionadas.

### Reglas (por producto × sucursal)

| Historia de ventas | Banda | Comportamiento |
|---|---|---|
| < 30 días corridos con datos | `sin_datos` | `sugerido = 0`, motivo `SIN_DATOS`. Excepción: si la persona fijó `piso` o `minimo_fijo` con política de alcance producto, se respeta (es su decisión) y se marca igual `SIN_DATOS` como bandera. |
| 1 a < 3 meses | rojo | Estimación provisional conservadora: cobertura tope `rojo_cobertura_max_dias_habiles = 20` (elegido por Claude, ajustable) y `sugerido ≤ rojo_tope_mes_mayor = 1,0 ×` el mes de mayor venta (elegido por Claude, ajustable). `es_referencial = true`. Para entrar a una orden la persona marca "Entiendo que es provisional". |
| 3 a < 12 meses | amarillo | Cálculo normal + bandera `SIN_TEMPORADA` con el texto de temporada. |
| ≥ 12 meses | verde (si cumple el resto del semáforo actual) | Completo, con estacionalidad. |

Topes para **todas** las bandas (después de redondeo y monto mínimo, antes de la explicación):

- **Tope por mes mayor:** `sugerido ≤ tope_multiplo_mes_mayor × mes_mayor`, con `tope_multiplo_mes_mayor = 3,0`
  (elegido por Claude, ajustable). `mes_mayor` = mayor venta mensual (unidades base) de los últimos 12 meses depurados (la serie
  de 12 meses que ya arma `motor.py`). Si recortar deja la cantidad bajo el MOQ, `sugerido = 0` y motivo
  `TOPE_BAJO_MINIMO_PROVEEDOR`.
- **Tope de cobertura 90 días corridos:** `tope_cobertura_dias_corridos = 90` (pedido del fundador). Se convierte a días
  hábiles con el calendario de la sucursal (días hábiles entre `fecha_datos` y `fecha_datos + 90`). Si la cobertura resultante
  supera el tope, se baja `sugerido` al mayor múltiplo que lo respete; si ni el MOQ lo respeta, `sugerido = 0` y motivo
  `COBERTURA_SOBRE_TOPE`. `alerta_cobertura_max_dias_habiles` existente se mantiene como alerta.
- Los topes **no aplican** a `contra_pedido` con pedido del cliente comprometido (la cantidad la pidió un cliente).
- El ajuste manual (`ajustar`) sigue permitiendo cualquier cantidad: la persona decide. Si su ajuste pasa un tope, se guarda con
  la bandera `TOPE_SUPERADO_POR_TI` y la pantalla lo dice.

### Archivos e interfaces

`packages/engine/src/abasto_motor/arbol.py`
```python
# Configuracion: claves nuevas
sin_datos_min_dias_corridos: int = 30
rojo_cobertura_max_dias_habiles: float = 20        # elegido por Claude, ajustable
rojo_tope_mes_mayor: float = 1.0                   # elegido por Claude, ajustable
tope_multiplo_mes_mayor: float = 3.0               # elegido por Claude, ajustable
tope_cobertura_dias_corridos: int = 90

# EntradaFila: campos nuevos (con valor por defecto para no romper llamadas existentes)
historia_dias: int = 0              # días corridos entre la primera venta cargada y fecha_datos
mes_mayor_unidades: float = 0.0     # máximo de la serie de 12 meses depurada
dias_habiles_tope_cobertura: float | None = None  # 90 corridos en hábiles de esa sucursal

BANDAS_HISTORIA: Final = ("sin_datos", "rojo", "amarillo", "verde")
def banda_historia(e: EntradaFila, cfg: Configuracion) -> str: ...
def aplicar_topes(fila: dict[str, Any], e: EntradaFila, cfg: Configuracion) -> dict[str, Any]: ...
```
- `TEXTO_MOTIVO` agrega:
  - `SIN_DATOS`: `Me faltan datos; súbeme más meses.`
  - `PROVISIONAL_ROJO`: `Estimación provisional: con menos de 3 meses de ventas pido poco, solo para unos días.`
  - `COBERTURA_SOBRE_TOPE`: `Con esto tendrías más de 90 días de stock: no lo sugiero.`
  - `TOPE_BAJO_MINIMO_PROVEEDOR`: `El mínimo del proveedor es más de lo prudente para lo que vendes: no lo sugiero; decide tú.`
- `TEXTO_BANDERA` (explicacion.py) y `ORDEN_BANDERAS` agregan:
  - `SIN_TEMPORADA`: `Sin un año completo de ventas no veo la temporada.`
  - `TOPE_MES_MAYOR`: `Recorté la cantidad: nunca sugiero más de {n} veces tu mejor mes ({mes_mayor} u.).`
  - `TOPE_COBERTURA`: `Recorté la cantidad para no pasar de 90 días de stock.`
  - `TOPE_SUPERADO_POR_TI`: `Pediste más que el tope prudente. Es tu decisión.`
- `calcular_fila`: devuelve además `banda_historia: str`, `historia_dias: int`, `mes_mayor_unidades: float`,
  `tope_aplicado: str | None` (`"mes_mayor" | "cobertura" | None`), `sugerido_antes_de_tope: float`.
- `motor.py::calcular`: calcula `historia_dias`, `mes_mayor_unidades` y `dias_habiles_tope_cobertura` al armar `EntradaFila`;
  llama `aplicar_topes` después de `aplicar_monto_minimo` (Paso 13) y antes de `explicar`. Si el tope baja una línea que
  participaba del relleno de monto mínimo, se recalcula el resumen `monto_minimo` del proveedor (una pasada, sin bucle).
- `explicacion.py`: paso nuevo `TOPES` (solo si `tope_aplicado`), con valores `sugerido_antes_de_tope`, `mes_mayor_unidades`,
  `tope_multiplo_mes_mayor`, `cobertura`.

`apps/api/src/abasto_api/compras/servicio.py`
- `insertar_resultados`: guarda `banda_historia`, `historia_meses`, `historia_dias`, `semaforo_motivos`, `tope_aplicado`.
- `armar_ordenes(sesion, seleccion=None, *, origen="abasto", provisionales_entendidas: Sequence[UUID] = ())`:
  una sugerencia con `es_referencial = true` entra a la orden **solo** si su id está en `provisionales_entendidas`; si no,
  queda fuera y se devuelve en `pendientes_provisional: list[UUID]`. Sin selección (armar todo) las rojas nunca entran solas.
  Firma de retorno: `ResultadoArmado(ordenes: list[UUID], pendientes_provisional: list[UUID])` (dataclass nueva; la ruta
  adapta su respuesta sin quitar el campo actual).
- Las líneas creadas así quedan con `orden_compra_linea.provisional_entendida = true`.
- Abastín (`origen="abastin"`) **nunca** marca provisionales: las deja en `pendientes_provisional`.

`apps/api/src/abasto_api/compras/cargas_previas.py`
- `analizar`: para cargas de ventas calcula `meses_cubiertos: int`, `desde: date`, `hasta: date` y
  `aviso_meses: Literal["ok","ideal","corto","muy_corto"]` (≥ 24 ideal, 12–23 ok, 1–11 corto, < 1 muy_corto). Se guarda en
  `carga_previa.analisis` (JSONB existente, sin migración).

`apps/api/src/abasto_api/rutas/compras.py`
- `POST /ordenes`: cuerpo agrega `provisionales_entendidas: list[UUID] = []`; respuesta agrega `pendientes_provisional`.
- `Sugerencia` y `SugerenciaDetalle` agregan `banda_historia`, `historia_meses`, `tope_aplicado`.

Web
- `datos/Revision.tsx`: bajo la vista previa de ventas, aviso según `aviso_meses`:
  - `ideal`: `Recibí {n} meses de ventas. Con eso veo bien la temporada.`
  - `ok`: `Recibí {n} meses de ventas. Sirve; con 24 meses vería mejor la temporada.`
  - `corto`: `Recibí solo {n} meses de ventas. Para sugerir bien necesito 12 (ideal 24). Puedo seguir, pero mis números serán provisionales.`
  - `muy_corto`: `Recibí menos de un mes de ventas. Así no puedo sugerir cantidades: súbeme al menos 12 meses (ideal 24).`
- `arranque/catalogo.ts` (paso donde Abastín pide la planilla de ventas): texto `Súbeme 12 meses de ventas, ideal 24. Con menos igual te ayudo, pero te aviso qué números son provisionales.`
- `sugerencias/Lista.tsx`: etiqueta por banda (`Sin datos`, `Provisional`, `Sin temporada`); en rojo, casilla
  `Entiendo que es provisional` que habilita su selección para la orden; leyenda "Abasto sugiere, tú decides…".
- `sugerencias/[id]/page.tsx`: muestra el paso `TOPES` y la banda.

### Migración T1 (`c2e4a6b8d0f1_historia_minima`)
- `abasto.resultado_motor` ADD: `banda_historia text NULL CHECK (banda_historia IN ('sin_datos','rojo','amarillo','verde'))`,
  `historia_meses smallint NULL`, `historia_dias integer NULL`, `semaforo_motivos text[] NULL`,
  `tope_aplicado text NULL CHECK (tope_aplicado IN ('mes_mayor','cobertura'))`.
- `abasto.orden_compra_linea` ADD `provisional_entendida boolean NOT NULL DEFAULT false`.
- Sin cambios de RLS (columnas en tablas que ya la tienen). Downgrade: DROP de las columnas.

### Pruebas que lo demuestran
- `packages/engine/pruebas/test_historia_minima.py` (nueva):
  - 20 días de ventas → `sugerido == 0`, motivo `SIN_DATOS`, texto exacto.
  - 20 días + política producto con `minimo_fijo=5` → respeta 5, bandera `SIN_DATOS`.
  - 2 meses → banda rojo, `cobertura ≤ 20` días hábiles, `sugerido ≤ mes_mayor`.
  - 6 meses → amarillo, bandera `SIN_TEMPORADA`.
  - 14 meses con temporada → verde, sin `SIN_TEMPORADA`.
  - Pico de demanda sintético que haría pedir 10× el mes mayor → recortado a 3×, `tope_aplicado == "mes_mayor"`.
  - MOQ que deja 150 días → `sugerido == 0`, motivo `COBERTURA_SOBRE_TOPE`.
  - Contra pedido comprometido no se recorta.
  - Propiedad (hypothesis si ya está en el repo; si no, tabla de casos): para cualquier entrada, `sugerido ≤ 3 × mes_mayor` o
    `sugerido == 0` salvo contra pedido.
- `test_pureza.py` sigue pasando (motor sin BD).
- API `apps/api/pruebas/cuentas/test_historia_minima_api.py`: `armar_ordenes` sin marcar deja la roja en
  `pendientes_provisional`; marcada entra con `provisional_entendida = true`; Abastín nunca la incluye.
- `test_carga_robusta.py` (ampliar): `aviso_meses` para 0,5 / 6 / 13 / 25 meses.
- Web: `Revision.dom.test.tsx` (los 4 avisos), `Lista` (casilla provisional habilita la selección).

### Riesgos
- **Datos existentes:** corridas viejas tienen las columnas nuevas en NULL; la web trata NULL como "sin información" y no muestra
  etiqueta. La próxima corrida las llena.
- **Compatibilidad con main:** main no conoce las columnas nuevas (todas nulas o con default). `armar_ordenes` de main sigue
  incluyendo rojas: aceptable, no rompe esquema.
- **Monto mínimo:** recortar después del relleno puede dejar un proveedor bajo su mínimo; se recalcula el resumen y la pantalla
  dice "no llegas al mínimo" (motivo existente).
- **Productos nuevos (Paso 2):** hoy reciben mínimo provisional; con la regla < 30 días pasan a `SIN_DATOS` salvo mínimo fijado
  por la persona. Es el pedido del fundador; se documenta en el texto del motivo.

---

## T2. Versión gratuita para siempre y límites que no bloquean

### Objetivo
Reemplazar la "prueba gratis de 30 días" por un plan **Gratis para siempre** con límites suaves, y dejar Premium para lo que
necesita integraciones.

### Plan Gratis (nueva versión de la fila `gratis`)
| Límite | Valor | Clave |
|---|---|---|
| Sucursales | 1 | `limite_sucursales` (existe) |
| Usuarios | 2 | `limite_usuarios` (existe) |
| Productos | 300 | `limite_productos` (existe; hoy `contador_cero` → contar de verdad) |
| Proveedores | 10 | `limite_proveedores` (nueva) |
| Cargas de Excel al mes | 4 | `limite_cargas_mes` (nueva) |
| Mensajes con Abastín al mes | 100 | `limite_mensajes_abastin_mes` (nueva) |
| Historial visible | 3 meses | `historial_meses` (nueva) |
| Tope IA US$ | se mantiene el valor vigente del plan gratis | `ia_tope_mensual_usd` |

Funciones: `onboarding_conversacional = true`; `red_multisucursal`, `conectores`, `canales_mensajeria`, `portal_b2b`,
`envio_pedidos_proveedor` (nueva) = `false`. Premium (`pago`) y Corporativo: límites nuevos en NULL (= sin límite práctico),
`envio_pedidos_proveedor = true`. **No se crea "probar Premium 14 días"** ni nada parecido.

### Comportamiento al llegar a un límite (nunca se pierden datos)
- **Productos (300):** la carga guarda todos los productos. El motor calcula sugerencias para los 300 de mayor valor de venta
  anual (orden determinista: valor desc, código asc); el resto queda con motivo `FUERA_DEL_PLAN` y sugerido 0. Texto:
  `Tu plan gratis calcula 300 productos (los que más vendes). Este quedó fuera; con Premium entran todos.`
- **Proveedores (10):** se guardan todos. Los productos de proveedores más allá de los 10 de mayor compra anual entran igual al
  cálculo si caben en los 300 (el límite de proveedores solo afecta la **ficha completa** de T3: frecuencia óptima y ayuda de
  Abastín solo para 10). Texto: `Tu plan gratis optimiza 10 proveedores. Los demás se guardan y siguen en tus sugerencias.`
- **Cargas (4/mes):** cuentan las `carga_previa` confirmadas en el mes (hora de America/Santiago) de tipo **ventas o productos**.
  Las cargas de **solo stock no cuentan** (tener el stock al día es lo esencial) (elegido por Claude, ajustable). La quinta se
  analiza y se guarda como `lista`; confirmar devuelve 200 con `confirmada=false` y aviso, y la carga queda esperando (no se
  borra) hasta el mes siguiente o hasta pasar a Premium. Texto: `Ya usaste tus 4 cargas de este mes. Guardé el archivo: lo
  confirmo el {fecha} o al tiro si pasas a Premium. Tu stock lo puedes seguir subiendo sin límite.`
- **Mensajes (100/mes):** se cuentan `abasto.mensaje` con `rol='usuario'` del mes. Desde el 101 el mensaje se guarda, **no se
  llama a la IA**, y Abastín responde un texto fijo (rol `sistema`): `Llegamos a los 100 mensajes de este mes en el plan gratis.
  Tus sugerencias, órdenes y datos siguen funcionando igual. El {fecha} vuelvo a conversar, o antes con Premium.`
  Las herramientas y pantallas no dependen de Abastín.
- **Historial (3 meses):** solo se **filtra la vista** (listas de órdenes, cargas, indicadores, gráficos de ventas, simulación
  de T5 si pide más). La BD conserva todo y **el motor usa la historia completa** (necesita 12–24 meses). Texto al pie de esas
  pantallas: `Ves los últimos 3 meses. Guardamos todo tu historial; con Premium lo ves completo.`
- **Sucursales y usuarios:** se mantiene el 409 `LIMITE_PLAN_EXCEDIDO` (agregar una sucursal o un usuario no es lo básico), con
  el texto actual de `TEXTO_LIMITE_ALCANZADO`.
- Cada cruce de límite registra el evento existente `empresa.limite_alcanzado` (una vez por mes y clave).

### Archivos e interfaces

`apps/api/src/abasto_api/planes.py`
```python
class ClaveLimite(StrEnum):
    ...  # existentes
    LIMITE_PROVEEDORES = "limite_proveedores"
    LIMITE_CARGAS_MES = "limite_cargas_mes"
    LIMITE_MENSAJES_ABASTIN_MES = "limite_mensajes_abastin_mes"
    HISTORIAL_MESES = "historial_meses"

class ClaveFuncion(StrEnum):
    ...  # existentes
    ENVIO_PEDIDOS_PROVEEDOR = "envio_pedidos_proveedor"

PLAN_DE_ALTA: Final = "gratis"           # antes "prueba"

@dataclass(frozen=True)
class Cupo:
    clave: ClaveLimite
    limite: int | None    # None = sin límite
    usado: int
    alcanzado: bool
    texto: str | None     # texto visible si alcanzado

async def cupo_suave(sesion: AsyncSession, clave: ClaveLimite, n: int = 1) -> Cupo: ...
async def desde_historial(sesion: AsyncSession) -> date | None: ...   # None = sin filtro
```
- `cupo_suave` **nunca lanza**: devuelve el estado y registra el evento. `verificar_cupo` (409) se mantiene para sucursales y
  usuarios.
- Contadores reales con `registrar_contador`: productos (activos), proveedores, cargas del mes (confirmadas, tipos
  ventas/productos), mensajes del mes (rol usuario). `LIMITE_PRODUCTOS` deja `contador_cero`.
- `prueba_vencida` devuelve siempre `False` para planes distintos de `prueba` (ya es así); tras la migración nadie queda en
  `prueba`, así `_exigir_prueba_vigente` queda inerte. Se deja el código (compatibilidad con main) con un comentario
  "inerte desde 2026-11-25" y se borra en una rama futura.
- `resumen_c6` / `GET /plan`: agregan `cupos: list[Cupo]` con los 7 topes.

Puntos de uso
- `compras/cargas_previas.py::confirmar`: `cupo_suave(LIMITE_CARGAS_MES)` antes de confirmar tipos ventas/productos.
- `abastin/conversaciones.py` / `rutas/abastin.py POST /mensajes`: `cupo_suave(LIMITE_MENSAJES_ABASTIN_MES)` antes de llamar a
  la IA; si alcanzado, respuesta fija sin IA.
- `compras/motor_entrada.py::leer_entrada`: recibe `limite_productos: int | None` y marca los excedentes con
  `politica = Politica(modo=NO_COMPRAR, motivo="FUERA_DEL_PLAN")`. Motor: `TEXTO_MOTIVO["FUERA_DEL_PLAN"]` y Paso 15 lo respeta.
- Lecturas con historial: `compras/indicadores.py`, `rutas/compras.py` (órdenes), `rutas/cargas.py` (lista), venta mensual del
  detalle: filtro `>= desde_historial()`.
- `empresas/crear.py`: alta en `gratis` sin `vence_en`.
- `admin/comando.py`: retirar `pasar-gratis-a-prueba` (queda un comando que responde "ya no existe: todas las empresas están
  en Gratis para siempre").
- `correo/plantillas.py`: nueva plantilla `bienvenida_gratis` (asunto `Bienvenido a Abasto`, cuerpo: `Tu cuenta gratis ya está
  lista, sin fecha de término. Sube tus ventas y Abastín te ayuda con el primer pedido.`). `bienvenida_prueba`,
  `prueba_por_vencer` y `prueba_vencida` se dejan registradas pero **no se envían** (correos_ciclo deja de programarlas).
  Regenerar `apps/web/src/lib/correo.plantillas.generado.json` (`--exportar`) y `apps/api/pruebas/datos/correo_casos.json`
  (`--casos`).
- `trabajos/correos_ciclo.py`: el evento de alta envía `bienvenida_gratis`; `envios_del_dia` ya no programa por vencer/vencida;
  el resumen del fundador cambia `pruebas_por_vencer` por `empresas_en_limite` (cuántas tocaron algún tope este mes).
- `rutas/precios.py`: deja de exponer `prueba_dias` (se mantiene la clave en la respuesta con `null` por compatibilidad web
  vieja durante una versión).
- Panel del fundador (`plataforma/panel.py`, `rutas/panel_fundador.py`, `plataforma/resumen.py`): quitar "extender prueba" de la
  interfaz; la ruta responde 410 con `La prueba de 30 días ya no existe.`

Web (textos)
- `lib/planes.ts`: `PRUEBA` → `GRATIS = { titulo: "Gratis para siempre", detalle: "1 sucursal, 2 usuarios, 300 productos, 10
  proveedores. Sin tarjeta y sin fecha de término.", accion: "/registro", boton: "Crear cuenta gratis" }`. Botones de Premium y
  Corporativo: `Hablemos` / `Contratar` (sin "prueba").
- Premium (texto): `Abastín envía y carga tus pedidos al proveedor y a sus portales, WhatsApp, avisos por correo y WhatsApp,
  conexión con Bsale y Defontana, y sin límites prácticos.`
- `Portada.tsx`: preguntas frecuentes `¿Es gratis de verdad?` → `Sí. El plan Gratis no vence. Pagas solo si quieres que Abastín
  envíe tus pedidos, use WhatsApp o se conecte con tu sistema.` y `¿Qué pasa si llego a un límite?` → `Nada se bloquea ni se
  borra. Abastín te avisa y lo esencial sigue funcionando.`
- `app/page.tsx` metadata: `Gratis para siempre, sin medio de pago`.
- `registro/page.tsx`: `Parte gratis, sin fecha de término.`
- `Bienvenida.tsx` / `crear-empresa/page.tsx`: quitar `prueba_dias`; texto `Tu cuenta es gratis para siempre.`
- `(app)/layout.tsx`: `AvisoPrueba` → `AvisoLimite` (solo aparece si algún cupo está alcanzado, con su texto); etiqueta
  `Gratis`.
- `plan/page.tsx`: tabla "Lo que usas" con los 7 cupos (`{usado} de {limite}`) y bloque "Lo que agrega Premium".
- `lib/entrada.ts`, `lib/plataforma.ts`, `plataforma/*`: quitar estado de prueba; tipos regenerados.
- `abastin/instrucciones.py`: agregar "Si un cupo del plan está alcanzado, dilo una vez, con el texto que entrega la
  herramienta, y recuerda que lo esencial sigue funcionando."

### Migración T2 (`d3f5b7c9e1a2_gratis_para_siempre`)
1. `abasto.plan` ADD `limite_proveedores integer NULL`, `limite_cargas_mes integer NULL`,
   `limite_mensajes_abastin_mes integer NULL`, `historial_meses integer NULL`,
   `envio_pedidos_proveedor boolean NOT NULL DEFAULT false` (con `CHECK (x IS NULL OR x >= 0)`). La tabla es de solo inserción:
   ADD COLUMN no dispara el trigger `plan_prohibir_cambio`.
2. Rehacer `app.limites_validos(jsonb)` agregando las 4 claves nuevas (lista blanca ampliada; las 4 viejas siguen válidas).
3. Datos: carpeta `migraciones/datos/20261125_gratis_para_siempre/` con `planes.json` (filas nuevas `gratis`, `pago`,
   `corporativo` con `vigente_desde = VIGENTE_DESDE_GRATIS_PARA_SIEMPRE` en `migraciones/utiles.py` y motivo `Gratis para
   siempre: límites suaves; Premium agrega envío al proveedor`) y `configuracion_plataforma.json` (`prueba_dias` se conserva
   sin uso). Carga con `insertar_si_no_existe` + `sembrar_configuracion`, cambiando de rol como el patrón existente
   (`RESET ROLE` … `SET ROLE abasto_owner`).
4. Paso de empresas: para cada `plan_asignado` vigente con `plan_codigo='prueba'` (vencida o no): cerrar la fila y abrir una con
   `gratis`, `vence_en NULL`, motivo `Paso a Gratis para siempre (2026-11-25)`, conservando `limites_propios`. Registrar en
   auditoría con actor sistema. Idempotente.
5. **No** se quita `prueba` de `ck_plan_codigo_valido` (main aún la usa al dar de alta).
- Downgrade: borra columnas y filas de la carpeta nueva; **no** devuelve empresas a prueba (se documenta: pérdida de vence_en
  aceptada).

### Pruebas que lo demuestran
- `apps/api/pruebas/planes/test_gratis_para_siempre.py` (nueva): alta queda en `gratis` sin vencimiento; empresa en `prueba`
  vencida pasa a `gratis` y deja de estar en solo lectura; 5.ª carga de ventas no se confirma pero queda `lista`; carga de solo
  stock no cuenta; mensaje 101 no llama a la IA (doble de IA con contador = 0) y se guarda; 301 productos → el de menor valor
  `FUERA_DEL_PLAN`; historial filtra a 3 meses y la BD conserva todo; el motor recibe 24 meses aunque la vista muestre 3.
- `pruebas/planes/test_c6.py`, `test_cupo_concurrente.py`: ampliar con las claves nuevas (sin relajar el bloqueo de fila).
- `pruebas/cuentas/test_prueba_30_dias.py`: se reescribe como `test_sin_prueba.py` (alta sin vencer, extensión → 410,
  comando retirado).
- `pruebas/migraciones`: subida y bajada de `d3f5b7c9e1a2`; `app.limites_validos` acepta las claves nuevas y rechaza una inventada.
- `pruebas/correo/test_correos_ciclo.py` + casos dorados regenerados; `test_siembra.py` con la carpeta nueva.
- `pruebas/aislamiento`: los contadores nuevos solo cuentan la empresa del contexto.
- `pruebas/calidad/test_c6_estatico.py` sigue pasando (solo `planes.py` lee plan).
- Web: `Portada.test.tsx`, `Bienvenida.dom.test.tsx`, `layout.test.tsx`, `plan/pagina.test.tsx` actualizados; una prueba que
  busca "30 días" en `apps/web/src` (excluyendo generados) y falla si aparece.

### Riesgos
- **Compatibilidad con main:** main sigue creando empresas en `prueba` con vencimiento (válido en el CHECK) y su
  `_exigir_prueba_vigente` funciona; main lee `plan` con columnas explícitas, las nuevas no lo afectan. Verificar con la prueba
  de compatibilidad que `test_prueba_30_dias.py` de main pasa contra el esquema nuevo.
- **Datos existentes:** empresas con más de 300 productos o 10 proveedores no pierden nada: se calcula el subconjunto y se avisa.
- **Costo de IA:** el texto fijo del mensaje 101 no consume IA; el tope en USD sigue como segunda barrera.
- **Concurrencia de cupos:** `cupo_suave` cuenta con la misma transacción que la escritura; dos cargas simultáneas pueden dejar
  5 confirmadas (aceptable, es suave). Sucursales/usuarios siguen con bloqueo de fila.

---

## T3. Módulo de proveedores, costo de pedir y frecuencia óptima

### Objetivo
Una ficha por proveedor con todos sus datos, indicador de lo que falta, ayuda guiada de Abastín que solo guarda tras
confirmación, y con el costo de pedir: frecuencia óptima por proveedor y ahorro de pedir así.

### Datos de la ficha
| Campo | Columna | Estado |
|---|---|---|
| Nombre de contacto | `contacto_nombre text` | nueva |
| Teléfono de contacto | `contacto_telefono text` | nueva |
| Correo de pedidos | `correo_pedidos` | existe |
| Canal / WhatsApp / portal | `canal_pedido`, `whatsapp_pedidos`, `portal_url` | existen |
| Plazo de entrega (días corridos) | `plazo_declarado_dias_corridos` | existe |
| Días en que se pide | `dias_pedido smallint[]` (ISO 1–7) | existe |
| Días en que despacha | `dias_despacho smallint[]` | nueva |
| Cada cuántos días hábiles se pide | `cada_dias_habiles` | existe |
| Monto mínimo | `monto_minimo_clp` | existe |
| Mínimo y múltiplo por defecto | `moq_defecto`, `multiplo_defecto` | existen |
| Forma de envío | `forma_envio text CHECK IN ('despacho','retiro')` | nueva |
| **Costo de pedir** (flete o costo de ir a buscar, por pedido) | `costo_flete_clp` | existe; se **reusa** con el nombre visible "Costo de pedir". Opcional, lo ingresa la persona. |
| Importado | `es_importado` | existe |
| Productos que provee | `producto_proveedor` | existe (lista; edición de MOQ/múltiplo/principal) |

Decisión: no se crea `costo_pedir_clp` aparte; `costo_flete_clp` ya significa "costo por pedido" en el Paso 13 y main lo usa
igual. La ayuda en pantalla: `Lo que te cuesta cada pedido: el flete, o lo que gastas en ir a buscarlo (bencina, tiempo,
peajes). Abasto no puede calcularlo: si lo pones, te digo cada cuánto conviene pedir.`

### Indicador de datos faltantes
Función pura en API `compras/proveedores.py::faltantes(p) -> list[Faltante]` con `Faltante(campo, importancia: "necesario" |
"util", texto)`. Necesarios: plazo, días de pedido o cada cuántos días, canal con su dato (correo/WhatsApp/portal). Útiles:
monto mínimo, costo de pedir, contacto, días de despacho, forma de envío. Puntaje `completo_pct` = necesarios×2 + útiles,
normalizado a 0–100. Texto en lista: `Faltan {n} datos` / `Completo`.

### Frecuencia óptima (motor, función pura)
`packages/engine/src/abasto_motor/frecuencia.py` (nuevo):
```python
@dataclass(frozen=True)
class EntradaFrecuencia:
    proveedor_id: str
    sucursal_id: str
    costo_pedir_clp: float | None       # costo_flete_clp
    valor_anual_clp: float              # Σ dd_anual_i × costo_i de sus productos con compra
    costo_mantener_anual: float         # Configuracion.costo_mantener_anual (0,25)
    dias_habiles_anio: float            # del calendario de la sucursal
    revision_actual_dias_habiles: float | None   # cada_dias_habiles, o la observada (mediana entre OC de 6 meses)
    ciclo_minimo_dias_habiles: float | None      # de cantidades.ciclo_minimo (RF-MOT-106)
    dias_pedido: tuple[int, ...]

@dataclass(frozen=True)
class Frecuencia:
    proveedor_id: str
    sucursal_id: str
    estado: str                    # "ok" | "falta_costo_pedir" | "sin_compras" | "sin_actual"
    revision_optima_dias_habiles: float | None
    pedidos_al_anio_optimo: float | None
    costo_anual_actual_clp: float | None   # K·N_act + h·V·R_act/2
    costo_anual_optimo_clp: float | None
    ahorro_anual_clp: float | None         # max(0, actual − óptimo)
    formula: str                           # simbólica
    formula_con_numeros: str

def frecuencia_optima(e: EntradaFrecuencia, cfg: Configuracion) -> Frecuencia: ...
```
- Fórmula (EOQ en tiempo): `R* = √(2·K / (h·V))` años, con `K` costo de pedir, `h` costo de mantener anual (fracción), `V` valor
  anual de compra. En días hábiles: `R* × dias_habiles_anio`.
- Ajustes, en orden: `R* ≥ ciclo_minimo` (no pedir tan seguido que no se llegue al mínimo); `R*` entre
  `frecuencia_min_dias_habiles = 1` y `frecuencia_max_dias_habiles = 60` (elegido por Claude, ajustable); redondeo al ritmo de
  `dias_pedido` (si pide lunes y jueves, R se redondea a múltiplos de los intervalos posibles 2,5 / 5 / 10…; regla simple:
  múltiplo de `5 / len(dias_pedido)` días hábiles).
- Costo anual con revisión R: `C(R) = K·(H/R) + h·V·R/(2H)` (H = días hábiles del año, R en días hábiles).
- Sin `K` → `estado="falta_costo_pedir"` y sin números (la pantalla lo pide). Sin compras → `"sin_compras"`.
- Consolidación: si dos proveedores comparten `forma_envio='retiro'` y dirección no se modela, **no** se consolida entre
  proveedores en esta versión; "consolidar" = juntar los pedidos de un mismo proveedor en la frecuencia óptima. (Documentar
  como siguiente paso.)
- `motor.py::calcular` agrega `entrada.frecuencias: list[Frecuencia]` al resultado (o función aparte
  `calcular_frecuencias(entrada, filas)` llamada después de `calcular`; se elige la segunda para no tocar la firma de
  `calcular`). El motor **no** cambia `cada_dias_habiles` solo: lo sugiere; la persona lo acepta en la ficha.

### API
`apps/api/src/abasto_api/compras/proveedores.py` (nuevo) y `rutas/proveedores.py` (nuevo; las rutas actuales de
`rutas/comprador.py` se mantienen):
- `GET /api/v1/proveedores/{id}/ficha` → `FichaProveedor` (todos los campos de la tabla + `faltantes` + `completo_pct` +
  `frecuencia: Frecuencia | None` + `productos: list[ProductoDeProveedor]` (id, código, nombre, moq, múltiplo, es_principal)).
- `PATCH /api/v1/proveedores/{id}` con `CambioProveedor` (todos opcionales; validaciones: plazo 0–365, días 1–7 sin repetir,
  montos ≥ 0, teléfono formato chileno flexible, `forma_envio` en la lista) + `origen: Literal["persona","abastin_confirmado"]`.
  Permiso `proveedores.editar`. Auditoría `proveedor.cambiar` con antes/después y origen.
- `POST /api/v1/proveedores/{id}/frecuencia/aceptar` → guarda `cada_dias_habiles = revision_optima` (redondeado), auditoría
  `proveedor.frecuencia_aceptada`.
- `PATCH /api/v1/proveedores/{id}/productos/{producto_id}` (moq, múltiplo, es_principal).
- `GET /api/v1/proveedores` agrega `completo_pct` y `n_faltantes`.
- `compras/planillas.py` planilla "proveedores": columnas opcionales nuevas `costo_pedir`, `contacto`, `telefono`,
  `dias_despacho`, `forma_envio` (las viejas siguen igual).
- Límite de T2: ficha completa (frecuencia y ayuda de Abastín) solo para los 10 proveedores de mayor compra en el plan gratis;
  los demás muestran `Tu plan gratis optimiza 10 proveedores…` pero se editan igual.

### Abastín: ayuda guiada con confirmación
- Herramienta nueva **de solo lectura** `proponer_datos_proveedor(proveedor_id, respuestas: dict)` en `abastin/herramientas.py`:
  valida con el mismo esquema `CambioProveedor`, **no escribe**, y devuelve `PropuestaProveedor(proveedor_id, cambios: dict,
  errores: list[str])`.
- Herramienta `ver_faltantes_proveedor(proveedor_id)` → `faltantes` (lectura).
- El chat muestra la propuesta como tarjeta `Esto voy a guardar en {proveedor}:` con cada campo y botones `Guardar` /
  `Corregir`. `Guardar` llama `PATCH /proveedores/{id}` con `origen="abastin_confirmado"` desde la web, con la sesión de la
  persona. Sin clic no se guarda nada.
- Preguntas guiadas (orden por `faltantes`, una por mensaje): `¿Cuántos días se demora {proveedor} en entregarte desde que le
  pides?`, `¿Qué días le haces pedidos?`, `¿Tiene monto mínimo de compra?`, `¿Cuánto te cuesta cada pedido? (el flete, o ir a
  buscarlo). Si no sabes, lo dejamos para después.`, `¿Te lo despachan o lo vas a buscar?`, `¿Con quién hablas allá y a qué
  número?`
- `arranque/catalogo.ts` OB10–OB13: pasan a abrir esta conversación por proveedor (y guardar vía el mismo PATCH tras
  confirmar), cerrando el TODO existente.

### Web
- `proveedores/page.tsx`: lista con nombre, `Faltan {n} datos` / `Completo`, plazo, canal, costo de pedir; botón `Completar con
  Abastín`.
- `proveedores/[id]/page.tsx` (nueva): ficha en secciones (Contacto, Pedidos y despacho, Condiciones, Costo de pedir,
  Productos), indicador de faltantes, bloque "Cada cuánto conviene pedir": `Hoy pides cada {actual} días hábiles. Con un costo
  de pedir de {K}, conviene cada {optimo}. Ahorrarías unos {ahorro} al año.` + botón `Usar esta frecuencia` + `¿Por qué?`
  (fórmula simbólica y con números). Sin K: `Pon tu costo de pedir y te digo cada cuánto conviene pedir.`

### Migración T3 (`e4a6c8e0f2b3_ficha_de_proveedor`)
- `abasto.proveedor` ADD `contacto_nombre text NULL CHECK (char_length ≤ 120)`, `contacto_telefono text NULL CHECK
  (char_length ≤ 30)`, `dias_despacho smallint[] NULL CHECK (dias_despacho <@ ARRAY[1,2,3,4,5,6,7]::smallint[])`,
  `forma_envio text NULL CHECK (forma_envio IN ('despacho','retiro'))`.
- `COMMENT ON COLUMN abasto.proveedor.costo_flete_clp IS 'Costo de pedir: flete o costo de ir a buscar, por pedido. Lo ingresa
  la persona.'`
- Acciones de auditoría nuevas en `auditoria/acciones.py` (si la lista vive en la BD como CHECK, ampliarlo aquí).
- Downgrade: DROP columnas.

### Pruebas que lo demuestran
- `packages/engine/pruebas/test_frecuencia.py`: caso de libro (K=10.000, V=12.000.000, h=0,25, H=250 → R* = √(20.000 / 3.000.000) año ≈ 0,0816 año ≈ 20,4 días hábiles);
  `C(R*) ≤ C(R)` para R en una grilla; respeta ciclo mínimo y máximo 60; sin K → `falta_costo_pedir`; ahorro nunca negativo;
  fórmula con números coincide con los valores; pureza (sin BD).
- API `apps/api/pruebas/cuentas/test_ficha_proveedor.py`: PATCH valida y audita con origen; aceptar frecuencia cambia
  `cada_dias_habiles`; `faltantes` correcto; Abastín `proponer_datos_proveedor` **no** cambia la BD (comparar antes/después);
  planilla con `costo_pedir` llena `costo_flete_clp`.
- Aislamiento: empresa B no lee ni cambia ficha de empresa A (404), ni vía la herramienta de Abastín.
- Migraciones: subida/bajada de `e4a6c8e0f2b3`.
- Web: `proveedores/[id]` (faltantes, bloque de frecuencia con y sin K), tarjeta de propuesta de Abastín (Guardar llama el
  PATCH; Corregir no).

### Riesgos
- **Compatibilidad con main:** columnas nuevas nulas; main sigue usando `/correo` y `/canal`. `costo_flete_clp` mantiene su
  significado.
- **Datos existentes:** proveedores sin costo de pedir quedan en `falta_costo_pedir`; nada cambia en sus sugerencias.
- **Seguridad del chat:** Abastín no tiene herramienta que escriba; la escritura exige sesión de la persona y permiso.
- **Frecuencia y plazo:** cambiar `cada_dias_habiles` cambia la revisión del motor en la próxima corrida; la pantalla lo avisa:
  `Desde tu próximo cálculo, las sugerencias usarán esta frecuencia.`

---

## T4. "¿Por qué esta cantidad?" y selector de modelo con vista previa

### Objetivo
Cada sugerencia muestra modelo, fórmula simbólica y con números, y los datos usados. La persona puede cambiar el modelo por
producto o grupo viendo antes cantidad, monto y días de cobertura de cada modelo; queda registrado que fue su decisión.

### Motor
`packages/engine/src/abasto_motor/explicacion.py`
```python
FORMULA_POR_MODO: Final[dict[str, str]] = {
    "periodico":     "Q = S − IP;  S = d·(R + L) + SS;  SS = z·σ·√(R + L)",
    "minimo_maximo": "si IP ≤ s: Q = S − IP;  s = d·L + SS;  S = s + lote",
    "minimo_fijo":   "si IP < mínimo: Q = mínimo − IP",
    "contra_pedido": "Q = pedidos de clientes − IP",
    "no_comprar":    "Q = 0",
}
@dataclass(frozen=True)
class DatosUsados:
    meses_ventas: int; dias_ventas: int; banda_historia: str
    plazo_dias_habiles: float; fuente_plazo: str; fuente_plazo_texto: str; n_recepciones_plazo: int
    stock: float; transito: float; comprometido: float
    semaforo: str; semaforo_motivos: list[str]
def formula(f: Mapping[str, Any]) -> dict[str, str]:   # {"simbolica": ..., "con_numeros": ...}
def datos_usados(f: Mapping[str, Any]) -> DatosUsados: ...
```
- Las fórmulas se copian del docstring de `arbol.py` (fuente única: el docstring pasa a citar `FORMULA_POR_MODO`). Variantes
  Poisson usan `S = Poisson⁻¹(CSL; λ)`; la variante se elige con `f["distribucion"]`.
- `con_numeros` usa solo valores de `f` (RNF-MOT-004: no recalcula), formateados es-CL con `n` y `pesos`.
- `explicar` agrega los pasos `FORMULA` y `DATOS_USADOS` al inicio de `explicacion_pasos`.

`packages/engine/src/abasto_motor/vista_modelos.py` (nuevo)
```python
@dataclass(frozen=True)
class OpcionModelo:
    modo: str; sugerido: float; monto_clp: float; cobertura_dias_habiles: float | None
    cobertura_dias_corridos: float | None; motivo: str; es_actual: bool; es_del_motor: bool
    bloqueado: str | None   # texto si el modo no aplica (p. ej. crítico sin alcance producto)
def opciones_de_modelo(e: EntradaFila, cfg: Configuracion, politica_actual: Politica) -> list[OpcionModelo]: ...
```
- Llama `calcular_fila` con `Politica(modo=X, origen_modo="producto")` para los 5 modos sobre la **misma** `EntradaFila`, y
  aplica `aplicar_topes` de T1 (la vista previa muestra lo que realmente se sugeriría). `minimo_fijo` sin valor usa el piso o
  el mínimo provisional y lo dice.
- Para grupo: la API agrega por producto (sumas de monto, cobertura mediana).

### API
- `compras/modelos.py` (nuevo):
  - `vista_previa_modelos(sesion, producto_ids: list[UUID] | None, proveedor_id: UUID | None, segmento: str | None) ->
    VistaModelos` (sin guardar nada, igual que `filas_de_prueba`; reutiliza `leer_entrada` y el motor en hilo con
    `calcular_sin_bloquear`). Para grupo devuelve por modo: total unidades, total $, cobertura mediana y `n_productos`.
  - `elegir_modelo(sesion, alcance: Literal["producto","proveedor","segmento"], ids..., modo, motivo: str | None)`: crea o
    cambia `politica_asignada` vía `compras/politicas.py::crear/cambiar` con `origen='usuario'` y motivo por defecto
    `Elegiste el modelo {modo} viendo la vista previa.` Selección de varios productos = una política de alcance producto por
    cada uno (no se crea alcance nuevo).
  - Volver al del motor = borrar la política (ruta existente `POST /politicas/{id}/borrar`).
- Rutas en `rutas/motor.py`: `POST /api/v1/modelos/vista_previa` y `POST /api/v1/modelos/elegir`. Permiso de editar
  políticas existente.
- `Sugerencia`/`SugerenciaDetalle` exponen `explicacion_pasos`, `formula`, `datos_usados`, `origen_politica`,
  `modelo_elegido_por_ti: bool` (origen de la política = usuario).

### Web
- `sugerencias/[id]/page.tsx`: sección `¿Por qué esta cantidad?` con: modelo en palabras (`TEXTO_MODO`), fórmula simbólica,
  la misma con números, "Datos que usé" (meses de ventas, plazo y de dónde salió, stock, en camino, comprometido, semáforo y
  motivos) y los pasos. Si `modelo_elegido_por_ti`: `Este modelo lo elegiste tú el {fecha}. Motivo: {motivo}.`
- Botón `Cambiar modelo` → tabla con los 5 modelos: `Cantidad`, `Monto`, `Días de cobertura`, marca `Lo sugiere Abasto` y
  `Actual`; filas bloqueadas con su texto. `Guardar` pide motivo opcional y confirma: `Desde ahora este producto usa {modo}.
  Queda registrado que lo decidiste tú.`
- `sugerencias/Lista.tsx`: selección múltiple → `Cambiar modelo a estos {n}` con la vista previa agregada.

### Migración
Ninguna (usa `politica_asignada` con `origen='usuario'` y `resultado_motor.explicacion_pasos` JSONB existentes).

### Pruebas que lo demuestran
- `packages/engine/pruebas/test_explicacion_formula.py`: para cada modo, `con_numeros` contiene `sugerido`, `nivel_objetivo` y
  `posicion` de la fila exactamente formateados; `datos_usados` refleja la fila; `explicar` no cambia ningún número de la fila.
- `test_vista_modelos.py`: 5 opciones; la que coincide con la fila del motor tiene el mismo `sugerido`; crítico con
  `no_comprar` en grupo → `bloqueado`; topes de T1 aplicados.
- API `test_selector_modelo.py`: vista previa no escribe (cuenta de filas igual en `politica_asignada` y `resultado_motor`);
  elegir crea política producto con origen usuario y auditoría; la siguiente corrida usa ese modo con
  `origen_politica='producto'`; cobertura > 90 pide `confirmar_cobertura` (regla existente).
- Aislamiento: vista previa y elección con producto de otra empresa → 404.
- Web: sección "¿Por qué?" renderiza fórmula y datos; tabla de modelos y guardado.

### Riesgos
- **Rendimiento:** 5 cálculos por producto; para grupos grandes limitar a 300 productos por vista previa (coincide con el plan
  gratis) y correr en hilo.
- **Corridas viejas:** `explicacion_pasos` sin `FORMULA`/`DATOS_USADOS`; la API calcula `formula` y `datos_usados` desde las
  columnas guardadas si faltan, o muestra `Recalcula para ver el detalle completo.`
- **Main:** sin cambios de esquema.

---

## T5. Prueba con el pasado

### Objetivo
"Si hubieras seguido a Abasto los últimos 3 meses": simular con las ventas reales y comparar quiebres y plata inmovilizada con
lo que pasó de verdad.

### Motor (puro)
`packages/engine/src/abasto_motor/simulacion.py` (nuevo)
```python
@dataclass(frozen=True)
class EntradaSimulacion:
    entrada: Entrada                  # la misma del motor, con historia completa
    desde: date                       # fecha_datos − 3 meses
    hasta: date                       # fecha_datos
    stock_inicial: Mapping[tuple[str, str], float]   # (producto, sucursal) → foto más cercana a `desde`

@dataclass(frozen=True)
class ResultadoProducto:
    producto_id: str; sucursal_id: str
    dias_quiebre_real: int | None; dias_quiebre_abasto: int
    venta_perdida_abasto_unidades: float
    inmovilizado_promedio_real_clp: float | None; inmovilizado_promedio_abasto_clp: float
    pedidos_abasto: int; pedidos_reales: int | None
    evaluable: bool; motivo_no_evaluable: str | None

@dataclass(frozen=True)
class ResultadoSimulacion:
    suficiente: bool; texto_insuficiente: str | None
    productos: list[ResultadoProducto]
    dias_quiebre_real: int; dias_quiebre_abasto: int
    inmovilizado_real_clp: float; inmovilizado_abasto_clp: float
    pedidos_reales: int; pedidos_abasto: int
    n_evaluables: int; n_total: int

def simular(e: EntradaSimulacion, cfg: Configuracion) -> ResultadoSimulacion: ...
```
- Recorre día a día de `desde` a `hasta`. En cada día de revisión del proveedor (`oportunidades` existente) corre el motor con
  la historia **hasta ese día** (`fecha_datos = día`, sin mirar el futuro) y la posición simulada; la orden llega tras el plazo
  vigente de ese momento. Vende la venta real del día; si el stock simulado no alcanza, cuenta día de quiebre y venta perdida
  (no se vende de más).
- "Lo que pasó de verdad": días con `foto_stock ≤ 0` o quiebre detectado por `demanda.py` (`DESCONOCIDO` no cuenta), stock
  promedio × costo con las fotos reales; pedidos reales = OC enviadas en el período. Si no hay fotos suficientes de un producto,
  `dias_quiebre_real = None` y se compara solo lo que existe.
- Inmovilizado = promedio diario de `stock × costo` (stock real: interpolado entre fotos; simulado: diario).
- Suficiencia: `suficiente = False` si menos de `simulacion_min_historia_meses = 6` meses antes de `desde` (elegido por Claude,
  ajustable: 3 de simulación + 3 de historia previa mínima para que el motor no esté en `sin_datos`) o si menos del
  `simulacion_min_fraccion_evaluable = 50 %` de los productos tiene foto de stock al inicio. Texto:
  `Todavía no tengo historia suficiente para probar con el pasado: necesito al menos 6 meses de ventas y una foto de stock de
  hace 3 meses. Súbelos y lo hago.`
- Los productos `sin_datos` o fuera del plan no se simulan (`evaluable=False` con motivo).
- Rendimiento: por defecto simula los productos A y B por valor (máximo 300) y **re-calcula solo en días de revisión**; el
  costo es O(días_revisión × productos). Meta: < 30 s para 300 productos × 1 sucursal en el PC del fundador.

### API
- `compras/simulacion.py`: `correr_simulacion(sesion, meses: int = 3) -> ResultadoSimulacion` (lee `leer_entrada` con historia
  completa, fotos y OC del período; corre `simular` con `calcular_sin_bloquear`). No guarda nada; caché en memoria por
  (empresa, corrida vigente) durante el proceso (elegido por Claude; se puede persistir después).
- `GET /api/v1/simulacion?meses=3` (meses ∈ {3}; con plan Premium se permite 6 y 12 en una versión futura). Permiso de ver
  sugerencias.
- Herramienta de Abastín `ver_prueba_con_el_pasado()` (lectura): devuelve los totales y los 5 productos con mayor diferencia.

### Web
- `prueba-con-el-pasado/page.tsx` (nueva, en el menú bajo Sugerencias): título `Si hubieras seguido a Abasto los últimos 3
  meses`. Dos columnas `Lo que pasó` / `Con Abasto`: `Días sin stock`, `Plata inmovilizada promedio`, `Pedidos`. Lista de
  productos con más diferencia. Nota: `Es una simulación con tus ventas reales. No sabe de ofertas ni de problemas del
  proveedor, así que tómala como referencia.` Si no hay datos: el texto de insuficiencia.

### Migración
Ninguna.

### Pruebas que lo demuestran
- `packages/engine/pruebas/test_simulacion.py`: escenario sintético donde lo real tuvo quiebres y la política no → menos días de
  quiebre; escenario con sobrestock real → menos inmovilizado; **sin mirar el futuro** (alterar ventas posteriores a un día no
  cambia la decisión de ese día); historia insuficiente → `suficiente=False` y texto exacto; determinismo (dos corridas iguales);
  pureza.
- API `test_simulacion_api.py`: no escribe en BD; aislamiento entre empresas; respeta el límite de 300 productos.
- Web: página con resultado y con insuficiencia.

### Riesgos
- **Tiempo de cálculo / carga del PC:** limitar productos y correr en hilo; la prueba de rendimiento se marca lenta y se corre
  sola (un proceso pesado a la vez).
- **Comparación injusta:** sin fotos diarias, "lo real" es aproximado; se dice en pantalla y solo se compara lo evaluable.
- **Main:** sin cambios de esquema.

---

## T6. Ahorro visible

### Objetivo
Abastín muestra lo que la empresa habría ahorrado, calculado por el motor, en cuatro partes: horas, quiebres evitados, plata
inmovilizada y costo de pedidos/despachos.

### Motor
`packages/engine/src/abasto_motor/ahorro.py` (nuevo)
```python
@dataclass(frozen=True)
class EntradaAhorro:
    simulacion: ResultadoSimulacion | None     # T5
    frecuencias: Sequence[Frecuencia]          # T3
    productos_revisados_al_mes: int            # productos con sugerencia en el mes
    pedidos_al_mes: int                        # OC armadas en el mes
    minutos_por_producto_manual: float         # Configuracion.ahorro_minutos_por_producto = 2 (elegido por Claude, ajustable)
    minutos_por_pedido_manual: float           # Configuracion.ahorro_minutos_por_pedido = 15 (elegido por Claude, ajustable)

@dataclass(frozen=True)
class Ahorro:
    horas_mes: float
    quiebres_evitados_dias: int | None
    inmovilizado_liberado_clp: float | None
    costo_pedidos_ahorro_anual_clp: float | None
    partes_sin_dato: list[str]                 # p. ej. ["costo_pedir"] → la pantalla pide el dato
    detalle: list[dict[str, Any]]              # por parte: fórmula simbólica y con números, de dónde sale

def calcular_ahorro(e: EntradaAhorro) -> Ahorro: ...
```
- Horas: `(productos × min_producto + pedidos × min_pedido) / 60`.
- Quiebres evitados: `max(0, dias_quiebre_real − dias_quiebre_abasto)` de T5 (None si T5 insuficiente).
- Inmovilizado liberado: `max(0, inmovilizado_real − inmovilizado_abasto)` de T5.
- Costo de pedir: `Σ ahorro_anual_clp` de T3 (None si ningún proveedor tiene costo de pedir).
- Nunca se suma todo en "un número mágico": se muestran las 4 partes por separado; las horas no se convierten a pesos.

### API
- `compras/ahorro.py::ahorro(sesion) -> Ahorro` (usa `correr_simulacion` y `calcular_frecuencias`); `GET /api/v1/ahorro`.
- Herramienta de Abastín `ver_ahorro()` (lectura).
- `abastin/instrucciones.py`: reemplazar `No prometas ahorros ni porcentajes de mejora` por `Nunca inventes ni estimes
  ahorros. Solo menciona los que entrega la herramienta ver_ahorro, con sus números exactos y diciendo que es una simulación.
  Si una parte no tiene dato, pide el dato que falta.` (no tocar `docs/referencia/abastin-personaje-y-rol.md`).
- `Matutino`/`Resumen` de Abastín: una línea semanal con el ahorro cuando existe.

### Web
- Tarjeta `Lo que habrías ahorrado` en el tablero y en `prueba-con-el-pasado`: `{horas} horas al mes en revisar y pedir`,
  `{n} días sin stock evitados`, `{monto} menos de plata parada en bodega`, `{monto} al año pidiendo cada cuánto conviene`.
  Cada línea con `¿Cómo lo calculé?` (fórmula y origen). Partes sin dato: `Pon el costo de pedir de tus proveedores para ver
  este ahorro.` / `Necesito más historia para calcular esto.`
- Leyenda: `Son estimaciones de Abasto con tus datos. Tú decides qué hacer.`

### Migración
Ninguna (los minutos son parámetros de `configuracion_motor`).

### Pruebas que lo demuestran
- `packages/engine/pruebas/test_ahorro.py`: valores exactos con entradas sintéticas; `None` y `partes_sin_dato` cuando falta T3
  o T5; ahorro nunca negativo; pureza.
- API `test_ahorro_api.py`: aislamiento; coincide con T3 y T5 para los mismos datos.
- Abastín: prueba que con la herramienta devolviendo `None` el texto no contiene montos (doble de IA que verifica que las
  instrucciones incluyen la regla nueva y que `ver_ahorro` es la única fuente).
- Web: tarjeta con y sin datos.

### Riesgos
- **Credibilidad:** si T5 dice que Abasto lo habría hecho peor en algún indicador, se muestra igual (no se esconde); el ahorro
  de esa parte queda en 0 y la pantalla dice `En esto no habrías ganado.`
- **Main:** sin cambios de esquema.

---

## Resumen de números elegidos por Claude (todos ajustables)

| Parámetro | Valor | Dónde |
|---|---|---|
| Sin datos: mínimo de días corridos | 30 | `Configuracion.sin_datos_min_dias_corridos` |
| Rojo: cobertura máxima provisional | 20 días hábiles (~1 mes) | `rojo_cobertura_max_dias_habiles` |
| Rojo: tope vs. mes mayor | 1,0 × | `rojo_tope_mes_mayor` |
| Tope general vs. mes mayor | 3,0 × | `tope_multiplo_mes_mayor` |
| Tope de cobertura | 90 días corridos (pedido del fundador) | `tope_cobertura_dias_corridos` |
| Cargas de solo stock | no cuentan para el límite de 4 | `planes.py` |
| Frecuencia óptima: rango | 1 a 60 días hábiles | `frecuencia_min/max_dias_habiles` |
| Simulación: historia mínima | 6 meses | `simulacion_min_historia_meses` |
| Simulación: fracción evaluable mínima | 50 % | `simulacion_min_fraccion_evaluable` |
| Ahorro: minutos por producto / por pedido | 2 / 15 | `ahorro_minutos_por_producto` / `ahorro_minutos_por_pedido` |
| Aviso de meses en la carga | ideal ≥ 24, ok 12–23, corto 1–11 | `cargas_previas.py` |

## Fuera de alcance
- "Probar Premium 14 días" (descartado por el fundador).
- Consolidar pedidos **entre** proveedores distintos (necesita direcciones y rutas).
- Persistir simulaciones y ahorros (se calculan a pedido).
- Borrar el código de la prueba de 30 días (queda inerte por compatibilidad con main; se borra en una rama futura).
