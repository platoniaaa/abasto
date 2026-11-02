# 08 · Etapas y construcción

> Versión 1 · 01-11-2026 · Dueño: editor jefe · Estado: para aprobación del fundador. Prefijos: ETP (entregables por etapa) y MET (método, cuentas y validación de mercado), 00 §2.1.

## 1. Alcance

**En simple.** Este capítulo dice qué se construye en cada etapa, en qué orden se arma la etapa 1, cuándo una tarea o un bloque está terminado, cómo se trabaja (plan aprobado, agentes en paralelo con pruebas primero, revisión y unión solo en verde), qué cuentas debe crear el fundador y cuándo, qué riesgos hay y cómo se valida el mercado en paralelo.

**Qué cubre:** la lista de IDs por etapa, compilada desde el campo Etapa de cada requisito (este capítulo no reasigna etapas: si una etapa cambia, se cambia en el capítulo dueño); los bloques verticales de la etapa 1 con su objetivo, IDs, dependencias y demo; la definición de terminado; el método; el uso de los ambientes en el proceso; las cuentas del fundador; los riesgos; y la validación de mercado.

**Qué no cubre (y quién lo tiene):** el contenido de cada requisito (su capítulo dueño, 00 §1.2); la definición técnica de los ambientes, del pipeline y de las puertas de publicación (06 RF-ARQ-011, RF-ARQ-012, RF-PRU-006, RF-PRU-007); los casos dorados del motor (03 §3.20).

## 2. Decisiones que aplica

| Decisión del fundador [ESP] | Cómo la aplica este capítulo |
|---|---|
| Etapa 1: base multiempresa, roles, panel del fundador con solicitudes de plan de pago; planes; carga Excel/CSV con reconocimiento de columnas; motor con catálogo de modelos; sugerencias con explicación; OC completas; multisucursal y traslados (Pago); Abastin en la web; indicadores [ESP Etapas] | RF-ETP-001 y los bloques B0 a B10 |
| Etapa 2: conectores automáticos, primero uno genérico (carpeta o correo) y después Bsale y Defontana [ESP Etapas] | RF-ETP-002 |
| Etapa 3: Abastin por WhatsApp y después Teams [ESP Etapas] | RF-ETP-003 |
| Etapa 4: cobro en línea (Flow.cl o Mercado Pago), factura electrónica y mejoras del motor [ESP Etapas] | RF-ETP-004 |
| Plan de trabajo aprobado por el fundador; tareas de punta a punta; 3 a 5 agentes en paralelo en copias separadas del código con TDD; revisión independiente; unión solo con todas las pruebas en verde, incluidas las de aislamiento; demo al fundador al cerrar cada bloque [ESP Método] | RF-MET-001 a RF-MET-005, RF-ETP-011, RF-ETP-020 a RF-ETP-022 |
| Ambientes local, pruebas y producción [ESP Método] | RF-MET-010 |
| Cuentas que crea el fundador; el asistente no crea cuentas ni escribe contraseñas [ESP Método] | RF-MET-020 a RF-MET-022 |
| Validación de mercado en paralelo: 15 a 20 entrevistas y 3 a 5 pilotos [ESP Método] | RF-MET-030, RF-MET-031 |
| Pruebas: casos dorados del motor, aislamiento entre empresas en cada cambio, recorridos completos automatizados [ESP Arquitectura] | RF-ETP-020, RF-ETP-021 |

## 3. Requisitos funcionales

### 3.1 Alcance por etapa

Conteo al 01-11-2026: 542 requisitos con ID (507 funcionales y 35 no funcionales) en los capítulos 01 a 07; 487 son de la etapa 1, 14 de la etapa 2, 8 de la etapa 3 y 33 de la etapa 4. 00 no tiene requisitos propios (su RF-COM-020 es el ejemplo normativo de 04).

#### RF-ETP-001 · Alcance de la etapa 1

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la etapa 1 entrega un Abasto completo en la web para ambos planes: multiempresa con roles, panel del fundador, planes y límites, cargas manuales, motor, sugerencias, OC, red multisucursal y traslados del plan Pago, Abastin en la web e indicadores. Esta es la lista cerrada de IDs que la componen.

  | Capítulo | IDs de la etapa 1 |
  |---|---|
  | 01 | RF-PLAT-001 a 008, 010 a 013, 020 a 022, 030 a 034, 040 a 042, 050, 051, 060 a 066, 070 a 072, 080 a 083, 090, 100, 101, 110 a 114; RF-ADM-001 a 006, 010 a 014, 020, 021, 030 a 032, 040 a 045, 050; RNF-PLAT-001 a 003; RNF-ADM-001 |
  | 02 | RF-DAT-001, 002, 010 a 023, 030 a 032, 040 a 047, 050 a 056, 060 a 066, 070 a 076, 080 a 082, 090 a 092, 100 a 104, 110, 120, 121, 130, 131, 140; RNF-DAT-001 a 005 |
  | 03 | RF-MOT-001 a 004, 010 a 013, 020 a 024, 030 a 037, 040 a 047, 050 a 055, 060 a 065, 070 a 076, 080 a 096, 100 a 102, 105, 106, 110 a 115, 120, 121, 125, 130 a 133, 140 a 143, 146, 150, 151, 155, 156, 160; RNF-MOT-001 a 005 |
  | 04 | RF-SUG-001 a 015; RF-COM-001 a 024; RF-TRA-001 a 008; RF-IND-001 a 016; RNF-SUG-001, 002; RNF-COM-001; RNF-IND-001, 002 |
  | 05 | RF-ABA-001 a 004, 010 a 016, 020, 021, 030 a 032, 040, 050 a 053, 060 a 063, 070 a 072, 080 a 082, 090 a 093, 100, 101, 110 a 112, 120, 121; RNF-ABA-001 a 003 |
  | 06 | RF-ARQ-001 a 012; RF-SEG-001 a 033; RF-OPS-001 a 011; RF-PRU-001 a 010; RNF-OPS-001 a 008; RNF-SEG-001; RNF-ARQ-001 |
  | 07 | RF-BD-001 a 008, 010 a 031; RF-API-001 a 023; RNF-BD-001, 002; RNF-API-001 |

- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La etapa 1 debe cerrarse solo cuando todos los IDs de la tabla cumplen la definición de terminado de RF-ETP-020 y todos los bloques de RF-ETP-010 tienen su demo aprobada (RF-ETP-011).
  2. **CA2 (ubicuo).** La suite dorada del motor de la etapa 1 debe ser GD-01 a GD-70 sin GD-49, que pasa a la etapa 4 con RF-MOT-145 (03 RF-MOT-160.CA1). RF-MOT-143 (conversión de las respuestas del onboarding) es de la etapa 1.
  3. **CA3 (ubicuo).** Los requisitos de etapa 1 con plan Pago (red, traslados y Abastin permanente) deben construirse en la etapa 1 aunque los primeros pilotos sean de una sucursal (00 §7.1).
  4. **CA4 (no deseado).** Si un capítulo cambia la etapa de un requisito, entonces esta tabla debe actualizarse en la misma unión y la prueba de RNF-MET-001 debe seguir en verde.
- **Fuentes:** [ESP Etapas]; [ESP Planes]; 00 §7.1 (plan × función); 03 §10 y RF-MOT-160.
- **Relacionados:** RF-ETP-010; RNF-MET-001.

