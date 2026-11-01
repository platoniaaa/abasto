# Abasto · Spec maestro de requerimientos

> Versión 2 · 01-11-2026 · Dueño: editor jefe · Estado: aprobado por el fundador el 01-11-2026, con los cambios de la sección siguiente.
> Este documento reúne las decisiones aprobadas del fundador, la visión de conjunto y el índice de los capítulos. No tiene requisitos con ID: el detalle está en `docs/requerimientos/` (00 a 08). Es la fuente de orden 1 (00 §1.1): si un capítulo lo contradice, se corrige el capítulo. Las citas [ESP …] de los capítulos apuntan a las secciones de este documento.

## Cambios del fundador del 01-11-2026

Al aprobar el documento, el fundador pidió estos cambios. Mandan sobre lo que digan los capítulos. 08 §3.2 ya está ajustado. Cada otro capítulo se ajusta en la tarea del plan de trabajo que toque el requisito afectado (08 RF-MET-001.CA3), y esa tarea debe citar este cambio por su número (C1 a C6).

1. **C1 · Versión 1 de prueba.** Los bloques B0 a B9 de la etapa 1 forman la versión 1. La prueba solo el fundador, con datos sintéticos, en local y en el ambiente de pruebas. Ninguna pyme real entra antes de cerrar B10.
2. **C2 · Costo base cero en la versión 1.** Se usa el plan gratis de cada servicio: Supabase Free, Vercel Hobby, el plan gratis de Render, Resend Free, Sentry Developer y GitHub Free. No se crea el ambiente de producción hasta B10. Si algo no tiene opción gratis viable, se paga con la aprobación del fundador anotada en `docs/operacion/costos.md`. Los planes pagados de 06 RNF-OPS-008 (≈ 109 USD al mes), la cuenta de AWS para el respaldo externo, GitHub Team y el dominio se contratan en B10. El plan de trabajo de B0 fija, con los límites vigentes de cada plan gratis, cómo se acomoda la arquitectura (por ejemplo, el trabajador corriendo dentro del mismo servicio que la API).
3. **C3 · Sin 2FA en la versión 1.** La 2FA de Abasto pasa al bloque B10: 01 RF-PLAT-050, RF-PLAT-051 y RF-ADM-043, y 06 RF-SEG-011. En la versión 1, las acciones sensibles de 06 RF-SEG-012 piden volver a escribir la contraseña (o volver a entrar con Google si la cuenta no tiene contraseña) dentro de `reautenticacion_vigencia_minutos` (10). Los campos, eventos y códigos de error que existen solo para la 2FA se crean en B10. La aprobación de OC por WhatsApp de la etapa 3 sigue pidiendo la 2FA. La 2FA de las cuentas propias del fundador en los proveedores no es la de Abasto, y GitHub la exige igual.
4. **C4 · B10 pasa a llamarse "Paso a clientes reales".** Conserva lo que tenía (operación, respaldos, control de gasto, rendimiento, puerta de producción y primer piloto). Suma la 2FA (C3), la contratación de los planes pagados (C2) y la creación del ambiente de producción. Nada de B10 se contrata sin la aprobación escrita del fundador de los costos de ese momento. Las metas de rendimiento de 06 se miden en B10, sobre la infraestructura pagada. En la versión 1 se miden en local con los mismos volúmenes.
5. **C5 · IA.** Abastin sigue con Claude, como dice la decisión 27. En la versión 1 se paga con los créditos mensuales de API que trae el plan Max del fundador (pregunta 73), sin costo extra. Se usa una clave de API de la organización de la Console vinculada al plan, nunca el inicio de sesión de claude.ai en el servidor. Local y CI siguen usando el adaptador con respuestas grabadas (06 RF-ARQ-011.CA4).
6. **C6 · Preguntas.** Las 72 preguntas quedan respondidas con su recomendación, con estos ajustes. La 17 y la 46 rigen desde B10 (2FA). La 47 queda en Resend, Sentry y GitHub Free durante la versión 1, y GitHub Team pasa a B10. La 48 (AWS) y la 49 (costo base) rigen desde B10. La 71 (Google Cloud) sigue antes de B1, en su plan sin costo.

## Producto

**Qué es.** Abasto es una plataforma web que le dice a una pyme qué comprar, cuánto y cuándo, y le explica cada número. Su asistente de IA, Abastin, configura la reposición con la pyme en lenguaje simple y le enseña con sus propios datos.

**Para quién.** Pymes chilenas que compran y reponen inventario. Primero distribuidoras, ferreterías y casas de repuestos con 1 a 15 sucursales.

**Para qué.** Comprar mejor y ahorrar: menos quiebres y menos sobrestock, con un ahorro que se puede demostrar (línea base congelada y modo sombra).

Decisiones aprobadas:

1. La plataforma se llama "Abasto" y el asistente de IA, "Abastin". El segmento inicial son distribuidoras, ferreterías y repuestos con 1 a 15 sucursales.
2. Todo va en español de Chile y en pesos chilenos (CLP), con costos sin IVA.
3. El objetivo es comprar mejor y ahorrar (menos quiebres y menos sobrestock), explicando cada número.
4. Abasto es multiempresa desde el día 1. Repositorio, cuentas e infraestructura son nuevos; del prototipo anterior se usa solo su conocimiento.

## Planes

5. **Gratis (autoservicio):** 1 sucursal, hasta 2 usuarios y hasta 5.000 productos. Incluye carga manual diaria de Excel o CSV, sugerencias, órdenes de compra con su ciclo completo y Abastin como asesor de configuración con tope de uso.
6. **Pago:** multisucursal con bodega central y traslados (etapa 1), Abastin permanente (etapa 1), conectores automáticos (etapa 2) y Abastin por WhatsApp y Teams (etapa 3).
7. El alta del plan Pago siempre pasa por una llamada con el fundador. El cliente la pide desde Abasto o lo contacta directo y agenda con un enlace de agenda externo (no se construye agenda propia). La solicitud se sigue en el panel del fundador (llamada agendada, integrando, activo); en la llamada se configuran las integraciones con un acceso de soporte autorizado, y el fundador activa el plan a mano. Al comienzo se cobra por transferencia o factura; el cobro en línea llega en la etapa 4.
8. Límites y precios se guardan como configuración, sin tocar código. Quien pasa de Gratis a Pago conserva sus datos y su configuración.

## Roles

