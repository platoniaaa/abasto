# Atajos del prototipo (`TODO(definitiva)`)

Inventario del 22-11-2026 en la rama `proto/final` (`git grep -n "TODO(definitiva)"`). Clases:

- **A**: crítico para producción en internet (seguridad, claves propias, IP del proxy, secretos, respaldos, límites).
- **B**: importante pronto (canales reales, correo, almacenamiento, avisos de seguridad).
- **C**: puede esperar (fidelidad con la especificación, panel, decisiones comerciales, ayudas de local).

Total: 142 filas (2 resueltas en esta rama). A: 6, B: 34, C: 102.

## A pendientes que necesitan algo externo

- `docs/operacion/respaldos.md:74`: Copia incremental de objetos y pruebas de aislamiento sobre la copia restaurada (RF-OPS-008.CA2). Pendiente: necesita el almacenamiento y la base de restauración del fundador.
- `infra/docker/api.Dockerfile:8`: Fijar las imágenes base por digest `@sha256` (cadena de suministro). Pendiente: necesita red para resolver el digest; no necesita cuentas.
- `infra/docker/respaldo.Dockerfile:4`: Fijar las imágenes base por digest `@sha256` (cadena de suministro). Pendiente: necesita red para resolver el digest; no necesita cuentas.
- `infra/docker/web.Dockerfile:4`: Fijar las imágenes base por digest `@sha256` (cadena de suministro). Pendiente: necesita red para resolver el digest; no necesita cuentas.

## Tabla completa