#### RF-ETP-002 · Alcance de la etapa 2

- **Etapa:** 2 · **Plan:** Pago
- **Descripción:** los conectores automáticos del plan Pago. Primero el conector genérico (la pyme deja su exportación diaria en un correo o en una carpeta) y después Bsale y Defontana, que tienen API pública. Los datos llegan por el mismo contrato C1 y el motor no cambia.

  | Capítulo | IDs de la etapa 2 |
  |---|---|
  | 01 | RF-PLAT-200 (estado de los conectores en "Plan y uso"), RF-ADM-200 (conectores en el panel) |
  | 02 | RF-DAT-200 (genérico por correo), RF-DAT-201 (genérico por carpeta), RF-DAT-202 (Bsale), RF-DAT-203 (Defontana), RF-DAT-204 (estado de cada conector) |
  | 04 | RF-COM-030 (OC y recepciones desde los conectores) |
  | 05 | RF-ABA-132 (Abastin en la configuración de conectores) |
  | 06 | RF-ARQ-101 (ingreso automático del conector genérico), RF-SEG-101 (credenciales cifradas), RF-PRU-101 (pruebas de contrato) |
  | 07 | RF-BD-040 (tablas de conectores), RF-API-040 (rutas y trabajo de conectores) |

- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La etapa 2 debe construirse en este orden: conector genérico por correo, conector genérico por carpeta, Bsale y Defontana (02 §11 pregunta 9).
  2. **CA2 (ubicuo).** Cada conector debe pasar sus pruebas de contrato (06 RF-PRU-101) y las pruebas de aislamiento antes de unirse.
  3. **CA3 (por estado).** Mientras la función `conectores` esté apagada en un plan, Abasto no debe ofrecer conectores a sus empresas (00 §7.1).
- **Fuentes:** [ESP Etapas]; [ESP Planes] (conectores automáticos del plan Pago, etapa 2).
- **Relacionados:** contrato C1 (00 §10.2).

#### RF-ETP-003 · Alcance de la etapa 3

- **Etapa:** 3 · **Plan:** Pago
- **Descripción:** Abastin por WhatsApp y después por Teams, para el plan Pago: consultas como qué pedir hoy, avisos de quiebre y aprobación de OC con confirmación.

  | Capítulo | IDs de la etapa 3 |
  |---|---|
  | 01 | RF-PLAT-201 (avisos por WhatsApp y Teams) |
  | 04 | RF-COM-031 (aprobar una OC desde WhatsApp o Teams), RF-SUG-030 ("qué pedir hoy" y avisos de quiebre) |
  | 05 | RF-ABA-130 (WhatsApp), RF-ABA-131 (Teams) |
  | 06 | RF-ARQ-102 (canales WhatsApp y Teams) |
  | 07 | RF-BD-041 (vínculo de canales), RF-API-041 (webhooks de canales) |

- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La etapa 3 debe entregar primero WhatsApp y después Teams.
  2. **CA2 (ubicuo).** La aprobación de una OC por un canal debe exigir el botón y un código vigente de la aplicación de segundo factor, o la confirmación en la web (05 RF-ABA-130.CA4; 06 RF-ARQ-102.CA3).
- **Fuentes:** [ESP Etapas]; [ESP Planes] (Abastin por WhatsApp y Teams, etapa 3).
- **Relacionados:** RF-MET-022 (cuenta de Meta/WhatsApp Business).

#### RF-ETP-004 · Alcance de la etapa 4

- **Etapa:** 4 · **Plan:** Ambos
- **Descripción:** cobro en línea y factura electrónica, y las mejoras del motor que el fundador puso en esta etapa. Algunos requisitos ya escritos para la etapa 4 son propuestas que no están en la lista del fundador: quedan fuera del alcance hasta que él los pida.

  | Grupo | IDs |
  |---|---|
  | Cobro en línea y factura | RF-PLAT-202, RF-PLAT-203, RF-ADM-201; RF-ARQ-103; RF-BD-042, RF-API-042 |
  | Mejoras del motor de la lista del fundador | RF-MOT-200 (variabilidad del plazo), RF-MOT-201 (venta esporádica), RF-MOT-202 (tendencia y estacionalidad avanzada), RF-MOT-203 y RF-SUG-031 (tope de presupuesto), RF-MOT-204 y RF-COM-032 (descuentos y compra anticipada), RF-MOT-205 y RF-COM-033 (lote económico y pedido conjunto, Paso 16), RF-MOT-206 y RF-COM-034 (desempeño de proveedores), RF-MOT-207 y RF-DAT-212 (kits y perecibles), RF-MOT-208 y RF-SUG-032 (exportar mínimos y máximos); RF-ABA-133; RF-BD-043, RF-BD-044 |
  | Condicionados a la pregunta F-13 de 03 | RF-SUG-016, RF-SUG-017 (lista priorizada cuando no alcanza la caja): etapa 4 salvo que el fundador los adelante a la etapa 1 |
  | [PROPUESTA] fuera de la lista del fundador (no entran hasta que los pida) | RF-MOT-145 (simulador ¿qué pasa si?, 03 F-19), RF-MOT-209 (error del pronóstico), RF-DAT-210 (moneda extranjera y costo internado), RF-DAT-211 (empaque por saltos de stock), RF-IND-030 a RF-IND-032 (valor agregado de los ajustes, grupo de comparación, GMROI), RF-ABA-133.CA2 (aviso de pronóstico desviado, con RF-MOT-209) |

- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El plan de trabajo de la etapa 4 (RF-MET-001) debe incluir solo los grupos "Cobro en línea y factura" y "Mejoras del motor de la lista del fundador", más RF-SUG-016 y RF-SUG-017 según la respuesta a F-13.
  2. **CA2 (no deseado).** Si un agente o un plan propone construir un requisito del grupo [PROPUESTA], entonces la tarea debe rechazarse hasta que el fundador lo apruebe por escrito; con su aprobación, el capítulo dueño le quita la marca [PROPUESTA].
  3. **CA3 (por evento).** Cuando el fundador adelanta la priorización a la etapa 1 (F-13), 04 debe mover RF-SUG-016 y RF-SUG-017 a la etapa 1 y 03 debe reducir RF-MOT-203 al tope automático y al open-to-buy, en la misma unión.
  4. **CA4 (ubicuo).** El cobro en línea debe usar Flow.cl o Mercado Pago, según elija el fundador al empezar la etapa 4.
- **Fuentes:** [ESP Etapas]; [ESP Planes] (cobro en línea en la etapa 4); 02 §11 pregunta 10; 03 §8 F-13 y F-19; 04 §11 preguntas 10 y 11.
- **Relacionados:** RF-MET-022 (Flow.cl y SpA).

### 3.2 Orden de construcción de la etapa 1

La etapa 1 se arma en bloques verticales: cada bloque entrega algo que el fundador puede usar en la web de pruebas, de la base de datos a la pantalla. Cada ID de la etapa 1 está en un solo bloque. Los bloques B0 a B9 forman la versión 1, que el fundador prueba solo, con datos sintéticos y planes gratis (costo base de 0 USD al mes). B10 es el paso a clientes reales (cambios C1 a C4 del documento maestro).