9. **Super-admin de plataforma (el fundador):** panel con todas las empresas (plan, estado, fecha de alta, última actividad, uso de productos, sucursales, cargas e IA); cambia planes, suspende cuentas, ve alertas (por ejemplo, una empresa que dejó de cargar datos) y sigue las solicitudes de plan de pago. Por defecto no ve datos comerciales, solo resúmenes; para dar soporte, la empresa lo autoriza y queda registrado. 2FA obligatoria.
10. **En cada empresa:** Administrador (configura, invita usuarios, aprueba órdenes de compra), Comprador (ve sugerencias y arma órdenes) y Encargado de sucursal (ve y carga datos solo de sus sucursales). 2FA obligatoria para los Administradores.

## Recorrido

11. Registro con correo y contraseña o con Google; la empresa queda en plan Gratis.
12. Abastin hace el onboarding como asesor de reposición: pregunta en lenguaje simple (empresa, RUT, rubro, sucursales y bodega central, sistema de ventas, proveedores, cada cuánto pide, plazos, mínimos y múltiplos, tolerancia al quiebre), recomienda el modelo de reposición por segmento y enseña con los datos de la propia pyme (inventario promedio, pedidos al mes y riesgo de quiebre por opción; stock de seguridad, punto de pedido y nivel de servicio). La recomendación sale de reglas deterministas; la IA conversa, explica y enseña, pero no inventa números ni guarda nada sin confirmación. Siempre hay un formulario común alternativo. En el plan Pago queda como asesor permanente y avisa cambios (por ejemplo, un proveedor que demora más de lo declarado). Para clientes de Pago el alta es la llamada, no el onboarding por chat.
13. Primera carga: mínimo 12 meses de ventas (ideal 24) y el stock actual; opcionales el maestro de productos, proveedores, órdenes de compra con fecha de recepción y comprometido. Abastin reconoce las columnas y el usuario confirma.
14. Uso diario: se sube el stock del día y las ventas nuevas; validación con errores por fila; cálculo en segundo plano con aviso al terminar; si falla, se conserva el último cálculo bueno.
15. Sugerencias: resumen (cuánto comprar, riesgo de quiebre, sobrestock), lista filtrable por proveedor, sucursal y clases, explicación en palabras de cada número, modelo usado por producto y ajuste manual con motivo.
16. Órdenes de compra agrupadas por proveedor respetando mínimos y múltiplos; aprobación del Administrador; PDF, Excel o correo al proveedor; recepción total o parcial que alimenta los plazos.
17. Plan Pago: reparto de la bodega central y traslados entre sucursales, con documento propio (borrador, enviado, recibido).

## Motor

18. Se reutiliza del prototipo lo que funciona: clase de frecuencia, winsorización corregida, plazos desde órdenes y recepciones, stock de seguridad, nivel objetivo, tránsito, códigos equivalentes; y del motor secundario, los estados nuevo y sin movimiento, el nivel de servicio como dato, MOQ y múltiplo, motivos, banderas y explicación paso a paso.
19. Correcciones y mejoras de la etapa 1: calendario por empresa y sucursal con feriados de Chile y todo en días hábiles; posición de inventario única (físico con negativo como 0, menos comprometido, más tránsito de órdenes enviadas por su saldo; las atrasadas avisan; recepciones marcadas o inferidas); demanda corregida por días censurados; plazo por mediana con al menos 3 recepciones y variabilidad guardada; política explícita por producto (se elimina "solo A y B compran"); cuatro modos (periódico R,S o con lote mínimo R,s,S; mínimo-máximo revisado a diario; contra pedido; mínimo fijo) asignables a empresa, proveedor, segmento o producto, donde gana lo más específico; Poisson en enteros si la venta esperada en R + L es menor a 10; días de pedido reales por proveedor; nivel de servicio por ciclo explicado con quiebres al año, por frecuencia y valor, con marca de producto crítico; unidades de compra, factor, MOQ, múltiplos y redondeo; relleno del monto mínimo solo si conviene frente al flete; red del plan Pago con compra por escalón de la bodega central, reparto igualando cobertura y traslados solo con exceso real; calidad de datos (cuarentena, semáforo de confianza, documentos mapeados, ventas especiales confirmadas, estacionales detectados); ahorro demostrable con línea base congelada, modo sombra de 4 a 8 semanas y 7 indicadores.
20. Segmentación en tres ejes calculados solos: frecuencia (A a D, regla del prototipo, por sucursal), valor (ABC por dinero 80/95 a nivel de red; alternativas por margen o por frecuencia de pedido; piezas como opción) y patrón de demanda (ADI/CV², regular, errático, esporádico, grumoso), más la marca crítico que pone el dueño. Sin XYZ. El usuario ve la política y su porqué, no la celda. Una clase cambia solo si se repite dos meses seguidos; los meses casi sin stock no cuentan; los cortes son configurables con vista previa.
21. Abastin recomienda con el árbol de decisión determinista (Pasos 0 a 15; el Paso 16 de pedido conjunto, después).
22. Se corrigen dos errores del prototipo confirmados en el código: el plazo en días corridos dividido por 22 días hábiles, y la fila de la bodega central de productos importados que usaba el plazo de traslado de 1 a 2 días.
23. En el plan Gratis (una sucursal) la lógica de red está apagada.
24. Donde no hay cambio intencional, el motor nuevo da lo mismo que el prototipo; cada corrección tiene su prueba.

## Arquitectura

25. Una sola base Postgres compartida, con cada empresa aislada por RLS sobre `empresa_id`; el servidor usa un usuario de base que no puede saltarse esas reglas; pruebas automáticas de aislamiento en cada cambio que bloquean la publicación.
26. Piezas: web Next.js en Vercel para las pymes y el panel del fundador; API en Python (FastAPI, SQLAlchemy 2, Pydantic v2, Alembic); trabajador con cola de trabajos (Procrastinate sobre psycopg 3) que corre el motor (Python con Polars); Postgres en Supabase (plan Pro); almacenamiento privado; correo transaccional; monitoreo de errores; todo en EE.UU. costa este. Login con Better Auth (organizaciones, admin, 2FA). Monorepo `apps/web`, `apps/api`, `packages/engine`. Python 3.14 con uv y Node 24 LTS.
27. Abastin usa la API de Claude con herramientas, llamada solo desde el servidor; la empresa la fija el servidor antes de llamar al modelo; las herramientas son de solo lectura de la empresa del usuario o de propuesta que el usuario confirma; nunca SQL libre; el consumo se mide por empresa con tope por plan.
28. Auditoría de lo importante (configuración, aprobaciones, accesos de soporte); respaldos diarios; Ley 21.719 (rige desde el 1 de diciembre de 2026): datos personales mínimos, política de privacidad y borrado de la empresa a pedido.
29. Fallas: un archivo con errores no se usa y se explica fila por fila; un cálculo fallido se reintenta, conserva el último resultado bueno y alerta al fundador; los errores quedan en el monitoreo.
30. Pruebas: casos dorados del motor, aislamiento entre empresas en cada cambio y recorridos completos automatizados (registro, carga, sugerencias, orden de compra).
31. Costo de partida estimado del orden de 60 a 100 USD al mes más la IA, a confirmar con precios actuales (06 lo estima en ≈ 109 USD al mes; pregunta 49).

