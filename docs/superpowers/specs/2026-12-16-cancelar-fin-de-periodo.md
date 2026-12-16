# Cancelar el plan: sigue activo hasta el fin del período pagado (16-12-2026)

Rama `cliente/cancelar-fin-periodo`. Cambia la §3 de `2026-11-27-cobro.md`: antes, cancelar cortaba el plan de pago al instante.

**Decisión del fundador (16-12-2026):** el cliente puede cancelar cuando quiera y, al cancelar, mantiene su plan **hasta el fin del
período** que pagó. No se le cobra más.

## Hasta cuándo

El último día pagado, en fecha de Santiago (`plataforma/cobro.py`, `fin_del_periodo_pagado`):

| Contratación | Último día |
|---|---|
| Mensual por transferencia | El mayor entre el fin del mes en curso, si ese mes ya se cobró (pagado o por pagar), y 30 días desde la primera transferencia confirmada (lo que dice el correo `pago_recibido`) |
| Anual por transferencia | Un año desde la transferencia confirmada, y sus aniversarios |
| Mensual con factura | El fin del mes en curso |
| Anual con factura | Un año desde la activación, y sus aniversarios |
| Nada pagado (transferencia sin confirmar, precio 0, piloto, cobro apagado) | No hay período: vuelve a Gratis al instante, como antes |

- Un mes cobrado y por pagar cuenta: el cliente usa el mes entero y lo debe. El cobro sigue pendiente y con sus recordatorios.
- Abasto no registra el pago de la renovación anual: pasado el primer año, la da por hecha y cuenta hasta el aniversario siguiente.
- No hay devoluciones: los textos no las prometen ni las niegan. El contrato lo define el fundador con su abogado.

## Cómo

- `plan_asignado.termina_en` (el primer instante sin plan: las 00:00 de Santiago del día siguiente al último pagado) y
  `plan_asignado.termino_pedido_en`. Los dos nulos o los dos con valor.
- No hay un trabajo que corte el plan: C6 (`planes.py`) responde Gratis desde `termina_en`, en la misma petición. El trabajador
  sigue sin permiso para escribir `plan_asignado`. El siguiente cambio de plan cierra la fila con `hasta = termina_en`.
- La contratación pasa a `cancelada` al cancelar, así que no salen más avisos de renovación. Con `termina_en` no se emite ningún
  cobro nuevo.
- Cancelar dos veces responde 409 con la fecha. Si el fundador cambia las condiciones de un plan con término, el término se conserva.

## Arrepentirse

`POST /api/v1/plan/seguir` (Administrador, `solicitud_plan.gestionar`, Idem), solo antes de `termina_en`: borra el término, la
contratación vuelve a `activo` (transición nueva `cancelada → activo`) y audita `plan.cancelacion_deshecha`. Después de
`termina_en`, 409: se contrata de nuevo.

## Pantallas y avisos

- «Plan y soporte» dice antes de cancelar hasta qué día sigue el plan. Ya cancelado: «Cancelaste tu plan. Sigue activo hasta el
  …», con el botón «Seguir con mi plan».
- El correo al fundador y al cliente, y el aviso a los demás Administradores, llevan la fecha.
- La ficha de la empresa en `/plataforma` muestra el término en la historia de planes.
