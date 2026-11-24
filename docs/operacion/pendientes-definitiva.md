# Pendientes `TODO(definitiva)` del prototipo

Lista de los `TODO(definitiva)` del código y de la especificación que quedan abiertos después de robustecer el prototipo
(rama `proto/robustecer`, 17-11-2026). No incluye compras, Abastin, el trabajador, avisos ni correo: esos módulos los toca el
comprador digital (`proto/comprador-digital`) y llevan su propia lista. Se busca con `grep -rn "TODO(definitiva)"`.

## Resueltos en esta rama

| Dónde | Qué se hizo |
| --- | --- |
| `autenticacion/contexto.py` | La prueba vencida responde 403 `PRUEBA_VENCIDA`, código propio del catálogo de 07 |
| `rutas/panel_fundador.py` (`ExtenderPrueba`) | El máximo de días sale de `prueba_extension_max_dias` (revisión `b8d2f4a61c37`) |
| Revisión `e3b7d0a92f15` | Los planes nuevos y `prueba_dias` salen de la semilla versionada `datos/20261117_prueba_30_dias/` |
| Revisión `e3b7d0a92f15` (empresas en Gratis) | Comando `abasto-admin pasar-gratis-a-prueba` |
| `plataforma/panel.py` | La duración máxima del soporte y la vigencia de la solicitud salen de `soporte_duracion_max_dias_corridos` y `soporte_solicitud_vigencia_horas` |
| `rutas/plan_y_soporte.py` | `enlace_agenda` sale de `enlace_agenda_externa` |

## Seguridad y datos (no simples)

| Dónde | Pendiente | Por qué no se hizo aquí |
| --- | --- | --- |
| `apps/api/src/abasto_api/autenticacion/contexto.py` (`_exigir_prueba_vigente`) | Leer la prueba vencida en la misma transacción que la membresía | Cambia el orden de los controles de `contexto_de_empresa`, compartido con todas las rutas |
| `apps/web/src/lib/auth/servidor.ts` | En local no hay tope de registros seguidos | Solo ambiente local; vuelve con el correo real |
| `apps/web/src/lib/auth/enlace_local.ts`, `apps/web/src/lib/buzon_local.ts`, `apps/api/src/abasto_api/adaptadores/claude/simulado.py` | Ayudas de ambiente local (enlace en pantalla, buzón y Abastin simulado) | Salen cuando exista el correo real y un servidor de pruebas propio |
| Revisión `c5a8e2f71d43` | Columnas de `resumen_empresa` del panel y su escritura solo por `abasto_worker` (`mantencion.resumen_empresas`) | Necesita a 07 y al trabajador |
| Revisión `a41e7c2b9d03` | `saldo` de la línea de OC sobre `cantidad_unidades_compra × factor` (RF-BD-014.CA2) | Es de compras |
| `plataforma/panel.py` | `soporte_duracion_defecto_horas` como valor por defecto del formulario | El modelo de entrada no lee la base; cambio de forma sin riesgo |

## Funciones que faltan

| Dónde | Pendiente |
| --- | --- |
| `plataforma/panel.py` y `plataforma/de_la_empresa.py` | Avisos y correos de `solicitud_plan.*`, `acceso_soporte.*` y `empresa.plan_cambiado`; 2FA al autorizar el acceso |
| `plataforma/panel.py` (`descartar_solicitud`) | Selección de RF-ADM-013 si la empresa queda sobre los límites de Gratis |
| `plataforma/panel.py` y `modelos/panel_y_red.py`, `apps/web/src/app/plataforma/empresas/[id]/page.tsx` | Conector de la etapa 2 (07 RF-BD-040) en vez de la integración manual; acción propia `integracion_plan_pago.actualizada` |
| `plataforma/resumen.py` y `rutas/panel_fundador.py` | La última `carga_archivo` aceptada; el refresco del resumen por el trabajador |
| `rutas/onboarding.py`, `apps/web/src/app/(app)/arranque/catalogo.ts` | `POST /onboarding/recomendacion`, `completar` decidido por el servidor y OB10 a OB13 por proveedor (05 RF-ABA-010 y 012) |
| `rutas/traslados_sugeridos.py`, `apps/web/src/app/(app)/traslados/page.tsx` | Documento de traslado (04 RF-TRA-002 a 007) |
| `apps/web/src/app/(acceso)/registro/page.tsx` | Registrar la intención de plan de pago como `solicitud_plan_pago` en vez de recordarla en el navegador |
| `apps/web/src/app/(app)/configuracion/page.tsx` | Partir la pantalla en empresa, sucursales y usuarios (T17) con reautenticación al invitar Administrador |
| `apps/web/src/lib/planes.ts` | Leer los planes del catálogo `plan` vía la API en vez de repetirlos |