## Etapas

32. **Etapa 1:** base multiempresa, roles, panel del fundador con solicitudes de plan de pago; planes; carga Excel/CSV con reconocimiento de columnas; motor con catálogo de modelos; sugerencias con explicación; órdenes de compra completas; multisucursal y traslados (Pago); Abastin en la web; indicadores.
33. **Etapa 2:** conectores automáticos; primero uno genérico (la pyme deja su exportación diaria en una carpeta o un correo) y después Bsale y Defontana, que tienen API pública.
34. **Etapa 3:** Abastin por WhatsApp y después Teams (qué pedir hoy, avisos de quiebre, aprobar órdenes con confirmación).
35. **Etapa 4:** cobro en línea (Flow.cl o Mercado Pago) y factura electrónica; mejoras del motor: variabilidad del plazo, métodos para venta esporádica, tendencia y estacionalidad avanzada, tope de presupuesto, descuentos y compra anticipada, lote económico y pedido conjunto, desempeño de proveedores, kits y perecibles, exportar mínimos y máximos al sistema de la pyme.

| Etapa | Qué entrega | Plan | Requisitos | Dónde |
|---|---|---|---|---|
| 1 | Todo Abasto en la web: cuentas y multiempresa, panel del fundador, planes, cargas, motor, sugerencias, OC, red y traslados (Pago), Abastin en la web, indicadores; operación y salida a producción | Ambos (red y Abastin permanente: Pago) | 487 en 01 a 07, más 17 de método en 08 | 08 RF-ETP-001 y bloques B0 a B10 |
| 2 | Conector genérico por correo y por carpeta; Bsale; Defontana | Pago | 14 | 08 RF-ETP-002 |
| 3 | Abastin y avisos por WhatsApp; después Teams | Pago | 8 (más la cuenta de RF-MET-022) | 08 RF-ETP-003 |
| 4 | Cobro en línea y factura; mejoras del motor de la lista del fundador | Ambos | 33 escritos: 24 comprometidos, 2 sujetos a la pregunta 36 y 7 propuestas fuera de la lista que no entran hasta que el fundador las pida | 08 RF-ETP-004 |

## Método

36. Plan de trabajo aprobado por el fundador; tareas de punta a punta; 3 a 5 agentes en paralelo en copias separadas del código con TDD; revisión independiente; se une solo con todas las pruebas en verde (incluidas las de aislamiento); el fundador revisa una demo al cerrar cada bloque. Ambientes: local, pruebas y producción.
37. Cuentas que crea el fundador (el asistente no crea cuentas ni escribe contraseñas): antes de programar, correo exclusivo, gestor de contraseñas con 2FA y organización en GitHub; durante la etapa 1, dominio, Supabase, Vercel, Render, API de Anthropic, correo y monitoreo; después, Meta/WhatsApp Business, Flow.cl y una SpA con inicio de actividades en el SII.
38. En paralelo, el fundador valida el mercado: 15 a 20 entrevistas con pymes y 3 a 5 pilotos.

La etapa 1 se construye en 11 bloques verticales, cada uno con su demo (08 §3.2): B0 Cimientos → B1 Cuentas, empresa y equipo → B2 Panel del fundador, planes y soporte, y B3 Datos y cargas (en paralelo) → B4 Motor → B5 Sugerencias → B6 Órdenes de compra → B7 Abastin en la web → B8 Red multisucursal y Abastin permanente, y B9 Indicadores (en paralelo) → B10 Operación y salida a producción.

## Índice

### Cómo leer los documentos

Lea primero este documento. Para un tema, vaya al capítulo dueño (00 §1.2): los demás lo citan por ID y no lo repiten. 00 fija nombres, estados, umbrales y contratos; prevalece sobre los capítulos. Cada requisito tiene ID, etapa, plan, criterios de aceptación en formato EARS y fuentes; lo que no decidió el fundador va marcado [PROPUESTA] y está en las preguntas de abajo.

| Archivo | Qué cubre | Requisitos (funcionales / no funcionales) |
|---|---|---|
| `docs/requerimientos/00-convenciones-y-glosario.md` | Reglas de oro, formato de requisitos, nombres y unidades, glosario, entidades, máquinas de estado, plan × función, umbrales por defecto, retención, roles y permisos, contratos C1 a C10, eventos y tipos de propuesta | 0 / 0 (es el contrato común) |
| `docs/requerimientos/01-plataforma-y-planes.md` | Registro, empresa, sucursales, usuarios, invitaciones, roles, 2FA, planes y límites, cambio de plan, solicitud de plan de pago, panel del fundador, alertas, suspensión y borrado, acceso de soporte, avisos | 76 / 4 |
| `docs/requerimientos/02-datos-y-cargas.md` | Maestros, calendario y feriados, tipos de archivo, carga inicial y diaria, reconocimiento de columnas, validación por fila, cuarentena, documentos, comprometido, retención de hechos, conectores (E2) | 73 / 5 |
| `docs/requerimientos/03-motor-de-calculo.md` | Corrida y disparos, días hábiles, posición de inventario, demanda, segmentación, plazos, servicio, cuatro modos, árbol Pasos 0 a 15, redondeo, monto mínimo, red, semáforo, explicación, configuración, propuestas del motor, equivalencia y casos dorados, mejoras (E4) | 104 / 5 |
| `docs/requerimientos/04-sugerencias-compras-e-indicadores.md` | Pantallas de sugerencias, ajustes y reglas recurrentes, órdenes de compra (armado, aprobación, envío, recepción, atraso), traslados, indicadores, línea base y modo sombra | 76 / 5 |
| `docs/requerimientos/05-abastin.md` | Conducta de Abastin, onboarding y formulario común, mapeo, recomendación con el árbol, enseñanza, propuestas y confirmación, herramientas, asesor permanente, consumo y tope, evaluación, canales (E3) | 46 / 3 |
| `docs/requerimientos/06-arquitectura-seguridad-y-rnf.md` | Piezas y despliegue, RLS y roles de base, Better Auth, archivos, cola, correo, seguridad de Abastin, auditoría, Ley 21.719 y retención, monitoreo y respaldos, tiempos, capacidad y costos, pruebas y puertas | 71 / 10 |
| `docs/requerimientos/07-modelo-de-datos-y-api.md` | Modelo físico y políticas RLS por tabla, migraciones, contrato de la API (rutas, errores, paginación, idempotencia), trabajos en cola, Better Auth ↔ dominio | 61 / 3 |
| `docs/requerimientos/08-etapas-y-construccion.md` | Alcance por etapa, bloques de la etapa 1 y sus demos, definición de terminado, método, ambientes, cuentas, riesgos y validación de mercado | 20 / 1 |
| **Total** | | **527 / 36** |

