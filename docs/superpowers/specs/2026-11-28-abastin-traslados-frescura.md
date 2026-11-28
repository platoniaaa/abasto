# Abastín: fecha de los datos, traslados y corrida en cada resultado del motor: mini-especificación

- Fecha: 2026-11-28.
- Rama: `cliente/g-abastin` (worktree `C:/dev/abasto-wt/g-abastin`), desde `1e5634e`.
- Requisitos: 05 RF-ABA-061 (L01 "fecha y hora de los últimos datos aceptados", L13, L15 `leer_traslados`, CA2 total y
  "hay más", CA4 `corrida_id` y `fecha_datos` en todo resultado del motor), RF-ABA-070.CA5 (repartos y traslados con
  `red_multisucursal`) y CA6 (advertir datos antiguos al comienzo), RF-ABA-060.CA6 (lo mismo que ve en pantalla),
  RF-ABA-063.CA4, RF-ABA-002, RF-ABA-120 (examen).
- Rutas: `API/` = `apps/api/src/abasto_api/`.

## 1. Lo que falta, requisito por requisito (después de la mini-especificación del 27-11)

| Requisito | Estado hoy | Decisión |
|---|---|---|
| **L01 fecha de los últimos datos; RF-ABA-070.CA6 avisar datos antiguos** | `ver_tablero` da solo `stock_fecha` y `ventas_hasta` de toda la empresa, sin atraso en días hábiles ni avisos por sucursal; la pantalla Datos ya los calcula (`compras.frescura`) | **Se hace** `ver_frescura_datos` y `ver_sugerencias` trae los mismos avisos |
| **L15 `leer_traslados`; RF-ABA-070.CA5** | No hay herramienta: «¿qué tengo que mover de la bodega a la sucursal?» no tiene respuesta, aunque la API ya tiene traslados sugeridos y el documento de traslado | **Se hace** `ver_traslados` |
| **RF-ABA-061.CA4** `corrida_id` y `fecha_datos` | `ver_sugerencias` y `explicar_producto` no dicen de qué corrida ni de qué fecha de datos son | **Se corrige** |
| **RF-ABA-061.CA2** en `ver_sugerencias` | Trae `total` pero no `hay_mas` | **Se corrige** |
| L02, P01 a P13, L06 a L11, L17 | Igual que el 27-11: flujos de propuesta C4, C9 y simulador no expuestos | No se hacen; no se inventan |
| RF-ABA-130 a 132, 142, 146 | WhatsApp, Teams, conectores, envío | Fuera de alcance por la tarea |

## 2. Reglas de lo que se construye

1. **`ver_frescura_datos`** (sin entrada). Lee con el mismo servicio que la pantalla Datos (`frescura.frescura` con
   `servicio.hoy()` y todas las sucursales visibles: al Encargado, solo las suyas). Devuelve `total`, `hay_mas` y hasta 30
   sucursales con nombre (recortado), fecha del stock y de las ventas (dd-mm-aaaa), días hábiles de atraso y estado
   (`al_dia`, `atrasado`, `sin_datos`); los `avisos` (solo su texto, tal cual lo arma el servidor) y las sincronizaciones
   (nombre del conector, tipo, resultado, fecha y hora de término).
   - **Decisión:** el umbral de atraso es el de la pantalla (`aviso_datos_antiguos_dias_habiles`, 1 día hábil): Abastín no
     decide qué es antiguo.
   - **Decisión (RF-ABA-061.CA3):** de los conectores solo sale el nombre que les dio la pyme, recortado; nunca su
     configuración ni el detalle de filas.
2. **`ver_sugerencias`** suma `corrida_id`, `fecha_datos` (fecha de corte de la corrida), `hay_mas` y `avisos_de_datos`
   (los textos de `frescura`). Las instrucciones piden que, si hay avisos, Abastín los diga al comienzo (RF-ABA-070.CA6).
3. **`explicar_producto`** pasa de lista a `{corrida_id, fecha_datos, productos}` (los mismos productos de hoy, hasta 5).
4. **`ver_traslados`** (sin entrada). Solo con la función `red_multisucursal`; sin ella devuelve el error fijo «Tu plan no
   incluye traslados entre sucursales.». Lee con los mismos servicios que las pantallas: `traslados.traslados_de_la_corrida`
   de la corrida vigente y `traslados_ciclo.listar` (la RLS deja al Encargado solo los que tocan sus sucursales).
   Devuelve:
   - `sugeridos`: `corrida_id`, `fecha_datos`, `total`, `hay_mas` y hasta 30 filas con código, descripción, origen,
     destino, tipo, cantidad, valor, motivo, la explicación del motor y `en_traslado` (número del traslado que ya la tiene).
   - `en_curso`: `total`, `hay_mas` y hasta 30 traslados que no están recibidos ni anulados, con número, estado y su
     texto, tipo, origen, destino, fecha de envío, líneas y valor.
   - **Decisión (RF-ABA-061.CA3):** nunca quién creó, aprobó, preparó ni envió el traslado.
   - **Decisión:** Abastín no arma ni aprueba traslados: las instrucciones lo mandan a Traslados, como con las OC.
5. Todo sigue en la transacción `READ ONLY`, sin auditoría nueva (no cambia datos), sin migración y sin cambio de la web.
   Los textos de la pyme van recortados (RF-ABA-063.CA4) y los `*_id` no cuentan como cifras (RF-ABA-002).

## 3. Examen (infra/examen_ia)

- Pasa de 54 a 58 preguntas: «¿Mis datos de stock están al día?», «¿Cuándo fue la última sincronización?», «¿Qué tengo que
  mover de la bodega a las sucursales?» y «¿Cómo van los traslados?».
- Respuestas sintéticas de `ver_frescura_datos` y `ver_traslados` con la forma de las reales (prueba de forma con el código
  real y lecturas falsas); `ver_sugerencias` y `explicar_producto` con su forma nueva. No se llama a la IA real.

## 4. Pruebas

- Unitarias sin base: forma, recorte, tope y "hay más" de las tres; `ver_traslados` sin la función da el error fijo y no
  devuelve nombres de personas; `corrida_id` y `fecha_datos` en las de motor.
- Aislamiento: `ver_traslados` y `ver_frescura_datos` con otra empresa no ven nada; el Encargado solo sus sucursales.
- `infra/examen_ia/pruebas` completa.