## Especificación

| Dónde | Pendiente |
| --- | --- |
| `docs/requerimientos/00-convenciones-y-glosario.md` §7.2 | Llevar la prueba de 30 días a §7.1, 01, 05 y 07 en todo el texto: esta rama cambió registro, planes, `/plan`, la extensión y `PRUEBA_VENCIDA`; quedan las bajadas a Gratis (RF-ADM-013, RF-PLAT-072), la comparación de RF-PLAT-065 y las tablas de trazabilidad, que siguen válidas para las empresas anteriores |

## Rama `proto/flujo-compra` (19-11-2026)

### Resueltos

| Dónde | Qué se hizo |
| --- | --- |
| `apps/web/src/lib/auth/tasa.bd.test.ts` | La prueba enciende el límite de tasa con `limiteTasa: true` (local lo apaga desde 76f4bf4) y espera la cabecera `sin-ip` del manejador |
| `compras/motor_entrada.py`, `compras/lector.py`, revisión `c2e4a6b8d0f1` | `venta.granularidad` (`dia` o `mes`); las ventas mensuales repartidas se guardan con `mes` y el motor deja esos días `DESCONOCIDO` (`HistoriaDia.meses_resumidos`): no busca quiebres diarios en un mes resumido |
| `compras/lector.py`, `compras/planillas.py` | Tope de 200 MB descomprimidos y razón 100:1 antes de abrir el .xlsx; lectura cortada por filas y columnas; `defusedxml` |
| `compras/documentos.py` | El Excel de la OC guarda como texto lo que empieza con `= + - @` tab o CR |
| `rutas/proveedor_publico.py` | Límite de tasa por IP y por token (constantes en código) |
| `rutas/abastin.py`, `abastin/conversaciones.py` | Reserva de costo con `pg_advisory_xact_lock` por empresa antes de llamar al modelo; `tasa_abastin_por_minuto` y `tasa_abastin_por_dia` por persona |
| `compras/ordenes.py` (`aprobar`) | Una OC `origen = 'abastin'` exige el monto máximo y quema su enlace por cualquier ruta |
| `rutas/aprobacion_canal.py` | `POST /abastin/aprobacion/enlace` con el token en el cuerpo, no en la ruta |
| `aplicacion.py` | `openapi.json` y `/docs` solo en ambiente `local` (RF-API-001.CA6 decía «salvo en producción»: ajustar 07) |
| `apps/web/src/app/flujo/**` | Las rutas POST exigen el `Origin` de la web (`lib/origen_flujo.ts`) |

### Quedan (requiere nube/decisión)