Referencias de investigación: `docs/referencia/reposicion-experto.md` [EXP] y `docs/referencia/motor-calculo.md` [PMC] (verificadas); `inventario-funcional.md` [PIF] y `modelo-datos.md` [PMD] (no revisadas: se comprueban contra el código del prototipo).

### Requisitos no funcionales clave

| Tema | Qué se exige | Dónde |
|---|---|---|
| Aislamiento | RLS forzada en toda tabla con `empresa_id`; roles en ejecución sin bypass; empresa fijada por el servidor; pruebas de aislamiento en cada cambio que bloquean la unión | 06 RF-SEG-001 a 005, RF-PRU-001 a 003; 07 RF-BD-003 a 008 |
| Tiempos | API ≤ 800 ms p95 en lecturas y ≤ 1.500 ms en escrituras; primera página de sugerencias ≤ 2 s p95; corrida ≤ 120 s con 1 sucursal y 5.000 productos, ≤ 600 s con 15 sucursales; carga diaria de 50.000 filas ≤ 60 s; primer texto de Abastin ≤ 10 s | 06 RNF-OPS-001 a 004 |
| Capacidad | 150 empresas activas (al menos 10 en Pago), 500 usuarios, 50 simultáneos, 200 corridas y 400 cargas al día | 06 RNF-OPS-005 |
| Disponibilidad y datos | ≥ 99,5% al mes; pérdida máxima de 24 h; volver a operar en ≤ 8 h; respaldo diario y externo con simulacro de restauración | 06 RNF-OPS-006, RNF-OPS-007, RF-OPS-007 a 009 |
| Motor | Determinista y reproducible; suite dorada GD-01 a GD-70 (sin GD-49); igual al prototipo donde no hay cambio intencional | 03 RNF-MOT-001 a 005, RF-MOT-155, 156, 160 |
| Abastin | Abasto funciona completo sin Abastin; ningún número sale de la IA; evaluación antes de publicar cualquier cambio de modelo o de instrucciones | 05 RNF-ABA-001 a 003, RF-ABA-002, RF-ABA-121 |
| Privacidad | Datos personales mínimos, seudónimo para los clientes de la pyme, retención con una tabla única, borrado a pedido, derechos de los titulares | 06 RF-SEG-025 a 032 |
| Costo | Versión 1 (B0 a B9): 0 USD al mes de base, con planes gratis (cambio C2). Desde B10: ≤ 115 USD al mes sin IA mientras no se active nada "con crecimiento". IA con tope por plan y límite de gasto por ambiente | 06 RNF-OPS-008, RF-SEG-022; cambio C2 |
| Configuración | Umbrales, límites, precios y modelo de IA se cambian sin desplegar código | 00 §8; 01 RNF-PLAT-001 |

## Preguntas abiertas para el fundador

Cada capítulo ya está escrito con la recomendación; si decides otra cosa, se cambia solo el valor o el requisito citado.