| Bloque | Objetivo | IDs que cubre | Depende de | Lo que ve el fundador en la demo |
|---|---|---|---|---|
| B0 · Cimientos | Repositorio, versiones, pipeline, ambientes, esquema base y puertas de unión, más las verificaciones técnicas de arranque | RF-ARQ-001 a 003, RF-ARQ-006, RF-ARQ-011, RF-ARQ-012; RF-SEG-008, RF-SEG-014, RF-SEG-018; RF-OPS-003, RF-OPS-004; RF-PRU-001, RF-PRU-006, RF-PRU-008 a 010; RF-BD-001, RF-BD-003, RF-BD-027 a 029; RF-API-001, RF-API-003, RF-API-004; RNF-BD-001, RNF-BD-002, RNF-API-001, RNF-ARQ-001, RNF-SEG-001 | — | Un cambio con una prueba de aislamiento fallida queda bloqueado; un cambio en verde se publica solo en pruebas; `GET /api/v1/salud` muestra versión y revisión del esquema; informe de las verificaciones de arranque |
| B1 · Cuentas, empresa y equipo | Registro, inicio de sesión, reautenticación con contraseña, empresa en Gratis, sucursal, usuarios, invitaciones, roles, límites (C6), RLS por empresa, auditoría y avisos (sin 2FA: cambio C3 del maestro) | RF-PLAT-001 a 008, 010 a 013, 020, 022, 030 a 034, 040 a 042, 060 a 063, 100, 101, 110 a 114; RF-ADM-001; RF-SEG-001 a 005, 009, 010, 012, 013, 017, 023, 024, 026, 033; RF-BD-002, RF-BD-004 a 008, RF-BD-010, RF-BD-020, RF-BD-021, RF-BD-026; RF-API-002, RF-API-005 a 008; RF-ARQ-005, RF-ARQ-010; RF-PRU-002, RF-PRU-003; RNF-PLAT-001 a 003 | B0 | Dos pymes se registran (correo y Google); el Administrador invita a un Comprador y a un Encargado y, para dar el rol Administrador, vuelve a escribir su contraseña; cada uno ve solo lo suyo; la auditoría y la bandeja de avisos muestran lo hecho; el límite de 2 usuarios de Gratis se respeta |
| B2 · Panel del fundador, planes, soporte y privacidad | Panel con todas las empresas, alertas, solicitudes de plan de pago, activación manual, cambio de plan, suspensión, borrado, acceso de soporte, recuperación asistida de cuentas y Ley 21.719 | RF-PLAT-064 a 066, 070 a 072, 080 a 083, 090; RF-ADM-002 a 006, 010 a 014, 020, 021, 030 a 032, 040 a 042, 044, 045, 050; RF-SEG-006, RF-SEG-007, RF-SEG-025, RF-SEG-027 a 030, RF-SEG-032; RF-BD-019, RF-BD-030, RF-BD-031; RF-API-016, RF-API-023; RNF-ADM-001 | B1 | Una pyme pide el plan Pago desde Abasto y ve el enlace de agenda; el fundador la sigue (llamada agendada, integrando, activo) con un acceso de soporte autorizado y registrado; suspende y reactiva; programa y cancela un borrado; el panel no muestra datos comerciales |
| B3 · Datos y cargas | Maestros, calendario y feriados, plantillas, subida segura, reconocimiento determinista y confirmación de columnas, validación por fila, cuarentena, carga inicial (12 a 24 meses), rutina diaria, documentos, comprometido, calidad y retención | RF-DAT-001, 002, 010 a 017, 019 a 023, 030 a 032, 040 a 047, 050 a 056, 060 a 066, 070 a 076, 080 a 082, 090 a 092, 100 a 104, 110, 120, 121, 130, 131, 140; RF-SEG-015, RF-SEG-016, RF-SEG-031; RF-ARQ-007, RF-ARQ-009; RF-BD-011 a 013, RF-BD-024, RF-BD-025; RF-API-009, RF-API-010, RF-API-017 a 019, RF-API-022; RNF-DAT-001 a 005; RNF-OPS-003 | B1 | La pyme sube 24 meses de ventas y el stock en Excel y CSV; las columnas se reconocen y se confirman; un archivo con errores se rechaza explicando fila por fila; uno parcial queda en cuarentena; la pantalla de carga del día muestra la frescura por sucursal |
| B4 · Motor de cálculo | Corrida en segundo plano con último cálculo bueno, días hábiles, posición de inventario, demanda corregida, segmentación, plazos, servicio, cuatro modos, árbol Pasos 0 a 15, redondeo, monto mínimo, semáforo, explicación, configuración versionada, propuestas del motor y equivalencia con el prototipo | RF-MOT-001 a 004, 010 a 013, 020 a 024, 030 a 037, 040 a 047, 050 a 055, 060 a 065, 070 a 076, 080 a 096, 100 a 102, 105, 106, 110, 120, 121, 125, 130 a 133, 140 a 142, 150, 151, 155, 156, 160; RF-ARQ-008; RF-OPS-001, RF-OPS-002; RF-BD-016, RF-BD-022, RF-BD-023; RF-API-020; RF-PRU-005; RNF-MOT-001 a 005; RNF-OPS-002 | B3 | Tras la carga del día, el cálculo corre solo y avisa al terminar; la suite dorada GD-01 a GD-70 en verde, salvo GD-49 y los casos de red GD-36, GD-37, GD-38, GD-56 y GD-61, que se cierran en B8; donde no hay cambio intencional, los números coinciden con el prototipo; el error del plazo dividido por 22 corregido con su prueba (CI-01); una corrida fallida conserva el último cálculo bueno y alerta al fundador |
| B5 · Sugerencias con explicación | Resumen, lista filtrable, política y su porqué, semáforo, explicación paso a paso, ajustes manuales y reglas recurrentes | RF-SUG-001 a 015; RF-API-011; RNF-SUG-001, RNF-SUG-002 | B4 | Resumen (cuánto comprar, riesgo de quiebre, sobrestock); lista por proveedor, sucursal y clases; cada número explicado en palabras; modelo usado por producto; ajuste manual con motivo y regla recurrente; exportación a Excel |
| B6 · Órdenes de compra | Armado por proveedor con MOQ, múltiplo y monto mínimo, aprobación, PDF, Excel y correo, recepción total o parcial, atraso, recepción inferida, cierre y anulación | RF-COM-001 a 024; RF-BD-014, RF-BD-015; RF-API-012, RF-API-021; RNF-COM-001 | B5 | Desde las sugerencias nace una OC por proveedor; el Administrador la aprueba; sale en PDF, Excel y por correo; se recibe en dos partes; el plazo medido del proveedor se actualiza; una OC atrasada avisa |
| B7 · Abastin en la web | Onboarding conversacional y formulario común, mapeo con IA, recomendación por segmento con comparación (C9), enseñanza, propuestas con confirmación, herramientas, seguridad, consumo y tope, y evaluación antes de publicar | RF-ABA-001 a 004, 010 a 016, 020, 021, 030 a 032, 040, 050 a 053, 060 a 063, 080 a 082, 090 a 093, 100, 101, 110 a 112, 120, 121; RF-MOT-143, RF-MOT-146; RF-SEG-019 a 022; RF-ARQ-004; RF-BD-017; RF-API-015; RNF-ABA-001 a 003; RNF-OPS-004 | B2, B3, B4, B5 | Abastin hace el onboarding en lenguaje simple y el formulario común llega al mismo resultado; propone el mapeo de un archivo; recomienda por segmento con inventario promedio, pedidos al mes y quiebres al año; enseña stock de seguridad y punto de pedido; nada se guarda sin "Confirmar"; al llegar al tope, Abasto sigue funcionando; la evaluación queda aprobada |
| B8 · Red multisucursal y Abastin permanente (Pago) | Bodega central, compra por escalón, reparto igualando cobertura, traslados solo con exceso real, documento de traslado, rutas, y asesor permanente con avisos | RF-PLAT-021; RF-DAT-018; RF-MOT-111 a 115; RF-TRA-001 a 008; RF-API-013; RF-ABA-070 a 072 | B2, B6, B7 | Una empresa en Pago con bodega central y tres sucursales: la central compra por escalón, reparte y sugiere un traslado; GD-36, GD-37, GD-38, GD-56 y GD-61 en verde; la fila de la bodega central de un importado usa el plazo del proveedor (CI-02, decisión 22); el traslado pasa por borrador, enviado y recibido; Abastin avisa que un proveedor demora más de lo declarado; en Gratis la red está apagada |
| B9 · Indicadores, línea base y modo sombra | Siete indicadores, insignia de salud, adherencia, modo sombra de 4 a 8 semanas, línea base congelada y comparación honesta | RF-IND-001 a 016; RF-BD-018; RF-API-014; RNF-IND-001, RNF-IND-002 | B6 | Tablero de 7 indicadores con su definición; modo sombra iniciado y línea base congelada con sus definiciones; la comparación con la línea base muestra el ahorro con su rango y sus supuestos |
| B10 · Paso a clientes reales | Salud y monitoreo, alertas técnicas, respaldos y restauración, mantención, control de gasto, recorridos completos, rendimiento y puerta de producción; además, 2FA, contratación de los planes pagados y creación del ambiente de producción (cambios C3 y C4 del maestro) | RF-OPS-005 a 011; RF-PRU-004, RF-PRU-007; RNF-OPS-001, RNF-OPS-005 a 008; RF-PLAT-050, RF-PLAT-051; RF-ADM-043; RF-SEG-011 | B0 a B9 | Los recorridos completos (registro, carga, sugerencias, OC) corren solos en pruebas y en verde; el Administrador activa su 2FA y la reautenticación pasa a pedir el código; simulacro de restauración con su tiempo; página de costos del mes con los planes pagados aprobados; publicación a producción con la puerta de 06 y el primer piloto entrando |