| Dónde | Pendiente | Por qué |
| --- | --- | --- |
| `rutas/proveedor_publico.py` | Pasar los topes a claves `tasa_*` de `configuracion_plataforma`; la IP real del proveedor (hoy llega la del servidor web) | Requiere nube (proxy con `X-Forwarded-For` de confianza) y semilla de 07 |
| `abastin/conversaciones.py` (`COSTO_RESERVADO_USD`) | Reserva en la base y estimada por tokens | Solo hace falta con más de una instancia (B10, nube) |
| `canales/mensajeria.py`, revisiones `a3c8e5f1b207`, `e4f6a8c0d2b3` | WhatsApp Business Cloud y Microsoft Graph reales | Requiere nube/cuentas reales |
| `plataforma/correos.py`, `plataforma/panel.py`, `plataforma/de_la_empresa.py` | Cola `correo.enviar`, avisos y correos, 2FA, UF del día | Requiere correo real, B10 o decisión del fundador |
| `compras/cargas_previas.py`, `modelos/cargas.py`, revisión `d1a3c5e7f9b2` | Archivo en almacenamiento de objetos y trabajo `cargas.procesar` | Requiere nube |
| `compras/enlace_proveedor.py` | Clave propia `ABASTO_ENLACES_CLAVE` en el gestor de secretos | Requiere nube |
| `compras/proveedor_confirma.py`, `plataforma/de_la_empresa.py` | Carga en portales B2B | Servicio aparte, se cobra: decisión del fundador |
| `planes.py` | «1 sucursal» en la portada | Decisión del fundador |
| `compras/lector.py` | .xls y celdas combinadas en modo solo lectura | Local; .xls pide una dependencia nueva |

## Trabajo nocturno 20-11-2026 (rama `proto/flujo-compra`)

### Resueltos

| Dónde | Qué se hizo |
| --- | --- |
| `compras/plazo_oc.py`, `compras/ordenes.py`, `compras/seguimiento.py` | Fecha esperada = envío + L vigente (jerarquía de RF-MOT-052) en días hábiles del calendario de la sucursal de destino; atraso con la gracia máx(3; 0,2 × L) días hábiles de RF-COM-020.CA2 sobre la fecha confirmada por el proveedor o la esperada |
| Revisión `f3a5c7e9b1d4`, `modelos/motor_entradas.py` | Tablas `comprometido`, `producto_equivalencia`, `politica_asignada` y `configuracion_motor` con RLS (E, Sp y S donde hay sucursal) y `corrida_motor.configuracion_version` |
| `abasto_motor/arbol.py`, `abasto_motor/equivalencias.py`, `compras/motor_entrada.py` | El motor resuelve la política campo por campo por alcance (RF-MOT-075, con segmento `F?_V?` o `CRITICO`), aplica las equivalencias (RF-MOT-031, cadenas y ciclos), usa el comprometido y la versión vigente de la configuración (RF-MOT-140.CA5) |
| `abasto_motor/red.py`, `compras/traslados.py` | Reparto igualando cobertura cuando a la central no le alcanza, por `prioridad_reparto` (RF-MOT-114, GD-37); la central también es origen en el paso entre sucursales con lo que le quedó |
| `compras/xls.py`, `compras/lector.py`, `apps/web/src/app/(app)/datos/carga.ts` | Lectura de .xls (BIFF8) propia, sin dependencias nuevas, con los mismos topes del .xlsx (tamaño, filas, columnas); rechaza cifrados, con macros y BIFF5. Celdas combinadas del .xlsx grande (modo de solo lectura) leídas de `<mergeCell>` por trozos |

### Resueltos (segunda parte, 20-11)

| Dónde | Qué se hizo |
| --- | --- |
| `rutas/motor.py`, `compras/politicas.py`, `compras/equivalencias.py`, `compras/configuracion_motor.py` | API de políticas por alcance (RF-MOT-076); equivalencias que rechazan el ciclo y marcan REEMPLAZO_CICLO en la lista y en la fila del motor (RF-MOT-031.CA4); versiones de configuración con rango, historial, vista previa sin guardar, huella de la prueba, aviso de datos nuevos y vuelta a una versión (RF-MOT-140 a 142). Permisos `motor.ver`, `motor.editar` y `equivalencias.editar` |
| `apps/web/src/app/(app)/configuracion/{politicas,equivalencias,motor}` | Pantallas en el estilo de Configuración; el Encargado no ve reglas ni configuración |
| `empresas/crear.py`, `compras/plazo_oc.py` | Versión 1 de `configuracion_motor` al crear la empresa (RF-MOT-140.CA1); la gracia de las OC sale de la versión vigente |
| `compras/planillas.py`, `compras/servicio.py` | Columna opcional Comprometido en la planilla de stock (02 RF-DAT-110) |
| `pruebas/cuentas/caso_a1.py` | Las pruebas con números a mano usan una fecha de datos fija: ya no dependen del día de la semana |
| `compras/politicas.py`, revisión `b4d6f8a0c2e5` | Una sola regla vigente por alcance (409 con el texto y un índice único con `NULLS NOT DISTINCT`); la alerta de cobertura mira la sucursal que menos vende y avisa sin venta; cambiar solo el motivo no la repite |
| `compras/planillas.py`, `rutas/motor.py`, `compras/configuracion_motor.py` | Un solo lector de números a la chilena (`leer_numero`) para planillas, parámetros del motor, reglas y equivalencias: «10.000» es diez mil y «0.125» sigue siendo una fracción |
| `compras/configuracion_motor.py` | La huella de datos de la vista previa incluye maestros con costos y plazos, sucursales, feriados, recepciones, traslados, cargas aceptadas y la foto de stock fila por fila; las versiones conservan las claves que la pantalla no edita |