| # | Pregunta | Recomendación (valor usado) | Dónde |
|---|---|---|---|
| 1 | ¿Precio de lista del plan Pago? | No publicarlo por ahora: se conversa en la llamada y se fija por empresa al activar | 00 §11.6; 01 pregunta 8 |
| 2 | ¿Límites del plan Pago y topes de IA? | 16 sucursales (15 + bodega central), 30 usuarios, 50.000 productos (si pasa la prueba de rendimiento); IA 2 USD al mes en Gratis y 30 en Pago | 00 §11.5; 06 pregunta 12 |
| 3 | Al bajar de Pago a Gratis, ¿qué pasa con lo que excede el límite? | Eliges con el cliente qué sucursal y qué usuarios quedan activos; el resto se desactiva sin borrar nada y vuelve si regresa a Pago. Un traslado ya enviado a la sucursal que queda activa se puede seguir recibiendo (los demás quedan como historia), y las OC ya enviadas a una sucursal que queda inactiva se pueden recibir o cerrar con faltante | 00 §11.14; 01 preguntas 1 y 19 |
| 4 | Mientras integras a un cliente (`integrando`), ¿ya tiene las funciones de Pago? | Sí, para crear sucursales, bodega y rutas en la llamada | 01 pregunta 2 |
| 5 | ¿Qué productos cuentan para el límite de 5.000? | Todos los del maestro no eliminados, aunque estén descontinuados | 01 pregunta 7 |
| 6 | ¿Hasta dónde llega Abastin en Gratis? | Onboarding, cargas, configuración y explicación de un producto; la operación diaria y los avisos son de Pago | 05 pregunta 1 |
| 7 | ¿Qué modelo usa Abastin y alcanza el tope Gratis? | `claude-opus-5-5` en todas las funciones; ≈ 0,83 USD por onboarding con el recargo de EE.UU., unos 41% del tope de 2 USD. Bajar de modelo por costo es tu decisión y exige pasar la evaluación | 05 preguntas 2 y 3 |
| 8 | ¿Se pide que la IA procese solo en EE.UU. (≈ 10% más caro, sin verificar)? | Sí, por "todo en EE.UU."; si el modelo se niega a responder, la consulta se reenvía a otro modelo solo si ese otro también procesa en EE.UU. | 00 §11.18; 05 preguntas 6 y 8; 06 pregunta 4 |
| 9 | ¿Estados `por_aprobar` y `aprobada` en la OC, con aprobación obligatoria del Administrador? | Sí; el Administrador puede aprobar la suya | 00 §11.1 |
| 10 | ¿Estado `solicitada` en la solicitud de plan de pago? | Sí, porque la agenda externa no avisa a Abasto | 00 §11.2 |
| 11 | ¿Acceso de soporte con estado `rechazado`, 72 h por defecto, 30 días como máximo y alcance de lectura o de lectura y escritura? | Sí; se corta solo al suspender o pedir el borrado, y todo queda registrado, incluso lo que solo miras | 00 §11.3; 01 preguntas 20 y 21 |
| 12 | ¿Plazo de arrepentimiento antes de borrar una empresa? | 14 días (`por_eliminar`), con exportación completa disponible mientras tanto | 00 §11.4; 01 RF-PLAT-081 |
| 13 | ¿Una sola bodega central por empresa en la etapa 1? | Sí | 00 §11.7 |
| 14 | ¿El Encargado registra recepciones y traslados de sus sucursales? | Sí (se lee como "cargar datos de sus sucursales") | 00 §11.8 |
| 15 | ¿Una persona puede estar en varias empresas? | Sí, por invitación, con un selector de empresa; solo puede crear una empresa por autoservicio quien todavía no pertenece a ninguna (evita empresas Gratis repetidas) | 01 pregunta 3 |
| 16 | ¿Cómo se cambia el correo de un usuario? | Solo tú, con el cambio asistido: confirma la dirección nueva, la anterior puede decir "No fui yo", se aplica recién a las 72 h y, si la persona es Administrador, lo confirma otro Administrador de su empresa (si es el único, bastan la espera y el aviso) | 01 pregunta 15 |
| 17 | ¿Qué 2FA se acepta? | Solo una aplicación de códigos en el teléfono (por ejemplo, Google Authenticator) más 10 códigos de respaldo, también al entrar con Google; se pide en cada inicio de sesión (no hay "recordar este equipo"); tu cuenta de super-admin entra sin Google y hay como máximo 2 | 01 preguntas 4 y 5; 06 pregunta 8; 00 §11.15 |
| 18 | ¿Contraseña mínima y verificación del correo? | 10 caracteres; correo verificado antes del primer acceso | 01 pregunta 6; 06 pregunta 15 |
| 19 | ¿Qué pasa con una pyme con menos de 12 meses de historia? | Se mantiene el mínimo de 12 meses; solo tú lo bajas para una empresa, con motivo | 02 pregunta 1 |
| 20 | ¿Cuánto tiempo se guardan los datos? | Archivos 90 días (30 si se rechazaron); ventas, stock y comprometido 36 meses; números del cálculo diario 90 días y su explicación 35; una foto por mes cerrado 25 meses; conversaciones con Abastin 180 días; auditoría 24 meses | 06 pregunta 10 (única pregunta de plazos; 00 §8.7) |
| 21 | ¿Se guarda el RUT de los clientes de la pyme? | No: solo un seudónimo | 02 pregunta 3; 07 pregunta 3 |
| 22 | ¿Qué puede cambiar el Comprador? | Datos de productos y condiciones de compra sí; proveedores no; las marcas del dueño, el corte de historia y las equivalencias solo los propone | 02 pregunta 4 |
| 23 | ¿Qué archivos se aceptan? | .xlsx, .xlsm, .xls, .csv y .txt hasta 100 MB; libros con macros o vínculos se rechazan con instrucciones | 02 pregunta 5 |
| 24 | ¿Quién mantiene los feriados y a qué hora se avisa la falta de datos? | Tú, una vez al año, con alerta 60 días antes; aviso de datos faltantes a las 11:00 | 02 preguntas 6 y 7 |
| 25 | ¿Cómo se evita contar dos veces una OC registrada también en el sistema de la pyme? | Campo "N° de esta OC en tu sistema" y cuarentena por OC parecida dentro de 3 días hábiles | 02 pregunta 8 |
| 26 | ¿El conector genérico parte por correo o por carpeta? | Correo primero | 02 pregunta 9 |
| 27 | ¿Mejoras de datos fuera de tu lista (moneda extranjera, empaque por saltos de stock) en la etapa 4? | No por ahora | 02 pregunta 10 |
| 28 | Si un proveedor acepta pedidos cualquier día, ¿periódico o diario? | Periódico cada 5 días hábiles; mínimo-máximo solo si la pyme lo asigna | 03 F-01 |
| 29 | Mientras la pyme no diga qué hace su cliente ante un quiebre, ¿qué se supone? | Que se lleva otro producto parecido: en los días sin stock se suma como demanda la mitad de lo que se vende un día normal (factor 0,5). Para estimar la venta perdida se supone que, de cada 10 clientes que no encuentran el producto, entre 2 y 6 no te compran | 03 F-02; 04 pregunta 3; 00 §11.13 |
| 30 | Con semáforo rojo, ¿número referencial o ninguno? | Referencial, confirmado línea por línea | 03 F-03 |
| 31 | Un producto nuevo sin historia ni productos parecidos, ¿cuántas unidades mantiene? Un producto que se vende poco y no tiene precio de venta (no se puede calcular su margen), ¿se mantiene en stock o se compra solo contra pedido? | 1 unidad, con un aviso para que la pyme diga cuánto espera vender; y stock de 1 unidad, marcado "margen sin dato" en la sugerencia | 03 F-04 y F-05 |
| 32 | ¿Cómo se convierte "quiebres al año que aceptas" en nivel de servicio? | Se calcula cuánto subir o bajar el nivel de servicio en el producto típico de cada grupo (el que más se vende y más vale, para los importantes; el de venta y valor bajos, para los secundarios), y se mueve todo el grupo en esa misma cantidad, sin bajar de 80% ni pasar de 99%. Así los baratos que se venden siempre siguen con más servicio | 03 F-18 |
| 33 | Al cambiar una cantidad a mano, ¿se redondea a la caja? | Sí, siempre hacia arriba | 03 F-07 |
| 34 | ¿El plazo de cada proveedor se mide una vez por OC (sumando sus entregas parciales), con las OC de los últimos 24 meses? ¿Una corrida se da por fallida cuando más del 1% de los productos por sucursal da error (2 de 200 todavía es exitosa)? | Sí y sí | 03 F-11 y F-12 |
| 35 | Demás propuestas del motor (central sin stock para todos, contra pedido, mínimo fijo, ventas especiales, reemplazos, estacionales, relleno con perecibles, rangos de parámetros, plazo y calendario por defecto, ventana para corregir los días sin stock, redondeo de la clase B y reintentos) | La bodega central guarda para su propio mesón lo de un ciclo de despacho, sin colchón (F-06); en contra pedido se pide lo ya vendido que no está en bodega ni en camino (F-08); el mínimo fijo completa hasta el mínimo cuando el stock baja de él (F-09); una venta es especial si un cliente explica más de la mitad del mes y además supera un mes normal (F-15); se propone que un producto reemplaza a otro si tienen el mismo código del proveedor, o si en la misma familia y marca el antiguo lleva 2 meses sin venta y el nuevo vende al menos la mitad de lo que vendía el antiguo (F-16); un estacional se recibe solo si quedan al menos 10 días hábiles de temporada (F-17); al completar el monto mínimo con productos que vencen, lo adelantado cubre como máximo la mitad de su vida útil (F-20); plazo por defecto de 10 días hábiles y calendario de lunes a viernes (00 §11.9); 120 días hábiles para corregir la venta de los días sin stock, redondeo de la clase B desde 0,25 de caja y 3 reintentos de una corrida fallida (00 §11.10); y los rangos editables de 03 §3.16 (F-10) | 03 F-06, F-08 a F-10, F-15 a F-17, F-20; 00 §11.9 y §11.10 |
| 36 | ¿La lista priorizada cuando no alcanza la caja va en la etapa 1 o en la 4? | Etapa 4, con el tope de presupuesto | 03 F-13; 04 pregunta 11 |
| 37 | ¿Simulador "¿qué pasa si?" y meta de nivel de atención (fill rate: "quiero atender el 98% de lo que me piden") en la etapa 1? | No: el simulador queda escrito para la etapa 4 como propuesta y la meta queda fuera; ninguno se construye hasta que lo pidas. En la etapa 1 están la vista previa de la configuración, la comparación de opciones del onboarding y el fill rate estimado | 03 F-14 y F-19 |
| 38 | Durante el modo sombra, ¿se bloquea crear OC desde las sugerencias? ¿Es obligatorio? | Sí se bloquea; es opcional y recomendado (sin línea base no se muestra ahorro) | 04 preguntas 1 y 2 |
| 39 | ¿Motivo en todo cambio de cantidad de la OC? ¿El ajuste permite restar? | Sí y sí | 04 preguntas 4 y 5 |
| 40 | ¿Las OC hechas fuera y cargadas por archivo se editan en Abasto? ¿Se puede pedir aprobación de una línea bajo la compra mínima del proveedor o fuera de su múltiplo? | No: se actualizan con una carga nueva desde el sistema de la pyme. Lo segundo solo marcando "El proveedor aceptó esta cantidad" con un texto que ve el Administrador | 04 preguntas 7 y 8 |
| 41 | ¿Entran en la etapa 1 un grupo de comparación para medir el ahorro (productos o sucursales que siguen sin Abasto), la medición de si cada ajuste manual mejoró o empeoró el resultado, y el GMROI (margen bruto del año por cada peso invertido en inventario)? | No: quedan escritos para la etapa 4 como propuesta y solo se construyen si los pides | 04 pregunta 10 |
| 42 | Valores para proteger el correo de la OC y para los indicadores | Los propuestos: correo de la OC con 3 copias como máximo y notas de hasta 500 caracteres, 10 correos al día para una empresa con menos de 14 días o sin ventas cargadas, y pausa si más del 5% de los envíos de 7 días rebotan o reciben quejas. Indicadores: ajustes manuales vigentes 7 días, reglas recurrentes que terminan a los 90 días, venta perdida medida en las últimas 12 semanas, adherencia medida desde 30 sugerencias, línea base con foto de stock en al menos 80% de los días, y salud de datos en rojo con más de 3 días hábiles sin carga (amarillo con 1% y rojo con 5% de stock negativo) | 04 preguntas 9 y 12 |
| 43 | ¿Cuánto tiempo y quién ve las conversaciones de Abastin? | Solo su autor; el soporte ve solo las que el autor comparte con un acceso vigente; 180 días | 05 preguntas 4 y 5 |
| 44 | ¿Avisar también cuando un proveedor demora menos? ¿Quién hace el onboarding? | No en la etapa 1; solo el Administrador | 05 preguntas 7 y 9 |
| 45 | ¿Cuánto cuesta evaluar a Abastin? | ≈ 45 USD por corrida completa; el límite de gasto de pruebas sube a 60 USD al mes | 05 pregunta 12; 06 RF-SEG-022 |
| 46 | Aprobar una OC por WhatsApp (etapa 3), ¿basta el botón? | No: botón más código de la aplicación de segundo factor, o confirmar en la web | 05 pregunta 14 |
| 47 | ¿Resend para el correo, Sentry para el monitoreo de errores y GitHub Team (4 USD al mes, necesario para bloquear la unión de un cambio cuando fallan las pruebas de aislamiento)? | Sí a los tres | 06 preguntas 1 y 13 |
| 48 | ¿Abrimos una cuenta de AWS para guardar un respaldo fuera de Supabase (permite ensayar restauraciones y cubre los archivos)? ¿Pagamos 100 USD al mes por la recuperación a un punto en el tiempo, que baja la pérdida máxima de datos de 24 horas a unos 2 minutos? | Sí a AWS (menos de 2 USD al mes); no a la recuperación a un punto en el tiempo en la etapa 1: se revisa con el primer cliente Pago | 06 preguntas 2 y 3 |
| 49 | El costo base es ≈ 109 USD al mes, sobre el rango de 60 a 100. ¿Se acepta, o se recorta el ambiente de pruebas a ≈ 92 USD, con el riesgo de que se pause por falta de uso? | Aceptar ≈ 109 USD | 06 pregunta 6 |
| 50 | ¿Quién responde por los datos antes de la SpA y quién revisa el texto legal? | Tú como persona natural hasta crear la SpA; un abogado revisa política, términos y contrato de encargo antes de abrir el registro | 06 pregunta 7 |
| 51 | Ya salió Node 26 con soporte largo; ¿seguimos con Node 24, la versión que elegiste, con mantención hasta el 30-04-2028? ¿Disponibilidad de 99,5% al mes (unas 3,6 h de corte como máximo) y mantenciones los domingos de 22:00 a 02:00? | Sí; evaluar Node 26 al cierre de la etapa 1 | 06 preguntas 9 y 11 |
| 52 | Validación de mercado: ¿mínimos por rubro y un piloto multisucursal? ¿Se puede postergar la red si los pilotos son de una sucursal? | Al menos 3 entrevistas por rubro y 3 con pymes de más de una sucursal, y un piloto en Pago con varias sucursales; si los pilotos son de una sucursal, la red se puede dejar al final de la etapa 1 | 08 §8 |
| 53 | Además de ver sugerencias y armar OC, ¿el Comprador puede enviar al proveedor una OC ya aprobada, registrar recepciones y cerrar saldos, liberar o descartar cargas en cuarentena, y crear y mover traslados? | Sí a todo; solo aprobar la OC queda para el Administrador | 00 §11 punto 20; 00 §9; 02 RF-DAT-140; 04 §3.6 a §3.8 |
| 54 | ¿Cuándo se avisa que los datos están atrasados? | A los usuarios, cuando los datos tienen 1 día hábil de atraso; a ti, cuando una empresa lleva 5 días hábiles sin una carga aceptada | 00 §11.11 |
| 55 | ¿Tu cuenta de super-admin puede ser también miembro de una empresa, por ejemplo una de demostración? | No: usa otro correo para la empresa de demostración, así tu panel nunca mezcla datos comerciales | 01 pregunta 9; RF-ADM-001.CA4 |
| 56 | ¿Las alertas de tu panel se cierran solas cuando el problema desaparece? | Sí, con la nota "Se resolvió sola"; quedan en la historia de la empresa | 01 pregunta 10 |
| 57 | ¿Quieres una alerta cuando una empresa llega a un límite de su plan (señal de venta)? | Sí, además del aviso a sus Administradores | 01 pregunta 11 |
| 58 | ¿Quieres un aviso en tu bandeja por cada empresa nueva que se registra? | Sí, en la bandeja y sin correo (el correo lo puedes activar en tus preferencias) | 01 pregunta 12 |
| 59 | ¿El cliente ve el motivo interno de una suspensión? | No: ve un mensaje de contacto; el motivo queda para ti en la ficha | 01 pregunta 13 |
| 60 | ¿Se permite que dos empresas tengan el mismo RUT en Abasto? | Sí, sin bloquear; el panel la marca como "RUT repetido" para que revises si es la misma pyme registrada dos veces | 01 pregunta 14; 07 §8.1 pregunta 4 |
| 61 | ¿Un usuario puede pedir que se elimine su cuenta ya en la etapa 1? | Sí, por la Ley 21.719; lo que hizo en la empresa queda como "Usuario eliminado" | 01 pregunta 16 |
| 62 | ¿Se crea una "Sucursal principal" al registrar la empresa? | Sí, para poder cargar datos de inmediato; se renombra en el onboarding | 01 pregunta 17 |
| 63 | ¿El cliente ve su consumo de Abastin en dólares? | No: lo ve como porcentaje de su cupo del mes y la fecha en que se renueva; tú lo ves en USD | 01 pregunta 18 |
| 64 | ¿Guardamos desde la etapa 1 una foto mensual del cálculo (25 meses), que solo sirve para medir más adelante el error del pronóstico, una mejora que no está en tu lista? | Sí: cuesta poco espacio y no se puede reconstruir después; si no la quieres, esa foto sale de la etapa 1 | 03 F-21; 06 RF-SEG-031 |
| 65 | ¿Quieres ver en tu panel, por empresa, el color de salud de sus datos y si está midiendo su línea base? ¿También cuántas OC envió en el mes y cuánto sigue las sugerencias? | Sí a la salud y a la línea base, que son estados; no a las OC enviadas ni al seguimiento de las sugerencias, que son actividad comercial y se ven solo con acceso de soporte | 04 pregunta 14; 06 RF-SEG-006.CA3; 01 RF-ADM-003 |
| 66 | En el indicador de disponibilidad de lo importante, ¿qué productos cuentan? | Los que más se venden en cada sucursal (clases de frecuencia A y B) más los críticos, activos y con venta, sin los que se compran solo contra pedido ni los marcados "no comprar"; se puede abrir por clase de valor | 04 pregunta 6 |
| 67 | Las mejoras del motor de la etapa 4 (tope de presupuesto, descuentos, pedido conjunto, desempeño de proveedores, exportar mínimos y máximos) y su explicación por Abastin, ¿son para los dos planes o solo para Pago? | Para los dos planes, como ya las calcula el motor | 04 pregunta 13; 05 pregunta 15 |
| 68 | Límites de funcionamiento de Abastin: respuestas de 150 palabras, hasta 8 llamadas al modelo por cada mensaje tuyo, hasta 20 propuestas pendientes por conversación, mensajes de hasta 2.000 caracteres, conversación nueva cuando la anterior se hace muy larga (100.000 tokens), cierre a los 7 días sin uso y menor esfuerzo de razonamiento al reconocer columnas | Usarlos y ajustarlos con la evaluación | 05 pregunta 10 |
| 69 | Notas mínimas para publicar un cambio de Abastin: 100% en números, recomendación, intentos de manipulación y negativas (cada caso se repite 3 veces); 95% en lectura de respuestas y reconocimiento de columnas; 90% en tono | Usarlas | 05 pregunta 11 |
| 70 | En el plan Pago, ¿Abastin puede preparar borradores de OC por ti? | No en la etapa 1: Abastin te lleva al armado de OC, que ya agrupa por proveedor y respeta mínimos y múltiplos | 05 pregunta 13 |
| 71 | ¿Creas también una cuenta de Google Cloud para que las pymes entren con Google? No está en tu lista de cuentas | Sí, antes de B1, con el correo exclusivo y la segunda clave activa | 08 §8 punto 7 y §3.6 |
| 72 | ¿Creas también, al planificar las etapas 2 y 3, las cuentas de desarrollador de Bsale y Defontana y la cuenta de Microsoft para Teams, que no están en tu lista? | Sí, al planificar cada etapa, con el correo exclusivo y la segunda clave activa | 08 §8 punto 6 |
| 73 | ¿Cómo se paga Claude durante la versión 1? | Con los créditos de API que trae el plan Max: 100 USD al mes desde el 07-10-2026, sin tarjeta; si se acaban, las llamadas se detienen y no se cobra nada (fuentes oficiales de Anthropic consultadas el 01-11-2026). Hay que llevar 7 días en el plan y vincular una organización de la Console desde claude.ai (Settings > Billing > API credits); el vínculo es permanente. No se compran créditos ni se activa la recarga automática, y se fija un límite de gasto en un espacio de trabajo propio de Abasto. La clave de la API vive solo en los secretos del servicio, con un nombre propio (no `ANTHROPIC_API_KEY` global en el equipo, porque Claude Code la tomaría y dejaría de usar el plan). Costo estimado de tus pruebas con `claude-opus-5-5`: ≈ 10 a 25 USD al mes en uso normal y ≈ 40 USD por corrida completa de la evaluación de 05; en el peor caso (mucho razonamiento y varias llamadas por pregunta) el mes se acerca a los 100 USD de créditos, y entonces las llamadas se detienen sin cobro (estimación propia, sin verificar con uso real) | Cambio C5 |