**Paralelismo esperado.** Con 3 a 5 agentes: B0 primero; después B1; con B1 cerrado corren a la vez B2 y B3; B4 sigue a B3; B5 y la parte de mapeo de B7 pueden avanzar en paralelo una vez que B4 entrega C2 y C3; B6 sigue a B5; B9 y B8 pueden correr en paralelo después de B6; B10 se prepara desde B0 (monitoreo, respaldos) y se cierra al final.

**Verificaciones técnicas de arranque (parte de B0).** Antes de escribir código de negocio se comprueba y se deja anotado, con su fuente: (1) que el rol `postgres` de Supabase puede crear roles con `BYPASSRLS` para `abasto_migraciones`, `abasto_puerta` y `abasto_respaldo` (06 RF-SEG-002; 07 RF-BD-003); (2) la lista de rutas que registra Better Auth en la versión fijada, para la prueba de 06 RF-SEG-033.CA2; (3) las opciones marcadas "sin verificar" de DOC-SENTRY-PY, DOC-XLSXWRITER, DOC-SUPA-SUBIDA, DOC-AWS-S3 y DOC-SUPA-PGAUDIT (06 §1.1); (4) los precios vigentes de Render y de los modelos de Claude (06 RNF-OPS-008; 05 RF-ABA-110). Si una verificación falla, el capítulo dueño cambia el requisito antes de construirlo.

#### RF-ETP-010 · Orden y dependencias de los bloques

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los bloques se construyen en el orden de la tabla de §3.2, y un bloque empieza solo cuando están cerrados los bloques de los que depende, para que cada demo se haga sobre algo que ya funciona.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El plan de trabajo (RF-MET-001) debe asignar cada ID de la etapa 1 a exactamente un bloque de la tabla de §3.2.
  2. **CA2 (por estado).** Mientras un bloque del que depende otro no esté cerrado (RF-ETP-021), el plan no debe asignar tareas del bloque dependiente que necesiten sus tablas, rutas o funciones, salvo pruebas y diseño de pantallas.
  3. **CA3 (no deseado).** Si una verificación técnica de arranque falla, entonces B1 no debe empezar hasta que el capítulo dueño cambie el requisito afectado y el fundador apruebe el cambio si toca una decisión suya.
  4. **CA4 (opcional).** Donde los pilotos sean solo de una sucursal, el fundador puede postergar B8 al final de la etapa 1, sin sacarlo de ella (RF-ETP-001.CA3).
- **Fuentes:** [ESP Método] (tareas de punta a punta; demo por bloque); 06 §1.1 (fuentes sin verificar).
- **Relacionados:** RF-ETP-011, RF-ETP-021.

#### RF-ETP-011 · Demo de cierre de cada bloque

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** al cerrar cada bloque, el fundador revisa una demo en el ambiente de pruebas con datos sintéticos, siguiendo un guion escrito que muestra lo de la columna "Lo que ve el fundador". Su aprobación cierra el bloque.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un bloque cumple RF-ETP-021.CA1 a CA3, el equipo debe preparar en el ambiente de pruebas el guion de la demo con los pasos, los datos sintéticos que usa (06 RF-PRU-010) y el resultado esperado de cada paso.
  2. **CA2 (por evento).** Cuando el fundador aprueba la demo, el bloque debe quedar cerrado con la fecha, el guion y la lista de observaciones en `docs/demos/` del repositorio.
  3. **CA3 (no deseado).** Si en la demo falla un paso o el fundador pide un cambio que contradice un requisito, entonces el bloque debe seguir abierto y el cambio debe pasar por el capítulo dueño antes de corregirse.
  4. **CA4 (ubicuo).** Una demo no debe usar datos de una pyme real ni del prototipo (00 §0 regla 9).
- **Fuentes:** [ESP Método] ("el fundador revisa una demo al cerrar cada bloque").
- **Relacionados:** 06 RF-PRU-010 (datos sintéticos).

### 3.3 Definición de terminado

#### RF-ETP-020 · Definición de terminado de una tarea

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una tarea está terminada cuando cumple los criterios de aceptación de los IDs que dice cumplir, con pruebas escritas antes del código, revisión independiente y todo el pipeline en verde. Vale para todas las etapas.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Cada criterio de aceptación de los IDs de la tarea debe tener al menos una prueba automática que lo nombra (por ejemplo `RF-COM-020.CA2`) o, si solo se puede comprobar en una demo, un paso del guion de RF-ETP-011.
  2. **CA2 (ubicuo).** Las pruebas de la tarea deben haberse escrito y visto fallar antes del código que las hace pasar (TDD, RF-MET-003).
  3. **CA3 (ubicuo).** El pipeline de 06 RF-PRU-006 debe estar en verde: pruebas unitarias, de integración, casos dorados del motor que toque la tarea (03 §3.20), pruebas de aislamiento `aislamiento` (06 RF-PRU-001 a 003), pruebas de migraciones (06 RF-PRU-008), análisis de dependencias y secretos (06 RF-PRU-009) y el contrato OpenAPI (07 RNF-API-001).
  4. **CA4 (ubicuo).** La tarea debe tener la aprobación de una revisión independiente (RF-MET-004) sin observaciones abiertas.
  5. **CA5 (no deseado).** Si una prueba de aislamiento falla, se marca como inestable o se salta, entonces la tarea no debe unirse, aunque el resto esté en verde (06 RF-PRU-003.CA7).
  6. **CA6 (ubicuo).** La tarea no debe dejar números sueltos: todo umbral nuevo debe tener su clave en 00 §8 (00 §0 regla 3).