### Quedan

| Dónde | Pendiente | Por qué |
| --- | --- | --- |
| `compras/motor_entrada.py` | Días especiales | Falta la tabla y su carga |
| `compras/configuracion_motor.py` | Tabla de CSL por segmento, probabilidades de pérdida y las demás claves de 03 §3.16 que el motor todavía no lee; matriz de cambios de clase por eje en la vista previa (RF-MOT-142.CA2) | Se agregan como filas de `PARAMETROS` cuando el motor las use |
| `compras/politicas.py`, `compras/configuracion_motor.py` | Encolar la corrida `manual` al guardar una regla o una versión (RF-MOT-076.CA4, RF-MOT-142.CA3); buscador «¿De dónde sale la política?» | Hoy se recalcula con «Calcular» |
| `infra/seeds`, base del fundador | Las empresas creadas por SQL antes de esto no tenían versión 1: las siembras la crean si falta. No hay migración de datos para empresas viejas (sin versión el motor usa los valores por defecto) | Decidir si vale una migración |
| `compras/configuracion_motor.py`, `configuracion/motor/page.tsx` | La vista previa corre el motor dos veces dentro de la solicitud, sin tope, y la página la vuelve a pedir en cada recarga mientras `?probar=` esté en la URL | Aceptable en el prototipo; con empresas grandes va a la cola junto con «encolar la corrida» |
| `compras/motor_entrada.py`, `compras/servicio.py` | `comprometido_fuente` por empresa (02 RF-DAT-110.CA1), `COMPROMETIDO_FALTANTE` (CA3) y el archivo de comprometido aparte | Hoy el comprometido vale solo para su foto de stock: una foto posterior sin la columna queda «sin dato» |
| Base del fundador, «Ferretería Red de Prueba» | La versión 7 de `configuracion_motor` se insertó por SQL al restituir la empresa después del recorrido: no la creó un usuario y no tiene auditoría | Dato de operación, no de código; no tomarla como cambio de alguien |
| `abasto_motor/red.py` | Compra de la central por escalón (RF-MOT-113), regla única de abastecimiento (RF-MOT-111), prueba de costo con `ruta_traslado` (RF-MOT-115), bandera REPARTO_INSUFICIENTE en la explicación (hoy solo `reparto_insuficiente` en la fila de la central) | De tamaño de módulo: cambia la fila de la central y necesita `ruta_traslado` |
| `compras/xls.py` | Fórmulas compartidas o de matriz sin resultado guardado, cadenas RSTRING/fechas antes de 1900-03-01 | Raro en exportaciones de ERP; se leen como vacío |

## Rama `proto/nube` (20-11-2026): código de B10 sin cuentas

Lo listo y las variables de cada servicio están en `docs/operacion/despliegue-nube.md`; los respaldos, en `respaldos.md`.

### Resueltos

