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
- Mientras el plan cancelado sigue corriendo se puede pedir otro: ver «Cambiarse a otro plan».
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
`termina_en`, 409: se contrata de nuevo. Hasta 3 por día por empresa (`tasa_solicitudes_plan_por_dia`, con su propio contador),
porque cada vuelta manda correos. Cancelar no tiene ese límite.

## Cambiarse a otro plan

**Decisión del fundador (16-12-2026):** quien canceló puede pasar a otro plan sin esperar, y los días pagados que no use se descuentan
del primer pago (`plataforma/cambio_de_plan.py`).

- **Subir** (por ejemplo, Premium → Corporativo): sigue con su plan hasta que el fundador activa el nuevo; si la solicitud se retira
  o se descarta, no pierde nada. Al activar, Abasto muestra los días que quedan después de hoy y un descuento sugerido, y el
  fundador confirma el monto (`descuento_dias_clp`, obligatorio aunque sea 0). Queda fijo en `condiciones.cambio_de_plan`, en la
  auditoría y en el monto que ve el cliente. No cambia los cobros siguientes.
- **Cuánto vale un día**, sin IVA: en un contrato anual, 12 meses de precio / 365; mes a mes, su parte de lo que se cobró por él (el
  cobro de ese mes, los 30 días de la primera transferencia o el mes facturado). Sin un precio en pesos no hay sugerencia: nunca se
  convierte la UF. Si el mes está por pagar, o si es un año renovado (Abasto no registra ese pago), se le avisa al fundador.
- El descuento no pasa del primer pago. Lo que no cabe queda anotado como saldo a favor (`saldo_a_favor_clp`), que Abasto **no**
  descuenta solo; el correo de activación se lo dice al cliente. Si cubre todo el primer pago y no hay puesta en marcha por pagar, la transferencia queda confirmada al activar.
- **Bajar** (Corporativo → Premium): se puede pedir antes, pero se activa desde el día siguiente al último pagado, sin descuento.
  Mientras tanto rige el plan mayor, también con la solicitud en `integrando`.
- El mismo plan no se contrata: está «Seguir con mi plan». Con una solicitud abierta no se puede deshacer la cancelación: primero se
  retira. «1 sucursal» no se ofrece: contratarla responde 422 (revisión 12-12-2026 #29).
- El mes en que se contrata un plan nunca tiene cobro mensual: lo paga la primera transferencia.
- Si cancela el plan nuevo sin haberlo pagado, **vuelve al anterior** hasta el día que ya tenía pagado, y no a Gratis; el
  descuento del plan nuevo queda en 0. Si ya pagó algún período del nuevo, no vuelve: esos días se los descontaron.
- «Corregir el monto» conserva el descuento hasta donde quepa en el precio nuevo, y el fundador lo puede cambiar. Al reabrir una
  transferencia después de pasar por factura parte en 0, porque pudo descontarse en ella.
- Nadie activa solo el plan al que se baja: si el día del término la solicitud no está en `integrando`, la empresa pasa a Gratis
  hasta que el fundador lo active.

## Pantallas y avisos

- «Plan y soporte» dice antes de cancelar hasta qué día sigue el plan. Ya cancelado: «Cancelaste tu plan. Sigue activo hasta el
  …», con el botón «Seguir con mi plan».
- El correo al fundador y al cliente, y el aviso a los demás Administradores, llevan la fecha.
- La ficha de la empresa en `/plataforma` muestra el término en la historia de planes.