## Riesgos

| Riesgo | Mitigación |
|---|---|
| Una empresa ve datos de otra | RLS forzada, roles sin bypass, empresa fijada por el servidor y pruebas de aislamiento que bloquean la unión |
| El motor sugiere mal o se aparta del prototipo sin querer | Casos dorados, equivalencia con el prototipo y una prueba por corrección |
| Datos de la pyme sucios o incompletos | Validación por fila, cuarentena, semáforo de confianza y sugerencia referencial |
| Abastin inventa números o guarda sin confirmar | Números solo desde herramientas, confirmación con botón, nunca SQL libre y evaluación antes de publicar |
| Costos de IA o de infraestructura sobre lo previsto | Tope por plan, límite de gasto por ambiente, tabla de costos y nada "con crecimiento" sin tu aprobación |
| Ley 21.719 desde el 1-12-2026 | Datos mínimos, política, contrato de encargo, borrado a pedido y revisión legal antes de abrir el registro |
| Supuestos de proveedores sin verificar (Supabase, Better Auth, precios) | Verificaciones técnicas de arranque en el bloque B0 |
| La etapa 1 es grande (487 requisitos) | Bloques verticales con demo, 3 a 5 agentes en paralelo y entrevistas y pilotos durante la construcción |
| Las pymes dejan de cargar datos | Aviso de datos antiguos, alerta al fundador y conectores en la etapa 2 |
| El mercado no valida el producto o el precio | 15 a 20 entrevistas y 3 a 5 pilotos con modo sombra y línea base |