- **Fuentes:** [ESP Método] (TDD; revisión independiente; unión con todas las pruebas en verde, incluidas las de aislamiento); [ESP Arquitectura] (pruebas automáticas que bloquean la publicación).
- **Relacionados:** RF-MET-003 a RF-MET-005; 06 RF-PRU-006.

#### RF-ETP-021 · Cierre de un bloque

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un bloque se cierra cuando todas sus tareas están terminadas, sus recorridos funcionan en el ambiente de pruebas y el fundador aprobó la demo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Todos los IDs del bloque deben cumplir RF-ETP-020.
  2. **CA2 (ubicuo).** El bloque debe estar publicado en el ambiente de pruebas desde la rama principal, con el pipeline en verde.
  3. **CA3 (ubicuo).** Los recorridos completos de 06 RF-PRU-004 que tocan el bloque deben pasar en el ambiente de pruebas.
  4. **CA4 (por evento).** Cuando el fundador aprueba la demo (RF-ETP-011.CA2), el bloque debe quedar cerrado y el plan de trabajo debe marcarlo así.
- **Fuentes:** [ESP Método].
- **Relacionados:** RF-ETP-010, RF-ETP-011.

#### RF-ETP-022 · Cierre de una etapa y paso a producción

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una etapa se cierra cuando todos sus bloques están cerrados y pasó la puerta de publicación a producción de 06. Las etapas 2, 3 y 4 siguen el mismo método con sus propios bloques, que el plan de trabajo de cada etapa define.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Una publicación a producción debe pasar la puerta de 06 RF-PRU-007, incluida la aprobación explícita del fundador.
  2. **CA2 (ubicuo).** El plan de trabajo de las etapas 2, 3 y 4 debe tener bloques verticales con la misma tabla de §3.2 (objetivo, IDs, dependencias y demo), aprobado por el fundador antes de empezar.
  3. **CA3 (no deseado).** Si una publicación a producción falla, entonces debe aplicarse la vuelta atrás de 06 RF-ARQ-012 y la etapa no debe darse por cerrada.
- **Fuentes:** [ESP Método]; [ESP Etapas].
- **Relacionados:** 06 RF-ARQ-012, RF-PRU-007.

### 3.4 Método de construcción

#### RF-MET-001 · Plan de trabajo aprobado por el fundador

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** antes de programar cada etapa hay un plan de trabajo escrito que el fundador aprueba: los bloques, sus tareas, los IDs de cada tarea y el orden. Nada se construye fuera del plan.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El plan de trabajo debe guardarse en el repositorio (`docs/plan/`) y listar por bloque sus tareas, con los IDs que cumple cada una, sus dependencias y el agente asignado.
  2. **CA2 (por evento).** Cuando el fundador aprueba el plan, el plan debe quedar con la fecha y la versión aprobadas, y solo entonces pueden empezar las tareas.
  3. **CA3 (no deseado).** Si una tarea necesita algo que no está en ningún requisito, entonces debe detenerse y pedirse el cambio al capítulo dueño (y al fundador si toca una decisión suya) antes de seguir (00 §0 reglas 2 y 8).
  4. **CA4 (por evento).** Cuando cambia un requisito durante la etapa, el plan debe actualizarse en la misma unión.
- **Fuentes:** [ESP Método] ("plan de trabajo aprobado por el fundador").
- **Relacionados:** RF-ETP-010.

#### RF-MET-002 · Tareas de punta a punta

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada tarea entrega una capacidad completa, de la migración a la pantalla, con sus pruebas, para que se pueda probar y mostrar sola.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Una tarea debe incluir, cuando su capacidad lo necesita, la migración (07), la lógica y la ruta de la API, el trabajo en cola, la pantalla web, las pruebas y la documentación de la ruta en OpenAPI.
  2. **CA2 (ubicuo).** Una tarea debe tocar una sola capacidad y caber en una revisión: si su cambio supera lo que un revisor puede revisar de una vez, debe dividirse por capacidad, no por capa.
  3. **CA3 (no deseado).** Si una tarea deja una ruta o una tabla sin pantalla ni uso, entonces debe declararlo y nombrar la tarea que la completa dentro del mismo bloque.
- **Fuentes:** [ESP Método] ("tareas de punta a punta").

#### RF-MET-003 · Agentes en paralelo en copias separadas con TDD

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** entre 3 y 5 agentes trabajan a la vez, cada uno en su propia copia del código (un worktree de git por tarea), escribiendo primero la prueba y después el código. Las tareas en paralelo se eligen para no pisarse.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Cada agente debe trabajar en un worktree propio con una rama por tarea, creada desde la rama principal vigente.
  2. **CA2 (ubicuo).** El plan debe tener a lo más 5 y, mientras haya tareas disponibles, al menos 3 agentes trabajando a la vez.
  3. **CA3 (ubicuo).** Dos tareas en paralelo no deben cambiar la misma migración ni la misma entidad de 00 §5; si lo necesitan, deben ir en serie.
  4. **CA4 (ubicuo).** Cada agente debe seguir el ciclo de TDD: escribir la prueba del criterio, verla fallar, escribir el código mínimo que la hace pasar y mejorar el código con las pruebas en verde.
  5. **CA5 (no deseado).** Si un agente necesita cambiar un contrato de 00 (nombres, entidades, estados, claves o interfaces), entonces debe detenerse y pedir el cambio al editor jefe (00, encabezado).
  6. **CA6 (ubicuo).** Ningún agente debe crear cuentas, escribir contraseñas ni usar credenciales de producción (RF-MET-020).
- **Fuentes:** [ESP Método] ("3 a 5 agentes en paralelo en copias separadas del codigo con TDD"; "el asistente no puede crear cuentas ni escribir contrasenas").
- **Relacionados:** RF-MET-004, RF-MET-005.

#### RF-MET-004 · Revisión independiente

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** toda tarea la revisa alguien que no la escribió: otro agente con instrucciones de revisión, que compara el cambio con los requisitos citados y busca errores, fugas entre empresas y números sueltos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El revisor debe ser un agente o una persona distinta del autor de la tarea, sin acceso a la conversación en que se escribió.
  2. **CA2 (ubicuo).** La revisión debe comprobar al menos: que cada criterio citado tiene prueba (RF-ETP-020.CA1); que ninguna consulta fija la empresa desde el cliente (00 §10.2 C7); que no hay SQL libre hacia Abastin (06 RF-SEG-020); que los nombres son los de 00; y que no hay números sueltos.
  3. **CA3 (no deseado).** Si la revisión deja observaciones, entonces la tarea no debe unirse hasta que el autor las resuelva y el revisor las cierre.
  4. **CA4 (ubicuo).** Toda tarea del motor que cambie un resultado debe revisarse contra los casos dorados y la equivalencia con el prototipo (03 RF-MOT-155, RF-MOT-156).
- **Fuentes:** [ESP Método] ("revision independiente").

