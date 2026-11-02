# Costos y aprobaciones del fundador

Registro de cada servicio que usa Abasto, con su plan y su precio (08 RF-MET-021.CA3; 06 RNF-OPS-008.CA1 y RF-OPS-011). En la versión 1 el costo base es 0 USD al mes (cambio C2 del maestro): todo pago se hace solo con la aprobación del fundador anotada aquí, con fecha.

## Servicios

| Servicio | Plan | Precio mensual | Aprobado por | Fecha |
|---|---|---|---|---|
| GitHub (cuenta personal `platoniaaa`, repositorio privado `platoniaaa/abasto`) | Free (D3) | 0 USD | Fundador | 02-11-2026 |

Supabase, Vercel, Render y Sentry se agregan en las Tareas 25 y 26, cuando el fundador cree cada cuenta.

## Decisiones del fundador

| Decisión | Qué se eligió | Costo | Aprobado por | Fecha |
|---|---|---|---|---|
| D13 · Fase A sin cuentas | Confirmado: las Tareas 0 a 23 de B0 corrieron en el equipo sin cuentas y las cuentas base se piden antes de la Tarea 24 | 0 USD | Fundador, por escrito en el chat | 02-11-2026 |
| D4 · Unión sin reglas de rama | La unión sin imposición técnica: ganchos locales, `infra/ci/unir.py` como único camino de unión y la detección de empujes directos o forzados. Se descartan por ahora GitHub Pro (unos 4 USD al mes, sin verificar) y el repositorio público | 0 USD | Fundador, por escrito en el chat | 02-11-2026 |
| D5 · Secretos de repositorio | Se acepta el riesgo de los secretos de repositorio descrito en `docs/operacion/secretos.md` (sin ambientes de GitHub hasta B10), en lugar de pagar GitHub Pro | 0 USD | Fundador, por escrito en el chat | 02-11-2026 |
| Decisión 9 · `ci_minutos_mes_max` | 2000 minutos al mes (minutos Linux de GitHub Free en un repositorio privado; 00 §8.6) | 0 USD | Fundador, por escrito en el chat | 02-11-2026 |

## Minutos de CI

GitHub cobra cada job redondeado hacia arriba al minuto, y los jobs saltados no cuentan. Las cifras salen de `gh run view <id> --json jobs` (`completedAt` menos `startedAt` de cada job). Las dos primeras corridas son las primeras del repositorio, con la caché de uv, npm y Playwright vacía; la tercera ya usa esa caché.

| Corrida | Qué es | Duración | Minutos cobrados |
|---|---|---|---|
| [41537989034](https://github.com/platoniaaa/abasto/actions/runs/41537989034) (02-11-2026) | `principal.yml`, primer empuje de `main`: `origen`, `ya_verificado`, las 9 verificaciones (no estaban verificadas antes) y `avisar_rojo` | 4 min 12 s | 22 |
| [41538238073](https://github.com/platoniaaa/abasto/actions/runs/41538238073) (02-11-2026) | `verificaciones.yml` en un PR de Dependabot (las 9 verificaciones) | 4 min 15 s | 18 |
| [41545260829](https://github.com/platoniaaa/abasto/actions/runs/41545260829) (02-11-2026) | `verificaciones.yml` en el PR #6 de la Tarea 24 (las 9 verificaciones en verde, con la caché de las corridas anteriores) | 2 min 50 s | 17 |

Por PR se cobran 17 a 19 minutos por corrida (las 9 verificaciones; la más lenta es `recorridos`, con 3 a 4 minutos); la proyección usa 19, el peor caso medido. Por unión con `infra/ci/unir.py`, `principal.yml` corre `origen` y `ya_verificado` (que da `si` y salta las 9 verificaciones): unos 2 minutos, más `desplegar_pruebas` cuando se active en la Tarea 27.

### Proyección del mes

Supuestos: 3 a 5 agentes en paralelo, cada uno con un PR por día hábil (21 días hábiles al mes, 63 a 105 PR); 1,5 corridas por PR en promedio (los arreglos tras una revisión o una verificación en rojo vuelven a correr las 9); unos 15 PR de Dependabot al mes con una corrida cada uno.

| Escenario | PR al mes | Corridas de PR (× 19 min) | Uniones (× 2 min) | Dependabot (× 19 min) | Total | `ci_minutos_mes_max` |
|---|---|---|---|---|---|---|
| 3 agentes | 63 | 1796 | 126 | 285 | unos 2210 | 2000 |
| 5 agentes | 105 | 2993 | 210 | 285 | unos 3490 | 2000 |

La proyección supera `ci_minutos_mes_max` en los dos escenarios. Según la Step 7 de la Tarea 24, el fundador decide antes de B1 entre un repositorio público y GitHub Pro, y su aprobación queda en esta página. La cifra se vuelve a medir con la caché llena (las corridas siguientes a estas), y antes de decidir se puede bajar el gasto sin cambiar de plan: menos corridas por PR (correr `uv run python -m infra.ci.verificar_local` antes de cada empuje) o agrupar los PR de Dependabot.

- Decisión del fundador sobre el exceso: pendiente (antes de B1).