| Archivo:línea | Clase | Qué falta | Estado |
| --- | --- | --- | --- |
| `apps/api/src/abasto_api/compras/enlace_proveedor.py:12 (antes)` | A | Clave propia `ABASTO_ENLACES_CLAVE` para los enlaces del proveedor (antes derivada de `CURSOR_CLAVE_HMAC`) | Resuelto en proto/final: obligatoria y distinta del cursor en pruebas y producción; prueba en unitarias/test_config.py |
| `apps/web/src/lib/auth/dispositivo.ts:16 (antes)` | A | Cabecera de IP del proxy real | Resuelto en proto/final: `ABASTO_WEB_IP_CABECERA` (lib/auth/ip_proxy.ts) para la tasa de Better Auth y el aviso de dispositivo; prueba en ip_proxy.test.ts |
| `docs/operacion/respaldos.md:74` | A | Copia incremental de objetos y pruebas de aislamiento sobre la copia restaurada (RF-OPS-008.CA2) | Pendiente: necesita el almacenamiento y la base de restauración del fundador |
| `infra/docker/api.Dockerfile:8` | A | Fijar las imágenes base por digest `@sha256` (cadena de suministro) | Pendiente: necesita red para resolver el digest; no necesita cuentas |
| `infra/docker/respaldo.Dockerfile:4` | A | Fijar las imágenes base por digest `@sha256` (cadena de suministro) | Pendiente: necesita red para resolver el digest; no necesita cuentas |
| `infra/docker/web.Dockerfile:4` | A | Fijar las imágenes base por digest `@sha256` (cadena de suministro) | Pendiente: necesita red para resolver el digest; no necesita cuentas |
| `apps/api/migraciones/versions/20261118_1400_a3c8e5f1b207_proveedor_canal_y_confirmacion.py:11` | B | WhatsApp Business Cloud API / Microsoft Graph reales (hoy simulados en local) | Pendiente: necesita cuentas de Meta y Microsoft |
| `apps/api/migraciones/versions/20261119_1000_e4f6a8c0d2b3_canal_teams.py:9` | B | WhatsApp Business Cloud API / Microsoft Graph reales (hoy simulados en local) | Pendiente: necesita cuentas de Meta y Microsoft |
| `apps/api/migraciones/versions/20261119_1600_d1a3c5e7f9b2_carga_en_dos_pasos.py:17` | B | Archivo de la carga al almacenamiento de objetos y `cargas.procesar` en el trabajador | Pendiente: necesita almacenamiento real |
| `apps/api/openapi.json:13675` | B | Aviso, auditoría por empresa y correo de seguridad al restablecer la 2FA de una persona | Abierto |
| `apps/api/src/abasto_api/compras/cargas_previas.py:10` | B | Archivo de la carga al almacenamiento de objetos y `cargas.procesar` en el trabajador | Pendiente: necesita almacenamiento real |
| `apps/api/src/abasto_api/compras/proveedor_confirma.py:4` | B | WhatsApp Business Cloud API / Microsoft Graph reales (hoy simulados en local) | Pendiente: necesita cuentas de Meta y Microsoft |
| `apps/api/src/abasto_api/conectores/cifrado.py:9` | B | Rotación de la clave de cifrado de conectores (`0x02`) y recifrado | Abierto |
| `apps/api/src/abasto_api/correo/ciclo.py:41` | B | Confirmar la idempotencia del proveedor de correo | Pendiente: necesita la cuenta del proveedor de correo |
| `apps/api/src/abasto_api/correo/plantillas.py:71` | B | Razón social, RUT y dirección en el pie legal | Pendiente: necesita la sociedad constituida |
| `apps/api/src/abasto_api/modelos/cargas.py:5` | B | Archivo de la carga al almacenamiento de objetos y `cargas.procesar` en el trabajador | Pendiente: necesita almacenamiento real |
| `apps/api/src/abasto_api/plataforma/agenda.py:11` | B | Caché de borde, límite por IP y sincronizar con el calendario del fundador | Abierto |
| `apps/api/src/abasto_api/plataforma/correos.py:8` | B | Correos de plataforma por la cola `correo.enviar` con reintentos y datos en `configuracion_plataforma` | Abierto |
| `apps/api/src/abasto_api/plataforma/correos_reunion.py:7` | B | Correos de plataforma por la cola `correo.enviar` con reintentos y datos en `configuracion_plataforma` | Abierto |
| `apps/api/src/abasto_api/push/envio.py:185` | B | Probar Web Push real (FCM, Mozilla, Apple); la simulación ya está limitada a local | Pendiente: necesita probar con los servicios reales |
| `apps/api/src/abasto_api/rutas/cargas.py:7` | B | Archivo de la carga al almacenamiento de objetos y `cargas.procesar` en el trabajador | Pendiente: necesita almacenamiento real |
| `apps/api/src/abasto_api/rutas/panel_fundador.py:663` | B | Aviso, auditoría por empresa y correo de seguridad al restablecer la 2FA de una persona | Abierto |
| `apps/api/src/abasto_api/rutas/precios.py:7` | B | Caché de borde, límite por IP y sincronizar con el calendario del fundador | Abierto |
| `apps/api/src/abasto_api/trabajos/correos_ciclo.py:274` | B | Correos de plataforma por la cola `correo.enviar` con reintentos y datos en `configuracion_plataforma` | Abierto |
| `apps/api/src/abasto_api/trabajos/correos_ciclo.py:464` | B | Correos de plataforma por la cola `correo.enviar` con reintentos y datos en `configuracion_plataforma` | Abierto |
| `apps/api/src/abasto_api/trabajos/correos_ciclo.py:559` | B | Correos de plataforma por la cola `correo.enviar` con reintentos y datos en `configuracion_plataforma` | Abierto |
| `apps/api/src/abasto_api/trabajos/correos_ciclo.py:61` | B | Correos de plataforma por la cola `correo.enviar` con reintentos y datos en `configuracion_plataforma` | Abierto |
| `apps/web/src/api/esquema.d.ts:2153` | B | Aviso, auditoría por empresa y correo de seguridad al restablecer la 2FA de una persona | Abierto |
| `apps/web/src/app/(app)/dev/push/page.tsx:4` | B | Probar Web Push real (FCM, Mozilla, Apple); la simulación ya está limitada a local | Pendiente: necesita probar con los servicios reales |
| `apps/web/src/app/(app)/dev/whatsapp/page.tsx:3` | B | WhatsApp Business Cloud API / Microsoft Graph reales (hoy simulados en local) | Pendiente: necesita cuentas de Meta y Microsoft |
| `apps/web/src/app/plataforma/agenda/page.tsx:2` | B | Caché de borde, límite por IP y sincronizar con el calendario del fundador | Abierto |
| `apps/web/src/lib/pwa.ts:62` | B | Probar Web Push real (FCM, Mozilla, Apple); la simulación ya está limitada a local | Pendiente: necesita probar con los servicios reales |
| `docs/operacion/app-instalable.md:47` | B | Probar Web Push real (FCM, Mozilla, Apple); la simulación ya está limitada a local | Pendiente: necesita probar con los servicios reales |
| `docs/privacidad/inventario.md:15` | B | Archivo de la carga al almacenamiento de objetos y `cargas.procesar` en el trabajador | Pendiente: necesita almacenamiento real |
| `docs/requerimientos/00-convenciones-y-glosario.md:761` | B | Archivo de la carga al almacenamiento de objetos y `cargas.procesar` en el trabajador | Pendiente: necesita almacenamiento real |
| `docs/requerimientos/05-abastin.md:957` | B | WhatsApp Business Cloud API / Microsoft Graph reales (hoy simulados en local) | Pendiente: necesita cuentas de Meta y Microsoft |
| `docs/requerimientos/05-abastin.md:980` | B | WhatsApp Business Cloud API / Microsoft Graph reales (hoy simulados en local) | Pendiente: necesita cuentas de Meta y Microsoft |
| `docs/requerimientos/07-modelo-de-datos-y-api.md:1196` | B | Archivo de la carga al almacenamiento de objetos y `cargas.procesar` en el trabajador | Pendiente: necesita almacenamiento real |
| `docs/requerimientos/07-modelo-de-datos-y-api.md:1221` | B | Archivo de la carga al almacenamiento de objetos y `cargas.procesar` en el trabajador | Pendiente: necesita almacenamiento real |
| `infra/respaldo/respaldo.py:435` | B | Respaldo incremental de objetos (RF-OPS-007.CA3) | Pendiente: necesita almacenamiento real |
| `apps/api/migraciones/versions/20261113_1000_a41e7c2b9d03_ciclo_oc_recepciones_y_conversaciones.py:13` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/migraciones/versions/20261113_1000_c5a8e2f71d43_panel_fundador_y_red.py:13` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/migraciones/versions/20261113_1000_c5a8e2f71d43_panel_fundador_y_red.py:15` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/migraciones/versions/20261113_1000_c5a8e2f71d43_panel_fundador_y_red.py:17` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/migraciones/versions/20261117_1100_b6d2f8a4c931_comprador_digital.py:18` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/migraciones/versions/20261118_1400_b7e2c4a9d351_traslados.py:24` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/migraciones/versions/20261119_1300_d9c1e5a7b3f2_motor_completo.py:10` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/pruebas/unitarias/test_acciones.py:16` | C | Forma de rutas y pantallas según 07 / T17 | Abierto |
| `apps/api/src/abasto_api/abastin/conversaciones.py:118` | C | Abastín: estimación de costo, precio del modelo, propuestas de configuración, onboarding | Abierto |
| `apps/api/src/abasto_api/abastin/conversaciones.py:81` | C | Abastín: estimación de costo, precio del modelo, propuestas de configuración, onboarding | Abierto |
| `apps/api/src/abasto_api/adaptadores/claude/simulado.py:7` | C | Ayudas de ambiente local: salen con el correo real o un servidor de pruebas propio | Verificado: solo corren con ABASTO_AMBIENTE=local |
| `apps/api/src/abasto_api/autenticacion/contexto.py:326` | C | Ajustes de especificación de rutas públicas y lectura en la misma transacción | Abierto |
| `apps/api/src/abasto_api/autenticacion/contexto.py:57` | C | Ajustes de especificación de rutas públicas y lectura en la misma transacción | Abierto |
| `apps/api/src/abasto_api/canales/estado.py:6` | C | Estado del canal WhatsApp en una tabla o en métricas (hoy en memoria) | Abierto |
| `apps/api/src/abasto_api/compras/aprobacion.py:38` | C | Vigencia del enlace de aprobación como clave de `configuracion_plataforma` | Abierto |
| `apps/api/src/abasto_api/compras/configuracion_motor.py:9` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/src/abasto_api/compras/enlace_proveedor.py:14` | C | Vigencia del enlace del proveedor como clave de `configuracion_plataforma` (la clave propia ya está) | Parcial: `ABASTO_ENLACES_CLAVE` resuelta en proto/final |
| `apps/api/src/abasto_api/compras/indicadores_04.py:18` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/src/abasto_api/compras/indicadores_04.py:6` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/src/abasto_api/compras/indicadores_04.py:95` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/src/abasto_api/compras/indicadores_traslados.py:11` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/src/abasto_api/compras/lector.py:18` | C | Conectores y propuesta de mapeo (Drive/OneDrive, OC externas, aviso) | Abierto |
| `apps/api/src/abasto_api/compras/motor_entrada.py:82` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/src/abasto_api/compras/motor_entrada.py:9` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/src/abasto_api/compras/ordenes.py:25` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/src/abasto_api/compras/ordenes.py:86` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/src/abasto_api/compras/politicas.py:9` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/src/abasto_api/compras/proveedor_confirma.py:6` | C | Ver el comentario en el código | Abierto |
| `apps/api/src/abasto_api/compras/traslados.py:11` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/src/abasto_api/compras/traslados_ciclo.py:9` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/src/abasto_api/conectores/archivo.py:7` | C | Conectores y propuesta de mapeo (Drive/OneDrive, OC externas, aviso) | Abierto |
| `apps/api/src/abasto_api/conectores/base.py:20` | C | Conectores y propuesta de mapeo (Drive/OneDrive, OC externas, aviso) | Abierto |
| `apps/api/src/abasto_api/conectores/servicio.py:176` | C | Conectores y propuesta de mapeo (Drive/OneDrive, OC externas, aviso) | Abierto |
| `apps/api/src/abasto_api/conectores/servicio.py:19` | C | Conectores y propuesta de mapeo (Drive/OneDrive, OC externas, aviso) | Abierto |
| `apps/api/src/abasto_api/modelos/panel_y_red.py:108` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/planes.py:88` | C | Decisiones comerciales de planes y contratación | Abierto: decide el fundador |
| `apps/api/src/abasto_api/plataforma/de_la_empresa.py:158` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/plataforma/de_la_empresa.py:159` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/plataforma/de_la_empresa.py:4` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/plataforma/panel.py:42` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/plataforma/panel.py:425` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/plataforma/panel.py:542` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/plataforma/panel.py:561` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/plataforma/panel.py:627` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/plataforma/panel.py:722` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/plataforma/panel.py:8` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/plataforma/resumen.py:113` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/plataforma/resumen.py:27` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/plataforma/resumen.py:6` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/rutas/abastin.py:8` | C | Abastín: estimación de costo, precio del modelo, propuestas de configuración, onboarding | Abierto |
| `apps/api/src/abasto_api/rutas/comprador.py:8` | C | Forma de rutas y pantallas según 07 / T17 | Abierto |
| `apps/api/src/abasto_api/rutas/compras.py:6` | C | Forma de rutas y pantallas según 07 / T17 | Abierto |
| `apps/api/src/abasto_api/rutas/onboarding.py:3` | C | Abastín: estimación de costo, precio del modelo, propuestas de configuración, onboarding | Abierto |
| `apps/api/src/abasto_api/rutas/panel_fundador.py:4` | C | Panel del fundador: avisos, resumen en el trabajador, conector etapa 2, UF del día | Abierto |
| `apps/api/src/abasto_api/rutas/traslados.py:9` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `apps/api/src/abasto_api/trabajos/respaldo.py:21` | C | Plazo del respaldo como clave de `configuracion_plataforma` | Abierto |
| `apps/web/src/app/(acceso)/registro/page.tsx:26` | C | Decisiones comerciales de planes y contratación | Abierto: decide el fundador |
| `apps/web/src/app/(app)/arranque/catalogo.ts:1` | C | Abastín: estimación de costo, precio del modelo, propuestas de configuración, onboarding | Abierto |
| `apps/web/src/app/(app)/configuracion/page.tsx:2` | C | Forma de rutas y pantallas según 07 / T17 | Abierto |
| `apps/web/src/lib/auth/buzon_local.ts:10` | C | Ayudas de ambiente local: salen con el correo real o un servidor de pruebas propio | Verificado: solo corren con ABASTO_AMBIENTE=local |
| `apps/web/src/lib/auth/enlace_local.ts:5` | C | Ayudas de ambiente local: salen con el correo real o un servidor de pruebas propio | Verificado: solo corren con ABASTO_AMBIENTE=local |
| `apps/web/src/lib/auth/oauth_simulado.ts:6` | C | Ayudas de ambiente local: salen con el correo real o un servidor de pruebas propio | Verificado: solo corren con ABASTO_AMBIENTE=local |
| `apps/web/src/lib/auth/servidor.test.ts:62` | C | Tope de Better Auth apagado solo en local | Verificado: en pruebas y producción el tope está encendido |
| `apps/web/src/lib/auth/servidor.ts:250` | C | Tope de Better Auth apagado solo en local | Verificado: en pruebas y producción el tope está encendido |
| `apps/web/src/lib/buzon_local.ts:5` | C | Ayudas de ambiente local: salen con el correo real o un servidor de pruebas propio | Verificado: solo corren con ABASTO_AMBIENTE=local |
| `apps/web/src/lib/planes.ts:5` | C | Decisiones comerciales de planes y contratación | Abierto: decide el fundador |
| `apps/web/src/lib/planes.ts:6` | C | Decisiones comerciales de planes y contratación | Abierto: decide el fundador |
| `docs/operacion/pendientes-definitiva.md:1` | C | Notas de especificación y operación | Abierto |
| `docs/operacion/pendientes-definitiva.md:3` | C | Notas de especificación y operación | Abierto |
| `docs/operacion/pendientes-definitiva.md:5` | C | Notas de especificación y operación | Abierto |
| `docs/operacion/versiones.md:86` | C | Notas de especificación y operación | Abierto |
| `docs/privacidad/inventario.md:51` | C | Notas de especificación y operación | Abierto |
| `docs/requerimientos/00-convenciones-y-glosario.md:824` | C | Decisiones comerciales de planes y contratación | Abierto: decide el fundador |
| `docs/requerimientos/00-convenciones-y-glosario.md:826` | C | Decisiones comerciales de planes y contratación | Abierto: decide el fundador |
| `docs/requerimientos/00-convenciones-y-glosario.md:840` | C | Decisiones comerciales de planes y contratación | Abierto: decide el fundador |
| `docs/requerimientos/01-plataforma-y-planes.md:1196` | C | Decisiones comerciales de planes y contratación | Abierto: decide el fundador |
| `docs/requerimientos/01-plataforma-y-planes.md:1197` | C | Decisiones comerciales de planes y contratación | Abierto: decide el fundador |
| `docs/requerimientos/01-plataforma-y-planes.md:1204` | C | Decisiones comerciales de planes y contratación | Abierto: decide el fundador |
| `docs/requerimientos/01-plataforma-y-planes.md:1210` | C | Decisiones comerciales de planes y contratación | Abierto: decide el fundador |
| `docs/requerimientos/02-datos-y-cargas.md:595` | C | Conectores y propuesta de mapeo (Drive/OneDrive, OC externas, aviso) | Abierto |
| `docs/requerimientos/04-sugerencias-compras-e-indicadores.md:590` | C | Notas de especificación y operación | Abierto |
| `docs/requerimientos/04-sugerencias-compras-e-indicadores.md:598` | C | Notas de especificación y operación | Abierto |
| `docs/requerimientos/04-sugerencias-compras-e-indicadores.md:601` | C | Notas de especificación y operación | Abierto |
| `docs/requerimientos/04-sugerencias-compras-e-indicadores.md:602` | C | Notas de especificación y operación | Abierto |
| `docs/requerimientos/04-sugerencias-compras-e-indicadores.md:619` | C | Vigencia del enlace en `configuracion_plataforma` (clave propia ya resuelta en código) | Parcial: `ABASTO_ENLACES_CLAVE` resuelta en proto/final |
| `docs/requerimientos/04-sugerencias-compras-e-indicadores.md:914` | C | Notas de especificación y operación | Abierto |
| `docs/requerimientos/07-modelo-de-datos-y-api.md:2733` | C | Notas de especificación y operación | Abierto |
| `docs/requerimientos/07-modelo-de-datos-y-api.md:877` | C | Notas de especificación y operación | Abierto |
| `docs/requerimientos/07-modelo-de-datos-y-api.md:998` | C | Notas de especificación y operación | Abierto |
| `infra/local/levantar_abasto.ps1:4` | C | Lanzadores y desvío del equipo del fundador; en la nube lo hacen Render y Vercel | Abierto (solo local) |
| `infra/local/levantar_abasto_3030.ps1:4` | C | Lanzadores y desvío del equipo del fundador; en la nube lo hacen Render y Vercel | Abierto (solo local) |
| `infra/local/levantar_abasto_3050.ps1:4` | C | Lanzadores y desvío del equipo del fundador; en la nube lo hacen Render y Vercel | Abierto (solo local) |
| `infra/local/levantar_abasto_3070.ps1:4` | C | Lanzadores y desvío del equipo del fundador; en la nube lo hacen Render y Vercel | Abierto (solo local) |
| `infra/local/py.ps1:5` | C | Lanzadores y desvío del equipo del fundador; en la nube lo hacen Render y Vercel | Abierto (solo local) |
| `infra/local/py.sh:7` | C | Lanzadores y desvío del equipo del fundador; en la nube lo hacen Render y Vercel | Abierto (solo local) |
| `packages/engine/src/abasto_motor/arbol.py:74` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `packages/engine/src/abasto_motor/calendario.py:243` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `packages/engine/src/abasto_motor/clasificacion.py:286` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `packages/engine/src/abasto_motor/demanda.py:264` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `packages/engine/src/abasto_motor/motor.py:8` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `packages/engine/src/abasto_motor/red.py:32` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
| `packages/engine/src/abasto_motor/servicio.py:103` | C | Fidelidad del motor e indicadores con la especificación (no afecta seguridad) | Abierto |