#### RF-MET-005 · Unión solo con todo en verde

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una rama se une a la principal solo con todas las pruebas en verde, incluidas las de aislamiento, y con la revisión aprobada. Las reglas de la rama lo imponen; nadie las salta.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La rama principal debe estar protegida con las reglas de 06 RF-PRU-006: unión solo por pedido de cambios con todas las verificaciones obligatorias en verde (incluida `aislamiento`) y una revisión aprobada.
  2. **CA2 (no deseado).** Si una verificación obligatoria falla después de unir (por ejemplo, por dos uniones que juntas rompen algo), entonces la siguiente tarea debe ser corregirla o revertir la unión, y ninguna otra unión debe entrar mientras tanto.
  3. **CA3 (ubicuo).** Antes de unir, la rama debe ponerse al día con la principal y volver a pasar todo el pipeline.
- **Fuentes:** [ESP Método] ("se une solo con todas las pruebas en verde (incluidas las de aislamiento)"); [ESP Arquitectura].
- **Relacionados:** 06 RF-PRU-006, RF-PRU-007.

### 3.5 Ambientes en el proceso

#### RF-MET-010 · Uso de los ambientes local, pruebas y producción

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada agente desarrolla en local; lo unido se publica solo en pruebas, donde se hacen las demos; a producción se pasa solo con la puerta de 06 y la aprobación del fundador. La definición técnica de cada ambiente es de 06 RF-ARQ-011.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El ambiente local debe levantarse con datos sintéticos (06 RF-PRU-010) y sin ninguna credencial de pruebas ni de producción.
  2. **CA2 (por evento).** Cuando una unión entra a la rama principal, el pipeline debe publicarla en el ambiente de pruebas con sus migraciones (06 RF-ARQ-012).
  3. **CA3 (ubicuo).** Las demos de RF-ETP-011 y los recorridos completos de 06 RF-PRU-004 deben hacerse en el ambiente de pruebas.
  4. **CA4 (ubicuo).** El paso a producción debe hacerse solo al cerrar una etapa, o con una corrección urgente aprobada por el fundador, siempre por la puerta de 06 RF-PRU-007.
  5. **CA5 (no deseado).** Si una tarea necesita datos de una pyme real para probar, entonces debe usar los datos de un piloto solo en producción, con el acceso de soporte que esa pyme autorice (01 RF-PLAT-090), nunca copiándolos a local o a pruebas.
- **Fuentes:** [ESP Método] ("Ambientes: local, pruebas y produccion"); 06 RF-ARQ-011.
- **Relacionados:** RF-ETP-022.

### 3.6 Cuentas que crea el fundador

El asistente no crea cuentas ni escribe contraseñas: el fundador crea cada cuenta, activa su segunda clave y entrega al equipo solo lo necesario (por ejemplo, una clave de API de pruebas guardada como secreto del pipeline, 06 RF-SEG-014).

En la versión 1, las Tareas 0 a 23 de B0 (Fase A) corrieron en el equipo del fundador sin cuentas, y las cuentas base se piden antes de la Tarea 24 (desviación D13 del plan de B0, confirmada por el fundador el 02-11-2026). El repositorio vive en la cuenta personal del fundador y no en una organización (D3, por C2 y C6) hasta B10.

| Momento | Cuenta | Para qué | Bloque que la necesita |
|---|---|---|---|
| Antes de programar | Correo exclusivo de Abasto | Dueño de todas las demás cuentas; `correo_contacto_plataforma` | B0 |
| Antes de programar | Gestor de contraseñas con 2FA (sirve uno gratis, por ejemplo Bitwarden) | Guardar claves y códigos de respaldo | B0 |
| Antes de la Tarea 24 de B0 | Cuenta personal de GitHub del fundador con GitHub Free y el repositorio privado `abasto` en la versión 1 (desviación D3 del plan de B0, por los cambios C2 y C6 del maestro: Vercel Hobby no se conecta a repositorios de una organización); organización con Team en B10 (06 §11 pregunta 13) | Repositorio privado y pipeline; las reglas de rama las reemplazan los ganchos locales y `infra/ci/unir.py` hasta B10 (D4) | B0 |
| B10 | Dominio | Web, correo transaccional y SPF, DKIM y DMARC (06 RF-ARQ-010); en la versión 1 se usan las direcciones gratis de Vercel y Render (cambio C2) | B10 |
| Etapa 1 | Supabase en EE.UU. costa este: plan Free con el proyecto de pruebas en la versión 1; plan Pro y proyecto de producción en B10 (cambio C2) | Base de datos y almacenamiento privado | B0 |
| Etapa 1 | Vercel (Hobby en la versión 1; Pro en B10, cambio C2) | Web Next.js | B0 |
| Etapa 1 | Render (plan gratis en la versión 1; pagado en B10, cambio C2) | API y trabajador | B0 |
| Etapa 1 | API de Anthropic, con espacios de trabajo de pruebas y de producción y su límite de gasto (06 RF-SEG-022.CA3); cómo se paga en la versión 1 es la pregunta 73 del maestro | Abastin | B7 (pruebas desde B3 por el mapeo) |
| Etapa 1 | Correo transaccional (Resend Free en la versión 1, 06 §11 pregunta 1) | Invitaciones, avisos y OC por correo | B1 |
| Etapa 1 [PROPUESTA] | Google Cloud (proyecto con cliente OAuth y pantalla de consentimiento; no está en la lista del fundador, §8 punto 7) | Ingreso con Google (01 RF-PLAT-002) | B1 |
| Etapa 1 | Monitoreo (Sentry, 06 §11 pregunta 1) y monitor externo de disponibilidad | Errores y caídas | B0 |
| B10 [PROPUESTA] | Cuenta de AWS solo para el respaldo externo (06 §11 pregunta 2) | Respaldo fuera de Supabase y simulacros | B10 |
| Después de la etapa 1 | Meta y WhatsApp Business | Abastin por WhatsApp | Etapa 3 |
| Después de la etapa 1 | Flow.cl (o Mercado Pago) | Cobro en línea | Etapa 4 |
| Después de la etapa 1 | SpA con inicio de actividades en el SII | Facturar y firmar contratos como empresa | Etapa 4 (y antes de cobrar si el fundador lo decide) |

#### RF-MET-020 · Cuentas antes de programar

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** sin el correo exclusivo, el gestor de contraseñas y la organización de GitHub no empieza ninguna tarea, porque de ellas cuelgan todas las demás cuentas y el repositorio.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras no existan el correo exclusivo, el gestor de contraseñas con 2FA y la organización de GitHub, el plan no debe empezar B0. En la versión 1 rige ajustado: la Fase A de B0 (Tareas 0 a 23) corre sin cuentas y las cuentas base se piden antes de la Tarea 24 (D13, confirmada por el fundador el 02-11-2026), y en lugar de la organización basta el repositorio privado en la cuenta personal del fundador con GitHub Free (D3, por los cambios C2 y C6 del maestro); la organización con Team llega en B10.
  2. **CA2 (ubicuo).** Cada cuenta debe crearla el fundador con el correo exclusivo, con su segunda clave activa y sus códigos de respaldo en el gestor de contraseñas.
  3. **CA3 (ubicuo).** Ningún agente debe crear una cuenta, aceptar términos de un proveedor ni escribir una contraseña; cuando una tarea necesita una cuenta, debe pedírsela al fundador por escrito con el nombre del servicio y para qué.