| Dónde | Qué se hizo |
| --- | --- |
| `correo/resend.py`, `apps/web/src/lib/correo.ts` | Resend real detrás de la interfaz de correo, con `ABASTO_CORREO_PROVEEDOR=resend`; en local sigue el buzón |
| `canales/whatsapp_cloud.py`, `canales/teams.py`, `rutas/canales_webhook.py` | WhatsApp Cloud y Teams reales con `ABASTO_CANALES_PROVEEDOR=real`; webhooks con firma de Meta y JWT de Bot Framework |
| `abastin/conversaciones.py`, revisión `a7c9e1b3d5f0` | Reserva del tope de IA en `reserva_ia` (varias copias de la API) |
| `ip_cliente.py`, `lib/ip_cliente.ts` | IP real detrás del proxy para los límites de tasa (cabecera de confianza y clave compartida web-API) |
| `infra/render.produccion.yaml`, `infra/docker/`, `migraciones/desplegar.py` | Blueprint de producción, imágenes y migraciones con candado antes de publicar |
| `infra/respaldo/respaldo.py` | Respaldo cifrado con clave pública, manifiesto y simulacro sin copia descifrada |
| Revisión `b3d5f7a9c1e4`, `/segunda-clave`, `/entrar/segunda-clave` | 2FA TOTP obligatoria para Administradores y /plataforma (`ABASTO_2FA_OBLIGATORIA`) |
| `/borradores/*` | Borradores de términos, privacidad y acuerdo de tratamiento, marcados «BORRADOR — revisar con abogado» |
| `canales/personas.py`, `rutas/canales_persona.py`, revisión `c4e6a8b0d2f3` | WhatsApp verificado (código por el canal) y conversación de Teams (código al bot) por persona; los avisos de Abastín salen al destino real |
| `canales/entrante.py`, `rutas/canales_webhook.py` | Webhook de WhatsApp y Teams → `aprobacion.responder_por_aviso`: aprobador verificado de esa empresa, monto máximo, canal vigente, una sola vez (`aviso_canal`) |
| `autenticacion/contexto.py`, `reautenticacion.py`, revisión `d5f7b9c1e3a4` | `mfa` y `mfa_en` en el token; `SEGUNDO_FACTOR_REQUERIDO` para Administradores y `/plataforma`; código para canales, monto máximo, integración y precios; restablecimiento asistido por el fundador, auditado |
| `infra/respaldo/respaldo.py`, `trabajos/respaldo.py`, revisión `e6a8c0d2f4b5` | `respaldo_ejecucion`, alerta `respaldo_fallido` (también por ausencia en 26 h) y copia cifrada de los archivos |
| `rutas/proveedor_publico.py`, revisión `f7b9d1e3a5c6` | Topes como `tasa_enlace_proveedor_por_minuto` y `tasa_enlace_proveedor_token_por_minuto` |
| `compras/seguimiento.py` | Tipos de `marcar` y `desmarcar` (mypy) |

### Quedan

| Dónde | Pendiente | Por qué |
| --- | --- | --- |
| `canales/whatsapp_cloud.py`, `canales/teams.py` | Plantilla con botones «Dale»/«No» aprobada por Meta y bot publicado en Teams | Cuentas reales |
| `rutas/panel_fundador.py` (`restablecer_segunda_clave`) | Aviso y auditoría en cada empresa de la persona (01 RF-ADM-043.CA5) y correo de seguridad | Correo real y plantilla del aviso |
| `infra/docker/*.Dockerfile` | Imágenes por digest | Necesita red |
| `infra/respaldo/respaldo.py` | Copiar solo los archivos nuevos o cambiados (RF-OPS-007.CA3) | Almacenamiento de objetos |
| `aviso_canal`, `canal_persona` | Purga de avisos respondidos o vencidos y de códigos vencidos | Mantención (B3) |
| `empresas/exportacion.py` | `exportacion` y `documentos.exportar` con URL firmada de 7 días (06 RF-SEG-032); hoy el ZIP se arma y se entrega en la misma petición | Almacenamiento de objetos |
| `trabajos/borrado_empresa.py` | Borrar `empresas/{empresa_id}/` y dejar `borrados/{empresa_id}.json` en el bucket de respaldo (06 RF-SEG-028.CA2 y CA5) | Almacenamiento de objetos y credencial propia |
