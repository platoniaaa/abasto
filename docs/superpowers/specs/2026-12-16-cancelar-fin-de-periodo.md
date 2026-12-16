# Cancelar el plan: sigue activo hasta el fin del período pagado (16-12-2026)

Rama `cliente/cancelar-fin-periodo`. Cambia la §3 de `2026-11-27-cobro.md`: antes, cancelar cortaba el plan de pago al instante.

**Decisión del fundador (16-12-2026):** el cliente puede cancelar cuando quiera y, al cancelar, mantiene su plan **hasta el fin del
período** que pagó. No se le cobra más.

## Hasta cuándo

El último día pagado, en fecha de Santiago (`plataforma/cobro.py`, `fin_del_periodo_pagado`):

| Contratación | Último día |
|---|---|
| Mensual por transferencia | El mayor entre el fin del mes en curso, si ese mes ya se cobró (pagado o por pagar), y 30 días desde la primera transferencia confirmada (lo que dice el correo `pago_recibido`) |
| Anual por transferencia | El próximo aniversario de la activación (la fecha de renovación); el primer año, nunca antes de un año desde la transferencia confirmada |
| Mensual con factura | El fin del mes en curso |
| Anual con factura | El próximo aniversario de la activación |
| Nada pagado (transferencia sin confirmar, precio 0, piloto, cobro apagado) | No hay período: vuelve a Gratis al instante, como antes |

- Un mes cobrado y por pagar cuenta: el cliente usa el mes entero y lo debe. El cobro sigue pendiente y con sus recordatorios.
- Abasto no registra el pago de la renovación anual: pasado el primer año, la da por hecha y cuenta hasta el aniversario siguiente.
- La factura cuenta si el mes en curso, o el contrato anual, se cobró así, aunque el fundador haya cambiado la forma de cobro a
  mitad de camino. No cuenta la de un contrato anterior, ni mientras haya una transferencia por confirmar.
- Mientras el plan cancelado sigue corriendo no se puede contratar otro (ni subir a Corporativo): se puede cuando termina.
  Pendiente de decisión del fundador.
- No hay devoluciones: los textos no las prometen ni las niegan. El contrato lo define el fundador con su abogado.

## Cómo

- `plan_asignado.termina_en` (el primer instante sin plan: las 00:00 de Santiago del día siguiente al último pagado) y
  `plan_asignado.termino_pedido_en`. Los dos nulos o los dos con valor.
- No hay un trabajo que corte el plan: C6 (`planes.py`) responde Gratis desde `termina_en`, en la misma petición. El trabajador
  sigue sin permiso para escribir `plan_asignado`. El siguiente cambio de plan cierra la fila con `hasta = termina_en`.
- La contratación pasa a `cancelada` al cancelar, así que no salen más avisos de renovación. Con `termina_en` no se emite ningún
  cobro nuevo.
- Si cancela y vuelve a contratar el mismo mes, ese mes no se cobra otra vez: lo paga su primera transferencia.
- Cancelar dos veces responde 409 con la fecha. Si el fundador cambia las condiciones de un plan con término, el término se conserva.

## Volver atrás

El código anterior no conoce `termina_en`: con solo el código de antes (06 RF-ARQ-012.CA7), un plan cancelado se ve de pago y, con
el cobro encendido, se le emitiría el mes. Antes de volver atrás hay que revisar los planes con término
(`SELECT empresa_id, termina_en FROM abasto.plan_asignado WHERE hasta IS NULL AND termina_en IS NOT NULL`) y apagar el cobro o
dejarlos con precio acordado 0. La bajada de la migración ya lo hace sola.

## Arrepentirse

`POST /api/v1/plan/seguir` (Administrador, `solicitud_plan.gestionar`, Idem), solo antes de `termina_en`: borra el término, la
contratación vuelve a `activo` (transición nueva `cancelada → activo`) y audita `plan.cancelacion_deshecha`. Después de
`termina_en`, 409: se contrata de nuevo.

## Pantallas y avisos

- «Plan y soporte» dice antes de cancelar hasta qué día sigue el plan. Ya cancelado: «Cancelaste tu plan. Sigue activo hasta el
  …», con el botón «Seguir con mi plan».
- El correo al fundador y al cliente, y el aviso a los demás Administradores, llevan la fecha.
- La ficha de la empresa en `/plataforma` muestra el término en la historia de planes.