- **Fuentes:** [ESP Método] ("antes de programar, correo exclusivo, gestor de contrasenas con 2FA y organizacion en GitHub").

#### RF-MET-021 · Cuentas durante la etapa 1

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** las cuentas de servicios se crean a medida que un bloque las necesita, según la tabla de §3.6, para no pagar meses sin uso.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el plan programa el primer bloque que necesita una cuenta de la tabla, el equipo debe pedirla al fundador con al menos una semana de anticipación.
  2. **CA2 (ubicuo).** Las claves de pruebas y de producción deben ser distintas y guardarse solo como secretos del ambiente o del pipeline (06 RF-SEG-014); ninguna debe quedar en el repositorio.
  3. **CA3 (ubicuo).** Toda cuenta con costo debe quedar anotada en `docs/operacion/costos.md` con su plan y su precio (06 RNF-OPS-008.CA1, RF-OPS-011).
- **Fuentes:** [ESP Método] ("durante la etapa 1, dominio, Supabase, Vercel, Render, API de Anthropic, correo y monitoreo"); [ESP Arquitectura] (costo de partida a confirmar).

#### RF-MET-022 · Cuentas posteriores

- **Etapa:** 3 · **Plan:** Pago
- **Descripción:** las cuentas de Meta y WhatsApp Business, del medio de pago y de la SpA se crean al acercarse la etapa que las usa.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras no exista la cuenta de Meta y WhatsApp Business verificada, el plan no debe empezar los bloques de WhatsApp de la etapa 3.
  2. **CA2 (por estado).** Mientras no existan la cuenta del medio de pago y la SpA con inicio de actividades, el plan no debe empezar el cobro en línea ni la factura electrónica de la etapa 4.
  3. **CA3 (ubicuo).** El plan de cada etapa debe listar las cuentas que necesita y cuándo, como la tabla de §3.6.
- **Fuentes:** [ESP Método] ("despues Meta/WhatsApp Business, Flow.cl y una SpA con inicio de actividades en el SII").

### 3.7 Validación de mercado en paralelo

#### RF-MET-030 · Entrevistas con pymes

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** mientras se construye la etapa 1, el fundador hace entre 15 y 20 entrevistas con pymes del segmento (distribuidoras, ferreterías y repuestos con 1 a 15 sucursales) para confirmar el problema, el precio y las decisiones abiertas de los capítulos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Las entrevistas deben ser entre 15 y 20, con al menos 3 de cada rubro del segmento y al menos 3 con más de una sucursal [PROPUESTA].
  2. **CA2 (ubicuo).** La guía de entrevista debe cubrir: cómo compran y reponen hoy, qué sistema de ventas usan, cada cuánto piden y con qué plazos, qué hace su cliente cuando falta un producto (05 OB14), cuántos quiebres al año aceptan (OB15), el dolor principal (quiebres, sobrestock o tiempo), si pagarían y cuánto, y si aceptarían un modo sombra de 4 a 8 semanas.
  3. **CA3 (por evento).** Cuando termina cada entrevista, el fundador debe anotar sus respuestas, sin datos personales de terceros, en `docs/mercado/entrevistas.md`.
  4. **CA4 (por evento).** Cuando terminan las entrevistas, el editor jefe debe resumir qué decisiones abiertas confirman o cambian (las preguntas del spec maestro) y llevarlas al fundador.
- **Fuentes:** [ESP Método] ("15 a 20 entrevistas con pymes"); [ESP Producto] (segmento inicial).
- **Relacionados:** RF-MET-031.

#### RF-MET-031 · Pilotos con pymes

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** entre 3 y 5 pymes usan Abasto en producción como piloto, con su consentimiento, modo sombra y línea base, para medir el ahorro de forma honesta antes de abrir el registro a todos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Los pilotos deben ser entre 3 y 5 pymes del segmento, y al menos uno con más de una sucursal y plan Pago, para probar la red (B8) [PROPUESTA].
  2. **CA2 (por evento).** Cuando un piloto empieza, Abasto debe iniciar el modo sombra de 4 a 8 semanas y congelar la línea base al terminarlo (04 RF-IND-011, RF-IND-012).
  3. **CA3 (ubicuo).** Cada piloto debe aceptar los términos, la política de privacidad y el contrato de encargo (06 RF-SEG-026, RF-SEG-027) antes de cargar datos.
  4. **CA4 (por evento).** Cuando termina el modo sombra de un piloto, el fundador debe revisar con la pyme la comparación con la línea base (04 RF-IND-014, RF-IND-015) y anotar en `docs/mercado/pilotos.md` lo aprendido: frecuencia real de carga, uso de las sugerencias, adherencia y ahorro con su rango.
  5. **CA5 (no deseado).** Si un piloto deja de cargar datos (alerta `sin_carga`, 01 RF-ADM-031), entonces el fundador debe contactarlo y anotar la causa.
- **Fuentes:** [ESP Método] ("3 a 5 pilotos"); [ESP Motor] (ahorro demostrable con línea base congelada, modo sombra de 4 a 8 semanas y 7 indicadores).
- **Relacionados:** 04 §3.10; RF-MET-030.

## 4. Requisitos no funcionales propios

#### RNF-MET-001 · Trazabilidad de cada unión a sus requisitos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada cambio unido dice qué IDs cumple, y una prueba de CI comprueba que la lista de IDs por etapa de este capítulo coincide con el campo Etapa de los capítulos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Cada pedido de cambio debe nombrar en su descripción los IDs y criterios que cumple, y debe rechazarse si no nombra ninguno (salvo tareas de B0 sin requisito de negocio).
  2. **CA2 (ubicuo).** Una prueba de CI debe leer los capítulos 01 a 07, extraer el ID y la etapa de cada requisito, y fallar si un ID falta en las tablas de RF-ETP-001 a RF-ETP-004, aparece en dos etapas o en dos bloques de §3.2.
  3. **CA3 (ubicuo).** La misma prueba debe fallar si un ID citado en un capítulo no está definido en ninguno.
- **Fuentes:** [ESP Método]; 00 §2.1 (IDs únicos por prefijo).

## 5. Datos que usa y produce

Este capítulo no crea entidades de 00 §5. Produce documentos del repositorio: `docs/plan/` (plan de trabajo), `docs/demos/` (guiones y aprobaciones), `docs/mercado/` (entrevistas y pilotos) y `docs/operacion/costos.md` (que 06 RNF-OPS-008 también usa).

## 6. Interfaces

| De o hacia | Qué |
|---|---|
| 01 a 07 (consume) | ID, etapa y plan de cada requisito; las pruebas de cada capítulo |
| 03 (consume) | Suite dorada GD-01 a GD-70 sin GD-49; preguntas F-13 y F-19 |
| 06 (consume) | Ambientes (RF-ARQ-011), despliegue y vuelta atrás (RF-ARQ-012), pipeline y puertas (RF-PRU-006, RF-PRU-007), datos sintéticos (RF-PRU-010), costos (RNF-OPS-008), fuentes sin verificar (§1.1) |
| Spec maestro (publica) | Tabla de alcance por etapa y método |

## 7. Auditoría y avisos

Este capítulo no agrega acciones auditadas ni eventos de 00 §10.3: el registro del método vive en el repositorio (plan, demos y pedidos de cambio).

## 8. Decisiones abiertas y propuestas