El detalle, con los IDs de cada mitigación, está en 08 §10.

## Trazabilidad

| Decisión | Requisitos que la cumplen |
|---|---|
| 1 Nombre y segmento | 01 RF-PLAT-011 (rubro); 05 RF-ABA-001 |
| 2 Español de Chile, CLP sin IVA | 00 §3.3; 02 RF-DAT-016, RNF-DAT-005; 05 RF-ABA-001; 04 RF-COM-009 |
| 3 Comprar mejor y explicar cada número | 03 RF-MOT-133; 04 RF-SUG-002, RF-SUG-007, RF-IND-001 a 016; 05 RF-ABA-031 |
| 4 Multiempresa desde el día 1; nada del prototipo salvo su conocimiento | 06 RF-SEG-001 a 005; 07 RF-BD-003 a 008; 00 §0 regla 9 |
| 5 Plan Gratis | 00 §7; 01 RF-PLAT-060 a 066; 02 RF-DAT-080 a 082, RF-DAT-090 a 092; 04 RF-SUG-001 a 015, RF-COM-001 a 024; 05 RF-ABA-003, RF-ABA-091, RF-ABA-092 |
| 6 Plan Pago | 03 RF-MOT-110 a 115; 04 RF-TRA-001 a 008; 05 RF-ABA-070 a 072; 08 RF-ETP-002, RF-ETP-003 |
| 7 Alta del Pago por llamada | 01 RF-PLAT-070, RF-PLAT-071, RF-ADM-004, RF-ADM-010 a 012, RF-ADM-040 a 042, RF-PLAT-090; 08 RF-ETP-004 (cobro en línea) |
| 8 Límites como configuración; se conservan datos al subir de plan | 01 RF-PLAT-060, RF-PLAT-061, RF-ADM-005, RF-ADM-012, RNF-PLAT-001; 02 RF-DAT-130.CA7 |
| 9 Super-admin y su panel | 01 RF-ADM-001 a 006, RF-ADM-020, RF-ADM-030 a 032, RF-ADM-040 a 045, RF-ADM-050, RNF-ADM-001; 06 RF-SEG-006, RF-SEG-007, RF-SEG-011 |
| 10 Roles en la empresa y 2FA de Administradores | 01 RF-PLAT-030 a 034, RF-PLAT-040 a 042, RF-PLAT-050, RF-PLAT-051; 02 RF-DAT-140; 04 RF-COM-007 |
| 11 Registro con correo o Google en Gratis | 01 RF-PLAT-001 a 004, RF-PLAT-010 |
| 12 Onboarding de Abastin con reglas deterministas y formulario común | 05 RF-ABA-010 a 016, RF-ABA-030 a 032, RF-ABA-040, RF-ABA-050 a 053, RF-ABA-070 a 072; 03 RF-MOT-143, RF-MOT-146 |
| 13 Primera carga con reconocimiento de columnas | 02 RF-DAT-040 a 047, RF-DAT-080 a 082; 05 RF-ABA-020, RF-ABA-021 |
| 14 Uso diario, cálculo en segundo plano, último cálculo bueno | 02 RF-DAT-050 a 056, RF-DAT-076, RF-DAT-090 a 092; 03 RF-MOT-002 a 004; 06 RF-OPS-002 |
| 15 Sugerencias | 04 RF-SUG-001 a 015 |
| 16 Órdenes de compra | 04 RF-COM-001 a 024; 03 RF-MOT-050 a 055 |
| 17 Reparto y traslados (Pago) | 03 RF-MOT-110 a 115; 04 RF-TRA-001 a 008 |
| 18 Reutilizar lo que funciona | 03 RF-MOT-031, 036, 037, 040, 050, 052, 062, 070, 073, 120, 131 a 133, 140, 155 |
| 19 Correcciones y mejoras del motor | 03 RF-MOT-010 a 013, 020 a 024, 032 a 034, 050 a 053, 060 a 065, 070 a 076, 080 a 096, 100 a 102, 105, 106, 110 a 115, 125, 150; 04 RF-IND-011 a 015 |
| 20 Segmentación en tres ejes | 03 RF-MOT-040 a 047, RF-MOT-142, RF-MOT-146 |
| 21 Árbol determinista Pasos 0 a 15 | 03 RF-MOT-080 a 096; 05 RF-ABA-030; 03 RF-MOT-205 (Paso 16, E4) |
| 22 Dos errores del prototipo corregidos | 03 RF-MOT-012, RF-MOT-112, RF-MOT-156 |
| 23 Red apagada en Gratis | 00 §7.1; 03 RF-MOT-093, RF-MOT-110; 04 RF-TRA-008 |
| 24 Igual al prototipo y prueba por corrección | 03 RF-MOT-155, RF-MOT-156, RF-MOT-160 |
| 25 Postgres compartido con RLS y pruebas de aislamiento | 06 RF-SEG-001 a 005, RF-PRU-001 a 003; 07 RF-BD-003 a 008, RNF-BD-002 |
| 26 Piezas y versiones | 06 RF-ARQ-001 a 012, RF-SEG-009 a 013, RF-SEG-033 |
| 27 Abastin con Claude desde el servidor, sin SQL, con tope | 05 RF-ABA-060 a 063, RF-ABA-090 a 092, RF-ABA-110 a 112; 06 RF-SEG-019 a 022 |
| 28 Auditoría, respaldos y Ley 21.719 | 06 RF-SEG-023 a 032, RF-OPS-007 a 009; 01 RF-PLAT-081 a 083 |
| 29 Conducta ante fallas | 02 RF-DAT-050 a 056; 03 RF-MOT-003; 06 RF-OPS-001 a 003, RF-OPS-006 |
| 30 Pruebas | 03 RF-MOT-160; 06 RF-PRU-001 a 007; 08 RF-ETP-020 |
| 31 Costo de partida | 06 RNF-OPS-008, RF-OPS-011 |
| 32 a 35 Etapas | 08 RF-ETP-001 a 004 |
| 36 Método | 08 RF-MET-001 a 005, RF-MET-010, RF-ETP-010, RF-ETP-011, RF-ETP-020 a 022 |
| 37 Cuentas del fundador | 08 RF-MET-020 a 022 |
| 38 Validación de mercado | 08 RF-MET-030, RF-MET-031 |