| # | Propuesta o pendiente | Dónde | Decide |
|---|---|---|---|
| 1 | Mínimos por rubro y por número de sucursales en las entrevistas, y al menos un piloto multisucursal en Pago | RF-MET-030.CA1, RF-MET-031.CA1 | Fundador |
| 2 | Cuenta de AWS para el respaldo externo | §3.6; 06 §11 pregunta 2 | Fundador |
| 3 | Si los pilotos son de una sucursal, postergar B8 al final de la etapa 1 | RF-ETP-010.CA4 | Fundador |
| 4 | Los requisitos [PROPUESTA] de la etapa 4 fuera de la lista del fundador (RF-MOT-145, RF-MOT-209, RF-DAT-210, RF-DAT-211, RF-IND-030 a RF-IND-032, RF-ABA-133.CA2) no entran hasta que los pida | RF-ETP-004 | Fundador |
| 5 | Priorización cuando no alcanza la caja en la etapa 4 (RF-SUG-016, RF-SUG-017), salvo que la adelante | RF-ETP-004.CA3; 03 F-13 | Fundador |
| 6 | La cuenta de Microsoft para Teams y las cuentas de desarrollador de Bsale y Defontana no están en la lista del fundador; se piden al planificar las etapas 2 y 3 | §3.6 | Fundador |
| 7 | La cuenta de Google Cloud (proyecto con cliente OAuth) para el ingreso con Google no está en la lista del fundador; se pide antes de B1, con el correo exclusivo y la segunda clave activa | §3.6; RF-MET-021; 06 RF-SEG-008.CA7; 01 RF-PLAT-002 | Fundador |

## 9. Trazabilidad

| Decisión del fundador [ESP] | Requisitos |
|---|---|
| Alcance de la etapa 1 | RF-ETP-001, RF-ETP-010 (bloques B0 a B10) |
| Alcance de las etapas 2, 3 y 4 | RF-ETP-002, RF-ETP-003, RF-ETP-004 |
| Plan de trabajo aprobado | RF-MET-001 |
| Tareas de punta a punta | RF-MET-002 |
| 3 a 5 agentes en copias separadas con TDD | RF-MET-003 |
| Revisión independiente | RF-MET-004 |
| Unión solo en verde, incluidas las pruebas de aislamiento | RF-MET-005, RF-ETP-020 |
| Demo al fundador al cerrar cada bloque | RF-ETP-011, RF-ETP-021 |
| Ambientes local, pruebas y producción | RF-MET-010, RF-ETP-022 |
| Cuentas que crea el fundador | RF-MET-020, RF-MET-021, RF-MET-022 |
| Validación de mercado: 15 a 20 entrevistas, 3 a 5 pilotos | RF-MET-030, RF-MET-031 |
| Pruebas: casos dorados, aislamiento en cada cambio, recorridos completos | RF-ETP-001.CA2, RF-ETP-020, RF-ETP-021.CA3 |

## 10. Riesgos y mitigaciones

| # | Riesgo | Efecto si ocurre | Mitigación (IDs) |
|---|---|---|---|
| 1 | Una empresa ve datos de otra | Pérdida de confianza y falta legal | RLS forzada por `empresa_id`, roles sin bypass, contexto fijado por el servidor y pruebas de aislamiento que bloquean la unión (06 RF-SEG-001 a 005, RF-PRU-001 a 003; 07 RF-BD-003 a 008; RF-MET-005) |
| 2 | El motor da números distintos al prototipo sin querer, o sugiere mal | Compras malas y desconfianza | Casos dorados, equivalencia con el prototipo y una prueba por corrección (03 RF-MOT-155, 156, 160); revisión del motor contra la suite (RF-MET-004.CA4) |
| 3 | Los datos de la pyme llegan sucios o incompletos | Sugerencias engañosas | Validación por fila, cuarentena, semáforo de confianza y sugerencia referencial (02 §3.6 y §3.7; 03 RF-MOT-125; 04 RF-SUG-006) |
| 4 | Abastin inventa un número o guarda algo sin confirmación | Error en la configuración | Números solo desde herramientas, propuestas con botón "Confirmar", nunca SQL libre y evaluación antes de publicar (05 RF-ABA-002, RF-ABA-050 a 053, RF-ABA-120, RF-ABA-121; 06 RF-SEG-019 a 021) |
| 5 | El costo de IA supera el tope o el presupuesto | Pérdida en el plan Gratis | Consumo medido por llamada, tope por plan, límite de gasto por ambiente y puerta de costo en la evaluación (01 RF-PLAT-066; 05 RF-ABA-090 a 092, RF-ABA-121; 06 RF-SEG-022) |
| 6 | La infraestructura cuesta más de lo previsto (≈ 109 USD al mes frente a 60 a 100) | Margen menor | Mínimo de la tabla de costos, nada "con crecimiento" sin aprobación, gasto real del mes (06 RNF-OPS-008, RF-OPS-011; 06 §11 pregunta 6) |
| 7 | Incumplir la Ley 21.719, que rige desde el 1-12-2026 | Multas y daño reputacional | Datos personales mínimos, política y términos, contrato de encargo, borrado a pedido, derechos de los titulares y revisión de un abogado antes de abrir el registro (06 RF-SEG-025 a 032; 06 §11 pregunta 7) |
| 8 | Una pieza de un proveedor no funciona como se supuso (roles con BYPASSRLS en Supabase, rutas de Better Auth, opciones sin verificar) | Retraso o rediseño | Verificaciones técnicas de arranque en B0 antes de construir (§3.2; RF-ETP-010.CA3) |
| 9 | Las pymes dejan de cargar datos todos los días | El cálculo envejece y se abandona | Aviso de datos antiguos, alerta al fundador por falta de cargas, pantalla de carga del día y conectores en la etapa 2 (02 RF-DAT-090 a 092; 01 RF-ADM-031; RF-ETP-002) |
| 10 | La etapa 1 es grande (487 requisitos) y se alarga | Validación tardía | Bloques verticales con demo, paralelismo de 3 a 5 agentes, B8 postergable si los pilotos son de una sucursal, y entrevistas en paralelo (RF-ETP-010, RF-MET-003, RF-MET-030) |
| 11 | Los agentes en paralelo se pisan | Conflictos y regresiones | Un worktree por tarea, sin dos tareas sobre la misma migración o entidad, contratos de 00 y unión al día con la principal (RF-MET-003, RF-MET-005) |
| 12 | El fundador es el único dueño de las cuentas y del panel | Bloqueo si pierde un acceso | Gestor de contraseñas con 2FA, códigos de respaldo, hasta 2 cuentas de super-admin (00 §8.6 `super_admin_max`; RF-MET-020) |
| 13 | Cambian los modelos o los precios de Claude | Costo o conducta distintos | Modelo, esfuerzo y precios como configuración y evaluación obligatoria antes de cambiar (05 RF-ABA-110, RF-ABA-121; 00 §8.6) |
| 14 | El mercado no valida el producto o el precio | Construir algo que no se compra | 15 a 20 entrevistas y 3 a 5 pilotos durante la etapa 1, con sus aprendizajes llevados a las decisiones abiertas (RF-MET-030, RF-MET-031) |

## 11. Preguntas abiertas para el fundador

Las preguntas de este capítulo están en §8 (puntos 1 a 7). El spec maestro reúne las de todos los capítulos con su recomendación.
