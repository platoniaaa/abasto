# 01 · Plataforma y planes

> Versión 3 · 01-11-2026 · Dueño: autor del capítulo 01 · Estado: borrador corregido tras la segunda revisión independiente (códigos de error de 07, alertas de todos los capítulos, panel solo con `resumen_empresa`, cambio de correo asistido, registro de lecturas en modo soporte y corte del soporte al suspender), para revisión del editor jefe y del fundador.
> Prefijos: RF-PLAT, RF-ADM, RNF-PLAT, RNF-ADM. Sigue el contrato de `00-convenciones-y-glosario.md` (en adelante, "00"): nombres, entidades, estados, umbrales y formato de requisitos salen de ahí.
> Las citas a la web del prototipo van desde la raíz del repositorio (`A:apps/web/…`); las de la API, desde `apps/api/src/` como dice 00 §1.5.

## 1. Alcance

**Cubre:**

- Registro con correo y contraseña o con Google, verificación del correo, inicio y cierre de sesión, recuperación de contraseña, perfil, aceptación de términos y baja de la cuenta de un usuario.
- Empresa: creación en la prueba de 30 días por autoservicio (antes, plan Gratis; decisión del fundador del 17-11-2026), alta asistida por el fundador, datos de la empresa, selector cuando un usuario pertenece a varias, última actividad y estados de la empresa (00 §6.7).
- Sucursales y el rol de bodega central (alta, edición, desactivación y eliminación).
- Usuarios: invitaciones, membresías, los tres roles, permisos detallados (desarrolla 00 §9) y alcance por sucursal del Encargado.
- Segunda clave (2FA): a quién se le exige, cuándo se pide y cómo se restablece; cambio de correo asistido por el fundador.
- Planes: catálogo configurable, plan asignado, límites, conteo de uso y su verificación (contrato C6), qué pasa al llegar a un límite y la pantalla "Plan y uso".
- Cambio de plan: elección de uno de los dos planes de pago ("1 sucursal" o "Multisucursal") al terminar la prueba, con enlace de agenda externo, seguimiento por el fundador, activación manual, extensión de la prueba, cambio de condiciones y bajada a Gratis (solo para empresas anteriores al cambio).
- Suspensión y borrado de una empresa (flujo).
- Panel del fundador (super-admin): lista y ficha de empresas, configuración de planes y de plataforma, solicitudes, alertas de plataforma y auditoría de plataforma.
- Acceso de soporte: pedido, consentimiento, modo soporte, vencimiento y registro.
- Auditoría: acciones de este capítulo que se registran y pantallas para leer el registro.
- Avisos: bandeja, correo, preferencias, agrupación y destinatarios; correos de cuenta.
- Etapas posteriores (§10): estado de conectores (E2), avisos por WhatsApp y Teams (E3), cobro en línea y factura electrónica (E4).

**No cubre (remite al dueño):**

| Tema | Dueño |
|---|---|
| Técnica de autenticación (Better Auth, sesiones, bloqueo por intentos fallidos, guardado de secretos), RLS, aplicación técnica del acceso de soporte, técnica del borrado y de los respaldos, envío técnico de correo y sus reintentos, almacenamiento, inmutabilidad y retención de la auditoría, monitoreo, textos legales (Ley 21.719), todo tiempo de respuesta y frecuencia de refresco | 06 |
| Columnas físicas, tipos, rutas finales de la API, formato único de error y paginación | 07 |
| Conducta de las cargas al exceder `limite_productos`, rechazo de cargas de sucursales inactivas, pantallas de maestros, calendario y parámetros de red de la sucursal (`prioridad_reparto`, rutas de traslado) | 02 |
| Disparo de corridas, uso de la red en el cálculo | 03 |
| Conducta de los traslados y de las OC en general | 04 |
| Onboarding, formulario común, conducta de Abastin al llegar al tope de IA, medición del consumo | 05 |
| Cuándo se emite cada evento de otro capítulo | Su emisor (00 §10.3); aquí solo cómo se entrega el aviso |

## 2. Decisiones que aplica

| Decisión del fundador | Cómo la aplica este capítulo |
|---|---|
| [ESP Producto] Multiempresa desde el día 1; todo en español de Chile y en CLP | Cada empresa es una `empresa` aislada; un usuario puede pertenecer a varias (RF-PLAT-012). Textos en tuteo (00 §3.7) |
| [ESP Planes] Gratis por autoservicio: 1 sucursal, hasta 2 usuarios, hasta 5.000 productos; Abastin asesor de configuración con tope | RF-PLAT-010, RF-PLAT-060 a RF-PLAT-066 |
| [ESP Planes] Pago: multisucursal con bodega central y traslados, Abastin permanente; el alta siempre pasa por una llamada con el fundador; agenda con enlace externo, sin agenda propia; seguimiento en el panel (llamada agendada, integrando, activo); integraciones con acceso de soporte autorizado; activación a mano; cobro por transferencia o factura; cobro en línea en la etapa 4 | RF-PLAT-070 a RF-PLAT-072, RF-ADM-010 a RF-ADM-014, RF-PLAT-202 |
| [ESP Planes] Límites y precios como configuración, sin tocar código; quien pasa de Gratis a Pago conserva datos y configuración | RF-ADM-005, RF-ADM-006, RNF-PLAT-001, RF-ADM-012.CA3 |
| [ESP Roles] Super-admin: panel con todas las empresas (plan, estado, alta, última actividad, uso de productos, sucursales, cargas e IA), cambia planes, suspende, ve alertas y sigue solicitudes; por defecto solo resúmenes; soporte con autorización registrada; 2FA obligatoria | RF-ADM-001 a RF-ADM-003, RF-ADM-020, RF-ADM-030 a RF-ADM-032, RF-ADM-040 a RF-ADM-045, RF-PLAT-080, RNF-ADM-001 |
| [ESP Roles] Administrador (configura, invita, aprueba OC), Comprador (sugerencias y OC), Encargado de sucursal (ve y carga solo sus sucursales); 2FA obligatoria para Administradores | §3.5, RF-PLAT-030 a RF-PLAT-034, RF-PLAT-040 a RF-PLAT-042, RF-PLAT-050 |
| [ESP Recorrido] punto 1: registro con correo y contraseña o Google; la empresa queda en la prueba de 30 días (antes, Gratis) | RF-PLAT-001, RF-PLAT-002, RF-PLAT-010 |
| [ESP Recorrido] punto 2: para clientes de pago el alta es la llamada, no el onboarding por chat | RF-ADM-004.CA6 |
| [ESP Arquitectura] Login con Better Auth (organizaciones, admin, 2FA); auditoría de configuración, aprobaciones y accesos de soporte; Ley 21.719 (rige desde el 1-12-2026): datos personales mínimos, política de privacidad, borrado de la empresa a pedido; correo transaccional | RF-PLAT-001.CA6, RF-PLAT-007, RF-PLAT-008, RF-PLAT-081 a RF-PLAT-083, RF-PLAT-100, RF-PLAT-114 |
| [ESP Etapas] Etapa 1: base multiempresa, roles, panel con solicitudes de plan de pago, planes. Etapas 2 a 4: conectores, WhatsApp y Teams, cobro en línea y factura | §3 (etapa 1) y §10 |

---

## 3. Requisitos funcionales

### 3.1 Registro, inicio de sesión y cuenta

#### RF-PLAT-001 · Registro con correo y contraseña

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cualquier persona crea su cuenta en la página pública de registro con nombre, correo y contraseña. La cuenta queda sin empresa hasta que verifica su correo y crea su empresa (RF-PLAT-010) o acepta una invitación (RF-PLAT-031). Se piden solo los datos personales indispensables. La técnica (hash, sesiones, bloqueo por intentos) es de 06.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una persona envía el formulario de registro con nombre de 2 a 80 caracteres, correo con formato válido, contraseña de al menos `contrasena_largo_min` (10) caracteres y la casilla de términos marcada, Abasto debe crear el `usuario` con el correo en minúsculas y sin espacios, dejarlo sin verificar, guardar la aceptación de términos (RF-PLAT-007.CA2) y enviar el correo de verificación (RF-PLAT-003.CA1).
  2. **CA2 (por evento).** Cuando el registro termina, Abasto debe mostrar la pantalla "Revisa tu correo: te enviamos un enlace a <correo> para continuar." con el botón "Reenviar correo".
  3. **CA3 (no deseado).** Si el correo ya pertenece a un usuario, entonces Abasto debe mostrar la misma pantalla de CA2, no crear otro usuario y enviar a ese correo el aviso "Ya tienes una cuenta en Abasto" con enlaces para entrar y para recuperar la contraseña, sin revelar en pantalla que la cuenta existe.
  4. **CA4 (no deseado).** Si la contraseña tiene menos de `contrasena_largo_min` caracteres o es igual al correo, entonces Abasto debe rechazar el envío con "Tu contraseña debe tener al menos <contrasena_largo_min> caracteres y no puede ser tu correo." y no crear el usuario.
  5. **CA5 (no deseado).** Si la casilla de términos no está marcada, entonces Abasto debe rechazar el envío con "Para crear tu cuenta tienes que aceptar los Términos y la Política de privacidad.".
  6. **CA6 (ubicuo).** Abasto debe pedir en el registro solo nombre, correo y contraseña como datos personales.
  7. **CA7 (opcional).** Donde el registro venga de un enlace de invitación, Abasto debe mostrar el correo invitado ya escrito y sin poder cambiarlo, y seguir con RF-PLAT-031.CA8.
- **Fuentes:** [ESP Recorrido] punto 1; [ESP Arquitectura] (Better Auth; Ley 21.719, datos personales mínimos); [PIF §4 punto 3] y [A:routers/usuarios.py:56] (el prototipo usaba largo mínimo 4, pensado para un mesón interno).
- **Relacionados:** `usuario`; clave `contrasena_largo_min` (nueva, §5.3); RF-PLAT-007.

#### RF-PLAT-002 · Registro e inicio de sesión con Google

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una persona puede crear su cuenta o entrar con su cuenta de Google. Google entrega el correo ya verificado. Si ese correo ya existe en Abasto, se vincula al mismo usuario y no se crea otro. Un usuario puede entrar con cualquiera de los métodos que tenga vinculados.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una persona elige "Continuar con Google" y Google entrega un correo verificado que no existe en Abasto, Abasto debe crear el `usuario` con ese correo y el nombre que entrega Google, marcar el correo como verificado y pedirle aceptar los términos (RF-PLAT-007.CA3) antes de seguir.
  2. **CA2 (por evento).** Cuando Google entrega un correo verificado que ya existe en Abasto con el correo verificado, Abasto debe vincular la cuenta de Google a ese usuario y abrir su sesión, sin crear un usuario nuevo, salvo que el correo del usuario haya cambiado o su 2FA se haya restablecido en los últimos `recuperacion_reciente_dias_corridos` (30) días corridos (`usuario.correo_cambiado_en`, `usuario.segundo_factor_restablecido_en`): en ese caso Abasto debe pedir primero la contraseña del usuario (o, si no tiene, que la cree con RF-PLAT-005) y vincular Google solo después [PROPUESTA].
  3. **CA3 (no deseado).** Si Google entrega un correo que existe en Abasto sin verificar, entonces Abasto debe marcarlo como verificado, vincular Google, borrar la contraseña que tenía ese usuario y cerrar todas sus otras sesiones, para que nadie que haya registrado ese correo antes conserve el acceso.
  4. **CA4 (no deseado).** Si Google no entrega un correo verificado o la persona cancela, entonces Abasto debe volver a la página de entrada con "No pudimos entrar con Google. Prueba de nuevo o usa tu correo y contraseña." y no crear nada.
  5. **CA5 (por estado).** Mientras el usuario deba tener 2FA (RF-PLAT-050.CA1), Abasto debe pedir el segundo factor también al entrar con Google (RF-PLAT-051.CA1) [PROPUESTA; la técnica es de 06].
  6. **CA6 (opcional).** Donde el usuario solo tenga Google, Abasto debe permitirle crear una contraseña con el flujo de recuperación (RF-PLAT-005.CA5).
  7. **CA7 (no deseado).** Si el correo que entrega Google es el de un super-admin, entonces Abasto debe rechazar el ingreso con "Esta cuenta entra solo con correo, contraseña y segunda clave." sin vincular Google ni abrir sesión (06 RF-SEG-011.CA6).
- **Fuentes:** [ESP Recorrido] punto 1; [ESP Arquitectura] (Better Auth); [ESP Roles] (2FA obligatoria para el super-admin).
- **Relacionados:** RF-PLAT-050; RF-ADM-043; RF-ADM-044; clave `recuperacion_reciente_dias_corridos` (nueva, §5.3); 00 §11 punto 15.

#### RF-PLAT-003 · Verificación del correo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** antes de entrar por primera vez con correo y contraseña, la persona confirma que el correo es suyo abriendo un enlace. Esto evita que alguien cree empresas o reciba avisos con un correo ajeno.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando se crea un usuario con correo y contraseña, Abasto debe enviarle un correo con un enlace de un solo uso que vence a las `verificacion_correo_vigencia_horas` (24) horas.
  2. **CA2 (por evento).** Cuando la persona abre un enlace vigente, Abasto debe marcar el correo como verificado, abrir su sesión y llevarla a sus invitaciones pendientes o a "Crear mi empresa" (RF-PLAT-010.CA1).
  3. **CA3 (no deseado).** Si el enlace venció o ya se usó, entonces Abasto debe mostrar "Este enlace ya no sirve." con el botón "Enviar un enlace nuevo".
  4. **CA4 (por estado).** Mientras el correo no esté verificado, Abasto debe rechazar el inicio de sesión con contraseña con "Confirma tu correo para entrar. ¿No te llegó?" y el botón "Reenviar", y la API debe responder `CORREO_NO_VERIFICADO`.
  5. **CA5 (por evento).** Cuando la persona pide reenviar, Abasto debe invalidar el enlace anterior y enviar uno nuevo con la misma vigencia.
  6. **CA6 (no deseado).** Si el correo no se puede enviar, entonces Abasto debe mostrar "No pudimos enviarte el correo. Prueba de nuevo más tarde o escríbenos a <correo_contacto_plataforma>." y registrar el error en el monitoreo (06).
- **Fuentes:** [ESP Recorrido] punto 1; [ESP Arquitectura] (correo transaccional).
- **Relacionados:** clave `verificacion_correo_vigencia_horas` (nueva); RF-PLAT-114.

#### RF-PLAT-004 · Inicio y cierre de sesión

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la persona entra con correo y contraseña o con Google, da su segundo factor si le corresponde y llega a la empresa que corresponde según su situación. Los mensajes dicen qué pasa y qué hacer, sin revelar si un correo tiene cuenta. El bloqueo por intentos fallidos y la duración de la sesión son de 06.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una persona entra con credenciales válidas, Abasto debe pedir el segundo factor si el usuario tiene 2FA (RF-PLAT-051.CA1), luego aplicar RF-PLAT-007.CA3 y RF-PLAT-050.CA1 si corresponden, y llevar al super-admin a `/plataforma` y a los demás a la pantalla de inicio de su empresa activa (RF-PLAT-041.CA2, RF-PLAT-012.CA1).
  2. **CA2 (no deseado).** Si el correo no existe o la contraseña no coincide, entonces Abasto debe mostrar "El correo o la contraseña no son correctos." en ambos casos y la API debe responder `CREDENCIALES_INVALIDAS`.
  3. **CA3 (no deseado).** Si el usuario no tiene membresías activas, no es super-admin y no tiene invitaciones pendientes, entonces Abasto debe llevarlo a "Crear mi empresa" (RF-PLAT-010.CA1).
  4. **CA4 (por estado).** Mientras la empresa activa esté `suspendida`, Abasto debe mostrar "La cuenta de <empresa> en Abasto está suspendida. Para más información escríbenos a <correo_contacto_plataforma>.", no mostrar datos de esa empresa, ofrecer a sus Administradores solo "Seguridad › Acceso de soporte" (RF-PLAT-080.CA7) y, si el usuario tiene otras empresas, ofrecer el selector (RF-PLAT-012).
  5. **CA5 (por estado).** Mientras la empresa activa esté `por_eliminar`, Abasto debe mostrar a sus Administradores solo la pantalla de RF-PLAT-082.CA1 y "Seguridad › Acceso de soporte" (RF-PLAT-080.CA7), y a los demás usuarios "<empresa> está programada para eliminarse el dd-mm-aaaa. Habla con tu Administrador.".
  6. **CA6 (por estado).** Mientras la membresía del usuario en la empresa activa esté `desactivada`, Abasto debe mostrar "Tu acceso a <empresa> fue desactivado. Habla con un Administrador de tu empresa." y no mostrar datos de esa empresa.
  7. **CA7 (por evento).** Cuando el usuario cierra sesión, Abasto debe terminar su sesión en el servidor, y la siguiente petición con esa sesión debe responder como no autenticada.
  8. **CA8 (por evento).** Cuando un usuario inicia sesión, Abasto debe actualizar `usuario.ultimo_acceso_en` y `empresa.ultima_actividad_en` de su empresa activa (RF-PLAT-013).
- **Fuentes:** [ESP Recorrido] punto 1; [ESP Roles]; 00 §6.7 (empresa suspendida: "ven un aviso de contacto"); [PIF §3 punto 11] (errores en palabras del usuario).
- **Relacionados:** estados de `empresa` y `membresia` (00 §6.7, §6.8); clave `correo_contacto_plataforma` (nueva).

#### RF-PLAT-005 · Recuperación de contraseña

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** quien olvidó su contraseña la cambia con un enlace que llega a su correo. El prototipo no tenía cómo recuperarla; aquí es parte del flujo básico. Recuperar la contraseña nunca quita la 2FA.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una persona pide recuperar la contraseña con un correo, Abasto debe mostrar siempre "Si hay una cuenta con <correo>, te enviamos un enlace para crear una contraseña nueva." y, solo si el usuario existe, enviarle un enlace de un solo uso que vence a los `recuperacion_contrasena_vigencia_minutos` (60) minutos.
  2. **CA2 (por evento).** Cuando la persona define una contraseña nueva con un enlace vigente y la contraseña cumple RF-PLAT-001.CA4, Abasto debe guardarla, marcar el correo como verificado, cerrar todas las sesiones abiertas del usuario y enviar el correo de seguridad "Tu contraseña de Abasto cambió" (RF-PLAT-114).
  3. **CA3 (no deseado).** Si el enlace venció o ya se usó, entonces Abasto debe mostrar "Este enlace ya no sirve. Pide uno nuevo." con el formulario de CA1.
  4. **CA4 (por estado).** Mientras el usuario tenga 2FA activa, Abasto debe seguir pidiendo el segundo factor en el siguiente inicio de sesión después de cambiar la contraseña.
  5. **CA5 (opcional).** Donde el usuario solo tenga Google vinculado, Abasto debe permitirle crear una contraseña con este mismo flujo.
- **Fuentes:** [PIF §2.13.1] y [PIF §4 punto 3] ("no hay forma de recuperarla"); [ESP Arquitectura].
- **Relacionados:** clave `recuperacion_contrasena_vigencia_minutos` (nueva); RF-PLAT-114.

#### RF-PLAT-006 · Perfil del usuario

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada usuario ve y cambia sus propios datos de cuenta: nombre, contraseña, 2FA, códigos de respaldo y preferencias de avisos, y desde aquí puede pedir la baja. En la etapa 1 el usuario no cambia su correo por sí mismo: se lo pide al fundador, que lo cambia con el cambio asistido de RF-ADM-044 [PROPUESTA].
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en "Perfil": nombre, correo (solo lectura), métodos de entrada vinculados (contraseña, Google), estado de la 2FA y cuántos códigos de respaldo le quedan, cada empresa a la que pertenece con su rol, y el acceso a sus preferencias de avisos (RF-PLAT-111.CA2).
  2. **CA2 (por evento).** Cuando el usuario cambia su nombre por uno de 2 a 80 caracteres, Abasto debe guardarlo con la ruta de la API `PATCH /api/v1/usuarios/yo` y la función de puerta `app.cambiar_nombre_usuario` (nunca con una ruta de Better Auth, 06 RF-SEG-033) y mostrarlo desde la siguiente petición en todas las empresas.
  3. **CA3 (por evento).** Cuando el usuario cambia su contraseña dando la actual y una nueva que cumple RF-PLAT-001.CA4, Abasto debe guardarla, cerrar sus otras sesiones y enviar el correo de seguridad "Tu contraseña de Abasto cambió".
  4. **CA4 (no deseado).** Si la contraseña actual no coincide, entonces Abasto debe rechazar el cambio con "Tu contraseña actual no es correcta." sin cambiar nada.
  5. **CA5 (por evento).** Cuando el usuario pide códigos de respaldo nuevos y da un código 2FA vigente, Abasto debe invalidar todos los anteriores y mostrar `codigos_respaldo_2fa_cantidad` (10) códigos nuevos una sola vez, con opción de copiarlos o descargarlos.
  6. **CA6 (ubicuo).** Abasto debe mostrar junto al correo el texto "Para cambiar tu correo escríbenos a <correo_contacto_plataforma>." y no debe ofrecer otra forma de cambiar el correo que el cambio asistido de RF-ADM-044.
- **Fuentes:** [ESP Roles] (2FA); [PIF §2.13.1].
- **Relacionados:** RF-PLAT-050, RF-PLAT-051, RF-PLAT-008, RF-PLAT-111, RF-ADM-044.

#### RF-PLAT-007 · Aceptación de términos y política de privacidad

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** toda persona acepta los Términos de servicio y la Política de privacidad vigentes para usar Abasto, y vuelve a aceptarlos cuando cambian. El texto legal y sus exigencias por la Ley 21.719 son de 06; aquí va solo el flujo y su registro.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en el registro, en la entrada con Google por primera vez y al pie de toda página, enlaces a los Términos de servicio y a la Política de privacidad de la versión `terminos_version_vigente`.
  2. **CA2 (por evento).** Cuando una persona acepta, Abasto debe guardar en su usuario `terminos_version` = `terminos_version_vigente` y `terminos_aceptados_en` = el instante de la aceptación.
  3. **CA3 (por estado).** Mientras `terminos_version` del usuario sea distinta de `terminos_version_vigente`, Abasto debe mostrar al entrar la pantalla "Actualizamos nuestros términos" con los dos enlaces y el botón "Acepto", y la API debe rechazar toda otra operación con `TERMINOS_PENDIENTES`, salvo aceptar, cerrar sesión y pedir la baja (RF-PLAT-008).
  4. **CA4 (por evento).** Cuando el super-admin cambia `terminos_version_vigente` (RF-ADM-006), Abasto debe aplicar CA3 a todos los usuarios desde su siguiente petición.
- **Fuentes:** [ESP Arquitectura] (Ley 21.719: política de privacidad).
- **Relacionados:** clave `terminos_version_vigente` (nueva); campos `usuario.terminos_version` y `usuario.terminos_aceptados_en` (nuevos).

#### RF-PLAT-008 · Baja de la cuenta de usuario a pedido

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un usuario puede pedir que se elimine su cuenta. Sus datos personales se borran, pero lo que hizo en las empresas (OC, cargas, auditoría) se conserva atribuido a "Usuario eliminado", igual que el prototipo desactivaba en vez de borrar para no perder la trazabilidad. Las exigencias legales y la técnica son de 06.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un usuario pide "Eliminar mi cuenta" desde su perfil y confirma con su contraseña, con un código 2FA vigente o, si solo tiene Google y no tiene 2FA, volviendo a entrar con Google, Abasto debe desactivar todas sus membresías, cerrar todas sus sesiones, borrar sus métodos de entrada (contraseña, vínculo con Google, secreto 2FA y códigos de respaldo), reemplazar su nombre por "Usuario eliminado" y su correo por un valor anónimo único conservando su `id`, borrar el contenido de sus mensajes con Abastin y los títulos de sus conversaciones (05 RF-ABA-101.CA6), y registrar `usuario.eliminado` en `auditoria`. La API lo hace con `POST /api/v1/usuarios/yo/eliminar` y la función de puerta `app.borrar_cuenta_usuario`, nunca con una ruta de Better Auth (06 RF-SEG-033).
  2. **CA2 (no deseado).** Si el usuario es el único Administrador activo de una empresa `activa`, `suspendida` o `por_eliminar`, entonces Abasto debe rechazar la baja con "Antes de eliminar tu cuenta, nombra a otro Administrador en <empresa> o pide el borrado de la empresa." y no cambiar nada.
  3. **CA3 (no deseado).** Si el usuario es super-admin, entonces Abasto debe rechazar la baja con `SIN_PERMISO`.
  4. **CA4 (ubicuo).** Abasto debe conservar el `usuario_id` del usuario dado de baja en la auditoría y en los registros que creó, y mostrarlo como "Usuario eliminado".
  5. **CA5 (por evento).** Cuando la baja se completa, Abasto debe haber enviado antes, al correo original, el aviso "Tu cuenta de Abasto fue eliminada".
- **Fuentes:** [ESP Arquitectura] (Ley 21.719: datos personales mínimos); [LEY 21.719] (derecho de supresión; artículo sin verificar); [PIF §2.13.1] y [A:routers/usuarios.py:14-16] (desactivar en vez de borrar para no perder la trazabilidad).
- **Relacionados:** RF-PLAT-034, RF-PLAT-083.CA3.

### 3.2 Empresa

#### RF-PLAT-010 · Creación de la empresa en plan Gratis

- **Etapa:** 1 · **Plan:** Gratis
> **Cambio, decisión del fundador del 17-11-2026 (00 §7.2).** La empresa nueva queda en la prueba de 30 días con todo (plan `prueba`, término en `plan_asignado.vence_en`), no en Gratis. Donde este requisito dice Gratis, se lee la prueba.

- **Descripción:** un usuario verificado que no pertenece a ninguna empresa crea la suya con solo el nombre. Abasto la deja en el plan Gratis, con una sucursal lista para cargar datos y con el usuario como Administrador. Los demás datos (RUT, rubro, sistema de ventas, sucursales) se piden después en el onboarding (05) o en la pantalla de empresa.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un usuario verificado sin membresías activas, que no es super-admin, entra a Abasto, Abasto debe mostrarle primero sus invitaciones pendientes vigentes, cada una con "Aceptar", y debajo la opción "Crear mi empresa".
  2. **CA2 (por evento).** Cuando el usuario envía "Crear mi empresa" con un nombre de 2 a 80 caracteres, Abasto debe crear en una sola transacción: la `empresa` en estado `activa` con `nombre_fantasia` = ese nombre y `origen_alta` = `autoservicio`; su `plan_asignado` en el plan `gratis` con `desde` = hoy, `precio_acordado_clp` = 0 y `forma_cobro` vacía; una `sucursal` con `codigo` = "principal", `nombre` = "Sucursal principal", `rol` = `sucursal`, `vende_al_publico` = verdadero y `activa` = verdadero; y la `membresia` del usuario con rol `administrador` en estado `activa`.
  3. **CA3 (por evento).** Cuando la empresa queda creada, Abasto debe fijarla como empresa activa de la sesión, llevar al usuario a configurar su 2FA (RF-PLAT-050.CA1), después al onboarding [05, inicio del onboarding], y emitir `empresa.creada`.
  4. **CA4 (no deseado).** Si la transacción falla, entonces Abasto no debe dejar ninguna de esas filas creada, debe mostrar "No pudimos crear tu empresa. Prueba de nuevo." y registrar el error en el monitoreo.
  5. **CA5 (no deseado).** Si el usuario ya tiene una membresía activa, entonces Abasto no debe ofrecer "Crear mi empresa" y la API debe rechazar la creación con `YA_TIENE_EMPRESA` [PROPUESTA].
  6. **CA6 (ubicuo).** Abasto debe dejar vacíos `razon_social`, `rut`, `rubro` y `sistema_ventas` de la empresa nueva hasta que se completen en el onboarding (05) o en RF-PLAT-011.
- **Fuentes:** [ESP Recorrido] punto 1 ("la empresa queda en plan gratis"); [ESP Planes]; [PIF §4 punto 1] (faltaba el alta de empresa).
- **Relacionados:** `empresa`, `plan_asignado`, `sucursal`, `membresia`; estado `activa` (00 §6.7); evento `empresa.creada` (nuevo); RF-ADM-004 (alta asistida).

#### RF-PLAT-011 · Datos de la empresa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador mantiene la identificación de su empresa: razón social, nombre de fantasía, RUT, rubro y sistema de ventas. Abastin puede proponer estos datos durante el onboarding, pero solo se guardan con la confirmación de una persona (C4). Moneda, zona horaria e idioma son fijos para toda la plataforma.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en "Empresa": nombre de fantasía (obligatorio, 2 a 80 caracteres), razón social (opcional, 2 a 120), RUT (opcional), rubro (`distribuidora`, `ferreteria`, `repuestos`, `otro`), sistema de ventas (`bsale`, `defontana`, `nubox`, `laudus`, `softland`, `random`, `manager`, `odoo`, `otro`, `solo_excel`) y, si es `otro`, un texto libre de hasta 80 caracteres en `sistema_ventas_detalle`.
  2. **CA2 (por evento).** Cuando se guarda un RUT, Abasto debe aceptarlo con o sin puntos y guion, verificar el dígito verificador por módulo 11 y guardarlo normalizado sin puntos, con guion y con K mayúscula (por ejemplo, `76123451-K`).
  3. **CA3 (no deseado).** Si el dígito verificador no corresponde, entonces Abasto debe rechazar el cambio con "El RUT no es válido. Revisa el dígito verificador." y la API debe responder `RUT_INVALIDO`.
  4. **CA4 (por evento).** Cuando un Administrador guarda cambios, Abasto debe registrar `empresa.datos_actualizados` en `auditoria` con los campos antes y después.
  5. **CA5 (ubicuo).** Abasto debe permitir editar estos datos solo al Administrador y al super-admin con acceso `lectura_escritura`; el Comprador debe verlos sin poder cambiarlos y el Encargado no debe ver esta pantalla.
  6. **CA6 (ubicuo).** Abasto debe usar para toda empresa la moneda CLP sin IVA, la zona horaria America/Santiago y el idioma es-CL, y no debe ofrecer cambiarlos.
  7. **CA7 (ubicuo).** Abasto debe permitir que dos empresas tengan el mismo RUT; el panel del fundador lo marca (RF-ADM-002.CA1).
- **Fuentes:** [ESP Recorrido] punto 2 (empresa, RUT, rubro, sistema de ventas); [ESP Producto] (rubros iniciales; CLP); [EXP §11 pregunta 5] (sistemas de venta chilenos); [PIF §4 punto 12] (moneda y zona horaria estaban fijas en el código).
- **Relacionados:** `empresa`; campos `origen_alta`, `sistema_ventas_detalle` (nuevos); tipo de propuesta `empresa.actualizar_datos` (§6.3); 00 §3.3 y §3.4.

#### RF-PLAT-012 · Usuario en varias empresas y empresa activa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una persona puede pertenecer a más de una empresa (por ejemplo, porque probó Gratis y después la invitaron a otra). Trabaja siempre dentro de una empresa activa, que fija el servidor en su sesión; nunca ve datos de dos empresas a la vez [PROPUESTA].
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde un usuario tenga membresías activas en más de una empresa, Abasto debe mostrar en la barra superior un selector con el nombre de cada empresa y su rol, y al iniciar sesión debe abrir la última empresa que usó (`usuario.ultima_empresa_id`) si sigue activa para él, o si no la primera por orden alfabético.
  2. **CA2 (por evento).** Cuando el usuario cambia de empresa en el selector, Abasto debe fijar la nueva empresa activa en la sesión del servidor (C7), guardar `usuario.ultima_empresa_id` y, desde la siguiente petición, mostrar y devolver solo datos de esa empresa.
  3. **CA3 (ubicuo).** Abasto debe mostrar siempre el nombre de la empresa activa en la barra superior.
  4. **CA4 (ubicuo).** La API no debe aceptar el `empresa_id` desde el cliente en ninguna ruta de negocio: debe tomarlo de la sesión (00 §3.1, C7).
  5. **CA5 (ubicuo).** Abasto debe mostrar en la bandeja de avisos de qué empresa viene cada aviso (RF-PLAT-110.CA2).
- **Fuentes:** [ESP Producto] (multiempresa); [ESP Arquitectura] (Better Auth con organizaciones; la empresa la fija el servidor).
- **Relacionados:** C7 (00 §10.2); campo `usuario.ultima_empresa_id` (nuevo).

#### RF-PLAT-013 · Última actividad de la empresa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el panel del fundador muestra cuándo fue la última vez que alguien de la empresa usó Abasto, para detectar empresas que se están yendo. Cuenta solo lo que hacen las personas de la empresa, no el fundador ni los procesos automáticos.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un usuario de la empresa inicia sesión, sube una carga, envía un mensaje a Abastin o hace una acción que queda en `auditoria` con `actor_tipo` = `usuario`, Abasto debe fijar `empresa.ultima_actividad_en` en ese instante.
  2. **CA2 (ubicuo).** Abasto no debe cambiar `ultima_actividad_en` por acciones del super-admin (incluido el modo soporte), de Abastin ni del sistema.
  3. **CA3 (por evento).** Cuando se crea una empresa, Abasto debe fijar `ultima_actividad_en` = `creado_en`.
- **Fuentes:** [ESP Roles] (panel con "ultima actividad").
- **Relacionados:** `empresa.ultima_actividad_en`; RF-ADM-002.

#### RF-ADM-004 · Alta asistida de una empresa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuando un cliente contacta directo al fundador y su empresa no existe en Abasto, el fundador la crea desde el panel, invita a su primer Administrador y deja registrada la solicitud de plan de pago con la llamada ya agendada. La empresa parte en Gratis y pasa a Pago con la activación manual (RF-ADM-012).
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el super-admin registra una empresa nueva con nombre de fantasía (obligatorio), RUT y rubro (opcionales, validados como en RF-PLAT-011), nombre y correo del primer Administrador (obligatorios), contacto de la solicitud (nombre y correo obligatorios, teléfono opcional) y fecha de la llamada (obligatoria), Abasto debe crear en una sola transacción: la `empresa` `activa` con `origen_alta` = `asistida`, su `plan_asignado` Gratis y su sucursal principal como en RF-PLAT-010.CA2, una `invitacion` con rol `administrador` a ese correo (`invitada_por` = el super-admin) y una `solicitud_plan_pago` en `llamada_agendada` con `origen` = `contacto_directo` y `fecha_llamada`.
  2. **CA2 (no deseado).** Si el correo del primer Administrador ya pertenece a un usuario con membresías activas, entonces Abasto debe advertir "Este correo ya es usuario de <n> empresa(s) en Abasto. Revisa que la empresa no exista antes de crear otra." y pedir confirmación antes de seguir.
  3. **CA3 (no deseado).** Si ya existe una empresa no eliminada con el mismo RUT, entonces Abasto debe advertirlo con su nombre, sugerir registrar la solicitud en esa empresa (RF-ADM-011.CA1) y pedir confirmación antes de crear otra.
  4. **CA4 (no deseado).** Si la transacción falla, entonces Abasto no debe dejar ninguna fila creada y debe mostrar el error al super-admin.
  5. **CA5 (por estado).** Mientras la invitación del primer Administrador esté `pendiente`, Abasto debe permitir al super-admin reenviarla o reemplazar el correo (revoca la invitación y crea otra).
  6. **CA6 (ubicuo).** Abasto no debe iniciar el onboarding conversacional en una empresa con `origen_alta` = `asistida`: su `onboarding` parte en `no_aplica` (05 RF-ABA-012), el alta es la llamada y el fundador usa el formulario común con acceso de soporte (05 RF-ABA-013).
  7. **CA7 (por evento).** Cuando el alta termina, Abasto debe registrar `empresa.creada` en `auditoria` con `actor_tipo` = `super_admin`.
- **Fuentes:** [ESP Planes] ("el cliente la pide desde Abasto o lo contacta directo"); [ESP Recorrido] punto 2 ("para clientes de pago el alta es la llamada"); 00 §6.5 (transición a `llamada_agendada` por contacto directo).
- **Relacionados:** RF-PLAT-031, RF-ADM-011, RF-ADM-012; 00 §7.1 (onboarding en Pago).

### 3.3 Sucursales y bodega central

#### RF-PLAT-020 · Alta y edición de sucursales

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador mantiene la lista de sucursales de su empresa: código (el mismo que traen sus archivos), nombre, región y si vende al público. En Gratis hay una sola sucursal, creada con la empresa. Los parámetros de red de cada sucursal (prioridad de reparto, rutas, calendario) se editan en las pantallas de 02.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en "Sucursales" una fila por sucursal no eliminada con código, nombre, rol (Sucursal o Bodega central), región, si vende al público y si está activa, más el uso y el límite de sucursales del plan (por ejemplo, "1 de 1").
  2. **CA2 (por evento).** Cuando un Administrador crea una sucursal con código de 1 a 20 caracteres (letras, números, guion y guion bajo), nombre de 2 a 80 caracteres, región opcional (`region_codigo`: una de las 16 regiones de Chile con su código ISO 3166-2:CL, por ejemplo `CL-RM`) y "vende al público" (por defecto sí), y la verificación de límite pasa (RF-PLAT-063.CA1), Abasto debe crearla con `rol` = `sucursal` y `activa` = verdadero, y registrar `sucursal.creada` en `auditoria`.
  3. **CA3 (no deseado).** Si otra sucursal no eliminada de la empresa tiene el mismo código o el mismo nombre (sin distinguir mayúsculas), entonces Abasto debe rechazar el cambio con "Ya hay una sucursal con ese código (o nombre)." y la API debe responder `CONFLICTO_UNICIDAD` con `detalle.restriccion` (07 RF-API-003).
  4. **CA4 (por evento).** Cuando un Administrador cambia el código de una sucursal, Abasto debe advertir "Desde ahora tus archivos tienen que usar el código nuevo para esta sucursal. Lo que ya cargaste se mantiene." y guardar el cambio solo con confirmación.
  5. **CA5 (opcional).** Donde la empresa ya esté en su límite de sucursales, Abasto debe mostrar el botón "Agregar sucursal" deshabilitado con el mensaje de RF-PLAT-063.CA2 o CA3.
  6. **CA6 (por evento).** Cuando cambian el nombre, la región o "vende al público", Abasto debe registrar `sucursal.actualizada` con antes y después, y el cambio debe usarse desde la siguiente corrida del motor, que se pide según 03 RF-MOT-002 (fila 4: maestro).
  7. **CA7 (ubicuo).** Abasto debe mostrar en cada sucursal un enlace a su calendario y, en el plan Pago, a sus rutas de traslado y prioridad de reparto (pantallas de 02).
- **Fuentes:** [ESP Planes] (Gratis 1 sucursal; Pago multisucursal); [PIF §4 punto 6] (ubicaciones y su tipo como dato, no en el código); [EXP §11 pregunta 2] (sucursales, bodega central y si vende directo).
- **Relacionados:** `sucursal`; campo `region_codigo` (00 §5.1; lo usa 02 para los feriados regionales); clave `limite_sucursales`; tipos de propuesta `sucursal.crear` y `sucursal.actualizar` (§6.3).

#### RF-PLAT-021 · Rol de bodega central

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** en el plan Pago, el Administrador marca una sucursal como bodega central: la que compra para la red y reparte a las demás, y que puede además vender directo. Hay a lo más una por empresa en la etapa 1. Cómo la usa el motor lo define 03.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde la función `red_multisucursal` esté habilitada para la empresa (C6), Abasto debe permitir al Administrador cambiar el rol de una sucursal activa a `bodega_central` y de vuelta a `sucursal`.
  2. **CA2 (opcional).** Donde `red_multisucursal` no esté habilitada, Abasto no debe ofrecer el rol `bodega_central` y la API debe rechazar el cambio con `FUNCION_NO_HABILITADA`.
  3. **CA3 (no deseado).** Si la empresa ya tiene otra sucursal no eliminada con rol `bodega_central`, entonces Abasto debe rechazar el cambio con "Ya tienes una bodega central (<nombre>). Cámbiale el rol primero." y la API debe responder `BODEGA_CENTRAL_EXISTE` [PROPUESTA, 00 §11 punto 7].
  4. **CA4 (por evento).** Cuando una sucursal pasa a `bodega_central`, Abasto debe proponer `vende_al_publico` = falso, dejar que el Administrador lo cambie a verdadero si la bodega también vende (mesón, despacho a obra), y registrar `sucursal.actualizada` en `auditoria`.
  5. **CA5 (por evento).** Cuando cambia el rol de una sucursal, Abasto debe mostrar "El cambio se usa desde el próximo cálculo." y el motor debe aplicarlo en la siguiente corrida, que se pide según 03 RF-MOT-002 (fila 4: maestro).
  6. **CA6 (ubicuo).** Abasto debe marcar la bodega central con la etiqueta "Bodega central" en toda lista o selector de sucursales.
- **Fuentes:** [ESP Planes] ("multisucursal con bodega central y traslados"); [ESP Motor] ("en el plan gratis la lógica de red está apagada"); [EXP §11 pregunta 2]; 00 §4.1.
- **Relacionados:** `sucursal.rol`, `sucursal.vende_al_publico`; función `red_multisucursal` (00 §7.1).

#### RF-PLAT-022 · Desactivación, reactivación y eliminación de sucursales

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una sucursal que cerró se desactiva: deja de recibir cargas, de calcularse y de contar para el límite, pero su historia queda. Solo una sucursal creada por error y sin ningún dato se puede eliminar. Las reglas impiden dejar a la empresa sin sucursal o a un Encargado sin nada que ver.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador desactiva una sucursal y confirma, Abasto debe fijar `activa` = falso, conservar todos sus datos, dejar de contarla en `limite_sucursales` y registrar `sucursal.desactivada`; desde ahí Abasto debe rechazar sus cargas [02] y el motor debe excluirla de las corridas [03].
  2. **CA2 (no deseado).** Si es la única sucursal activa de la empresa, entonces Abasto debe rechazar la desactivación con "Tu empresa necesita al menos una sucursal activa." (`SUCURSAL_UNICA`).
  3. **CA3 (no deseado).** Si es la única sucursal activa asignada a un Encargado con membresía activa, entonces Abasto debe rechazar la desactivación con "Antes asigna otra sucursal a: <nombres>." (`ENCARGADO_SIN_SUCURSAL`).
  4. **CA4 (no deseado).** Si la sucursal es destino de alguna OC en `enviada` o `recepcion_parcial`, u origen o destino de un traslado `enviado`, entonces Abasto debe rechazar la desactivación con la lista de esos documentos y "Recíbelos o ciérralos antes de desactivar la sucursal." (`SUCURSAL_CON_PENDIENTES`), salvo en la bajada a Gratis (RF-PLAT-072), que desactiva aunque haya documentos pendientes.
  5. **CA5 (por evento).** Cuando se desactiva la bodega central, Abasto debe advertir antes "Sin bodega central, la lógica de red se apaga desde el próximo cálculo." y pedir confirmación.
  6. **CA6 (por evento).** Cuando un Administrador reactiva una sucursal y la verificación de límite pasa (RF-PLAT-063.CA1), Abasto debe fijar `activa` = verdadero y registrar `sucursal.reactivada`.
  7. **CA7 (por evento).** Cuando un Administrador elimina una sucursal que no tiene ninguna carga, foto de stock, venta, comprometido, OC, recepción ni traslado, Abasto debe marcar `eliminado_en` y registrar `sucursal.eliminada`.
  8. **CA8 (no deseado).** Si la sucursal tiene alguno de esos datos, entonces Abasto debe rechazar la eliminación con "Esta sucursal tiene datos: puedes desactivarla." (`SUCURSAL_CON_DATOS`).
- **Fuentes:** [ESP Planes]; [PIF §3 punto 12] ("archivar en vez de borrar"); [PIF §2.13.1] y [A:routers/usuarios.py:222-232] (no dejar a un usuario de sucursal sin sucursal).
- **Relacionados:** `sucursal.activa`, `sucursal.eliminado_en`; RF-PLAT-042; máquinas de estado de OC y traslado (00 §6.1, §6.2).

### 3.4 Usuarios, invitaciones y membresías

#### RF-PLAT-030 · Invitar usuarios

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador suma personas a su empresa invitándolas por correo con un rol y, si es Encargado, con sus sucursales. Nadie escribe contraseñas por otro: la persona crea su cuenta al aceptar. Una invitación pendiente ocupa un cupo del límite de usuarios.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador envía una invitación con correo válido, rol (`administrador`, `comprador`, `encargado_sucursal`) y, si el rol es `encargado_sucursal`, al menos una sucursal activa, si el rol es `administrador`, vuelve a escribir su contraseña (o vuelve a entrar con Google si su cuenta no tiene contraseña) dentro de `reautenticacion_vigencia_minutos` (10) minutos (C3, D15; el segundo factor de RF-PLAT-051.CA4 vuelve en B10), y la verificación de límite pasa (RF-PLAT-063.CA1), Abasto debe crear la `invitacion` en `pendiente` con `vence_en` = ahora + `invitacion_vigencia_dias_corridos` (7) días corridos e `invitada_por`, y registrar `invitacion.creada`.
  2. **CA2 (por evento).** Cuando se crea la invitación, Abasto debe enviar al correo invitado "<nombre> te invitó a <empresa> en Abasto como <rol>" con un enlace de un solo uso a la página de la invitación (RF-PLAT-031.CA1) y la fecha de vencimiento.
  3. **CA3 (no deseado).** Si el correo ya tiene una membresía activa en la empresa, entonces Abasto debe rechazar con "<correo> ya es parte de <empresa>." (`YA_ES_MIEMBRO`); si la tiene desactivada, debe ofrecer "Reactivar" (RF-PLAT-034.CA4) en vez de invitar.
  4. **CA4 (no deseado).** Si ya hay una invitación pendiente para ese correo en la empresa, entonces Abasto debe rechazar con "Ya hay una invitación pendiente para <correo>. Puedes reenviarla." (`INVITACION_PENDIENTE_EXISTE`).
  5. **CA5 (no deseado).** Si el rol es `encargado_sucursal` y no se eligió ninguna sucursal activa, entonces Abasto debe rechazar con "Elige al menos una sucursal para este Encargado." (`ENCARGADO_SIN_SUCURSAL`).
  6. **CA6 (no deseado).** Si el correo de invitación no se puede enviar, entonces Abasto debe mantener la invitación `pendiente`, marcarla en la lista con "No pudimos enviar el correo" y ofrecer "Reenviar".
  7. **CA7 (ubicuo).** Abasto debe permitir invitar solo al Administrador; para los demás roles, y para el super-admin salvo RF-ADM-004, la API debe responder `SIN_PERMISO`.
- **Fuentes:** [ESP Roles] ("Administrador ... invita usuarios"); [PIF §2.13.1] y [PIF §4 punto 3] (invitación por correo en vez de clave inicial escrita por el admin); 00 §6.8 (invitación).
- **Relacionados:** `invitacion`; claves `invitacion_vigencia_dias_corridos`, `limite_usuarios`; campos `invitada_por`, `correo_enviado_en`, `correo_error` (nuevos).

#### RF-PLAT-031 · Aceptar una invitación

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la persona invitada abre el enlace, entra o crea su cuenta con el mismo correo invitado y queda como miembro de la empresa con el rol y las sucursales de la invitación. Si el rol es Administrador, configura su 2FA antes de ver la empresa.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando alguien abre el enlace de una invitación `pendiente` y vigente, Abasto debe mostrar la empresa, el rol, quién invitó y la fecha de vencimiento, con los botones "Crear cuenta", "Entrar" y "Continuar con Google".
  2. **CA2 (no deseado).** Si el correo de la cuenta con que entra la persona, o el que entrega Google, no es el correo invitado, entonces Abasto debe rechazar con "Esta invitación no es para esta cuenta. Entra con el correo al que te llegó." (`CORREO_NO_COINCIDE`), no aceptar y no mostrar la empresa, quién invitó ni el correo invitado; la pantalla debe ofrecer seguir con su cuenta o salir. Si entró teniendo abierta en ese navegador una invitación para otro correo, Abasto debe olvidarla, llevarlo a su pantalla y avisarle una sola vez "La invitación que abriste es para otro correo. Seguiste con tu cuenta.".
  3. **CA3 (por evento).** Cuando la persona acepta con el correo correcto, Abasto debe crear en una transacción la `membresia` `activa` con el rol y sus filas de `membresia_sucursal`, pasar la invitación a `aceptada` con `aceptada_en`, registrar `invitacion.aceptada`, emitir `invitacion.aceptada` y fijar esa empresa como activa.
  4. **CA4 (por evento).** Cuando el rol aceptado es `administrador` y el usuario no tiene 2FA, Abasto debe llevarlo a configurarla antes de mostrar la empresa (RF-PLAT-050.CA1).
  5. **CA5 (no deseado).** Si la invitación está `vencida`, `revocada` o `aceptada`, entonces Abasto debe mostrar "Esta invitación ya no sirve. Pídele a un Administrador de la empresa que te invite de nuevo." (`INVITACION_NO_VIGENTE`).
  6. **CA6 (no deseado).** Si la empresa está `suspendida` o `por_eliminar`, o si las membresías activas ya alcanzan `limite_usuarios` (porque el límite bajó después de invitar), entonces Abasto debe rechazar la aceptación con "Por ahora no puedes unirte a <empresa>. Habla con quien te invitó." y dejar la invitación `pendiente`.
  7. **CA7 (no deseado).** Si la invitación es de Encargado y ninguna de sus sucursales sigue activa, entonces Abasto debe rechazar con "Las sucursales de tu invitación ya no están activas. Pide una invitación nueva." y aceptar solo con las sucursales que sigan activas cuando quede al menos una.
  8. **CA8 (por evento).** Cuando una persona crea su cuenta desde el enlace de invitación, Abasto debe dar su correo por verificado al aceptar (el enlace llegó a ese correo) y no debe crearle una empresa propia.
- **Fuentes:** [ESP Roles]; [ESP Recorrido] punto 1; 00 §6.8.
- **Relacionados:** `invitacion`, `membresia`, `membresia_sucursal`; evento `invitacion.aceptada` (nuevo).

#### RF-PLAT-032 · Reenviar, revocar y vencer invitaciones

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador ve las invitaciones pendientes y puede reenviarlas o revocarlas. Las que nadie acepta vencen solas y liberan su cupo del límite de usuarios.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en "Usuarios" las invitaciones pendientes con correo, rol, sucursales, quién invitó, fecha de vencimiento y si el correo se pudo enviar, cada una con "Reenviar" y "Revocar".
  2. **CA2 (por evento).** Cuando un Administrador reenvía una invitación, Abasto debe invalidar el enlace anterior, enviar uno nuevo, fijar `vence_en` = ahora + `invitacion_vigencia_dias_corridos` y registrar `invitacion.reenviada`.
  3. **CA3 (por evento).** Cuando un Administrador revoca una invitación, Abasto debe pasarla a `revocada`, invalidar su enlace, dejar de contarla en `limite_usuarios` y registrar `invitacion.revocada`.
  4. **CA4 (por evento).** Cuando llega `vence_en` de una invitación pendiente, Abasto debe tratarla como `vencida` desde ese instante, aunque la tarea diaria del trabajador todavía no haya cambiado su estado, y dejar de contarla en `limite_usuarios`.
  5. **CA5 (ubicuo).** Abasto debe permitir reenviar y revocar solo al Administrador, y al super-admin solo para la invitación del primer Administrador de un alta asistida (RF-ADM-004.CA5).
- **Fuentes:** 00 §6.8 (vence, la revoca un Administrador, una pendiente cuenta para el límite).
- **Relacionados:** `invitacion.estado`, `invitacion.vence_en`; campo `revocada_por` (nuevo).

#### RF-PLAT-033 · Lista de usuarios, cambio de rol y sucursales

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador ve quién tiene acceso y con qué rol, y cambia roles y sucursales. Un Administrador no puede quitarse su propio rol (otro debe hacerlo) y la empresa nunca queda sin un Administrador activo, igual que en el prototipo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en "Usuarios" una fila por membresía con nombre, correo, rol, sucursales (si es Encargado), estado, si tiene 2FA (desde B10, C3) y último acceso.
  2. **CA2 (por evento).** Cuando un Administrador cambia el rol o las sucursales de otra membresía y, si el rol cambia hacia o desde `administrador`, vuelve a escribir su contraseña (o vuelve a entrar con Google si su cuenta no tiene contraseña) dentro de `reautenticacion_vigencia_minutos` (10) minutos (C3, D15; el segundo factor de RF-PLAT-051.CA4 vuelve en B10), Abasto debe guardar el cambio, registrar `membresia.rol_cambiado` o `membresia.sucursales_cambiadas` con antes y después, y aplicar los permisos nuevos desde la siguiente petición de ese usuario.
  3. **CA3 (no deseado).** Si un Administrador intenta cambiar su propio rol, entonces Abasto debe rechazar con "No puedes cambiar tu propio rol. Pídeselo a otro Administrador." (`ACCION_SOBRE_SI_MISMO`).
  4. **CA4 (no deseado).** Si el cambio deja a la empresa sin ninguna membresía activa con rol `administrador`, entonces Abasto debe rechazarlo con "Tu empresa necesita al menos un Administrador activo." (`ULTIMO_ADMINISTRADOR`).
  5. **CA5 (no deseado).** Si una membresía queda como Encargado sin ninguna sucursal activa, entonces Abasto debe rechazar con "Elige al menos una sucursal para este Encargado." (`ENCARGADO_SIN_SUCURSAL`).
  6. **CA6 (por evento).** Cuando una membresía pasa a `administrador` y su usuario no tiene 2FA, Abasto debe aplicarle RF-PLAT-050.CA1 desde su siguiente petición.
  7. **CA7 (ubicuo).** Abasto debe permitir ver esta lista al Administrador y al super-admin con acceso de soporte, y cambiar roles o sucursales solo al Administrador.
- **Fuentes:** [ESP Roles]; 00 §6.8 ("nunca puede quedar una empresa sin un Administrador activo"); [PIF §1.2] y [A:routers/usuarios.py:16-19,156-170] (un admin no se quita el admin ni se desactiva a sí mismo); [A:routers/usuarios.py:222-232].
- **Relacionados:** `membresia`, `membresia_sucursal`; RNF-PLAT-002.

#### RF-PLAT-034 · Desactivar y reactivar membresías

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuando alguien deja la empresa, el Administrador desactiva su membresía: pierde el acceso desde su siguiente petición, pero todo lo que hizo queda con su nombre. Las membresías nunca se borran.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador desactiva otra membresía, Abasto debe pasarla a `desactivada`, rechazar desde la siguiente petición todo acceso de ese usuario a la empresa (RF-PLAT-004.CA6), dejar de contarla en `limite_usuarios` y registrar `membresia.desactivada`.
  2. **CA2 (no deseado).** Si un Administrador intenta desactivarse a sí mismo, entonces Abasto debe rechazar con "No puedes desactivarte a ti mismo. Pídeselo a otro Administrador." (`ACCION_SOBRE_SI_MISMO`).
  3. **CA3 (no deseado).** Si la desactivación deja a la empresa sin un Administrador activo, entonces Abasto debe rechazarla (`ULTIMO_ADMINISTRADOR`).
  4. **CA4 (por evento).** Cuando un Administrador reactiva una membresía, si su rol es `administrador` vuelve a escribir su contraseña (o vuelve a entrar con Google si su cuenta no tiene contraseña) dentro de `reautenticacion_vigencia_minutos` (10) minutos (C3, D15; el segundo factor de RF-PLAT-051.CA4 vuelve en B10), y la verificación de límite pasa (RF-PLAT-063.CA1), Abasto debe pasarla a `activa`, registrar `membresia.reactivada` y, si el rol es `administrador` y el usuario no tiene 2FA, aplicar RF-PLAT-050.CA1 (desde B10, C3).
  5. **CA5 (ubicuo).** Abasto no debe ofrecer ninguna acción para borrar una membresía, y debe seguir mostrando el nombre del usuario desactivado en los registros que creó.
  6. **CA6 (por estado).** Mientras una membresía esté desactivada, Abasto no debe entregarle avisos de esa empresa.
- **Fuentes:** 00 §6.8 (membresía `activa ↔ desactivada`); [PIF §2.13.1] y [A:routers/usuarios.py:14-16] ("No borra usuarios: los desactiva").
- **Relacionados:** `membresia.estado`; RF-PLAT-113.

### 3.5 Roles y permisos

Esta sección desarrolla la matriz de 00 §9. Para las acciones de los capítulos 02 a 05 rige la matriz de 00 §9, completada con las reglas generales de RF-PLAT-040 a RF-PLAT-042. Para las acciones de este capítulo rige la tabla siguiente.

"SA" = super-admin. "Soporte L" = SA con acceso de soporte `autorizado` de alcance `lectura`; "Soporte LE" = de alcance `lectura_escritura`. "—" = no aplica.

| Acción | SA sin acceso | Soporte L | Soporte LE | Administrador | Comprador | Encargado |
|---|---|---|---|---|---|---|
| Ver datos de la empresa | Resumen de la ficha (RF-ADM-003) | Ver | Ver | Ver | Ver | No |
| Editar datos de la empresa | No | No | Sí | Sí | No | No |
| Ver sucursales | Resumen de la ficha | Ver | Ver | Ver | Ver | Solo las suyas |
| Crear, editar, desactivar, reactivar o eliminar sucursales; asignar bodega central | No | No | Sí | Sí | No | No |
| Ver usuarios e invitaciones | Solo los Administradores (nombre, correo, 2FA, último acceso) | Ver | Ver | Ver | No | No |
| Invitar, reenviar, revocar; cambiar rol o sucursales; desactivar o reactivar membresías | Solo la invitación del primer Administrador de un alta asistida | No | No | Sí, con reautenticación si da o quita el rol Administrador (D15; código 2FA desde B10, C3) | No | No |
| Confirmar o rechazar el cambio de correo asistido de otro Administrador de la empresa | No | No | No | Sí (RF-ADM-044.CA2) | No | No |
| Ver "Plan y uso" | En el panel | Ver | Ver | Ver | No | No |
| Pedir o retirar la solicitud de plan Pago | Registrarla y moverla (RF-ADM-011) | No | No | Sí | No | No |
| Activar Pago, cambiar condiciones, bajar a Gratis | Sí | — | — | No | No | No |
| Suspender o reactivar la empresa | Sí | — | — | No | No | No |
| Pedir el borrado de la empresa | Solo a pedido escrito (RF-ADM-021) | No | No | Sí, con 2FA | No | No |
| Cancelar el borrado | Sí | — | — | Sí | No | No |
| Autorizar, rechazar o revocar un acceso de soporte | Pedirlo y terminarlo antes | — | — | Sí, con 2FA para autorizar | No | No |
| Ver la auditoría de la empresa | Solo acciones de plataforma (RF-ADM-050) | Ver | Ver | Ver | No | No |
| Bandeja, preferencias y perfil propios | Los suyos | — | — | Sí | Sí | Sí |
| Panel, planes, configuración de plataforma, alertas, alta asistida, restablecer 2FA, cambio de correo asistido | Sí | — | — | No | No | No |
| Usar Abastín y confirmar propuestas | No | No | No | Según 00 §9 | Según 00 §9 | Según 00 §9 |

#### RF-PLAT-040 · Verificación de permisos en el servidor

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada permiso se decide en el servidor, en cada petición, con el rol, las sucursales y el acceso de soporte que fija la sesión (C7). Esconder un botón no basta: la ruta sigue existiendo, como ya advertía el prototipo. Los mensajes de permiso van en palabras del usuario.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La API debe decidir cada operación con el rol, las `sucursal_ids` y el `acceso_soporte_id` del contexto C7, según la tabla de §3.5 y la matriz de 00 §9.
  2. **CA2 (no deseado).** Si una operación no está permitida, entonces la API debe responder `SIN_PERMISO` (403) sin datos, y la web debe mostrar "No tienes permiso para <acción>. Pídeselo a un Administrador de tu empresa." sin mostrar la ruta ni el código HTTP.
  3. **CA3 (por evento).** Cuando cambian el rol, las sucursales o el estado de una membresía, la API debe aplicar los permisos nuevos desde la siguiente petición de ese usuario, sin esperar a que cierre sesión.
  4. **CA4 (ubicuo).** Para una acción que no esté en §3.5 ni en 00 §9, la API debe permitirla por defecto solo al Administrador y al SA con Soporte LE, y nunca al SA si es una aprobación, una gestión de usuarios, una autorización de soporte o un borrado.
  5. **CA5 (ubicuo).** La API debe aplicar a la confirmación de una propuesta (C4) el mismo permiso que tendría la persona al hacer ese cambio por sí misma (00 §6.8).
- **Fuentes:** [ESP Roles]; [PIF §1.1] y [A:services/auth.py:177-181] ("esconder el menú no alcanza, la URL sigue existiendo. Este es el gate de verdad"); [A:apps/web/app/configuracion/page.tsx:107-112] (403 traducido a palabras del usuario).
- **Relacionados:** C7; RNF-PLAT-003.

#### RF-PLAT-041 · Menú y pantalla de inicio por rol

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada rol ve su propio menú, solo con lo que puede usar, y no el menú completo con cosas escondidas. Cada rol llega a la pantalla que más usa.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar a cada rol solo las secciones donde tiene al menos una acción permitida: el Administrador ve todas; el Comprador no ve "Usuarios", "Plan y uso", "Seguridad" ni "Auditoría"; el Encargado ve solo "Cargas", "Sugerencias", "Órdenes de compra", "Traslados" (plan Pago), "Indicadores", "Abastin", "Avisos" y "Perfil", filtradas a sus sucursales.
  2. **CA2 (por evento).** Cuando un usuario entra a una empresa, Abasto debe llevar al Administrador a "Configuración inicial" solo mientras el `onboarding` de la empresa esté `no_iniciado` o `en_curso`: a la conversación de onboarding donde `onboarding_conversacional` esté habilitada y, si no, al formulario común (05 RF-ABA-003.CA4, RF-ABA-013). En los demás casos, y siempre en el caso del Comprador, Abasto debe llevarlo a "Sugerencias" [04] o, mientras la empresa no tenga ninguna corrida exitosa, al asistente de carga inicial (02 RF-DAT-080). Al Encargado debe llevarlo a "Cargas" [02] y al super-admin al panel.
  3. **CA3 (no deseado).** Si un usuario abre la dirección de una sección que su rol no ve, entonces Abasto debe mostrar el mensaje de RF-PLAT-040.CA2.
- **Fuentes:** [PIF §1.2 MEJORA] (menú distinto por rol); [A:apps/web/components/sidebar.tsx:59-61] ("No es el menu completo con cosas escondidas: es OTRO menu"); [ESP Roles]; [ESP Recorrido] punto 2 ("para clientes de pago el alta es la llamada, no el onboarding por chat").
- **Relacionados:** 00 §9; 05 RF-ABA-003, RF-ABA-012 (estados del `onboarding`); función `onboarding_conversacional` (RF-PLAT-060.CA1); 04 RF-SUG-001.CA6.

#### RF-PLAT-042 · Alcance por sucursal del Encargado

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Encargado de sucursal ve y carga datos solo de las sucursales que tiene asignadas. Los maestros sin sucursal (productos, proveedores) los ve solo para leer lo que necesita en sus pantallas.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras el usuario sea Encargado, la API debe filtrar toda lectura y escritura de datos con sucursal (fotos de stock, ventas, comprometido, cargas, sugerencias, OC por sucursal de destino, recepciones, traslados por origen o destino, indicadores) a sus sucursales activas de `membresia_sucursal`.
  2. **CA2 (por estado).** Mientras el usuario sea Encargado, la API debe permitirle leer los maestros sin sucursal (productos, proveedores) y no debe permitirle cambiarlos.
  3. **CA3 (no deseado).** Si un Encargado pide un dato de una sucursal que no es suya, entonces la API debe responder `NO_ENCONTRADO` (404), sin revelar que el dato existe.
  4. **CA4 (no deseado).** Si un Encargado sube un archivo con filas de una sucursal que no es suya, entonces Abasto debe tratarlas como error por fila según el catálogo de 02 [02, catálogo de errores de carga].
  5. **CA5 (ubicuo).** Abasto debe mostrar a un Encargado con varias sucursales un filtro de sucursal con solo las suyas.
- **Fuentes:** [ESP Roles] ("Encargado de sucursal (ve y carga datos solo de sus sucursales)"); 00 §9.
- **Relacionados:** `membresia_sucursal`; C7 (`sucursal_ids`).

### 3.6 Segunda clave (2FA) y recuperación asistida de la cuenta

#### RF-PLAT-050 · 2FA obligatoria para Administradores y super-admin

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** todo Administrador de al menos una empresa y el super-admin deben tener 2FA con una app de códigos (TOTP) [PROPUESTA]. Mientras no la configuren, no pueden hacer nada más. Comprador y Encargado pueden activarla si quieren.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras un usuario sea Administrador activo de al menos una empresa, o super-admin, y no tenga 2FA, Abasto debe mostrarle solo la pantalla "Protege tu cuenta" después de entrar, y la API debe rechazar toda otra operación con `SEGUNDO_FACTOR_REQUERIDO` (07 RF-API-003), salvo configurar la 2FA, aceptar términos y cerrar sesión.
  2. **CA2 (por evento).** Cuando el usuario empieza la configuración, Abasto debe mostrar un código QR y la clave en texto para su app de códigos, y pedir un código de 6 dígitos para confirmar.
  3. **CA3 (por evento).** Cuando el código es correcto, Abasto debe fijar `usuario.tiene_2fa` = verdadero, mostrar una sola vez `codigos_respaldo_2fa_cantidad` (10) códigos de respaldo de un solo uso con opción de copiarlos o descargarlos, enviar el correo de seguridad "Activaste la segunda clave en Abasto" y registrar `usuario.2fa_activada`.
  4. **CA4 (no deseado).** Si el código no coincide, entonces Abasto debe mostrar "El código no coincide. Revisa que la hora de tu teléfono esté bien y prueba con el código nuevo." (`CODIGO_2FA_INVALIDO`) y no activar la 2FA.
  5. **CA5 (por estado).** Mientras un usuario sea Administrador activo o super-admin, Abasto no debe ofrecerle desactivar su 2FA y la API debe rechazarlo con `SIN_PERMISO`.
  6. **CA6 (opcional).** Donde el usuario solo tenga membresías de Comprador o Encargado, Abasto debe permitirle activar la 2FA desde su perfil y desactivarla dando un código vigente, con el correo de seguridad correspondiente.
- **Fuentes:** [ESP Roles] ("Segunda clave (2FA) obligatoria" para el super-admin; "2FA obligatoria para administradores"); [ESP Arquitectura] (Better Auth con 2FA); [PIF §4 punto 3] (MFA para el dueño).
- **Relacionados:** `usuario.tiene_2fa`; clave `codigos_respaldo_2fa_cantidad` (nueva); RF-PLAT-031.CA4, RF-PLAT-033.CA6, RF-PLAT-034.CA4.

#### RF-PLAT-051 · Segundo factor al entrar y en acciones sensibles

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** quien tiene 2FA da un código al iniciar cada sesión, con contraseña o con Google. Las acciones más delicadas de un Administrador (autorizar o dar un acceso de soporte, pedir el borrado de la empresa y dar o quitar el rol Administrador) piden además un código en el mismo diálogo, como exige la reautenticación de 06. El límite de intentos es de 06.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un usuario con 2FA inicia sesión con contraseña o con Google, Abasto debe pedir un código de su app o un código de respaldo antes de abrir la sesión completa [PROPUESTA para Google; la técnica es de 06].
  2. **CA2 (no deseado).** Si el código no es válido, entonces Abasto debe mostrar "El código no es correcto." (`CODIGO_2FA_INVALIDO`) y no abrir la sesión.
  3. **CA3 (por evento).** Cuando el usuario entra con un código de respaldo, Abasto debe invalidar ese código y mostrar "Te quedan <n> códigos de respaldo. Puedes generar nuevos en tu perfil." (RF-PLAT-006.CA5).
  4. **CA4 (por evento).** Cuando un Administrador autoriza o da un acceso de soporte (RF-PLAT-090.CA2 y CA3), pide el borrado de la empresa (RF-PLAT-081.CA2), invita a una persona como Administrador (RF-PLAT-030.CA1), cambia el rol de una membresía hacia o desde Administrador (RF-PLAT-033.CA2) o reactiva una membresía de Administrador (RF-PLAT-034.CA4), Abasto debe pedir un código 2FA vigente en el mismo diálogo y rechazar la acción sin él, como exige 06 RF-SEG-012.CA1.
  5. **CA5 (ubicuo).** Abasto no debe mostrar, registrar en la auditoría ni enviar por correo el secreto de la 2FA ni los códigos de respaldo después de mostrarlos por primera vez.
- **Fuentes:** [ESP Roles]; [ESP Arquitectura]; 00 §6.7 (borrado "con 2FA"); 06 RF-SEG-012.CA1 (reautenticación para dar o quitar el rol Administrador).
- **Relacionados:** RF-PLAT-002.CA5; RF-PLAT-030.CA1, RF-PLAT-033.CA2, RF-PLAT-034.CA4; 00 §11 punto 15.

#### RF-ADM-043 · Restablecer la 2FA de un usuario

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si alguien perdió su teléfono y sus códigos de respaldo, el fundador le restablece la 2FA después de verificar su identidad fuera de Abasto (por ejemplo, con una videollamada). Para ubicarlo, busca por correo exacto. Ningún otro rol puede hacerlo. Como un restablecimiento mal hecho (o pedido por alguien que engañó al fundador) entrega la cuenta, los Administradores de cada empresa del usuario se enteran y no se puede combinar con un cambio de correo reciente.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el super-admin busca un usuario por su correo exacto, el panel de plataforma debe resolverlo con la función de puerta `app.buscar_usuario_por_correo` (07 §3.3.4), nunca con SQL directo, y mostrar nombre, correo, si tiene 2FA, último acceso y cada empresa con su rol, sin ningún otro dato.
  2. **CA2 (por evento).** Cuando el super-admin, reautenticado (06 RF-SEG-012), restablece la 2FA de un usuario con un motivo obligatorio (cómo verificó la identidad), Abasto debe borrar el secreto y los códigos de respaldo, fijar `tiene_2fa` = falso y `segundo_factor_restablecido_en` = ahora, cerrar todas las sesiones del usuario, enviarle el correo de seguridad "Restablecimos tu segunda clave en Abasto" y registrar `usuario.2fa_restablecida` con el motivo en la auditoría de plataforma.
  3. **CA3 (por evento).** Cuando ese usuario vuelve a entrar y es Administrador, Abasto debe aplicarle RF-PLAT-050.CA1.
  4. **CA4 (no deseado).** Si el usuario es el propio super-admin, entonces Abasto debe rechazar el restablecimiento desde el panel: la 2FA del super-admin solo se restablece con el comando de servidor de RF-ADM-001.CA1.
  5. **CA5 (por evento).** Cuando se restablece la 2FA de un usuario, Abasto debe emitir `usuario.2fa_restablecida` hacia todos los Administradores activos de cada empresa del usuario, con el texto "El equipo de Abasto restableció la segunda clave de <nombre>. Si nadie de tu empresa lo pidió, escríbenos a <correo_contacto_plataforma>." (bandeja y correo, obligatorio en §7.2), y registrar `usuario.2fa_restablecida`, sin el motivo, también en la auditoría de cada una de esas empresas.
  6. **CA6 (no deseado).** Si al usuario se le cambió el correo en los últimos `recuperacion_reciente_dias_corridos` (30) días corridos (`usuario.correo_cambiado_en`), entonces el panel de plataforma debe rechazar el restablecimiento con `OPERACION_DE_RECUPERACION_RECIENTE` y el texto "A esta cuenta se le cambió el correo el dd-mm-aaaa. Espera hasta el dd-mm-aaaa para restablecer su segunda clave." [PROPUESTA].
- **Fuentes:** [ESP Roles] (el super-admin da soporte); [ESP Arquitectura] (Better Auth admin y 2FA); 06 RF-SEG-011.CA7 y RF-SEG-012.CA1 (restablecer la 2FA de otra persona exige reautenticación).
- **Relacionados:** RF-PLAT-050; RF-PLAT-002.CA2; RF-ADM-044; clave `recuperacion_reciente_dias_corridos` (nueva, §5.3); campo `usuario.segundo_factor_restablecido_en` (nuevo); evento `usuario.2fa_restablecida` (nuevo).

#### RF-ADM-044 · Cambio de correo asistido

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** en la etapa 1 un usuario no cambia su correo por sí mismo: se lo pide al fundador (RF-PLAT-006.CA6). Como el correo es la llave de la cuenta (recuperación de contraseña, vínculo con Google), el cambio no se aplica de inmediato: lo confirma la dirección nueva, la anterior puede frenarlo, pasa un plazo de espera y, si el usuario es Administrador, lo confirma otro Administrador de su empresa. Así, ni el fundador ni alguien que lo engañe por teléfono pueden quedarse con la cuenta de un Administrador [PROPUESTA].
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el super-admin, reautenticado (06 RF-SEG-012), pide cambiar el correo de un usuario con la dirección nueva y un motivo obligatorio (cómo verificó la identidad), Abasto debe crear el `cambio_correo` en `pendiente`, enviar a la dirección nueva un enlace de confirmación de un solo uso que vence a las `verificacion_correo_vigencia_horas` (24) horas, enviar a la dirección anterior el aviso "Pidieron cambiar el correo de tu cuenta de Abasto a <correo nuevo enmascarado>. Si no fuiste tú, presiona No fui yo." con el botón "No fui yo", y registrar `usuario.cambio_correo_pedido`.
  2. **CA2 (opcional).** Donde el usuario sea Administrador activo de alguna empresa, Abasto debe emitir `usuario.cambio_correo_pedido` hacia los demás Administradores activos de cada una de esas empresas, con los botones "Confirmar" y "Rechazar", y exigir la confirmación de al menos uno de cada empresa; si el usuario es el único Administrador activo de una empresa, en esa empresa rigen solo la espera y el aviso de CA1.
  3. **CA3 (por evento).** Cuando la dirección nueva confirmó, pasaron `correo_cambio_espera_horas` (72) horas desde el pedido sin que nadie presionara "No fui yo" ni "Rechazar", y se cumplió CA2 si corresponde, el trabajador debe aplicar el cambio: guardar el correo nuevo en minúsculas y sin espacios, fijar `usuario.correo_cambiado_en` = ahora, cerrar todas las sesiones del usuario, desvincular su cuenta de Google (si no tiene contraseña, la crea con RF-PLAT-005.CA5) y pasar el `cambio_correo` a `aplicado`.
  4. **CA4 (por evento).** Cuando el cambio se aplica, Abasto debe registrar `usuario.correo_cambiado` con los ids y sin los correos en la auditoría de plataforma y en la de cada empresa del usuario, enviar a ambas direcciones el correo de seguridad "Cambiamos el correo de tu cuenta de Abasto" y emitir `usuario.correo_cambiado` hacia los Administradores activos de cada empresa del usuario.
  5. **CA5 (no deseado).** Si alguien presiona "No fui yo" o un Administrador presiona "Rechazar" antes de aplicarse el cambio, si el enlace de la dirección nueva vence sin confirmarse o si el super-admin lo cancela, entonces Abasto debe pasar el `cambio_correo` a `cancelado` sin cambiar nada del usuario, registrar `usuario.cambio_correo_cancelado` con la causa y avisar al super-admin.
  6. **CA6 (no deseado).** Si la dirección nueva ya es el correo de otro usuario, o si al usuario se le restableció la 2FA en los últimos `recuperacion_reciente_dias_corridos` (30) días corridos (`usuario.segundo_factor_restablecido_en`), entonces el panel de plataforma debe rechazar el pedido con `CONFLICTO_UNICIDAD` o `OPERACION_DE_RECUPERACION_RECIENTE`, según el caso.
  7. **CA7 (no deseado).** Si el usuario ya tiene un `cambio_correo` `pendiente` o es el propio super-admin, entonces el panel de plataforma debe rechazar el pedido con `TRANSICION_NO_PERMITIDA`; el correo del super-admin solo se cambia con el comando de servidor de RF-ADM-001.CA1.
  8. **CA8 (ubicuo).** Abasto no debe ofrecer otra forma de cambiar el correo de un usuario: la API debe hacerlo solo con las rutas de este requisito, implementadas con funciones de puerta de 07 §3.3.4 y nunca con SQL directo.
- **Fuentes:** [ESP Roles] (el super-admin da soporte; 2FA obligatoria para Administradores); [ESP Arquitectura] (Better Auth; auditoría de los accesos); 06 RF-SEG-012 (reautenticación del super-admin para acciones sensibles).
- **Relacionados:** RF-PLAT-002.CA2, RF-PLAT-006.CA6, RF-ADM-043.CA6; entidad nueva `cambio_correo` (§5.2); claves `correo_cambio_espera_horas` y `recuperacion_reciente_dias_corridos` (nuevas, §5.3); eventos `usuario.cambio_correo_pedido` y `usuario.correo_cambiado` (nuevos).

#### RF-ADM-045 · Bloqueo de una persona por el fundador

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** ante un abuso o una cuenta comprometida, el fundador puede bloquear a una persona: deja de poder entrar en todas sus empresas hasta que la desbloquea. También puede cerrar todas sus sesiones sin bloquearla. Lo hace por la API, con funciones de puerta y auditoría, nunca con las rutas de administración de Better Auth (06 RF-SEG-033).
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el super-admin, reautenticado (06 RF-SEG-012), bloquea a un usuario con un motivo con `POST /api/v1/plataforma/usuarios/{id}/bloquear`, el panel de plataforma debe impedirle iniciar sesión, cerrar todas sus sesiones con `app.bloquear_usuario` y registrar `usuario.bloqueado` con el motivo.
  2. **CA2 (por evento).** Cuando el super-admin lo desbloquea con `POST /api/v1/plataforma/usuarios/{id}/desbloquear`, el panel de plataforma debe permitirle entrar de nuevo y registrar `usuario.desbloqueado`.
  3. **CA3 (por evento).** Cuando el super-admin pide `POST /api/v1/plataforma/usuarios/{id}/revocar_sesiones`, el panel de plataforma debe cerrar todas las sesiones del usuario con `app.revocar_sesiones_usuario` sin bloquearlo y registrar `usuario.sesiones_revocadas`.
  4. **CA4 (no deseado).** Si el usuario es el propio super-admin, entonces el panel de plataforma debe rechazar la acción con `ACCION_SOBRE_SI_MISMO`.
  5. **CA5 (ubicuo).** Una persona bloqueada que intenta entrar debe ver "Tu cuenta está bloqueada. Escríbenos a <correo_contacto_plataforma>.".
- **Fuentes:** [ESP Roles] (el super-admin suspende cuentas y da soporte con registro); 06 RF-SEG-033.CA4 y CA5.
- **Relacionados:** RF-ADM-043, RF-ADM-044; acciones `usuario.bloqueado`, `usuario.desbloqueado`, `usuario.sesiones_revocadas` (§7.1).

### 3.7 Planes, límites y uso

#### RF-PLAT-060 · Catálogo de planes configurable

> **Cambio, decisión del fundador del 17-11-2026 (00 §7.2).** El plan Gratis deja de ofrecerse: los planes son `prueba` (30 días con todo; término en `plan_asignado.vence_en`, días en `configuracion_plataforma.prueba_dias`), `una_sucursal` ("1 sucursal") y `pago` ("Multisucursal"), ambos de pago con precio a conversar. Con la prueba vencida la empresa queda en solo lectura (la API rechaza los cambios con 403 `PRUEBA_VENCIDA`, del catálogo de 07 RF-API-003) hasta que un Administrador elija plan, lo que crea la `solicitud_plan_pago` con `plan_codigo` (RF-PLAT-070). El panel del fundador muestra el estado y el término de la prueba por empresa y permite extenderla (`POST /api/v1/plataforma/empresas/{id}/prueba/extender`, RF-ADM-012). Lo que este requisito y RF-PLAT-070 dicen de Gratis y Pago se lee con este cambio.

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** existen dos planes, Gratis y Pago, cada uno con sus límites, sus funciones habilitadas y su precio de lista, guardados como datos versionados. El fundador los cambia desde el panel (RF-ADM-005), sin tocar código. Desde el 17-11-2026 los planes que se ofrecen son tres: `prueba` (30 días), `una_sucursal` ("1 sucursal") y `pago` ("Multisucursal"); `gratis` queda solo para las empresas anteriores, que el fundador pasa a la prueba con `abasto-admin pasar-gratis-a-prueba`.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe tener exactamente dos planes, con `codigo` `gratis` y `pago`, y cada versión de un plan debe guardar `limite_sucursales`, `limite_usuarios`, `limite_productos`, `ia_tope_mensual_usd`, las funciones `red_multisucursal`, `abastin_permanente`, `onboarding_conversacional`, `conectores`, `canales_mensajeria` y `cobro_en_linea`, `precio_mensual_clp` y `vigente_desde`.
  2. **CA2 (ubicuo).** Abasto debe tomar como versión vigente de un plan la de mayor `vigente_desde` menor o igual al instante de la consulta.
  3. **CA3 (por evento).** Cuando se instala Abasto por primera vez en un ambiente, Abasto debe crear con los datos iniciales de la instalación los dos planes con los límites por defecto de 00 §7.2; Gratis con `onboarding_conversacional` encendida, las demás funciones apagadas y precio 0; y Pago con `red_multisucursal` y `abastin_permanente` encendidas, `onboarding_conversacional` apagada (el alta de Pago es la llamada, 05 RF-ABA-003), `conectores`, `canales_mensajeria` y `cobro_en_linea` apagadas (el fundador las enciende al llegar sus etapas) y precio vacío.
  4. **CA4 (opcional).** Donde el `precio_mensual_clp` del plan Pago esté vacío, Abasto debe mostrar en la comparación de planes "Precio según el tamaño de tu operación: lo conversamos en la llamada.".
  5. **CA5 (ubicuo).** Abasto debe mostrar el precio del plan Gratis como "$0".
- **Fuentes:** [ESP Planes] ("Limites y precios guardados como configuracion, sin tocar codigo"); [ESP Recorrido] punto 2 (para clientes de pago el alta es la llamada, no el onboarding por chat); 00 §7.1 y §7.2 (valores por defecto [PROPUESTA]); [EXP §10.7] (cobrar por sucursales y SKU, no por valor del inventario).
- **Relacionados:** `plan`; función `onboarding_conversacional` (pedida por 05 RF-ABA-003; nueva en 00 §7.1); 00 §11 puntos 5 y 6.

#### RF-PLAT-061 · Plan asignado, límites efectivos y funciones (C6)

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada empresa tiene un plan asignado vigente; de él y del catálogo salen sus límites y funciones. Todos los módulos preguntan por funciones y límites con el contrato C6, nunca por el nombre del plan. Mientras el fundador integra a un cliente nuevo de Pago, la empresa ya tiene las funciones de Pago.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mantener para toda empresa no eliminada exactamente un `plan_asignado` vigente (con `hasta` vacía), y cada cambio de plan o de condiciones debe cerrar el vigente con `hasta` = hoy y crear uno nuevo con `desde` = hoy y `motivo`.
  2. **CA2 (ubicuo).** La API debe calcular `limite(empresa, clave)` como `limites_propios[clave]` del plan asignado vigente si existe y, si no, el valor de la versión vigente del plan del mismo `codigo` (RF-PLAT-060.CA2).
  3. **CA3 (ubicuo).** La API debe calcular `funcion_habilitada(empresa, clave)` como el valor de la función en la versión vigente del plan del plan asignado vigente.
  4. **CA4 (ubicuo).** La API debe calcular `uso(empresa, clave)` como el conteo de RF-PLAT-062 en el momento de la consulta.
  5. **CA5 (por estado).** Mientras la empresa tenga una `solicitud_plan_pago` en `integrando`, la API debe responder en C6 con los límites y funciones de la versión vigente del plan Pago, sin cambiar el `plan_asignado` [PROPUESTA].
  6. **CA6 (ubicuo).** Abasto no debe decidir ninguna conducta de negocio (cálculo, cargas, compras, traslados, Abastin) preguntando por el `codigo` del plan: debe usar `funcion_habilitada` o `limite`; solo las pantallas y mensajes de plan de este capítulo muestran el nombre del plan.
  7. **CA7 (no deseado).** Si una empresa no tiene plan asignado vigente, entonces la API debe responder en C6 con la versión vigente del plan Gratis y registrar el error en el monitoreo.
  8. **CA8 (por evento).** Cuando cambia un plan, un plan asignado o un límite propio, la API debe responder en C6 con el valor nuevo desde la siguiente petición (RNF-PLAT-001).
- **Fuentes:** [ESP Planes]; 00 §7.1 ("Ningún capítulo pregunta ¿es Pago?"), §7.2 y §10.2 (C6).
- **Relacionados:** `plan_asignado`; campo `plan_asignado.motivo` (nuevo); RF-ADM-011.CA4.

#### RF-PLAT-062 · Conteo de uso por límite

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** define con exactitud qué se cuenta contra cada límite, para que la empresa, el fundador y cada módulo vean el mismo número.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La API debe calcular `uso(empresa, 'limite_sucursales')` como la cantidad de sucursales de la empresa con `activa` = verdadero y `eliminado_en` vacío, incluida la bodega central.
  2. **CA2 (ubicuo).** La API debe calcular `uso(empresa, 'limite_usuarios')` como la cantidad de membresías `activa` más las invitaciones `pendiente` con `vence_en` posterior al instante de la consulta; el super-admin y los accesos de soporte no cuentan.
  3. **CA3 (ubicuo).** La API debe calcular `uso(empresa, 'limite_productos')` como la cantidad de productos del maestro con `eliminado_en` vacío, cualquiera sea su `estado_ciclo_vida` [PROPUESTA].
  4. **CA4 (ubicuo).** La API debe calcular `uso(empresa, 'ia_tope_mensual_usd')` como la suma de `consumo_ia.costo_usd_estimado` de la empresa con `instante` dentro del mes calendario en curso en America/Santiago.
- **Fuentes:** 00 §7.2 ("Cómo se cuenta"; "regla exacta en 01"); [ESP Planes].
- **Relacionados:** C6; 00 §11 punto 5.

#### RF-PLAT-063 · Verificación al llegar a un límite

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** antes de agregar una sucursal, una invitación, una reactivación o productos, Abasto verifica que haya cupo. Si no lo hay, rechaza la acción y explica qué hacer según el rol y el plan. Llegar al límite nunca borra ni esconde nada.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando una operación agregaría n unidades a un uso (crear o reactivar una sucursal, invitar, reactivar una membresía, crear productos), la API debe verificar en la misma transacción de la escritura que `uso + n ≤ limite` y, si no se cumple, rechazar con `LIMITE_PLAN_EXCEDIDO` y `detalle` = `clave`, `limite` y `uso` (07 RF-API-003).
  2. **CA2 (opcional).** Donde la empresa esté en Gratis, Abasto debe mostrar al Administrador "Llegaste al límite de tu plan Gratis: <límite> <recurso>. Con el plan Pago puedes tener más." con el botón "Quiero el plan Pago" (RF-PLAT-070).
  3. **CA3 (opcional).** Donde la empresa esté en Pago, Abasto debe mostrar al Administrador "Llegaste al límite de tu plan: <límite> <recurso>. Escríbenos a <correo_contacto_plataforma> para ampliarlo.".
  4. **CA4 (por evento).** Cuando un Comprador o un Encargado choca con un límite, Abasto debe mostrar "Tu empresa llegó al límite de <recurso> de su plan. Pídele a un Administrador que lo revise.".
  5. **CA5 (por evento).** Cuando el uso de sucursales, usuarios o productos llega a ser igual o mayor que su límite, habiendo estado bajo él, Abasto debe emitir `empresa.limite_alcanzado` una sola vez hasta que el uso vuelva a quedar bajo el límite.
  6. **CA6 (ubicuo).** Abasto no debe borrar, desactivar ni esconder datos existentes por llegar a un límite.
  7. **CA7 (ubicuo).** Abasto debe aplicar a una carga que traería más productos que el límite la conducta que define 02 [02, conducta al exceder `limite_productos`], y a Abastin al llegar al tope de IA la que define 05, ambas usando C6.
- **Fuentes:** [ESP Planes]; 00 §1.2 (fronteras: límites del plan); [PIF §3 punto 11] (errores en palabras del usuario).
- **Relacionados:** C6; evento `empresa.limite_alcanzado` (nuevo); alerta `limite_alcanzado` (nueva, RF-ADM-030); RNF-PLAT-002.

#### RF-PLAT-064 · Empresa sobre el límite

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una empresa puede quedar con más uso que su límite si el fundador baja un límite o la empresa pasa a Gratis con más productos que el tope. En ese caso todo sigue funcionando, pero no se puede agregar más de ese recurso hasta volver bajo el límite.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras `uso > limite` en una clave, Abasto debe mostrar esa clave en "Plan y uso" como "Sobre el límite: <uso> de <límite>" y rechazar toda operación que la aumente (RF-PLAT-063.CA1).
  2. **CA2 (ubicuo).** Abasto no debe desactivar ni borrar nada por estar sobre el límite, salvo en la bajada a Gratis con la selección del fundador (RF-ADM-013).
  3. **CA3 (por evento).** Cuando el uso vuelve a quedar en o bajo el límite, Abasto debe quitar la marca de CA1.
- **Fuentes:** [ESP Planes] (conservar datos); 00 §11 punto 14.
- **Relacionados:** RF-ADM-005.CA3, RF-ADM-014.CA2.

#### RF-PLAT-065 · Pantalla "Plan y uso"

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador ve su plan, lo que incluye, cuánto usa de cada límite y, si está en Gratis, cómo pasar a Pago. Es el único lugar de la empresa donde aparece el precio acordado.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en "Plan y uso": nombre del plan, fecha desde la que rige, y para Pago el precio acordado ("$<monto> al mes + IVA") y la forma de cobro; la lista de funciones de 00 §7.1 con "Incluida" o "No incluida"; y para sucursales, usuarios y productos el uso, el límite y el porcentaje.
  2. **CA2 (ubicuo).** Abasto debe mostrar el uso de Abastin del mes como porcentaje del tope y la fecha de renovación ("Usaste el 45% de tu cupo de Abastin de este mes. Se renueva el 01-12-2026."), sin montos en USD [PROPUESTA].
  3. **CA3 (opcional).** Donde la empresa esté en Gratis sin solicitud abierta, Abasto debe mostrar la comparación Gratis frente a Pago (funciones y límites) y el botón "Quiero el plan Pago".
  4. **CA4 (opcional).** Donde la empresa tenga una solicitud no terminal, Abasto debe mostrar su estado según RF-PLAT-071.CA1 en lugar del botón.
  5. **CA5 (opcional).** Donde la empresa esté en Pago, Abasto debe mostrar "¿Quieres cambiar tu plan? Escríbenos a <correo_contacto_plataforma>.".
  6. **CA6 (ubicuo).** Abasto debe mostrar esta pantalla solo al Administrador y al super-admin con acceso de soporte; para los demás, la API debe responder `SIN_PERMISO`.
- **Fuentes:** [ESP Planes]; [EXP §10.3] requisito 4 ("Precio predecible, publicado en CLP o UF y sin saltos al crecer").
- **Relacionados:** C6; RF-PLAT-066.

#### RF-PLAT-066 · Tope mensual de IA

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada empresa tiene un tope mensual de consumo de Abastin, medido en USD estimados, que sale de su plan o de un límite propio. Este capítulo fija el valor y la renovación; 05 mide el consumo y define qué hace Abastin al acercarse y al llegar al tope.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La API debe tomar como tope de una empresa `limite(empresa, 'ia_tope_mensual_usd')` y como su consumo `uso(empresa, 'ia_tope_mensual_usd')` (RF-PLAT-062.CA4).
  2. **CA2 (por evento).** Cuando empieza un mes calendario en America/Santiago, la API debe contar el consumo del mes desde 0.
  3. **CA3 (por evento).** Cuando la empresa cambia de plan o el fundador cambia su límite propio a mitad de mes, Abasto debe conservar el consumo ya hecho en el mes y aplicar el tope nuevo desde la siguiente llamada a Abastin.
  4. **CA4 (ubicuo).** Abastin debe emitir `ia.tope_cercano` e `ia.tope_alcanzado` y aplicar la conducta al tope que define 05 usando C6, y Abasto debe mantener funcionando el formulario común y las pantallas con el tope alcanzado [05, tope de IA].
- **Fuentes:** [ESP Planes] ("Abastin como asesor de configuracion con tope de uso"); [ESP Arquitectura] ("consumo medido por empresa con tope por plan").
  5. **CA5 (por evento; decisión del fundador del 18-11-2026).** Cuando el fundador guarda el tope de un plan en `/plataforma/precios` (`PUT /api/v1/plataforma/topes_ia`, `plataforma.planes.gestionar`, `If-Match` con la `revision` del plan), Abasto debe insertar una versión nueva del plan con el tope nuevo (de 0 a 10.000 USD), que rige desde la siguiente llamada de cada empresa del plan, y auditar `plan.tope_ia_cambiado` con el antes y el después. El tope no está fijo en el código.
  6. **CA6 (por evento).** Cuando una respuesta de Abastín hace cruzar el 80 % (`ia_tope_aviso_fraccion`) o el 100 % del tope del mes, la API debe emitir `ia.tope_cercano` o `ia.tope_alcanzado` a los Administradores una sola vez por cruce y por mes; con el tope alcanzado Abastín no llama al modelo y lo explica.
- **Relacionados:** clave `ia_tope_mensual_usd`; alerta `tope_ia` (RF-ADM-030).

### 3.8 Cambio de plan

#### RF-PLAT-070 · Solicitud de plan de pago desde Abasto

- **Etapa:** 1 · **Plan:** Gratis
- **Descripción:** el Administrador de una empresa en Gratis pide el plan Pago desde "Plan y uso". Abasto registra la solicitud, avisa al fundador y le muestra el enlace de agenda externo para elegir la hora de la llamada. Abasto no agenda: solo guarda el pedido y su seguimiento.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un Administrador envía el formulario "Quiero el plan Pago" con nombre de contacto (obligatorio, 2 a 80 caracteres), correo de contacto (obligatorio, prellenado con el suyo), teléfono (opcional), sucursales estimadas (entero ≥ 1, opcional) y notas (opcional, hasta 1.000 caracteres), Abasto debe crear la `solicitud_plan_pago` en `solicitada` con `origen` = `desde_abasto` y `creado_por` = ese Administrador, registrar `solicitud_plan.creada` y emitir `solicitud_plan.creada`.
  2. **CA2 (por evento).** Cuando la solicitud queda creada y `enlace_agenda_externa` tiene valor, Abasto debe mostrar "¡Listo! Ahora elige la hora de tu llamada con nosotros." con un botón que abre ese enlace en otra pestaña, y enviar al Administrador un correo de confirmación con el mismo enlace.
  3. **CA3 (no deseado).** Si `enlace_agenda_externa` está vacío, entonces Abasto debe crear igual la solicitud y mostrar "¡Listo! Te escribiremos a <correo de contacto> para coordinar la llamada.".
  4. **CA4 (no deseado).** Si la empresa ya tiene una solicitud en `solicitada`, `llamada_agendada` o `integrando`, entonces Abasto debe rechazar la nueva con `SOLICITUD_ABIERTA` (409, código propio de este capítulo que 07 agrega a su catálogo) y mostrar la existente con su estado.
  5. **CA5 (no deseado).** Si la empresa está en Pago, `suspendida` o `por_eliminar`, entonces Abasto no debe ofrecer el botón y la API debe rechazar con `TRANSICION_NO_PERMITIDA`.
  6. **CA6 (ubicuo).** Abasto debe permitir crear la solicitud solo al Administrador; para los demás roles la API debe responder `SIN_PERMISO`.
  7. **CA7 (no deseado).** Si el correo de confirmación no se puede enviar, entonces Abasto debe mantener la solicitud creada, seguir mostrando el enlace en "Plan y uso" y registrar el error en el monitoreo.
- **Fuentes:** [ESP Planes] ("el cliente la pide desde Abasto ..., agenda con un enlace de agenda externo (no se construye un sistema de agenda propio)"); 00 §6.5.
- **Relacionados:** `solicitud_plan_pago`; estado `solicitada`; clave `enlace_agenda_externa` (nueva); evento `solicitud_plan.creada`.

#### RF-PLAT-071 · Seguimiento y retiro de la solicitud por la empresa

- **Etapa:** 1 · **Plan:** Gratis
- **Descripción:** mientras la solicitud avanza, el Administrador ve en qué va, en palabras simples. Puede retirarla antes de que el fundador empiece a integrar la empresa.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras la solicitud no sea terminal, Abasto debe mostrar en "Plan y uso" según su estado: `solicitada` → "Recibimos tu solicitud. Falta agendar la llamada." con el enlace de agenda; `llamada_agendada` → "Tu llamada con Abasto es el dd-mm-aaaa."; `integrando` → "Estamos configurando tu cuenta para el plan Pago.".
  2. **CA2 (por evento).** Cuando un Administrador retira una solicitud en `solicitada` o `llamada_agendada`, Abasto debe pasarla a `descartada` con `motivo_descarte` = `retirada_por_cliente`, registrar la transición y emitir `solicitud_plan.actualizada` hacia el super-admin.
  3. **CA3 (no deseado).** Si la solicitud está en `integrando`, entonces Abasto no debe ofrecer el retiro, debe mostrar "Si ya no quieres seguir, escríbenos a <correo_contacto_plataforma>." y la API debe rechazar el retiro con `TRANSICION_NO_PERMITIDA`.
  4. **CA4 (por evento).** Cuando la solicitud termina en `descartada`, Abasto debe volver a ofrecer "Quiero el plan Pago" (RF-PLAT-065.CA3).
- **Fuentes:** [ESP Planes] ("la solicitud se sigue en el panel del fundador (llamada agendada, integrando, activo)"); 00 §6.5 (el Administrador retira antes de `integrando`).
- **Relacionados:** evento `solicitud_plan.actualizada` (nuevo).

#### RF-ADM-010 · Bandeja de solicitudes de plan de pago

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el fundador ve en una sola lista todas las solicitudes, en qué estado está cada una y hace cuánto, para no dejar a ningún cliente esperando.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El panel de plataforma debe mostrar las solicitudes agrupadas por estado (`solicitada`, `llamada_agendada`, `integrando`) y, en pestañas aparte, las `activo` y `descartada`, con empresa, origen, contacto (nombre, correo, teléfono), sucursales estimadas, fecha de creación, fecha de la llamada, días corridos en el estado actual (desde `estado_cambiado_en`) y notas.
  2. **CA2 (por evento).** Cuando se emite `solicitud_plan.creada`, el panel de plataforma debe avisar al super-admin en su bandeja y por correo (RF-PLAT-111).
  3. **CA3 (ubicuo).** El panel de plataforma debe mostrar en su barra el número de solicitudes no terminales.
  4. **CA4 (ubicuo).** El panel de plataforma debe ofrecer en cada solicitud solo las acciones de RF-ADM-011 permitidas en su estado.
- **Fuentes:** [ESP Planes]; [ESP Roles] ("sigue las solicitudes de plan de pago").
- **Relacionados:** `solicitud_plan_pago`; campo `estado_cambiado_en` (nuevo).

#### RF-ADM-011 · Avance de una solicitud de plan de pago

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el fundador mueve cada solicitud por su ciclo: registra un contacto directo, anota la llamada, pasa a integrar y, al final, activa (RF-ADM-012) o descarta. Cada paso queda registrado y la empresa ve su avance.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el super-admin registra un contacto directo de una empresa existente en Gratis sin solicitud no terminal, con contacto (nombre y correo obligatorios) y `fecha_llamada`, el panel de plataforma debe crear la solicitud en `llamada_agendada` con `origen` = `contacto_directo`.
  2. **CA2 (por evento).** Cuando el super-admin pasa una solicitud de `solicitada` a `llamada_agendada` con `fecha_llamada`, o cambia la fecha de una ya agendada, el panel de plataforma debe guardarla y emitir `solicitud_plan.actualizada` hacia los Administradores ("Tu llamada con Abasto quedó para el dd-mm-aaaa.").
  3. **CA3 (por evento).** Cuando el super-admin pasa una solicitud de `llamada_agendada` a `integrando`, el panel de plataforma debe ofrecerle "Pedir acceso de soporte" con alcance `lectura_escritura` prellenado (RF-ADM-040) y emitir `solicitud_plan.actualizada` hacia los Administradores.
  4. **CA4 (por estado).** Mientras la solicitud esté en `integrando`, la API debe responder para la empresa con las funciones y límites de Pago (RF-PLAT-061.CA5), para que el fundador cree sucursales, la bodega central y sus rutas.
  5. **CA5 (por evento).** Cuando el super-admin descarta una solicitud no terminal, el panel de plataforma debe exigir `motivo_descarte` (`no_responde`, `no_califica`, `precio`, `prefiere_gratis`, `otro` con texto) y emitir `solicitud_plan.actualizada` hacia los Administradores con "Cerramos tu solicitud de plan Pago. Si quieres retomarla, pídela de nuevo desde Plan y uso.", sin mostrarles el motivo.
  6. **CA6 (no deseado).** Si la solicitud descartada estaba en `integrando` y la empresa quedó sobre algún límite de Gratis, entonces el panel de plataforma debe abrir en la misma operación el diálogo de selección de RF-ADM-013.CA3 y CA4.
  7. **CA7 (no deseado).** Si se pide una transición no listada en 00 §6.5, entonces la API debe rechazarla con `TRANSICION_NO_PERMITIDA`.
  8. **CA8 (ubicuo).** El panel de plataforma debe fijar en toda transición `estado_cambiado_en` y registrar `solicitud_plan.estado_cambiado` en `auditoria`.
- **Fuentes:** [ESP Planes] ("llamada agendada, integrando, activo"; "en la llamada se configuran las integraciones con el acceso de soporte autorizado"); 00 §6.5.
- **Relacionados:** RF-ADM-004, RF-ADM-012, RF-ADM-040.

#### RF-ADM-012 · Activación manual del plan Pago

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** al terminar la integración, el fundador activa el plan Pago a mano con el precio y la forma de cobro acordados en la llamada. La empresa conserva todos sus datos y su configuración. En la etapa 1 el cobro se hace fuera de Abasto (transferencia o factura).
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el super-admin abre "Activar plan Pago" en una solicitud en `integrando`, el panel de plataforma debe pedir `precio_acordado_clp` (entero ≥ 0, obligatorio; si es 0, un motivo como "piloto"), `forma_cobro` (`transferencia` o `factura`, obligatoria), límites propios opcionales (enteros ≥ 1 para sucursales, usuarios y productos; ≥ 0 para el tope de IA) y notas.
  2. **CA2 (por evento).** Cuando el super-admin confirma, Abasto debe en una sola transacción cerrar el plan asignado vigente con `hasta` = hoy, crear el `plan_asignado` de Pago con `desde` = hoy, `activado_por`, `solicitud_plan_pago_id` y los datos de CA1, pasar la solicitud a `activo` y registrar `plan_asignado.creado`.
  3. **CA3 (ubicuo).** Abasto no debe borrar, recalcular ni modificar ningún dato de la empresa al activar, y la versión vigente de `configuracion_motor` debe seguir siendo la misma.
  4. **CA4 (por evento).** Cuando la activación termina, Abasto debe emitir `empresa.plan_cambiado` hacia los Administradores con "¡Listo! <empresa> ya tiene el plan Pago." y pedir una corrida según 03 RF-MOT-002 (fila 5: plan).
  5. **CA5 (no deseado).** Si `forma_cobro` es `factura` y la empresa no tiene RUT y razón social, entonces el panel de plataforma debe pedirlos en el mismo diálogo y validarlos como en RF-PLAT-011.CA2.
  6. **CA6 (no deseado).** Si la solicitud no está en `integrando` o la empresa está `suspendida` o `por_eliminar`, entonces la API debe rechazar la activación con `TRANSICION_NO_PERMITIDA`.
  7. **CA7 (no deseado).** Si la transacción falla, entonces Abasto no debe cambiar nada (la solicitud sigue en `integrando`) y debe mostrar el error al super-admin.
  8. **CA8 (por evento).** Cuando se activa con `forma_cobro` = `transferencia` y queda algo por pagar (`precio_acordado_clp`, que es mensual, o la puesta en marcha de `condiciones`), Abasto debe exigir que los datos de transferencia tengan al menos banco y número de cuenta (si no, `VALIDACION`), guardar el precio acordado en `condiciones.precio_acordado_clp` y dejar la transferencia por confirmar. Ese monto es el que ven la pantalla, los correos y la confirmación aunque después cambien el plan o el precio; Abasto no convierte la UF ni suma el IVA. Con `factura`, o sin nada por pagar, no queda transferencia por confirmar.
  9. **CA9 (por evento).** Cuando las condiciones pasan a `factura` con una transferencia por confirmar, Abasto debe quitarla (sin más recordatorios) y dejar en `auditoria` el plazo que tenía. Abasto no debe recordar el pago a una empresa `suspendida`.
  10. **CA10 (por evento).** Mientras la transferencia no esté confirmada, el super-admin, reautenticado, debe poder corregir el monto acordado, o reabrirla si estaba pendiente y se quitó al pasar a factura y la empresa volvió a transferencia, con un motivo; reabierta o vencida, parte un plazo nuevo (`POST /api/v1/plataforma/solicitudes_plan_pago/{id}/corregir_transferencia`; 409 si está confirmada o si se cobra con factura; 422 si no queda nada por transferir). Queda en `auditoria` (`empresa.condiciones_cambiadas`) y los Administradores reciben el monto por correo (`transferencia_corregida`, por la cola). Los datos del banco van solo a los Administradores; al contacto que no lo es se le dice que falta el pago.
  11. **CA11 (no deseado).** Si hay transferencias por confirmar, entonces la API debe rechazar con `TRANSICION_NO_PERMITIDA` que se borren los datos de la cuenta (sí se pueden cambiar).
- **Fuentes:** [ESP Planes] ("el fundador activa el plan a mano"; "cobra por transferencia o factura"; "conserva sus datos y configuracion"); 00 §6.5 (`integrando → activo`).
- **Relacionados:** `plan_asignado`; evento `empresa.plan_cambiado` (nuevo).

#### RF-ADM-013 · Bajada de Pago a Gratis

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el fundador pasa una empresa de Pago a Gratis (por ejemplo, porque dejó de pagar o lo pidió). Como Gratis tiene 1 sucursal y 2 usuarios, el fundador elige, de acuerdo con el cliente, qué sucursal y qué usuarios quedan activos. Nada se borra: lo demás queda desactivado y vuelve si la empresa regresa a Pago [PROPUESTA].
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el super-admin abre "Cambiar a Gratis" en una empresa en Pago, el panel de plataforma debe pedir un motivo obligatorio y mostrar para cada límite el uso actual frente al límite de Gratis.
  2. **CA2 (ubicuo).** El panel de plataforma debe explicar en el diálogo: "Nada se borra. Las sucursales y usuarios que no elijas quedan desactivados y se pueden reactivar si la empresa vuelve al plan Pago.".
  3. **CA3 (opcional).** Donde las sucursales activas superen el límite de Gratis, el panel de plataforma debe exigir elegir la única sucursal que queda activa.
  4. **CA4 (opcional).** Donde las membresías activas superen el límite de Gratis, el panel de plataforma debe exigir elegir las que quedan activas, hasta el límite y con al menos un Administrador, y no debe permitir elegir un Encargado cuyas sucursales queden todas inactivas.
  5. **CA5 (por evento).** Cuando el super-admin confirma, Abasto debe en una sola transacción cerrar el plan asignado de Pago, crear el de Gratis (precio 0, sin forma de cobro, con el motivo), aplicar RF-PLAT-072 y registrar `plan_asignado.creado`.
  6. **CA6 (no deseado).** Si la transacción falla, entonces Abasto no debe cambiar nada y debe mostrar el error al super-admin.
- **Fuentes:** [ESP Roles] ("cambia planes"); [ESP Planes]; 00 §11 punto 14 (qué pasa al bajar de Pago a Gratis: 01 con el fundador).
- **Relacionados:** RF-PLAT-072, RF-ADM-011.CA6.

#### RF-PLAT-072 · Efectos de pasar a Gratis

- **Etapa:** 1 · **Plan:** Pago
- **Descripción:** lo que cambia en la empresa cuando baja a Gratis, tanto por decisión del fundador (RF-ADM-013) como al descartar una solicitud que estaba en integración. Se apagan las funciones de Pago, pero datos, configuración e historia quedan intactos [PROPUESTA].
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando la empresa pasa a Gratis, Abasto debe dejar activas solo la sucursal y las membresías elegidas, desactivar las demás (sucursal `activa` = falso; membresía `desactivada`), revocar todas las invitaciones pendientes y registrar cada cambio en `auditoria` con `actor_tipo` = `sistema`.
  2. **CA2 (por evento).** Cuando la sucursal que queda activa tiene rol `bodega_central`, Abasto debe cambiar su rol a `sucursal` sin cambiar `vende_al_publico`.
  3. **CA3 (por evento).** Cuando la empresa pasa a Gratis, la API debe responder en C6 desde la siguiente petición con las funciones y límites de Gratis: la red queda apagada [03], no se crean traslados nuevos [04], Abastin deja de ser asesor permanente [05] y rige el tope de IA de Gratis sobre el consumo ya hecho en el mes.
  4. **CA4 (ubicuo).** Abasto debe dejar los traslados existentes como historia de solo lectura, salvo que un traslado `enviado` cuyo destino es la sucursal que queda activa todavía se pueda marcar `recibido` [PROPUESTA; conducta del traslado en 04].
  5. **CA5 (ubicuo).** Abasto debe dejar de solo lectura las OC cuya sucursal de destino quedó inactiva, salvo las OC en `enviada` o `recepcion_parcial`: esas siguen siendo tránsito de esa sucursal y se deben poder recibir o cerrar con faltante [04, recepción y cierre], aunque la sucursal se haya desactivado con documentos pendientes (RF-PLAT-022.CA4).
  6. **CA6 (ubicuo).** Abasto no debe borrar ni cambiar la configuración del motor, las políticas, los mapeos, los maestros ni la historia, y al volver a Pago el Administrador debe poder reactivar sucursales y membresías con las verificaciones de límite.
  7. **CA7 (por evento).** Cuando termina el cambio, Abasto debe emitir `empresa.plan_cambiado` hacia los Administradores activos con "Tu empresa pasó al plan Gratis. Quedaron activas la sucursal <nombre> y <n> usuarios. Lo demás quedó guardado y vuelve si regresas al plan Pago.".
- **Fuentes:** [ESP Planes] (Gratis: 1 sucursal, 2 usuarios); [ESP Motor] ("En el plan gratis (una sucursal) la logica de red esta apagada"); 00 §11 punto 14.
- **Relacionados:** RF-PLAT-064 (productos sobre el límite); RF-ADM-013.

#### RF-ADM-014 · Cambio de condiciones del plan asignado

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el fundador ajusta las condiciones de una empresa sin cambiarla de plan: precio acordado, forma de cobro o límites propios (por ejemplo, permitir 3 usuarios a un piloto en Gratis). Cada ajuste crea un plan asignado nuevo y deja la historia.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el super-admin guarda nuevas condiciones con un motivo obligatorio, Abasto debe cerrar el plan asignado vigente y crear uno nuevo del mismo plan con las condiciones nuevas, y registrar `plan_asignado.creado` con antes y después.
  2. **CA2 (no deseado).** Si un límite propio nuevo queda bajo el uso actual, entonces el panel de plataforma debe advertir "<empresa> quedará sobre el límite de <recurso> (<uso> de <límite>). No se desactiva nada." y pedir confirmación (RF-PLAT-064).
  3. **CA3 (opcional).** Donde la empresa esté en Gratis, el panel de plataforma debe permitir cambiar solo los límites propios.
  4. **CA4 (por evento).** Cuando cambian el precio, la forma de cobro o un límite, Abasto debe emitir `empresa.plan_cambiado` hacia los Administradores con "Cambiaron las condiciones de tu plan." y el detalle de lo que cambió.
  5. **CA5 (no deseado).** Si la transacción falla, entonces Abasto no debe cambiar nada.
- **Fuentes:** [ESP Planes] ("Limites y precios guardados como configuracion"); 00 §7.2 (límites propios por empresa).
- **Relacionados:** `plan_asignado.limites_propios`, `precio_acordado_clp`, `forma_cobro`.

### 3.9 Suspensión y borrado

#### RF-ADM-020 · Suspender y reactivar una empresa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el fundador suspende una empresa (por ejemplo, por falta de pago o uso indebido) y la reactiva cuando corresponde. Suspender no borra nada: corta el acceso y el procesamiento.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el super-admin suspende una empresa `activa` con motivo obligatorio (`falta_de_pago`, `pedido_del_cliente`, `uso_indebido`, `otro` con texto), Abasto debe pasarla a `suspendida`, guardar `motivo_suspension`, `motivo_suspension_texto` y `suspendida_en`, cerrar las sesiones de sus usuarios en esa empresa desde su siguiente petición, registrar `empresa.suspendida` y emitir `empresa.suspendida`.
  2. **CA2 (ubicuo).** Abasto debe enviar a los Administradores el aviso de `empresa.suspendida` con el texto "La cuenta de <empresa> en Abasto está suspendida. Para más información escríbenos a <correo_contacto_plataforma>." y sin el motivo interno.
  3. **CA3 (por evento).** Cuando el super-admin reactiva una empresa `suspendida`, Abasto debe pasarla a `activa`, vaciar `motivo_suspension` y `motivo_suspension_texto`, registrar `empresa.reactivada` y emitir `empresa.reactivada` ("<empresa> ya está activa de nuevo en Abasto.").
  4. **CA4 (no deseado).** Si la empresa está `por_eliminar`, entonces el panel de plataforma no debe ofrecer suspender ni reactivar (solo cancelar el borrado, RF-PLAT-082) y la API debe responder `TRANSICION_NO_PERMITIDA`.
  5. **CA5 (ubicuo).** El panel de plataforma debe permitir cambiar el plan o las condiciones de una empresa suspendida.
- **Fuentes:** [ESP Roles] ("suspende cuentas"); 00 §6.7.
- **Relacionados:** RF-PLAT-080; campos `motivo_suspension`, `motivo_suspension_texto`, `suspendida_en` (00 §5.1).

#### RF-PLAT-080 · Conducta de una empresa suspendida

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** mientras una empresa está suspendida (o por eliminar), nadie de la empresa entra, no se aceptan cargas, no corre el motor, Abastin no responde y Abasto no le escribe a sus proveedores. Los datos quedan intactos. Como la relación con la empresa está en conflicto (falta de pago, pedido de borrado) y nadie de la empresa podría revocar un consentimiento, todo acceso de soporte se corta al suspender y sus Administradores solo pueden ver qué hizo el equipo de Abasto.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras la empresa esté `suspendida`, la API debe rechazar toda operación de sus usuarios sobre ella con `EMPRESA_SUSPENDIDA` y `detalle.estado` (07 RF-API-003), salvo las de CA7, y la web debe mostrar el mensaje de RF-PLAT-004.CA4.
  2. **CA2 (por estado).** Mientras la empresa esté `suspendida`, Abasto debe rechazar sus cargas nuevas [02] y la aceptación de sus invitaciones (RF-PLAT-031.CA6), el trabajador no debe iniciar sus corridas [03] ni evaluar su alerta `sin_carga` (RF-ADM-031.CA4), Abastin no debe llamar al modelo para ella [05] y Abasto no debe enviar correos a sus proveedores [04].
  3. **CA3 (por estado).** Mientras la empresa esté `suspendida`, Abasto no debe entregar avisos a sus usuarios, salvo los de este capítulo marcados como obligatorios en §7.2.
  4. **CA4 (por estado).** Mientras la empresa esté `suspendida`, Abasto debe rechazar el modo soporte (RF-ADM-041.CA1) y la API debe responder a toda petición del super-admin con contexto de soporte en esa empresa con `EMPRESA_SUSPENDIDA`.
  5. **CA5 (por evento).** Cuando la empresa pasa a `suspendida` o `por_eliminar`, Abasto debe pasar en la misma transacción todo acceso de soporte `autorizado` a `revocado` y todo acceso `solicitado` a `vencido`, con `terminado_en` y `terminado_por` vacío, registrar `acceso_soporte.revocado` o `acceso_soporte.vencido` con `actor_tipo` = `sistema` y emitir `acceso_soporte.terminado` hacia los Administradores (RF-ADM-042.CA4).
  6. **CA6 (ubicuo).** Abasto debe conservar todos los datos de una empresa suspendida sin cambios.
  7. **CA7 (por estado).** Mientras la empresa esté `suspendida` o `por_eliminar`, Abasto debe permitir a sus Administradores, con su sesión con 2FA, ver "Seguridad › Acceso de soporte" con la historia de accesos y el enlace "Ver lo que hizo" (RF-PLAT-090.CA6), y revocar un acceso que siga vigente (RF-PLAT-090.CA5).
  8. **CA8 (por estado).** Mientras la empresa esté `por_eliminar`, Abasto debe aplicar CA1 a CA7, con `EMPRESA_POR_ELIMINAR` en lugar de `EMPRESA_SUSPENDIDA` hacia sus usuarios (07 RF-API-002.CA6), salvo que sus Administradores pueden entrar además a la pantalla de cancelación (RF-PLAT-082.CA1).
- **Fuentes:** 00 §6.7 ("Los usuarios no pueden entrar (ven un aviso de contacto), no se aceptan cargas ni corren corridas. Los datos se conservan"; `por_eliminar` "se comporta como suspendida"); [ESP Roles] ("para dar soporte la empresa lo autoriza y queda registrado").
- **Relacionados:** RF-PLAT-004.CA4 y CA5, RF-ADM-020, RF-ADM-040.CA4; transiciones de `acceso_soporte` por el sistema al suspender (§5.2, para 00 §6.6).

#### RF-PLAT-081 · Pedir el borrado de la empresa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador pide desde Abasto que se borre su empresa. El borrado se programa con un plazo de arrepentimiento; mientras corre, la empresa se comporta como suspendida. Las exigencias legales y la técnica del borrado son de 06.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en "Seguridad" la sección "Eliminar empresa" con el texto "Se borrarán todos los datos de <empresa>: productos, ventas, stock, proveedores, órdenes de compra, cálculos, conversaciones con Abastin y las cuentas de los usuarios que solo pertenecen a esta empresa. Tienes <eliminacion_gracia_dias_corridos> días para arrepentirte; después no se puede deshacer." y la fecha en que ocurriría.
  2. **CA2 (por evento).** Cuando un Administrador escribe exactamente el nombre de fantasía de la empresa, da un código 2FA vigente y confirma, Abasto debe pasar la empresa a `por_eliminar`, guardar `estado_antes_de_eliminar`, fijar `eliminacion_programada_en` = ahora + `eliminacion_gracia_dias_corridos` (14) días corridos, `eliminacion_pedida_por`, `eliminacion_pedida_por_tipo` (`administrador`) y `eliminacion_pedida_en`, registrar `empresa.borrado_programado` y emitir `empresa.borrado_programado`.
  3. **CA3 (no deseado).** Si el nombre escrito no coincide (`NOMBRE_NO_COINCIDE`) o el código 2FA no es válido (`CODIGO_2FA_INVALIDO`), entonces Abasto debe rechazar el pedido sin cambiar nada.
  4. **CA4 (por evento).** Cuando el borrado queda programado, Abasto debe cerrar las sesiones de los demás usuarios de la empresa desde su siguiente petición y enviar a todos los Administradores el correo "Programamos el borrado de <empresa> para el dd-mm-aaaa a las HH:MM" con el enlace "Cancelar el borrado".
  5. **CA5 (ubicuo).** Abasto debe permitir pedir el borrado solo al Administrador; para los demás roles la API debe responder `SIN_PERMISO`.
  6. **CA6 (ubicuo).** Abasto debe ofrecer en la sección "Eliminar empresa", antes de confirmar el borrado y mientras la empresa esté `por_eliminar`, el botón "Descargar todos los datos de la empresa", que pide la exportación completa de 06 RF-SEG-032; la API la permite en `por_eliminar` como excepción de 07 RF-API-002.CA6.
- **Fuentes:** [ESP Arquitectura] ("borrado de la empresa a pedido"; Ley 21.719); 00 §6.7 (con 2FA y confirmación escrita del nombre); 06 RF-SEG-032.
- **Relacionados:** estado `por_eliminar`; clave `eliminacion_gracia_dias_corridos`; campos `eliminacion_programada_en`, `eliminacion_pedida_por`, `eliminacion_pedida_en`, `estado_antes_de_eliminar` (nuevos); alerta `borrado_solicitado` (nueva).

#### RF-ADM-021 · Programar el borrado a pedido escrito

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cuando una empresa pide su borrado por escrito al fundador (por ejemplo, porque su Administrador ya no puede entrar), el fundador lo programa desde el panel con el mismo plazo de arrepentimiento.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el super-admin, reautenticado (06 RF-SEG-012), programa el borrado de una empresa `activa` o `suspendida` con un motivo obligatorio, la referencia del pedido escrito (por ejemplo, "correo del 30-10-2026 de <nombre>") y el nombre de fantasía escrito exactamente, Abasto debe aplicar RF-PLAT-081.CA2 y CA4 con `eliminacion_pedida_por` = el super-admin.
  2. **CA2 (no deseado).** Si el nombre escrito no coincide, entonces el panel de plataforma debe rechazar el pedido sin cambiar nada.
  3. **CA3 (ubicuo).** El panel de plataforma debe guardar la referencia del pedido escrito en `auditoria` junto a `empresa.borrado_programado`.
- **Fuentes:** 00 §6.7 ("super-admin (a pedido escrito de la empresa)"); [ESP Arquitectura].
- **Relacionados:** RF-PLAT-081, RF-PLAT-082.

#### RF-PLAT-082 · Cancelar el borrado

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** dentro del plazo, un Administrador o el fundador cancela el borrado y la empresa vuelve a como estaba. Si estaba suspendida antes del pedido, vuelve suspendida: pedir y cancelar un borrado no sirve para saltarse una suspensión.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras la empresa esté `por_eliminar`, Abasto debe mostrar a sus Administradores, al entrar, solo la pantalla "<empresa> se eliminará el dd-mm-aaaa a las HH:MM." con el botón "Cancelar el borrado" (y el selector si tienen otras empresas).
  2. **CA2 (por evento).** Cuando un Administrador o el super-admin cancela antes de `eliminacion_programada_en` y `estado_antes_de_eliminar` es `activa`, Abasto debe pasar la empresa a `activa`, vaciar los campos de eliminación, registrar `empresa.borrado_cancelado`, emitir `empresa.borrado_cancelado` y cerrar la alerta `borrado_solicitado` (RF-ADM-030.CA5).
  3. **CA3 (no deseado).** Si `estado_antes_de_eliminar` es `suspendida`, entonces Abasto debe permitir cancelar solo al super-admin y, en la misma operación, pasar la empresa por `activa` y de vuelta a `suspendida` con el motivo de suspensión anterior, registrando ambas transiciones.
  4. **CA4 (no deseado).** Si ya pasó `eliminacion_programada_en`, entonces Abasto debe rechazar la cancelación con "El plazo para cancelar terminó.".
  5. **CA5 (por evento).** Cuando un Administrador abre el enlace "Cancelar el borrado" del correo, Abasto debe pedirle entrar (con 2FA) y llevarlo a la pantalla de CA1.
- **Fuentes:** 00 §6.7 (`por_eliminar → activa`: "Cancela el borrado dentro del plazo").
- **Relacionados:** campo `estado_antes_de_eliminar` (nuevo).

#### RF-PLAT-083 · Ejecución del borrado

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** al vencer el plazo, el trabajador borra la empresa con sus datos comerciales y personales, y deja solo un registro mínimo. Las cuentas de usuarios que no pertenecen a otra empresa también se borran. La técnica (incluidos los archivos y los respaldos) es de 06.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando llega `eliminacion_programada_en` de una empresa `por_eliminar`, el trabajador debe borrar todas las filas con su `empresa_id`, sus archivos del almacenamiento privado, sus membresías, invitaciones, accesos de soporte, solicitudes, avisos, conversaciones y consumo de IA, y pasar la empresa a `eliminada` con `eliminada_en` [06, técnica del borrado].
  2. **CA2 (ubicuo).** Abasto debe conservar de una empresa eliminada solo el registro mínimo de 06 RF-SEG-028.CA3: `id`, `estado`, `creado_en`, `eliminacion_pedida_en`, `eliminacion_programada_en`, `eliminada_en`, `eliminacion_pedida_por_tipo` (`administrador` o `super_admin`, en lugar del id del usuario) y el conteo de filas borradas por tabla, y debe borrar su nombre, razón social y RUT.
  3. **CA3 (por evento).** Cuando un usuario de la empresa no tiene membresías en otra empresa, el trabajador debe darlo de baja como en RF-PLAT-008.CA1, después de enviarle "<empresa> y tu cuenta en Abasto fueron eliminadas."; los usuarios con otras empresas solo pierden esta membresía.
  4. **CA4 (por evento).** Cuando comienza el borrado, el trabajador debe haber enviado antes a los Administradores el correo "Eliminamos <empresa> de Abasto el dd-mm-aaaa.".
  5. **CA5 (ubicuo).** Abasto debe registrar `empresa.eliminada` en la auditoría de plataforma solo con el `empresa_id` y el conteo de filas por tabla en `detalle`, y la auditoría de la empresa se borra con el resto de las filas de la empresa (06 RF-SEG-028).
  6. **CA6 (no deseado).** Si el borrado falla, entonces el trabajador debe dejar la empresa en `por_eliminar` comportándose como suspendida, reintentar según 06, registrar el error en el monitoreo y emitir `empresa.borrado_fallido` (alerta `borrado_fallido`).
  7. **CA7 (ubicuo).** Abasto no debe ofrecer restaurar una empresa eliminada.
- **Fuentes:** 00 §6.7 (`por_eliminar → eliminada`: "Conserva solo un registro mínimo (id, fechas, quién lo pidió). Los respaldos caducan según 06"); [ESP Arquitectura] (Ley 21.719).
- **Relacionados:** evento `empresa.borrado_fallido` (nuevo); alerta `borrado_fallido` (nueva).

### 3.10 Panel del fundador

#### RF-ADM-001 · Acceso al panel de plataforma

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** solo el super-admin entra al panel. La marca de super-admin no se da desde la web ni desde la API, sino con un comando del servidor que corre el fundador. El super-admin no pertenece a ninguna empresa: ve resúmenes y, con permiso de la empresa, entra en modo soporte.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe permitir fijar `usuario.es_super_admin` = verdadero, y restablecer la 2FA del super-admin, solo con un comando de administración del servidor [06, comando], que exige un usuario existente con correo verificado y registra `usuario.super_admin_otorgado` (o `usuario.2fa_restablecida`) en `auditoria` con `actor_tipo` = `sistema`.
  2. **CA2 (ubicuo).** Abasto no debe ofrecer en ninguna ruta de la API ni pantalla de la web una forma de cambiar `es_super_admin`.
  3. **CA3 (no deseado).** Si un usuario que no es super-admin pide una ruta bajo `/api/v1/plataforma/` o una página bajo `/plataforma`, entonces la API debe responder `SIN_PERMISO` y la web debe mostrar "No tienes permiso para ver esta página.".
  4. **CA4 (ubicuo).** Abasto no debe permitir que un super-admin tenga membresías: debe rechazar que acepte una invitación con "Esta cuenta administra la plataforma. Usa otro correo para entrar a una empresa." [PROPUESTA].
  5. **CA5 (por evento).** Cuando el super-admin inicia sesión, Abasto debe exigirle 2FA (RF-PLAT-050) y registrar `super_admin.inicio_sesion` en `auditoria`.
  6. **CA6 (ubicuo).** El panel de plataforma debe tener las secciones "Empresas", "Solicitudes", "Alertas", "Configuración" y "Auditoría", con el número de solicitudes no terminales y de alertas abiertas en la barra.
- **Fuentes:** [ESP Roles] ("Super-admin de plataforma (el fundador) ... Segunda clave (2FA) obligatoria"); [ESP Etapas] (el asistente no crea cuentas ni escribe contraseñas: la cuenta la crea el fundador); [PIF §4 punto 4] (permisos como dato, no como listas de correos en variables de entorno).
- **Relacionados:** `usuario.es_super_admin`; 00 §9.

#### RF-ADM-002 · Lista de empresas con su uso

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el fundador ve todas las empresas en una tabla con su plan, estado, fechas y uso, para detectar a quién llamar, quién está creciendo y quién se está yendo. La lista muestra conteos y fechas, nunca datos comerciales.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El panel de plataforma debe mostrar por cada empresa no eliminada: nombre de fantasía, RUT (con la marca "RUT repetido" si otra empresa no eliminada tiene el mismo), plan, estado, fecha de alta (`creado_en`), última actividad (fecha y "hace <n> días"), sucursales, usuarios y productos como uso y límite, cargas de los últimos 30 días corridos por estado (aceptadas, rechazadas y en cuarentena) con la fecha de la última aceptada, consumo de IA del mes (USD y porcentaje del tope), última corrida (estado y fecha de datos), estado de la solicitud abierta, número de alertas abiertas y acceso de soporte vigente (alcance y vencimiento).
  2. **CA2 (ubicuo).** El panel de plataforma debe filtrar por plan, estado, origen de alta, con alertas abiertas, con solicitud abierta, sobre algún límite y "sin actividad hace al menos <n> días corridos" (n lo escribe el fundador); buscar por nombre de fantasía, razón social, RUT o correo de un Administrador (este último resuelto con la función de puerta `app.buscar_usuario_por_correo`, 07 §3.3.4); y ordenar por cualquier columna.
  3. **CA3 (ubicuo).** El panel de plataforma debe ordenar por defecto primero las empresas con más alertas abiertas y, a igualdad, la última actividad más antigua.
  4. **CA4 (ubicuo).** El panel de plataforma debe calcular cada valor solo con `resumen_empresa` (06 RF-SEG-006) y las demás tablas visibles en el alcance plataforma (07 RF-API-016.CA2), que el trabajador actualiza dentro del contexto de cada empresa (06 RF-SEG-006.CA4), y nunca debe leer tablas comerciales; mientras `resumen_empresa.actualizado_en` tenga más de 60 minutos, debe mostrar "Resumen actualizado al dd-mm-aaaa HH:MM" (06 RF-SEG-006.CA6).
  5. **CA5 (ubicuo).** El panel de plataforma no debe mostrar ni devolver por la API de esta lista nombres o códigos de productos, proveedores ni clientes, cantidades, montos de ventas, stock, OC ni contenido de conversaciones (RNF-ADM-001).
  6. **CA6 (opcional).** Donde el fundador active "Mostrar eliminadas", el panel de plataforma debe listar el registro mínimo de cada empresa eliminada (id, fecha de alta, fecha de eliminación y quién lo pidió).
- **Fuentes:** [ESP Roles] ("panel con todas las empresas (plan, estado, fecha de alta, ultima actividad, uso de productos, sucursales, cargas e IA)"; "Por defecto no ve datos comerciales, solo resúmenes"); 06 RF-SEG-006 (el panel se alimenta solo de tablas de plataforma y de `resumen_empresa`).
- **Relacionados:** RF-PLAT-013, RF-PLAT-062; entidad `resumen_empresa` (00 §5.1; contenido pedido a 06 en §6.2).

#### RF-ADM-003 · Ficha de una empresa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** la ficha reúne todo lo que el fundador necesita para atender a una empresa sin ver sus datos comerciales: identificación, contactos de sus Administradores, plan e historia, uso, salud de cargas y cálculos, IA, solicitudes, alertas y accesos de soporte, más las acciones disponibles.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El panel de plataforma debe mostrar en la ficha: identificación (nombre de fantasía, razón social, RUT, rubro, sistema de ventas, origen de alta, estado, motivo de suspensión si aplica y fecha de borrado programado si aplica); los Administradores (nombre, correo, 2FA y último acceso), leídos con la función de puerta `app.administradores_de_empresa(p_empresa_id)` (07 §3.3.4), y la cantidad de Compradores y Encargados.
  2. **CA2 (ubicuo).** El panel de plataforma debe mostrar el plan asignado vigente y su historia (plan, desde, hasta, precio acordado, forma de cobro, límites propios, quién lo activó y motivo), y el uso de cada límite (C6).
  3. **CA3 (ubicuo).** El panel de plataforma debe mostrar las cargas del mes en curso y del anterior por tipo y estado, la fecha de la última carga aceptada por tipo y por sucursal (código y nombre de la sucursal), y las últimas 10 corridas con tipo, estado, fecha de datos, inicio, término, intento y código de error, sin datos comerciales en el error; y el color de la insignia de salud de datos, la fecha de los últimos datos aceptados y el estado de la línea base (04 RF-IND-016) [PROPUESTA].
  4. **CA4 (ubicuo).** El panel de plataforma debe mostrar el consumo de IA del mes en curso y de los 6 meses anteriores con las métricas y el desglose por función y modelo de 05 RF-ABA-112.CA1 y CA2, y todas las solicitudes, alertas y accesos de soporte de la empresa con sus estados y fechas.
  5. **CA5 (ubicuo).** El panel de plataforma debe ofrecer, según el estado de la empresa: suspender o reactivar, programar o cancelar el borrado, cambiar a Gratis, cambiar condiciones, registrar una solicitud, pedir o terminar un acceso de soporte, entrar en modo soporte y reenviar la invitación del primer Administrador.
  6. **CA6 (ubicuo).** El panel de plataforma debe mostrar las acciones de plataforma sobre la empresa (RF-ADM-050) en una pestaña "Historia".
  7. **CA7 (ubicuo).** El panel de plataforma debe tomar los datos de CA1 a CA4 solo de `resumen_empresa` y sus tablas hijas de solo lectura en el alcance plataforma (§6.2), de las tablas visibles en ese alcance y de la función de puerta de CA1, como dice RF-ADM-002.CA4; nunca debe abrir `sucursal`, `carga_archivo`, `corrida_motor` ni `consumo_ia` al contexto de plataforma, y `membresia` solo en lectura y solo para los Administradores y los conteos de roles (06 RF-SEG-006.CA1; 07 RF-API-016.CA2).
- **Fuentes:** [ESP Roles]; [ESP Arquitectura] ("calculo fallido ... alerta al fundador"); 06 RF-SEG-006; 05 RF-ABA-112 (métricas de IA del panel).
- **Relacionados:** RNF-ADM-001; §6.2.

#### RF-ADM-005 · Configuración de planes

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el fundador cambia límites, funciones y precio de lista de cada plan desde el panel. Cada cambio crea una versión nueva y rige desde la siguiente petición; antes de guardar ve a qué empresas afecta.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El panel de plataforma debe mostrar Gratis y Pago con los valores de su versión vigente (RF-PLAT-060.CA1), la fecha `vigente_desde` y quién hizo el último cambio.
  2. **CA2 (por evento).** Cuando el super-admin va a guardar un cambio que baja un límite, el panel de plataforma debe mostrar antes "Con este cambio, <n> empresas quedan sobre el límite de <recurso>." con su lista, y pedir confirmación si n > 0.
  3. **CA3 (por evento).** Cuando el super-admin guarda, Abasto debe crear una versión nueva del plan con `vigente_desde` = ahora, sin modificar la anterior, y registrar `plan.version_creada` con antes y después.
  4. **CA4 (no deseado).** Si un límite de sucursales, usuarios o productos no es un entero ≥ 1, el tope de IA no es un número ≥ 0, o el precio de Pago no es un entero ≥ 0 o vacío, entonces el panel de plataforma debe rechazar el guardado indicando el campo.
  5. **CA5 (ubicuo).** El panel de plataforma no debe permitir cambiar el precio de Gratis (siempre 0), borrar un plan ni crear planes con otro `codigo`.
  6. **CA6 (ubicuo).** Abasto no debe cambiar el `precio_acordado_clp` de ninguna empresa al cambiar el precio de lista, ni aplicar un cambio de límite a las empresas que tienen un límite propio en esa clave.
- **Fuentes:** [ESP Planes] ("Limites y precios guardados como configuracion, sin tocar codigo"); [EXP §10.3] requisito 4 (precio predecible); [PIF §3 punto 12] (versionar en vez de sobrescribir).
- **Relacionados:** `plan`; RNF-PLAT-001.

#### RF-ADM-006 · Configuración de plataforma

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el fundador cambia los valores de plataforma (enlace de agenda, correo de contacto, umbrales de alertas, vigencias, versión de los términos y los valores de plataforma de otros capítulos) sin tocar código. Cada cambio queda versionado y registrado.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El panel de plataforma debe listar cada clave de `configuracion_plataforma` con su valor vigente, unidad, descripción en palabras, `vigente_desde` y quién la cambió, incluidas las de §5.3 de este capítulo y las de nivel P de 00 §8 que son de otros capítulos.
  2. **CA2 (por evento).** Cuando el super-admin guarda un valor, Abasto debe crear una fila nueva con `vigente_desde` = ahora sin borrar la anterior, registrar `configuracion_plataforma.cambiada` con antes y después, y usar el valor nuevo desde la siguiente petición.
  3. **CA3 (no deseado).** Si el valor no cumple su tipo (entero en su rango, URL que empieza con `https://` para `enlace_agenda_externa`, correo válido para `correo_contacto_plataforma`, texto no vacío para `terminos_version_vigente`), entonces el panel de plataforma debe rechazar el guardado indicando la regla.
  4. **CA4 (ubicuo).** Abasto no debe cambiar los `vence_en` ni los `eliminacion_programada_en` ya fijados cuando cambia una vigencia (invitaciones, accesos de soporte, borrado).
  5. **CA5 (por evento).** Cuando se instala Abasto en un ambiente, Abasto debe cargar con los datos iniciales de la instalación los valores por defecto de 00 §8 y de §5.3, con `correo_contacto_plataforma` = el correo exclusivo que crea el fundador antes de programar [08, cuentas] y `enlace_agenda_externa` vacío.
- **Fuentes:** [ESP Planes] (enlace de agenda externo; configuración sin tocar código); 00 §5.1 (`configuracion_plataforma`) y §8.6.
- **Relacionados:** claves nuevas de §5.3.

### 3.11 Alertas de plataforma

#### RF-ADM-030 · Generación y cierre de alertas de plataforma

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** Abasto le avisa al fundador cuando una empresa necesita atención (dejó de cargar, sus cálculos fallan, llegó al tope de IA o a un límite, pidió su borrado o el borrado falló) y cuando la plataforma la necesita (faltan feriados o el precio de un modelo de IA, la cola se atrasa, un respaldo falla, el disco o el gasto de IA suben, o Claude se queda sin saldo). Este capítulo maneja todos los tipos con las mismas reglas: una sola alerta abierta por tipo y empresa (o por tipo, si no tiene empresa), y cierre automático cuando el problema desaparece [PROPUESTA].
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El panel de plataforma debe manejar estos tipos de alerta de empresa, cada uno con su apertura y su cierre: `sin_carga` (se abre según RF-ADM-031; se cierra con una carga aceptada), `corrida_fallida` (se abre con `corrida.fallida`; se cierra con la siguiente corrida diaria o manual exitosa), `tope_ia` (se abre con `ia.tope_alcanzado`; se cierra al empezar el mes o si el tope sube sobre el consumo), `limite_alcanzado` (se abre con `empresa.limite_alcanzado`; se cierra cuando el uso queda bajo el límite), `borrado_solicitado` (se abre al pasar a `por_eliminar`; se cierra al cancelar o al eliminarse) y `borrado_fallido` (se abre con `empresa.borrado_fallido`; se cierra al eliminarse).
  2. **CA2 (ubicuo).** El panel de plataforma debe manejar además, con `empresa_id` nulo cuando la condición no es de una empresa, los tipos que abren otros capítulos: `feriados_faltantes` (02 RF-DAT-021.CA4; se cierra al cargar los feriados del año siguiente), `precio_ia_faltante` (05 RF-ABA-090.CA4; se cierra al cargar en `precio_modelo_ia` el precio de ese modelo), y `cola_atrasada`, `respaldo_fallido`, `disco_alto`, `ia_sin_saldo` y `gasto_ia_alto` (06 RF-OPS-006; cada una se cierra cuando su condición de 06 deja de cumplirse: espera de la cola bajo `cola_espera_alerta_minutos`, un respaldo exitoso, disco bajo el 80%, una llamada exitosa a Claude o el inicio de un mes nuevo, respectivamente). Maneja también `correo_oc_pausado`, que es de una empresa (04 RF-COM-024.CA4: se abre al pausarse el envío de OC por correo y se cierra cuando el super-admin presiona "Reanudar el envío de OC por correo" en la alerta, acción auditada `empresa.correo_oc_reanudado` que deja `empresa.correo_oc_pausado_en` en nulo).
  3. **CA3 (por evento).** Cuando ocurre la condición de apertura y no hay una alerta `abierta` de ese tipo para esa empresa (o con `empresa_id` nulo, si no tiene empresa), el panel de plataforma debe crear la `alerta_plataforma` `abierta` con tipo, empresa (o ninguna), detalle y `abierta_en`, y avisar al super-admin (bandeja y correo según §7.2).
  4. **CA4 (por evento).** Cuando ocurre otra vez la condición con una alerta ya abierta del mismo tipo y la misma empresa (o sin empresa), el panel de plataforma debe actualizar su detalle, `ultima_ocurrencia_en` y `ocurrencias`, sin un aviso nuevo.
  5. **CA5 (por evento).** Cuando se cumple la condición de cierre, el panel de plataforma debe pasar la alerta, como acción del sistema, a `atendida` con `atendida_en`, `atendida_por` vacío y la nota "Se resolvió sola".
  6. **CA6 (ubicuo).** El panel de plataforma no debe incluir datos comerciales en el detalle de una alerta: solo fechas, conteos, códigos de error y valores de uso y límite.
- **Fuentes:** [ESP Roles] ("ve alertas (por ejemplo una empresa que dejo de cargar datos)"); [ESP Arquitectura] ("calculo fallido se reintenta, conserva el ultimo resultado bueno y alerta al fundador"); 00 §5.1 (`alerta_plataforma` y sus tipos) y §10.3; 02 RF-DAT-021.CA4; 05 RF-ABA-090.CA4; 06 RF-OPS-006.
- **Relacionados:** `alerta_plataforma`; tipos `limite_alcanzado`, `borrado_solicitado`, `borrado_fallido` (01), `feriados_faltantes` (02), `precio_ia_faltante` (05), `cola_atrasada`, `respaldo_fallido`, `disco_alto`, `ia_sin_saldo`, `gasto_ia_alto` (06); transición `abierta → atendida` por el sistema (nueva).

#### RF-ADM-031 · Alerta de empresa sin cargas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** si una empresa lleva varios días hábiles sin cargas aceptadas, el fundador recibe una alerta para llamarla antes de que deje de usar Abasto. También alerta a las empresas que se registraron y nunca cargaron datos.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando corre la evaluación diaria de alertas (una tarea diaria del trabajador cuyo horario fija 06), el trabajador debe contar, para cada empresa `activa`, los días hábiles del calendario de la empresa [02, calendario] posteriores a la fecha de su última carga aceptada (aunque después haya quedado `reemplazada`) [02, última carga aceptada] y hasta hoy inclusive.
  2. **CA2 (por evento).** Cuando ese conteo es ≥ `alerta_sin_carga_dias_habiles` (5), el trabajador debe emitir `empresa.sin_carga` y abrir o actualizar la alerta `sin_carga` con el número de días hábiles y la fecha de la última carga aceptada.
  3. **CA3 (opcional).** Donde la empresa nunca haya tenido una carga aceptada, el trabajador debe contar desde la fecha de `creado_en` y poner "Nunca cargó datos" en el detalle.
  4. **CA4 (por estado).** Mientras la empresa esté `suspendida` o `por_eliminar`, el trabajador no debe evaluar esta alerta.
  5. **CA5 (por evento).** Cuando se acepta una carga de la empresa, el panel de plataforma debe cerrar su alerta `sin_carga` abierta (RF-ADM-030.CA5).
- **Fuentes:** [ESP Roles]; 00 §8.6 (`alerta_sin_carga_dias_habiles` [PROPUESTA]); [EXP §10.3] (queja recurrente: "datos que dejan de actualizarse").
- **Relacionados:** evento `empresa.sin_carga`; 00 §11 punto 11.

#### RF-ADM-032 · Bandeja de alertas

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el fundador revisa las alertas, entra a la ficha de cada empresa (o a la sección de la plataforma que corresponde, si la alerta no es de una empresa) y marca como atendidas las que ya resolvió.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El panel de plataforma debe mostrar las alertas `abierta` (por defecto) y `atendida`, filtrables por tipo y por empresa (con la opción "Plataforma" para las que no tienen empresa), con tipo en palabras ("Sin cargas", "Cálculo fallido", "Tope de IA", "Límite alcanzado", "Borrado pedido", "Borrado fallido", "Faltan feriados", "Falta el precio de un modelo de IA", "Cola de cálculo atrasada", "Respaldo fallido", "Disco de la base casi lleno", "Claude sin saldo", "Gasto de IA alto", "Correo de OC pausado"), empresa (o "Plataforma"), detalle, fecha de apertura, última ocurrencia y número de ocurrencias.
  2. **CA2 (por evento).** Cuando el super-admin marca una alerta como atendida con una nota opcional, el panel de plataforma debe pasarla a `atendida` con `atendida_por`, `atendida_en` y la nota, y registrar `alerta_plataforma.atendida`.
  3. **CA3 (por evento).** Cuando la condición de una alerta atendida a mano vuelve a ocurrir, el panel de plataforma debe abrir una alerta nueva.
  4. **CA4 (ubicuo).** El panel de plataforma debe enlazar cada alerta de empresa a la ficha de su empresa, `feriados_faltantes` a `/plataforma/feriados` (02 RF-DAT-021.CA1), `precio_ia_faltante` y `gasto_ia_alto` a "Configuración" (RF-ADM-006), y las demás sin empresa a su detalle en la propia bandeja.
- **Fuentes:** [ESP Roles]; 00 §6.8 (`alerta_plataforma`: `abierta → atendida`); 00 §5.1 (tipos de `alerta_plataforma`).
- **Relacionados:** RF-ADM-030.

### 3.12 Acceso de soporte

#### RF-ADM-040 · Pedir un acceso de soporte

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** para ver o cambiar datos comerciales de una empresa (por ejemplo, durante la llamada de integración), el fundador pide permiso con un motivo, un alcance y una duración. Los Administradores de la empresa deciden.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el super-admin pide acceso a una empresa `activa` con motivo (10 a 500 caracteres), alcance (`lectura` o `lectura_escritura`) y duración en horas (por defecto `soporte_duracion_defecto_horas` (72)), el panel de plataforma debe crear el `acceso_soporte` en `solicitado` con `solicitado_por`, registrar `acceso_soporte.solicitado` y emitir `acceso_soporte.solicitado`.
  2. **CA2 (no deseado).** Si la duración pedida supera `soporte_duracion_max_dias_corridos` (30) × 24 horas o es menor que 1 hora, entonces el panel de plataforma debe rechazar el pedido con `DURACION_FUERA_DE_RANGO`.
  3. **CA3 (no deseado).** Si la empresa ya tiene un acceso `solicitado` o `autorizado`, entonces el panel de plataforma debe rechazar el pedido con `ACCESO_SOPORTE_VIGENTE` y mostrar el existente.
  4. **CA4 (no deseado).** Si la empresa está `suspendida` o `por_eliminar`, entonces el panel de plataforma debe rechazar el pedido con "No se puede pedir acceso de soporte mientras la empresa esté <estado>." (RF-PLAT-080.CA4 y CA5).
  5. **CA5 (por evento).** Cuando pasan `soporte_solicitud_vigencia_horas` (72) horas sin respuesta, el trabajador debe pasar el acceso a `vencido` y emitir `acceso_soporte.terminado`.
- **Fuentes:** [ESP Roles] ("para dar soporte la empresa lo autoriza y queda registrado"); [ESP Planes] (integraciones con acceso de soporte autorizado); 00 §6.6.
- **Relacionados:** `acceso_soporte`; claves `soporte_duracion_defecto_horas`, `soporte_duracion_max_dias_corridos`, `soporte_solicitud_vigencia_horas`; campo `duracion_horas` (nuevo).

#### RF-PLAT-090 · Autorizar, rechazar y revocar el acceso de soporte

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador ve qué pide el equipo de Abasto y por qué, y lo autoriza (pudiendo achicar el alcance o la duración), lo rechaza o lo corta en cualquier momento. También puede dar un acceso directo, sin pedido previo, por ejemplo durante la llamada.
- **Criterios de aceptación:**
  1. **CA1 (por estado).** Mientras haya un acceso `solicitado`, Abasto debe mostrar a los Administradores una franja fija: "El equipo de Abasto pide acceso a los datos de <empresa>: <motivo>. Alcance: <Solo ver | Ver y cambiar>. Duración: <n> horas." con el botón "Revisar", que lleva a "Seguridad › Acceso de soporte".
  2. **CA2 (por evento).** Cuando un Administrador autoriza con un código 2FA vigente, pudiendo bajar el alcance a `lectura` y acortar la duración, Abasto debe pasar el acceso a `autorizado`, fijar `autorizado_por`, `autorizado_en` y `vence_en` = ahora + duración, registrar `acceso_soporte.autorizado` y emitir `acceso_soporte.autorizado`.
  3. **CA3 (por evento).** Cuando un Administrador da un acceso directo con motivo, alcance y duración (dentro de RF-ADM-040.CA2) y un código 2FA vigente, Abasto debe crearlo directamente en `autorizado`.
  4. **CA4 (por evento).** Cuando un Administrador rechaza un acceso `solicitado`, Abasto debe pasarlo a `rechazado` y emitir `acceso_soporte.terminado`.
  5. **CA5 (por evento).** Cuando un Administrador revoca un acceso `autorizado`, Abasto debe pasarlo a `revocado` con `terminado_por` y `terminado_en`, la API debe rechazar desde la siguiente petición todo acceso del super-admin a esa empresa, y Abasto debe emitir `acceso_soporte.terminado`.
  6. **CA6 (ubicuo).** Abasto debe mostrar en "Seguridad › Acceso de soporte" la historia de accesos con estado, alcance, motivo, quién autorizó, vencimiento y el enlace "Ver lo que hizo", que abre la auditoría filtrada por ese `acceso_soporte_id` con todas sus filas: lecturas (`soporte.lectura`), descargas y exportaciones (`soporte.descarga`) y cambios (RF-ADM-041.CA5).
  7. **CA7 (ubicuo).** Abasto debe permitir autorizar, rechazar, dar o revocar accesos solo al Administrador; para los demás roles la API debe responder `SIN_PERMISO`.
- **Fuentes:** [ESP Roles]; 00 §6.6 (autorización directa; `vence_en` por defecto y máximo; revocación en cualquier momento).
- **Relacionados:** RF-PLAT-051.CA4; campos `autorizado_en`, `terminado_en`, `terminado_por` (nuevos).

#### RF-ADM-041 · Modo soporte

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** con un acceso autorizado, el fundador entra a la empresa y ve sus pantallas como un Administrador, solo para mirar o también para cambiar según el alcance. Siempre sabe que está en modo soporte, y todo lo que mira, descarga o cambia queda registrado con ese acceso.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el super-admin elige "Entrar en modo soporte" en la ficha de una empresa con acceso `autorizado` vigente, Abasto debe fijar en su sesión (C7) el `empresa_id` y el `acceso_soporte_id`, abrir la pantalla de inicio del Administrador y registrar `soporte.sesion_iniciada`.
  2. **CA2 (por estado).** Mientras esté en modo soporte, Abasto debe mostrar en todas las pantallas una franja fija "Modo soporte en <empresa> · <Solo ver | Ver y cambiar> · vence el dd-mm-aaaa HH:MM · Salir".
  3. **CA3 (por estado).** Mientras el alcance sea `lectura`, la API debe permitir al super-admin leer lo mismo que un Administrador y rechazar toda escritura con `SOPORTE_SOLO_LECTURA` (06 RF-SEG-007.CA3; 07 RF-API-003).
  4. **CA4 (por estado).** Mientras el alcance sea `lectura_escritura`, la API debe permitir además las acciones marcadas "Soporte LE" en §3.5 y "Con acceso de lectura y escritura" en 00 §9, y nunca aprobar OC, gestionar usuarios, autorizar accesos de soporte, pedir el borrado, usar Abastin ni confirmar propuestas.
  5. **CA5 (ubicuo).** Abasto debe registrar en `auditoria`, con `actor_tipo` = `super_admin` y el `acceso_soporte_id`, una fila `soporte.lectura` por cada petición de lectura en modo soporte (método, ruta, entidad e id, sin el contenido), una fila `soporte.descarga` por cada descarga o exportación, y una fila por cada escritura con su acción (06 RF-SEG-007.CA4).
  6. **CA6 (no deseado).** Si el acceso venció o fue revocado, entonces la API debe rechazar la siguiente petición del modo soporte con `ACCESO_SOPORTE_TERMINADO` y la web debe volver a la ficha con "Tu acceso de soporte a <empresa> terminó.".
  7. **CA7 (por evento).** Cuando el super-admin elige "Salir", Abasto debe quitar la empresa de su sesión, volver al panel y registrar `soporte.sesion_terminada`.
- **Fuentes:** [ESP Roles] ("Por defecto no ve datos comerciales, solo resúmenes; para dar soporte la empresa lo autoriza y queda registrado"); 00 §6.6 y §9; 06 RF-SEG-007 (aplicación técnica y registro de cada lectura).
- **Relacionados:** C7 (`acceso_soporte_id`); RF-PLAT-013.CA2; RF-PLAT-080.CA4 (sin modo soporte en una empresa suspendida); acciones `soporte.lectura` y `soporte.descarga` (§7.1).

#### RF-ADM-042 · Vencimiento y término del acceso de soporte

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** todo acceso termina: vence solo, lo corta la empresa o lo termina antes el fundador. Al terminar, los Administradores reciben un resumen de lo que se hizo.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La API debe tratar como sin acceso todo `acceso_soporte` con `vence_en` ≤ ahora, aunque la tarea del trabajador todavía no haya cambiado su estado.
  2. **CA2 (por evento).** Cuando llega `vence_en` de un acceso `autorizado`, el trabajador debe pasarlo a `vencido` con `terminado_en` y emitir `acceso_soporte.terminado`.
  3. **CA3 (por evento).** Cuando el super-admin elige "Terminar ahora", Abasto debe pasar el acceso a `revocado` con `terminado_por` = el super-admin y emitir `acceso_soporte.terminado`.
  4. **CA4 (ubicuo).** Abasto debe enviar a los Administradores el aviso de `acceso_soporte.terminado` con el texto "El acceso del equipo de Abasto a <empresa> terminó (<vencido | revocado | rechazado>). Revisó <n> pantallas o registros, descargó <d> archivos e hizo <m> cambios." con el enlace a la auditoría filtrada por ese acceso, donde n, d y m son las filas `soporte.lectura`, `soporte.descarga` y de escritura de ese acceso (RF-ADM-041.CA5).
- **Fuentes:** [ESP Roles]; 00 §6.6.
- **Relacionados:** evento `acceso_soporte.terminado` (nuevo).

### 3.13 Auditoría

#### RF-PLAT-100 · Registro de las acciones de este capítulo

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** las acciones importantes de plataforma (configuración, usuarios, planes, suspensiones, borrados y accesos de soporte) quedan en el registro de auditoría con quién, cuándo y qué cambió. El mecanismo, la inmutabilidad y la retención son de 06; aquí va la lista de acciones de este capítulo (§7.1).
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando ocurre una acción de §7.1, Abasto debe escribir una fila en `auditoria` con `instante`, `actor_usuario_id`, `actor_tipo`, `acceso_soporte_id` si aplica, `accion`, `entidad`, `entidad_id`, y `antes` y `despues` con los campos que cambiaron.
  2. **CA2 (ubicuo).** Abasto no debe guardar en `antes` ni en `despues` contraseñas, secretos de 2FA, códigos de respaldo ni tokens de enlaces.
  3. **CA3 (ubicuo).** Abasto debe registrar las transiciones automáticas de este capítulo (vencimientos, efectos de la bajada a Gratis, borrado) con `actor_tipo` = `sistema`.
  4. **CA4 (ubicuo).** Abasto debe registrar con `empresa_id` vacío las acciones sin empresa (configuración de plataforma, planes, cuentas de usuario).
- **Fuentes:** [ESP Arquitectura] ("Auditoria de lo importante (configuracion, aprobaciones, accesos de soporte)"); 00 §1.2 (auditoría: 06 mecanismo, cada capítulo sus acciones); [PIF §2.13.2] y [A:services/auditoria_service.py:1-5] (todo endpoint que cambia algo registra).
- **Relacionados:** `auditoria`; §7.1.

#### RF-PLAT-101 · Pantalla de auditoría de la empresa

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el Administrador lee el registro de su empresa, con las acciones de todos los capítulos, para saber quién cambió qué y qué hizo el equipo de Abasto en modo soporte.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en "Auditoría" las filas de la empresa, de la más nueva a la más antigua, con fecha y hora, quién (nombre y rol; "Equipo de Abasto (soporte)" si `actor_tipo` = `super_admin`; "Abasto (automático)" si es `sistema`; "Abastin" si es `abastin`), la acción en palabras, sobre qué (entidad con su número o nombre) y los cambios como antes → después.
  2. **CA2 (ubicuo).** Abasto debe filtrar la pantalla por rango de fechas, persona, tipo de actor, acción, entidad y acceso de soporte.
  3. **CA3 (ubicuo).** Abasto debe mostrar esta pantalla solo al Administrador y al super-admin con acceso de soporte; para los demás roles la API debe responder `SIN_PERMISO`.
  4. **CA4 (ubicuo).** Abasto debe mostrar cada acción con el texto en palabras que define su capítulo dueño, y con el código de la acción cuando falte ese texto.
- **Fuentes:** [ESP Arquitectura]; 00 §9 ("Ver la auditoría: De su empresa" para el Administrador); [PIF §2.13.2].
- **Relacionados:** RF-PLAT-090.CA6.

#### RF-ADM-050 · Auditoría de plataforma

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el fundador ve el registro de las acciones de plataforma: las suyas, las de configuración y las automáticas de este capítulo. No ve las acciones comerciales de las empresas salvo en modo soporte.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El panel de plataforma debe mostrar las filas de `auditoria` con `empresa_id` vacío completas, y las acciones del super-admin dentro de las empresas (planes, solicitudes, suspensiones, borrados, accesos y sesiones de soporte, restablecimientos de 2FA) solo como resumen, con `app.auditoria_soporte_resumen` (instante, acción, entidad, actor y `acceso_soporte_id`) y sin `antes`, `despues` ni `detalle`, con los filtros de RF-PLAT-101 más el filtro por empresa.
  2. **CA2 (ubicuo).** El panel de plataforma no debe mostrar fuera de un modo soporte vigente filas de acciones de los capítulos 02 a 05, ni `antes`, `despues` o `detalle` de las filas con `empresa_id` no nulo (06 RF-SEG-024.CA4); ese detalle se ve solo dentro de un modo soporte vigente de esa empresa.
- **Fuentes:** [ESP Roles]; 00 §9 ("Ver la auditoría: De plataforma").
- **Relacionados:** RF-ADM-003.CA6.

### 3.14 Avisos y correos

#### RF-PLAT-110 · Bandeja de avisos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada usuario tiene una bandeja con los avisos de los eventos que le tocan, de todas sus empresas. Al abrir un aviso llega a lo que lo causó.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe mostrar en la barra superior un ícono de avisos con el número de avisos no leídos del usuario, que se actualiza sin recargar la página (cada `avisos_refresco_segundos`, 00 §8.6; D26 del plan B1).
  2. **CA2 (ubicuo).** Abasto debe listar los avisos del más nuevo al más antiguo, con texto, empresa, fecha y hora y marca de no leído, con el filtro "Solo no leídos".
  3. **CA3 (por evento).** Cuando el usuario abre un aviso, Abasto debe fijar `leida_en`, cambiar a la empresa del aviso si no es la activa (RF-PLAT-012.CA2) y abrir la entidad enlazada.
  4. **CA4 (por evento).** Cuando el usuario elige "Marcar todo como leído", Abasto debe fijar `leida_en` en todos sus avisos no leídos.
  5. **CA5 (no deseado).** Si el usuario ya no puede ver la entidad del aviso (cambió su rol o sus sucursales, o la membresía está desactivada), entonces Abasto debe mostrar "Ya no tienes acceso a este elemento." sin abrirla.
- **Fuentes:** [PIF §2.12.2] (campanita de notificaciones: NÚCLEO-MVP) y [A:apps/web/components/campanita-notificaciones.tsx:38]; 00 §1.2 (avisos: 01 mecanismo y bandeja).
- **Relacionados:** `notificacion`.

#### RF-PLAT-111 · Envío por correo y preferencias

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada aviso llega también por correo según el evento y la preferencia del usuario. Algunos avisos de seguridad y de cuenta llegan siempre por correo.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando se crea un aviso, Abasto debe enviarlo también por correo si el evento es obligatorio en §7.2, o si su correo por defecto es "Sí" y el usuario no lo apagó, y fijar `enviada_por_correo_en`.
  2. **CA2 (ubicuo).** Abasto debe mostrar en "Preferencias de avisos" los eventos que el rol del usuario puede recibir en alguna de sus empresas, cada uno con la casilla "También por correo"; los obligatorios deben verse marcados y bloqueados con "Este aviso siempre llega por correo.".
  3. **CA3 (ubicuo).** Abasto debe guardar las preferencias por usuario y evento en `preferencia_aviso` y aplicarlas en todas sus empresas.
  4. **CA4 (ubicuo).** Abasto debe enviar todo correo de aviso con el asunto "[Abasto] <texto corto>", el texto del aviso, el nombre de la empresa, el botón "Ver en Abasto" que abre la entidad, y al pie un enlace a las preferencias (salvo en los obligatorios), sin adjuntos.
  5. **CA5 (no deseado).** Si el correo no se puede enviar después de los reintentos de 06, entonces Abasto debe dejar el aviso en la bandeja con `enviada_por_correo_en` vacío y registrar el error en el monitoreo.
- **Fuentes:** [PIF §2.12.2 MEJORA] ("mismo evento → campanita, correo y canal de mensajería según preferencia del usuario"); [ESP Arquitectura] (correo transaccional).
- **Relacionados:** entidad `preferencia_aviso` (nueva); §7.2.

#### RF-PLAT-112 · Agrupación de avisos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** un mismo proceso puede emitir muchos eventos iguales (por ejemplo, varias líneas de OC atrasadas en una corrida). Para no llenar la bandeja, se agrupan en un solo aviso con su cantidad. Nunca hay un aviso por producto.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un mismo proceso (una corrida, una carga o una tarea diaria del trabajador) emite varias veces el mismo evento para el mismo destinatario, Abasto debe crear un solo aviso con `cantidad_agrupada` y un texto resumen (por ejemplo, "12 líneas de 3 OC quedaron atrasadas") que enlace a la lista filtrada.
  2. **CA2 (ubicuo).** Abasto debe agrupar con el identificador del proceso que trae cada evento en su contenido (`corrida_id`, `carga_id` o el de la tarea), que todo emisor debe incluir (C8).
  3. **CA3 (ubicuo).** Abasto debe enviar un solo correo por aviso agrupado.
  4. **CA4 (ubicuo).** Abasto no debe crear avisos por producto.
- **Fuentes:** [PIF §3 punto 13] y [A:services/snapshot_service.py:246-247] ("Notificacion por sucursal ... Agregada, no por producto").
- **Relacionados:** campos `notificacion.cantidad_agrupada` y `notificacion.agrupacion_clave` (nuevos); C8; RF-COM-020.CA4.

#### RF-PLAT-113 · Destinatarios de los avisos

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** cada evento dice a quién avisar en términos de roles (00 §10.3); este requisito fija cómo se traduce eso a personas concretas.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe traducir "Administradores", "Compradores" y "usuarios de la empresa" a las membresías `activa` de la empresa con ese rol (o con cualquier rol); "Encargados del destino" (u origen) a los Encargados activos con esa sucursal en `membresia_sucursal`; y "quien subió" o "quien la creó" a ese usuario si su membresía sigue activa; y, en los eventos de una cuenta (`usuario.2fa_restablecida`, `usuario.cambio_correo_pedido`, `usuario.correo_cambiado`), "Administradores de cada empresa del usuario" a los Administradores activos de cada empresa donde ese usuario tiene una membresía activa, con un aviso por empresa.
  2. **CA2 (ubicuo).** Abasto no debe avisar a la persona que causó el evento con su propia acción en la misma petición (por ejemplo, al Administrador que envía su OC a aprobación).
  3. **CA3 (por estado).** Mientras una membresía esté desactivada o la empresa esté `suspendida` o `por_eliminar`, Abasto no debe crear avisos para esos usuarios, salvo los obligatorios de este capítulo para los Administradores (§7.2).
  4. **CA4 (ubicuo).** Abasto debe entregar los eventos dirigidos al "super-admin" a todos los usuarios con `es_super_admin` = verdadero.
  5. **CA5 (no deseado).** Si un evento no tiene destinatarios después de aplicar CA1 a CA3, entonces Abasto no debe crear ningún aviso.
- **Fuentes:** 00 §10.3 (columna "Avisa a"); [ESP Roles].
- **Relacionados:** RF-PLAT-042.

#### RF-PLAT-114 · Correos de cuenta

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** algunos correos no son avisos de un evento de negocio sino parte de la cuenta: verificación, recuperación, invitación y seguridad. Se envían siempre, sin preferencias, y nunca llevan datos comerciales.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe enviar como correos de cuenta: verificación de correo (RF-PLAT-003), "Ya tienes una cuenta" (RF-PLAT-001.CA3), recuperación de contraseña y contraseña cambiada (RF-PLAT-005, RF-PLAT-006), invitación (RF-PLAT-030), 2FA activada, desactivada o restablecida (RF-PLAT-050, RF-ADM-043), cambio de correo (enlace de confirmación a la dirección nueva, aviso con "No fui yo" a la anterior y cambio aplicado a ambas, RF-ADM-044), confirmación de solicitud de plan Pago (RF-PLAT-070.CA2), borrado programado y ejecutado (RF-PLAT-081.CA4, RF-PLAT-083.CA4) y cuenta eliminada (RF-PLAT-008.CA5, RF-PLAT-083.CA3).
  2. **CA2 (ubicuo).** Abasto debe escribir los correos de cuenta en español de Chile con tuteo, sin datos comerciales y con enlaces de un solo uso con la vigencia de su requisito.
  3. **CA3 (no deseado).** Si un correo de cuenta no se puede enviar, entonces Abasto debe registrar el error en el monitoreo y mostrar al usuario el mensaje de falla de su requisito cuando lo tenga.
- **Fuentes:** [ESP Arquitectura] ("correo transaccional"); 00 §3.7.
- **Relacionados:** envío técnico en 06.

---

## 4. Requisitos no funcionales propios

#### RNF-PLAT-001 · Configuración que rige sin desplegar código

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los valores de planes, planes asignados y `configuracion_plataforma` se leen de la base, de modo que un cambio guardado en el panel rige sin un despliegue.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el super-admin cambia `limite_usuarios` de Gratis de 2 a 3, la API debe aceptar la tercera invitación de una empresa Gratis sin límite propio en su siguiente petición, sin desplegar código.
  2. **CA2 (opcional).** Donde la API guarde en caché valores de plan o de plataforma, la API debe invalidar esa caché en la misma operación que guarda el cambio.
- **Fuentes:** [ESP Planes] ("sin tocar codigo").
- **Relacionados:** RF-ADM-005, RF-ADM-006, RF-PLAT-061.CA8.

#### RNF-PLAT-002 · Verificaciones de unicidad y límite sin carreras

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** dos peticiones simultáneas no pueden pasarse de un límite ni romper una regla de "a lo más uno" o "al menos uno".
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando llegan a la vez dos invitaciones a una empresa con `uso` = `limite` − 1, la API debe aceptar exactamente una y rechazar la otra con `LIMITE_PLAN_EXCEDIDO`.
  2. **CA2 (por evento).** Cuando dos Administradores, siendo los únicos dos, se desactivan mutuamente a la vez, la API debe dejar al menos uno activo.
  3. **CA3 (ubicuo).** La API debe garantizar con la misma técnica que haya a lo más una bodega central activa por empresa, una solicitud de plan no terminal por empresa, un acceso de soporte `solicitado` o `autorizado` por empresa y un `cambio_correo` `pendiente` por usuario.
- **Fuentes:** 00 §6.8 ("Nunca puede quedar una empresa sin un Administrador activo"); 00 §11 punto 7.
- **Relacionados:** RF-PLAT-063.CA1.

#### RNF-PLAT-003 · Matriz de permisos única y probada

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** los permisos viven en una sola tabla en el código, de la que salen las verificaciones de la API y el menú, y una prueba automática recorre todas las rutas con todos los roles.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe leer en la API y en la web los permisos de una única tabla de permisos por acción y rol (incluidos SA sin acceso, Soporte L y Soporte LE), sin reglas de permiso escritas en otros lugares.
  2. **CA2 (ubicuo).** La API debe pasar en cada cambio, como puerta de publicación [06, puertas de publicación], una prueba automática que llama cada ruta con cada rol y verifica que la respuesta coincide con §3.5 y 00 §9.
- **Fuentes:** [ESP Arquitectura] (pruebas automáticas en cada cambio que bloquean la publicación); [PIF §1.2 MEJORA] (roles como dato).
- **Relacionados:** RF-PLAT-040.

#### RNF-ADM-001 · Panel sin datos comerciales por defecto

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** el panel del fundador muestra solo resúmenes. Esto se garantiza con esquemas de respuesta cerrados y con una prueba automática, no solo con cuidado al programar.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La API debe construir toda respuesta bajo `/api/v1/plataforma/` fuera del modo soporte con un esquema que enumera sus campos permitidos (identificación, contactos de Administradores, plan, estados, fechas, conteos, uso, consumo de IA y códigos de error).
  2. **CA2 (por evento).** Cuando corre la prueba automática con una empresa sembrada con textos marcadores en productos, proveedores, ventas, OC y conversaciones, la API no debe devolver esos marcadores en ninguna respuesta del panel.
- **Fuentes:** [ESP Roles] ("Por defecto no ve datos comerciales, solo resumenes").
- **Relacionados:** RF-ADM-002.CA5, RF-ADM-003.

---

## 5. Datos que usa y produce

### 5.1 Entidades canónicas que usa

| Entidad (00 §5) | Uso en este capítulo |
|---|---|
| `empresa` | Crea, edita, cambia de estado y borra (RF-PLAT-010, 011, 080 a 083; RF-ADM-004, 020, 021) |
| `sucursal` | Crea, edita, cambia de rol, desactiva y elimina (RF-PLAT-020 a 022) |
| `usuario` | Registro, perfil, 2FA, baja, super-admin, cambio de correo asistido (RF-PLAT-001 a 008, 050, 051; RF-ADM-001, 043, 044) |
| `membresia`, `membresia_sucursal` | Roles y alcance (RF-PLAT-031, 033, 034, 042) |
| `invitacion` | RF-PLAT-030 a 032 |
| `plan`, `plan_asignado` | RF-PLAT-060 a 066; RF-ADM-005, 012 a 014 |
| `solicitud_plan_pago` | RF-PLAT-070, 071; RF-ADM-010 a 012 |
| `acceso_soporte` | RF-PLAT-090; RF-ADM-040 a 042 |
| `auditoria` | Escribe sus acciones (§7.1) y las muestra (RF-PLAT-101, RF-ADM-050) |
| `notificacion` | RF-PLAT-110 a 113 |
| `alerta_plataforma` | RF-ADM-030 a 032 |
| `configuracion_plataforma` | RF-ADM-006 |
| `resumen_empresa` | Única fuente de las métricas de uso, cargas, corridas e IA del panel (RF-ADM-002.CA4, RF-ADM-003.CA7); la escribe el trabajador de 06 dentro del contexto de cada empresa |
| `carga_archivo`, `producto`, `corrida_motor`, `consumo_ia` | El panel no las lee. C6 las cuenta dentro del contexto de la empresa (RF-PLAT-062) y el trabajador las resume en `resumen_empresa` (§6.2) |
| `membresia` | El panel la lee solo en lectura y solo para mostrar los Administradores y los conteos de roles (06 RF-SEG-006.CA1; 07 RF-API-016.CA2) |

### 5.2 Campos funcionales nuevos (para reconciliar en 00 y 07)

| Entidad | Campo | Significado |
|---|---|---|
| `empresa` | `origen_alta` | `autoservicio` o `asistida` (RF-PLAT-010, RF-ADM-004) |
| `empresa` | `sistema_ventas_detalle` | Texto si `sistema_ventas` = `otro` |
| `empresa` | `motivo_suspension`, `motivo_suspension_texto`, `suspendida_en` | Categoría (`falta_de_pago`, `pedido_del_cliente`, `uso_indebido`, `otro`), texto e instante de la suspensión (nombres de 00 §5.1) |
| `empresa` | `eliminacion_programada_en`, `eliminacion_pedida_por`, `eliminacion_pedida_por_tipo` (`administrador`, `super_admin`), `eliminacion_pedida_en`, `estado_antes_de_eliminar`, `eliminada_en` | Borrado programado y su ejecución (RF-PLAT-081 a 083); el tipo es lo que queda en el registro mínimo |
| `empresa` | `correo_oc_pausado_en` | Pausa del envío de OC por correo (04 RF-COM-024.CA4); la borra el super-admin al reanudar (RF-ADM-030.CA2) |
| `empresa` | valores de `rubro` | `distribuidora`, `ferreteria`, `repuestos`, `otro` |
| `empresa` | valores de `sistema_ventas` | `bsale`, `defontana`, `nubox`, `laudus`, `softland`, `random`, `manager`, `odoo`, `otro`, `solo_excel` |
| `sucursal` | `region_codigo` | Una de las 16 regiones de Chile con su código ISO 3166-2:CL (00 §5.1), opcional; la usa 02 para los feriados regionales |
| `usuario` | `terminos_version`, `terminos_aceptados_en` | RF-PLAT-007 |
| `usuario` | `ultima_empresa_id` | Última empresa activa usada (RF-PLAT-012) |
| `usuario` | `eliminado_en` | Baja de la cuenta (RF-PLAT-008) |
| `usuario` | `correo_cambiado_en`, `segundo_factor_restablecido_en` | Instante del último cambio de correo asistido (RF-ADM-044.CA3) y del último restablecimiento de la 2FA (RF-ADM-043.CA2); los usan RF-PLAT-002.CA2, RF-ADM-043.CA6 y RF-ADM-044.CA6 |
| `invitacion` | `invitada_por`, `aceptada_en`, `revocada_por`, `correo_enviado_en`, `correo_error` | RF-PLAT-030 a 032 |
| `plan` | funciones `red_multisucursal`, `abastin_permanente`, `conectores`, `canales_mensajeria`, `cobro_en_linea` | Ya nombradas en 00 §7.1; aquí se fijan sus valores iniciales (RF-PLAT-060.CA3) |
| `plan` | función `onboarding_conversacional` (nueva) | Pedida por 05 RF-ABA-003; Gratis encendida, Pago apagada (RF-PLAT-060.CA3); dada de alta en 00 §7.1 |
| `plan_asignado` | `motivo` | Motivo del cambio que lo creó |
| `solicitud_plan_pago` | `estado_cambiado_en`, `notas_cliente`, `motivo_descarte_texto` | RF-ADM-010; notas que escribe el Administrador (aparte de las `notas` internas) y texto del motivo de descarte. Quien la pidió es `creado_por` (00 §5), no un campo propio |
| `solicitud_plan_pago` | valores de `motivo_descarte` | `no_responde`, `no_califica`, `precio`, `prefiere_gratis`, `retirada_por_cliente`, `otro` |
| `acceso_soporte` | `duracion_horas`, `autorizado_en`, `terminado_en`, `terminado_por` | RF-ADM-040 a 042, RF-PLAT-090 |
| `alerta_plataforma` | `empresa_id` (Ref), `abierta_en`, `ultima_ocurrencia_en`, `ocurrencias`, `atendida_en`, `nota` | RF-ADM-030 a 032 |
| `alerta_plataforma` | tipos | `sin_carga`, `corrida_fallida`, `tope_ia`, `limite_alcanzado`, `borrado_solicitado`, `borrado_fallido` (01); `feriados_faltantes` (02); `precio_ia_faltante` (05); `cola_atrasada`, `respaldo_fallido`, `disco_alto`, `ia_sin_saldo`, `gasto_ia_alto` (06); `correo_oc_pausado` (04), como en 00 §5.1. Los de 02, 05 y 06 pueden tener `empresa_id` nulo (RF-ADM-030.CA2). Nombres en palabras en RF-ADM-032.CA1 |
| `notificacion` | `cantidad_agrupada`, `agrupacion_clave` | RF-PLAT-112 |

**Entidad nueva:** `preferencia_aviso` (`usuario_id`, `evento`, `por_correo`; `empresa_id`: No, porque vale para todas las empresas del usuario). Dueño: 01.

**Entidad nueva:** `cambio_correo` (`usuario_id`, `correo_nuevo`, `motivo`, `estado` (`pendiente → aplicado | cancelado`), `confirmado_nuevo_en`, `confirmaciones` (por empresa: `empresa_id`, Administrador, decisión e instante), `causa_cancelacion` (`no_fui_yo`, `rechazado_administrador`, `enlace_vencido`, `cancelado_super_admin`), `aplicado_en`; quien lo pidió es `creado_por`; `empresa_id`: No, porque es de la cuenta). Dueño: 01 (RF-ADM-044). Los tokens de sus enlaces se guardan solo como hash.

**Transiciones nuevas:** `alerta_plataforma` `abierta → atendida` también por **sistema** cuando la condición desaparece (RF-ADM-030.CA5). `acceso_soporte` `autorizado → revocado` y `solicitado → vencido` también por **sistema** cuando la empresa pasa a `suspendida` o `por_eliminar` (RF-PLAT-080.CA5), para 00 §6.6.

### 5.3 Claves de configuración nuevas (nivel P, `configuracion_plataforma`)

| Clave | Qué controla | Valor por defecto | Unidad |
|---|---|---|---|
| `enlace_agenda_externa` | Enlace que ve el Administrador para agendar la llamada | Vacío hasta que el fundador lo cargue | URL `https://` |
| `correo_contacto_plataforma` | Correo que muestran los mensajes de contacto | El correo exclusivo que crea el fundador [08, cuentas] | correo |
| `contrasena_largo_min` | Largo mínimo de contraseña | 10 [PROPUESTA] | caracteres |
| `verificacion_correo_vigencia_horas` | Vigencia del enlace de verificación | 24 [PROPUESTA] | horas |
| `recuperacion_contrasena_vigencia_minutos` | Vigencia del enlace de recuperación | 60 [PROPUESTA] | minutos |
| `codigos_respaldo_2fa_cantidad` | Códigos de respaldo de la 2FA | 10 [PROPUESTA] | códigos |
| `correo_cambio_espera_horas` | Espera mínima entre el pedido de un cambio de correo asistido y su aplicación, para que la dirección anterior pueda frenarlo (RF-ADM-044.CA3) | 72 [PROPUESTA] | horas |
| `recuperacion_reciente_dias_corridos` | Plazo en que no se combinan un cambio de correo y un restablecimiento de 2FA, y en que Google no se vincula sin contraseña (RF-PLAT-002.CA2, RF-ADM-043.CA6, RF-ADM-044.CA6) | 30 [PROPUESTA] | días corridos |
| `terminos_version_vigente` | Versión vigente de Términos y Política de privacidad | "1" | texto |

Las demás claves de plataforma que usa este capítulo ya están en 00 §8.6: `alerta_sin_carga_dias_habiles`, `soporte_duracion_defecto_horas`, `soporte_duracion_max_dias_corridos`, `soporte_solicitud_vigencia_horas`, `invitacion_vigencia_dias_corridos`, `eliminacion_gracia_dias_corridos`, y los límites de §7.2 (nivel L).

---

#### RF-PLAT-073 · Precios visibles y contratación directa

- **Etapa:** B1 · **Decisión del fundador:** 18-11-2026 (00 §7.2)
- **Descripción:** los planes se muestran con precio en UF + IVA leído de `configuracion_plataforma.precios_planes`; el fundador lo edita en el panel sin tocar código. El cliente contrata directo: 1 sucursal queda activa al confirmar (pago por transferencia que el fundador confirma); Premium (el Multisucursal de antes) y Corporativo piden fecha de puesta en marcha y siguen la integración (RF-PLAT-070). Mensual o anual.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** La portada (`GET /api/v1/precios`, sin sesión, solo `precios_planes` y `enlace_agenda_externa`), `/plan` y el aviso de fin de prueba deben mostrar el precio vigente de cada plan; ningún texto dice "a conversar".
  2. **CA2 (por evento).** Cuando el fundador guarda precios o condiciones (`PUT /api/v1/plataforma/precios`, `plataforma.planes.gestionar`), Abasto debe insertar filas nuevas de `configuracion_plataforma` que rigen desde ese momento y auditar `precios_planes.cambiados` con el antes y el después.
  3. **CA3 (no deseado).** Un precio fuera de 0 a 1.000 UF, un plazo de confirmación fuera de 1 a 60 días o un enlace de agenda sin `https://` se rechazan con 422; nadie que no sea el super-admin cambia precios (403).
  4. **CA4 (por evento).** Cuando el Administrador pulsa "Contratar" (`POST /api/v1/solicitudes_plan_pago/contratar`, también con la prueba vencida) eligiendo plan y mensual o anual, Abasto debe: en **1 sucursal** (hoy no ofrecido en la web), crear la solicitud en `activo`, asignar el plan con cobro por transferencia, mostrar `transferencia_datos` y fijar `transferencia_confirmar_antes_de` = ahora + `transferencia_plazo_confirmacion_dias`; en **Premium** y **Corporativo**, crear la solicitud en `solicitada` y llevar al cliente a agendar altiro su reunión de puesta en marcha en la agenda propia (RF-PLAT-074, decisión del fundador del 20-11-2026), y seguir RF-ADM-011 y RF-ADM-012; con `fecha_puesta_en_marcha` responde 422 (la fecha suelta dejaba la solicitud agendada sin reunión ni recordatorio). La solicitud guarda `periodicidad` y `condiciones` (el precio en UF vigente; la puesta en marcha a pagar es 0 si es anual y el plan la regala). Con otra solicitud abierta, 409 `SOLICITUD_ABIERTA`.
  5. **CA5 (por evento).** Cuando cambia una solicitud o la contratación (contratar, retirar, agendar, integrar, activar, descartar, confirmar la transferencia, suspender, reactivar, bajar de plan, cambiar condiciones), Abasto debe mandar la plantilla `contratacion` a cada super-admin y al cliente (el correo de contacto de la solicitud o los Administradores). El correo sale después de confirmar el cambio; si falla, el cambio se mantiene. TODO(definitiva): por la cola `correo.enviar`.
  6. **CA6 (por estado).** Mientras una transferencia de 1 sucursal pase su plazo sin confirmar, el panel debe mostrar el aviso (`GET /api/v1/plataforma/avisos_contratacion` y la marca `transferencia_atrasada` de la solicitud). El fundador la confirma con `POST /api/v1/plataforma/solicitudes_plan_pago/{id}/confirmar_transferencia` (Rev, Idem; 409 si no hay transferencia por confirmar). TODO(definitiva): alerta de plataforma y correo del trabajador al vencer el plazo.
  7. **CA7 (por evento).** En el panel (solo super-admin, 403 a cualquier otro), `POST /api/v1/plataforma/empresas/{id}/suspender` (motivo de 00 §5; con `otro`, texto) y `/reactivar` (`plataforma.empresas_suspender`; auditados `empresa.suspendida` y `empresa.reactivada`), y `POST /api/v1/plataforma/empresas/{id}/plan` (`plataforma.planes_gestionar`) para bajar de plan (Corporativo → Premium → 1 sucursal; subir es una contratación: 409) o cambiar precio, forma de cobro y límites; lo que no viene queda igual; crea un `plan_asignado` nuevo y audita `empresa.condiciones_cambiadas` con el antes y el después.
  8. **CA8 (ubicuo).** Cambio del fundador del 18-11-2026: la portada y `/plan` ofrecen Gratis (la prueba), Premium y Corporativo; Corporativo dice «A conversar» mientras su precio mensual sea nulo y el fundador lo edita en `/plataforma/precios` junto con Premium. «1 sucursal» queda en la base sin ofrecerse (TODO: lo decide el fundador).

#### RF-PLAT-074 · Agenda propia de la reunión de puesta en marcha

- **Etapa:** B1 (prototipo) · **Decisión del fundador:** 20-11-2026 ("que el usuario al contratar alguno de los planes, altiro pueda agendar la reunión conmigo en el horario que le acomode, y así queda altiro la reunión agendada. En cualquiera de los planes, excepto el gratuito.")
- **Descripción:** al contratar Premium o Corporativo, el Administrador elige la hora de su reunión de puesta en marcha (donde el fundador integra a mano el sistema de ventas y stock) de los horarios libres de una agenda propia de Abasto, sin cuentas externas. Gratis no ve nada de esto. TODO(definitiva): sincronizar con el Google Calendar u Outlook del fundador para bloquear sus horarios ocupados.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando el fundador guarda su disponibilidad en `/plataforma/agenda` (`PUT /api/v1/plataforma/agenda`, `plataforma.planes_gestionar`, Rev): franjas semanales por día (hora de Santiago, sin que se pisen), duración (15 a 240 minutos, 45 por defecto), margen entre reuniones (0 a 120, 15), anticipación mínima (0 a 720 horas, 24) y máxima (1 a 90 días, 21), hasta cuántas horas antes el cliente puede cambiarla (0 a 168, 12), días bloqueados y un enlace fijo de videollamada `https://`, Abasto debe reemplazar la configuración y auditar `agenda.configuracion_cambiada` con el antes y el después. Los feriados nacionales e irrenunciables de `feriado` se saltan solos.
  2. **CA2 (por evento).** Cuando el Administrador contrata Premium o Corporativo, la web debe mostrarle altiro "Agenda tu reunión de puesta en marcha" con los horarios libres (`GET /api/v1/reunion_puesta_en_marcha/horarios`), y al elegir uno (`POST /api/v1/reunion_puesta_en_marcha`) crear la `reunion` `agendada`, pasar la solicitud de `solicitada` a `llamada_agendada` con `fecha_llamada` = el día de la reunión, auditar `reunion.agendada` y mostrar la confirmación con fecha, hora y enlace.
  3. **CA3 (no deseado).** Si el horario ya no está libre (lo tomó otro cliente, también al mismo tiempo, o dejó de estar en la agenda), entonces Abasto debe rechazarlo con 409 `HORARIO_NO_DISPONIBLE` y volver a mostrar los libres. Dos reuniones agendadas nunca se pisan: lo garantiza la base (`ex_reunion_sin_choque`), con el margen incluido.
  4. **CA4 (no deseado).** Si la empresa no tiene una contratación de Premium o Corporativo abierta (Gratis, la prueba o 1 sucursal), entonces `horarios`, agendar, reprogramar y cancelar deben responder 403 `FUNCION_NO_HABILITADA` y la web no debe mostrar nada de la reunión; solo el Administrador agenda (`solicitud_plan.gestionar`; C y E, 403 `SIN_PERMISO`). Una sola reunión agendada por contratación (`uq_reunion_vigente`).
  5. **CA5 (por evento).** Cuando la reunión se agenda, se reprograma o se cancela, Abasto debe mandar al cliente y a cada super-admin la plantilla `contratacion` con los datos y la invitación `.ics` adjunta (`DTSTART`/`DTEND` con `TZID=America/Santiago` y su `VTIMEZONE` sacado de tzdata, `DTSTAMP` en UTC, `UID` estable `reunion-<id>@abasto`, `SEQUENCE` que sube en cada cambio, `METHOD:REQUEST`, y `METHOD:CANCEL` con `STATUS:CANCELLED` al cancelar). El correo sale después de confirmar; si falla, el cambio queda. TODO(definitiva): por la cola `correo.enviar`.
  6. **CA6 (por evento).** Cuando el Administrador reprograma o cancela con al menos `cambio_hasta_horas` de anticipación (después, 409 `CAMBIO_FUERA_DE_PLAZO`; a lo más 3 reprogramaciones por reunión y 3 reuniones canceladas por solicitud, si no 409 `LIMITE_DE_CAMBIOS`), o el fundador lo hace desde `/plataforma/reuniones` con motivo (sin plazo y sin la anticipación mínima), Abasto debe mover o cancelar la reunión, auditar `reunion.reprogramada` o `reunion.cancelada` y, al cancelar, devolver la solicitud a `solicitada`. Al retirar o descartar la solicitud, su reunión agendada se cancela en la misma transacción.
  7. **CA7 (por estado).** Mientras la contratación esté en `solicitada` sin reunión, la web debe mostrar al Administrador un recordatorio en todas las pantallas ("Agenda tu reunión de puesta en marcha") hasta que agende, y la opción en Plan y soporte. 24 horas antes de la reunión, el trabajador (`agenda.recordatorios`, cada 10 minutos) debe mandar el recordatorio por correo con el `.ics` al día, una sola vez (reprogramar lo vuelve a pedir).
  8. **CA8 (ubicuo).** El panel del fundador debe mostrar "Próximas reuniones" (`GET /api/v1/plataforma/reuniones`) con empresa (enlace a su ficha), plan, persona, hora y estado, y el aviso de la próxima en la portada del panel.
- **Fuentes:** decisión del fundador del 20-11-2026; RF-PLAT-073; 00 §6.5 y §6.8.
- **Relacionados:** `agenda_configuracion`, `agenda_franja`, `agenda_bloqueo`, `reunion` (07 §3.4.1); acciones `reunion.agendada`, `reunion.reprogramada`, `reunion.cancelada`, `agenda.configuracion_cambiada`; códigos `HORARIO_NO_DISPONIBLE`, `CAMBIO_FUERA_DE_PLAZO`.

## 6. Interfaces

### 6.1 Lo que define este capítulo

| Interfaz | Contenido |
|---|---|
| C6 Límites y funciones | `funcion_habilitada(empresa, clave)`, `limite(empresa, clave)`, `uso(empresa, clave)` según RF-PLAT-061 y RF-PLAT-062. La verificación al agregar es `uso + n ≤ limite` en la misma transacción (RF-PLAT-063.CA1) |
| Eventos emitidos | `empresa.creada`, `empresa.sin_carga`, `empresa.limite_alcanzado`, `empresa.plan_cambiado`, `empresa.suspendida`, `empresa.reactivada`, `empresa.borrado_programado`, `empresa.borrado_cancelado`, `empresa.borrado_fallido`, `invitacion.aceptada`, `solicitud_plan.creada`, `solicitud_plan.actualizada`, `acceso_soporte.solicitado`, `acceso_soporte.autorizado`, `acceso_soporte.terminado`, `usuario.2fa_restablecida`, `usuario.cambio_correo_pedido`, `usuario.correo_cambiado` (§7.2) |
| Mecanismo de avisos | Bandeja, correo, preferencias, agrupación y destinatarios para los eventos de todos los capítulos (RF-PLAT-110 a 113) |
| `empresa.ultima_actividad_en` | Regla de RF-PLAT-013 |
| Códigos de error | Del catálogo normativo de 07 RF-API-003, con el mismo nombre: `SEGUNDO_FACTOR_REQUERIDO`, `SIN_EMPRESA_ACTIVA` (sin membresía en la empresa), `MEMBRESIA_DESACTIVADA` (membresía desactivada), `SIN_PERMISO`, `SOPORTE_SOLO_LECTURA`, `NO_ENCONTRADO`, `EMPRESA_SUSPENDIDA` y `EMPRESA_POR_ELIMINAR` (con `detalle.estado`), `FUNCION_NO_HABILITADA`, `PRUEBA_VENCIDA`, `CONFLICTO_UNICIDAD` (con `detalle.restriccion`), `LIMITE_PLAN_EXCEDIDO` (con `detalle.clave`, `limite` y `uso`), `TRANSICION_NO_PERMITIDA`. Propios de este capítulo, que 07 agrega a su catálogo con su HTTP: 409 `YA_TIENE_EMPRESA`, `SUCURSAL_UNICA`, `SUCURSAL_CON_PENDIENTES`, `SUCURSAL_CON_DATOS`, `BODEGA_CENTRAL_EXISTE`, `YA_ES_MIEMBRO`, `INVITACION_PENDIENTE_EXISTE`, `INVITACION_NO_VIGENTE`, `ACCION_SOBRE_SI_MISMO`, `ULTIMO_ADMINISTRADOR`, `SOLICITUD_ABIERTA`, `ACCESO_SOPORTE_VIGENTE`, `OPERACION_DE_RECUPERACION_RECIENTE`; 422 `RUT_INVALIDO`, `ENCARGADO_SIN_SUCURSAL`, `CODIGO_2FA_INVALIDO`, `DURACION_FUERA_DE_RANGO`, `NOMBRE_NO_COINCIDE`; 403 `TERMINOS_PENDIENTES`, `CORREO_NO_COINCIDE`, `ACCESO_SOPORTE_TERMINADO`. Del flujo de Better Auth (06): `CREDENCIALES_INVALIDAS`, `CORREO_NO_VERIFICADO`. El formato de error es de 07 |

### 6.2 Lo que consume

| De | Qué | Usado en |
|---|---|---|
| 02 | Conteo de productos no eliminados (C6, en el contexto de la empresa); calendario de la empresa; feriados y su alerta `feriados_faltantes`; rechazo de cargas de sucursales inactivas, de empresas suspendidas y de filas de sucursales ajenas para el Encargado; conducta al exceder `limite_productos` | RF-PLAT-022, 042, 062, 063; RF-ADM-002, 003, 031 |
| 03 | Evento `corrida.fallida`; disparo de corridas según la tabla de 03 RF-MOT-002 (fila 5 ante `empresa.plan_cambiado`; fila 4 ante cambios de sucursal); no iniciar corridas de empresas suspendidas; red apagada si `red_multisucursal` está apagada | RF-PLAT-020, 021, 072, 080; RF-ADM-003, 012, 030 |
| 04 | No enviar correos a proveedores de empresas suspendidas; conducta de traslados y OC al bajar a Gratis | RF-PLAT-072, 080 |
| 05 | Suma mensual de `consumo_ia` (C6, en el contexto de la empresa); métricas de IA del panel (RF-ABA-112); estados del `onboarding` y función `onboarding_conversacional` (RF-ABA-003, RF-ABA-012); eventos `ia.tope_cercano` e `ia.tope_alcanzado`; conducta al tope; no iniciar onboarding en empresas con `origen_alta` = `asistida`; Abastin no llama al modelo para empresas suspendidas; alerta `precio_ia_faltante` | RF-PLAT-041, 062, 066, 080; RF-ADM-003, 004, 030 |
| 06 | `resumen_empresa` (RF-SEG-006), calculado por el trabajador dentro del contexto de cada empresa y leído por el panel sin abrir tablas comerciales, con al menos: uso y límite de sucursales, usuarios y productos; cantidad de Compradores y Encargados; cargas por estado (aceptadas, rechazadas y en cuarentena) de los últimos 30 días corridos y, por tipo y estado, del mes en curso y del anterior; última carga aceptada por tipo y por sucursal (código y nombre); estado y fecha de datos de la última corrida y las últimas 10 corridas (tipo, estado, fecha de datos, inicio, término, intento y código de error); consumo de IA por mes (7 meses), función y modelo con las métricas de 05 RF-ABA-112; estado de la solicitud de plan abierta; color de la insignia de salud de datos y estado de la línea base (04 RF-IND-016) [PROPUESTA]; `actualizado_en`. Además: Better Auth (organizaciones, admin, 2FA), segundo factor también con Google, reautenticación (RF-SEG-012), sesiones y bloqueo por intentos, comando de servidor para super-admin, contexto C7 con `acceso_soporte_id`, RLS, registro de cada lectura en modo soporte (RF-SEG-007.CA4), técnica del borrado y respaldos, envío de correo y reintentos, almacenamiento y retención de la auditoría, monitoreo, textos legales, frecuencia de refresco de la bandeja, horario de la tarea diaria de alertas, alertas técnicas (RF-OPS-006), lectura de los avisos y alertas del super-admin sin acceso a datos comerciales | Todo el capítulo; RF-ADM-002, 003 |
| 07 | Modelo físico, rutas, esquemas, catálogo y formato de error, paginación; funciones de puerta `app.administradores_de_empresa(p_empresa_id)` y `app.buscar_usuario_por_correo(p_correo)` (07 §3.3.4) para la lista de Administradores y la búsqueda por correo del panel | Todo el capítulo; RF-ADM-002.CA2, RF-ADM-003.CA1, RF-ADM-043.CA1 |

### 6.3 Tipos de propuesta sobre entidades de este capítulo (C4)

| Tipo | Qué cambia | Quién puede confirmarla |
|---|---|---|
| `empresa.actualizar_datos` | `razon_social`, `nombre_fantasia`, `rut`, `rubro`, `sistema_ventas`, `sistema_ventas_detalle` | Administrador |
| `sucursal.crear` | Nueva sucursal con código, nombre, región y "vende al público" (verifica el límite al aplicar) | Administrador |
| `sucursal.actualizar` | Nombre, región, "vende al público" o rol `bodega_central` (este último solo con `red_multisucursal`) | Administrador |

La herramienta P11 de 05 crea `empresa.actualizar_datos` (también desde OB01) y la P12 crea `sucursal.crear` y `sucursal.actualizar`. No se aceptan propuestas sobre usuarios, invitaciones, roles, planes, solicitudes, accesos de soporte, suspensión ni borrado.

### 6.4 Pantallas y operaciones (indicativas; las rutas finales las fija 07)

Las rutas de esta tabla son las finales de 07 (RF-API-008 y RF-API-016). Los flujos de cuenta (RF-PLAT-006.CA2, RF-PLAT-008, RF-ADM-043, RF-ADM-044 y RF-ADM-045) se hacen por rutas de la API con funciones de puerta, nunca por rutas de Better Auth, que expone solo la lista cerrada de 06 RF-SEG-033.CA1.

| Pantalla (web) | Operaciones de la API |
|---|---|
| `/registro`, `/entrar`, `/verificar-correo`, `/recuperar-contrasena` | Better Auth, solo las rutas de la lista cerrada de 06 RF-SEG-033.CA1 |
| `/invitacion/{token}` | `POST /api/v1/invitaciones/aceptar` |
| `/crear-empresa` | `POST /api/v1/registro` |
| `/configurar-2fa`, `/perfil` | Better Auth (plugin `twoFactor` y cambio de la propia contraseña, 06 RF-SEG-033.CA1); `PATCH /api/v1/usuarios/yo` (nombre); `POST /api/v1/usuarios/yo/aceptar_terminos`; `GET /api/v1/usuarios/yo/datos`; `POST /api/v1/usuarios/yo/eliminar` |
| `/configuracion/empresa` | `GET`, `PATCH /api/v1/empresa` |
| `/configuracion/sucursales` | `GET`, `POST /api/v1/sucursales`; `PATCH /api/v1/sucursales/{id}` (incluido `activa` para desactivar o reactivar) |
| `/configuracion/usuarios` | `/api/v1/membresias`; `POST …/{id}/desactivar`, `…/{id}/activar`; `/api/v1/invitaciones`; `POST …/{id}/reenviar`, `…/{id}/revocar` |
| `/configuracion/plan` | `GET /api/v1/plan`; `/api/v1/solicitudes_plan_pago`; `POST …/{id}/retirar` |
| `/plan/agendar` (Agenda tu reunión de puesta en marcha) | `GET /api/v1/reunion_puesta_en_marcha`, `…/horarios`; `POST /api/v1/reunion_puesta_en_marcha`, `…/{id}/reprogramar`, `…/{id}/cancelar` (RF-PLAT-074) |
| `/configuracion/seguridad` | `/api/v1/accesos_soporte` (`POST` para la autorización directa); `POST …/{id}/autorizar`, `…/{id}/rechazar`, `…/{id}/revocar`; `POST /api/v1/empresa/solicitar_eliminacion`, `…/cancelar_eliminacion`; `POST /api/v1/exportaciones` con `tipo` = `empresa_completa` (RF-PLAT-081.CA6). Con la empresa `suspendida` o `por_eliminar` siguen permitidas para el Administrador `GET /api/v1/accesos_soporte`, `POST …/{id}/revocar` y `GET /api/v1/auditoria` filtrada por `acceso_soporte_id` (RF-PLAT-080.CA7) |
| `/cambio-correo/{token}` (dirección nueva y "No fui yo"), `/avisos` (confirmación del Administrador) | `POST /api/v1/cambios_correo/confirmar`, `POST /api/v1/cambios_correo/objetar` (token en el cuerpo); `POST /api/v1/cambios_correo/{id}/confirmar`, `…/{id}/rechazar` (Administrador de la empresa) |
| `/auditoria` | `GET /api/v1/auditoria` |
| `/avisos`, `/perfil/avisos` | `/api/v1/notificaciones`; `POST …/{id}/marcar_leida`, `…/marcar_todas_leidas`; `/api/v1/preferencias_aviso` |
| `/plataforma`, `/plataforma/empresas/{id}` | `GET`, `POST /api/v1/plataforma/empresas` (alta asistida); `GET …/{id}/consumo_ia`; `POST …/{id}/reenviar_invitacion`, `…/{id}/suspender`, `…/reactivar`, `…/solicitar_eliminacion`, `…/cancelar_eliminacion`, `…/cambiar_a_gratis`, `…/cambiar_condiciones`, `…/reanudar_correo_oc` |
| `/plataforma/solicitudes` | `/api/v1/plataforma/solicitudes_plan_pago`; `POST …/{id}/agendar`, `…/integrar`, `…/activar`, `…/descartar` |
| `/plataforma/empresas/{id}` (soporte) | `/api/v1/plataforma/accesos_soporte`; `POST …/{id}/terminar`. El modo soporte se usa enviando el encabezado `X-Abasto-Acceso-Soporte` en cada petición (07 RF-API-002.CA3) |
| `/plataforma/agenda` | `GET`, `PUT /api/v1/plataforma/agenda` (RF-PLAT-074.CA1) |
| `/plataforma/reuniones` | `GET /api/v1/plataforma/reuniones`; `GET …/{id}/horarios`; `POST …/{id}/reprogramar`, `…/{id}/cancelar` (RF-PLAT-074.CA6 y CA8) |
| `/plataforma/alertas` | `/api/v1/plataforma/alertas`; `POST …/{id}/atender` |
| `/plataforma/configuracion` | `GET /api/v1/plataforma/planes`; `POST /api/v1/plataforma/planes/{codigo}/versiones/vista_previa`, `POST /api/v1/plataforma/planes/{codigo}/versiones`; `/api/v1/plataforma/configuracion` |
| `/plataforma/usuarios` | `POST /api/v1/plataforma/usuarios/buscar` (correo en el cuerpo, nunca en la URL); `POST …/usuarios/{id}/restablecer_2fa`; `POST …/usuarios/{id}/cambiar_correo` (Idem); `POST …/cambios_correo/{id}/cancelar`; `POST …/usuarios/{id}/bloquear`, `…/{id}/desbloquear` y `…/{id}/revocar_sesiones` (RF-ADM-045). Las tres con funciones de puerta de 07 §3.3.4, nunca con SQL directo; las dos últimas con reautenticación (06 RF-SEG-012) |
| `/plataforma/auditoria` | `GET /api/v1/plataforma/auditoria` |

---

## 7. Auditoría y avisos

### 7.1 Acciones auditadas de este capítulo

| `accion` | Cuándo | Actor |
|---|---|---|
| `empresa.creada` | RF-PLAT-010, RF-ADM-004 | usuario, super_admin |
| `empresa.datos_actualizados` | RF-PLAT-011 | usuario, super_admin (soporte LE) |
| `empresa.suspendida`, `empresa.reactivada` | RF-ADM-020, RF-PLAT-082.CA3 | super_admin |
| `empresa.borrado_programado`, `empresa.borrado_cancelado` | RF-PLAT-081, RF-ADM-021, RF-PLAT-082 | usuario, super_admin |
| `empresa.eliminada` | RF-PLAT-083 | sistema |
| `sucursal.creada`, `sucursal.actualizada`, `sucursal.desactivada`, `sucursal.reactivada`, `sucursal.eliminada` | RF-PLAT-020 a 022, RF-PLAT-072 | usuario, super_admin (soporte LE), sistema |
| `invitacion.creada`, `invitacion.reenviada`, `invitacion.revocada`, `invitacion.aceptada` | RF-PLAT-030 a 032, RF-PLAT-072 | usuario, super_admin (alta asistida), sistema |
| `membresia.rol_cambiado`, `membresia.sucursales_cambiadas`, `membresia.desactivada`, `membresia.reactivada` | RF-PLAT-033, 034, 072 | usuario, sistema |
| `usuario.2fa_activada`, `usuario.2fa_desactivada`, `usuario.2fa_restablecida`, `usuario.codigos_respaldo_regenerados` | RF-PLAT-006, 050, RF-ADM-043, RF-ADM-001. `usuario.2fa_restablecida` va en la auditoría de plataforma y, sin el motivo, en la de cada empresa del usuario (RF-ADM-043.CA5) | usuario, super_admin, sistema |
| `usuario.cambio_correo_pedido`, `usuario.correo_cambiado`, `usuario.cambio_correo_cancelado` | RF-ADM-044. Con ids y sin los correos; `usuario.correo_cambiado` también en la auditoría de cada empresa del usuario (RF-ADM-044.CA4) | super_admin, usuario (Administrador que confirma o rechaza; titular que presiona "No fui yo"), sistema |
| `usuario.contrasena_cambiada`, `usuario.nombre_cambiado`, `usuario.terminos_aceptados`, `usuario.eliminado` | RF-PLAT-005 a 008 | usuario, sistema |
| `usuario.bloqueado`, `usuario.desbloqueado`, `usuario.sesiones_revocadas` | RF-ADM-045 | super_admin |
| `empresa.correo_oc_reanudado` | RF-ADM-030.CA2 (04 RF-COM-024.CA5) | super_admin |
| `usuario.super_admin_otorgado`, `super_admin.inicio_sesion` | RF-ADM-001 | sistema, super_admin |
| `plan.version_creada` | RF-ADM-005 | super_admin |
| `plan_asignado.creado` | RF-ADM-012 a 014 | super_admin |
| `solicitud_plan.creada`, `solicitud_plan.estado_cambiado` | RF-PLAT-070, 071, RF-ADM-011, 012 | usuario, super_admin |
| `acceso_soporte.solicitado`, `acceso_soporte.autorizado`, `acceso_soporte.rechazado`, `acceso_soporte.revocado`, `acceso_soporte.vencido` | RF-ADM-040 a 042, RF-PLAT-090, RF-PLAT-080.CA5 (revocación y vencimiento por suspensión) | usuario, super_admin, sistema |
| `soporte.sesion_iniciada`, `soporte.sesion_terminada` | RF-ADM-041 | super_admin |
| `soporte.lectura` | RF-ADM-041.CA5: una fila por petición de lectura en modo soporte (método, ruta, entidad e id, sin el contenido; 06 RF-SEG-007.CA4) | super_admin |
| `soporte.descarga` | RF-ADM-041.CA5: una fila por descarga o exportación en modo soporte | super_admin |
| `configuracion_plataforma.cambiada` | RF-ADM-006 | super_admin |
| `alerta_plataforma.atendida` | RF-ADM-032 (los cierres automáticos no se auditan: quedan en la propia alerta) | super_admin |

### 7.2 Catálogo de avisos y entrega por defecto

"Obligatorio" = el correo no se puede apagar. Los destinatarios de los eventos de otros capítulos son los de 00 §10.3; aquí se fija la entrega.

| Evento | Emisor | Destinatarios | Correo por defecto | Obligatorio |
|---|---|---|---|---|
| `carga.aceptada` | 02 | Quien subió | No | No |
| `carga.rechazada` | 02 | Quien subió | Sí | No |
| `carga.en_cuarentena` | 02 | Quien subió, Administradores, Compradores | Sí | No |
| `carga.inicial_completa` | 02 | Administradores | Sí | No |
| `datos.antiguos` | 02 | Administradores, Compradores, Encargados de la sucursal | Sí | No |
| `carga.esperando_mapeo` [E2] | 02 | Administradores, Compradores | Sí | No |
| `conector.correo_rechazado` [E2] | 02 | Administradores | Sí | Sí |
| `corrida.exitosa` | 03 | Usuarios de la empresa | No | No |
| `corrida.fallida` | 03 | Usuarios de la empresa; super-admin (alerta `corrida_fallida`) | Sí | No |
| `oc.por_aprobar` | 04 | Administradores | Sí | No |
| `oc.aprobada`, `oc.rechazada` | 04 | Quien la creó | Sí | No |
| `oc.atrasada` | 04 | Compradores, Administradores, Encargados del destino | Sí | No |
| `oc.envio_fallido` | 04 | Quien la envió | Sí | Sí |
| `oc.correo_pausado` | 04 | Administradores; super-admin (alerta `correo_oc_pausado`) | Sí | Sí |
| `oc.recepcion_registrada` | 04 | Quien creó la OC | No | No |
| `oc.recepcion_por_confirmar` | 04 | Encargados del destino; desde el 3.er día hábil, también el encargado de compras y su reemplazo (05 RF-ABA-150); sin Encargado en el destino, el encargado de compras desde el primer día | No | No |
| `traslado.enviado` | 04 | Encargados del destino | Sí | No |
| `traslado.con_diferencia` | 04 | Compradores, Administradores | Sí | No |
| `traslado.atrasado` | 04 | Compradores, Administradores, Encargados del origen y del destino | Sí | No |
| `solicitud.creada` | 04 | Compradores, Administradores | Sí | No |
| `solicitud.resuelta` | 04 | Encargados de la sucursal | Sí | No |
| `linea_base.lista_para_congelar` | 04 | Administradores | Sí | No |
| `propuesta.creada` | 05 | Quien puede resolverla | No | No |
| `proveedor.plazo_mayor` | 03 | Compradores, Administradores | No | No |
| `ia.tope_cercano` | 05 | Administradores | Sí | No |
| `ia.tope_alcanzado` | 05 | Administradores; super-admin (alerta `tope_ia`) | Sí | No |
| `empresa.creada` (nuevo) | 01 | Super-admin | No | No |
| `empresa.sin_carga` | 01 | Super-admin (alerta `sin_carga`) | Sí | No |
| `empresa.limite_alcanzado` (nuevo) | 01 | Administradores; super-admin (alerta `limite_alcanzado`) | Sí | No |
| `empresa.plan_cambiado` (nuevo) | 01 | Administradores | Sí | Sí |
| `empresa.suspendida`, `empresa.reactivada` (nuevos) | 01 | Administradores | Sí | Sí |
| `empresa.borrado_programado` (nuevo) | 01 | Administradores; super-admin (alerta `borrado_solicitado`) | Sí | Sí |
| `empresa.borrado_cancelado` (nuevo) | 01 | Administradores; super-admin | Sí | Sí |
| `empresa.borrado_fallido` (nuevo) | 01 | Super-admin (alerta `borrado_fallido`) | Sí | Sí |
| `invitacion.aceptada` (nuevo) | 01 | Quien invitó | No | No |
| `solicitud_plan.creada` | 01 | Super-admin | Sí | Sí |
| `solicitud_plan.actualizada` (nuevo) | 01 | Administradores si la movió el super-admin; super-admin si la movió un Administrador | Sí | Sí |
| `acceso_soporte.solicitado` | 01 | Administradores | Sí | Sí |
| `acceso_soporte.autorizado` (nuevo) | 01 | Super-admin; los demás Administradores | Sí | Sí |
| `acceso_soporte.terminado` (nuevo) | 01 | Administradores; super-admin | Sí | Sí |
| `usuario.2fa_restablecida` (nuevo) | 01 | Administradores de cada empresa del usuario (RF-PLAT-113.CA1) | Sí | Sí |
| `usuario.cambio_correo_pedido` (nuevo) | 01 | Los demás Administradores de cada empresa donde el usuario es Administrador | Sí | Sí |
| `usuario.correo_cambiado` (nuevo) | 01 | Administradores de cada empresa del usuario | Sí | Sí |
| Apertura de una alerta `feriados_faltantes`, `precio_ia_faltante`, `cola_atrasada`, `respaldo_fallido`, `disco_alto`, `ia_sin_saldo`, `gasto_ia_alto` o `correo_oc_pausado` (RF-ADM-030.CA2) | 02, 04, 05, 06 | Super-admin | Sí | No |

---

## 8. Decisiones abiertas heredadas de 00

Estos valores y comportamientos vienen de 00 §11 marcados [PROPUESTA] o [PENDIENTE]; este capítulo los aplica tal cual hasta que el fundador los confirme.

| 00 §11 | Propuesta | Dónde la aplica |
|---|---|---|
| 2 | Estado `solicitada` en la solicitud de plan de pago | RF-PLAT-070, RF-PLAT-071, RF-ADM-011 |
| 3 | Estado `rechazado` del acceso de soporte; 72 horas por defecto, 30 días como máximo; alcance `lectura` o `lectura_escritura`; solicitud sin respuesta vence a las 72 horas | RF-ADM-040 a 042, RF-PLAT-090 |
| 4 | Estado `por_eliminar` con 14 días de arrepentimiento | RF-PLAT-081 a 083, RF-ADM-021 |
| 5 | Límites de Pago (16 sucursales, 30 usuarios, 50.000 productos) y topes de IA (2 USD Gratis, 30 USD Pago) | RF-PLAT-060.CA3 |
| 6 | Precio del plan Pago | RF-PLAT-060.CA4 (sin precio de lista; se acuerda por empresa en RF-ADM-012) y §11 pregunta 8 |
| 7 | A lo más una bodega central por empresa | RF-PLAT-021.CA3, RNF-PLAT-002.CA3 |
| 11 | Alerta al fundador a 5 días hábiles sin carga aceptada | RF-ADM-031 |
| 14 | Qué pasa al bajar de Pago a Gratis | RF-ADM-013, RF-PLAT-072 (resuelto con la recomendación de §11 pregunta 1) |
| 15 | Cómo se exige la 2FA a un Administrador que entra con Google | RF-PLAT-002.CA5, RF-PLAT-051.CA1 (conducta; la técnica es de 06) |
| — | Vigencia de invitación de 7 días corridos (00 §8.6) | RF-PLAT-030, RF-PLAT-032 |

---

## 9. Trazabilidad

| Decisión del fundador | IDs |
|---|---|
| Multiempresa desde el día 1 [ESP Producto] | RF-PLAT-010, RF-PLAT-012, RF-PLAT-040, RNF-ADM-001 |
| Gratis: 1 sucursal, 2 usuarios, 5.000 productos [ESP Planes] | RF-PLAT-060, RF-PLAT-062, RF-PLAT-063, RF-PLAT-064 |
| Abastin con tope por plan [ESP Planes; ESP Arquitectura] | RF-PLAT-062.CA4, RF-PLAT-066, RF-ADM-030 |
| Pago con bodega central y traslados; red apagada en Gratis [ESP Planes; ESP Motor] | RF-PLAT-021, RF-PLAT-061, RF-PLAT-072 |
| Alta de Pago por llamada, enlace de agenda externo, seguimiento y activación manual [ESP Planes] | RF-PLAT-070, RF-PLAT-071, RF-ADM-004, RF-ADM-010, RF-ADM-011, RF-ADM-012 |
| Cobro por transferencia o factura; en línea en E4 [ESP Planes] | RF-ADM-012.CA1, RF-PLAT-202, RF-PLAT-203 |
| Límites y precios como configuración [ESP Planes] | RF-ADM-005, RF-ADM-006, RF-ADM-014, RNF-PLAT-001 |
| Conservar datos al pasar a Pago [ESP Planes] | RF-ADM-012.CA3, RF-PLAT-072.CA6 |
| Panel del fundador con plan, estado, alta, actividad y uso [ESP Roles] | RF-ADM-001, RF-ADM-002, RF-ADM-003, RF-PLAT-013 |
| Cambiar planes y suspender [ESP Roles] | RF-ADM-012, RF-ADM-013, RF-ADM-014, RF-ADM-020, RF-PLAT-080 |
| Alertas (empresa que dejó de cargar) [ESP Roles] | RF-ADM-030, RF-ADM-031, RF-ADM-032 |
| Solo resúmenes; soporte autorizado y registrado [ESP Roles] | RF-ADM-002.CA4, RF-ADM-003.CA7, RF-ADM-040, RF-ADM-041, RF-ADM-042, RF-PLAT-080.CA4 a CA7, RF-PLAT-090, RNF-ADM-001 |
| 2FA del super-admin y de los Administradores [ESP Roles] | RF-PLAT-050, RF-PLAT-051, RF-ADM-043, RF-ADM-044, RF-PLAT-002.CA2 |
| Roles Administrador, Comprador, Encargado [ESP Roles] | §3.5, RF-PLAT-030 a 034, RF-PLAT-040 a 042 |
| Registro con correo y contraseña o Google; empresa en Gratis [ESP Recorrido] | RF-PLAT-001 a 005, RF-PLAT-010 |
| Para Pago el alta es la llamada [ESP Recorrido] | RF-ADM-004.CA6, RF-PLAT-041.CA2, RF-PLAT-060.CA3 (`onboarding_conversacional` apagada en Pago) |
| Auditoría de lo importante [ESP Arquitectura] | RF-PLAT-100, RF-PLAT-101, RF-ADM-050 |
| Ley 21.719: datos mínimos, política de privacidad, borrado a pedido [ESP Arquitectura] | RF-PLAT-001.CA6, RF-PLAT-007, RF-PLAT-008, RF-PLAT-081 a 083, RF-ADM-021 |
| Correo transaccional [ESP Arquitectura] | RF-PLAT-111, RF-PLAT-114 |
| Pruebas automáticas que bloquean la publicación [ESP Arquitectura] | RNF-PLAT-003, RNF-ADM-001 |
| Etapas 2 a 4 [ESP Etapas] | RF-PLAT-200, RF-PLAT-201, RF-PLAT-202, RF-PLAT-203, RF-ADM-200, RF-ADM-201 |

---

## 10. Etapas posteriores

#### RF-PLAT-200 · Estado de los conectores en "Plan y uso"

- **Etapa:** 2 · **Plan:** Pago
- **Descripción:** cuando lleguen los conectores (primero el genérico de carpeta o correo, después Bsale y Defontana), el Administrador ve en "Plan y uso" cuáles tiene configurados y cuándo trajeron datos por última vez. La configuración del conector la define 02 y se hace en la llamada con acceso de soporte.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde `conectores` esté habilitada para la empresa, Abasto debe mostrar en "Plan y uso" cada conector con su tipo, estado y fecha de la última carga recibida por él [02, conectores].
  2. **CA2 (opcional).** Donde `conectores` no esté habilitada, la API debe rechazar la configuración de conectores con `FUNCION_NO_HABILITADA`.
- **Fuentes:** [ESP Planes] ("conectores automáticos (etapa 2)"); [ESP Etapas]; [EXP §1 punto 15].
- **Relacionados:** función `conectores`.

#### RF-ADM-200 · Conectores en el panel del fundador

- **Etapa:** 2 · **Plan:** Ambos
- **Descripción:** el fundador ve qué empresas tienen conectores y cuáles fallan, para actuar antes de que la empresa deje de tener datos.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El panel de plataforma debe mostrar en la lista y en la ficha el número de conectores por empresa y su estado.
  2. **CA2 (por evento).** Cuando un conector falla según 02, el panel de plataforma debe abrir una alerta de tipo `conector_fallido` con las reglas de RF-ADM-030.
- **Fuentes:** [ESP Etapas]; [ESP Roles].
- **Relacionados:** RF-ADM-030.

#### RF-PLAT-201 · Avisos por WhatsApp y Teams

- **Etapa:** 3 · **Plan:** Pago
- **Descripción:** los mismos eventos de §7.2 pueden llegar también por WhatsApp y, después, por Teams, según la preferencia de cada usuario. La vinculación de la identidad del usuario con el canal y las conversaciones son de 05.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde `canales_mensajeria` esté habilitada y el usuario tenga su canal vinculado [05, canales], Abasto debe agregar en "Preferencias de avisos" la casilla "También por WhatsApp" (y "También por Teams" cuando llegue) para cada evento.
  2. **CA2 (no deseado).** Si el envío por el canal falla, entonces Abasto debe dejar el aviso en la bandeja y en el correo según sus preferencias, y registrar el error en el monitoreo.
- **Fuentes:** [ESP Planes] ("Abastin por WhatsApp y Teams (etapa 3)"); [ESP Etapas]; [PIF §2.12.2 MEJORA].
- **Relacionados:** `preferencia_aviso` (agregar el canal).

#### RF-PLAT-202 · Cobro en línea

- **Etapa:** 4 · **Plan:** Pago
- **Descripción:** el plan Pago se cobra en línea con Flow.cl o Mercado Pago, en vez de transferencia. El alta sigue pasando por la llamada y la activación manual; lo que cambia es la forma de cobro.
- **Criterios de aceptación:**
  1. **CA1 (opcional).** Donde `cobro_en_linea` esté habilitada, el panel de plataforma debe ofrecer `forma_cobro` = `en_linea` al activar o cambiar condiciones, y Abasto debe pedir al Administrador registrar su medio de pago en el proveedor de cobro.
  2. **CA2 (por evento).** Cuando corresponde el cobro mensual, Abasto debe cobrar `precio_acordado_clp` más IVA y registrar el resultado.
  3. **CA3 (no deseado).** Si un cobro falla, entonces Abasto debe avisar a los Administradores y al super-admin (alerta `pago_fallido`), y la suspensión sigue siendo una decisión manual del fundador.
- **Fuentes:** [ESP Planes] ("el cobro en línea llega en la etapa 4"); [ESP Etapas] ("cobro en línea (Flow.cl o Mercado Pago)").
- **Relacionados:** `plan_asignado.forma_cobro` (`en_linea`).

#### RF-PLAT-203 · Factura electrónica

- **Etapa:** 4 · **Plan:** Pago
- **Descripción:** cada cobro emite su factura electrónica a nombre de la empresa cliente. Requiere la SpA del fundador con inicio de actividades en el SII.
- **Criterios de aceptación:**
  1. **CA1 (por evento).** Cuando un cobro queda aprobado, Abasto debe emitir la factura electrónica con la razón social y el RUT de la empresa y dejarla disponible para descargar en "Plan y uso".
  2. **CA2 (no deseado).** Si la factura no se puede emitir, entonces Abasto debe registrar el error, avisar al super-admin y reintentar.
- **Fuentes:** [ESP Etapas] ("factura electrónica"; "una SpA con inicio de actividades en el SII").
- **Relacionados:** RF-PLAT-011 (RUT y razón social).

#### RF-ADM-201 · Pagos en el panel del fundador

- **Etapa:** 4 · **Plan:** Ambos
- **Descripción:** con el cobro en línea, el fundador ve el estado de pago de cada empresa en la lista y en la ficha.
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** El panel de plataforma debe mostrar por empresa en Pago el último cobro (fecha, monto y resultado) y las facturas emitidas.
  2. **CA2 (ubicuo).** El panel de plataforma debe filtrar las empresas con un cobro fallido.
- **Fuentes:** [ESP Etapas].
- **Relacionados:** RF-PLAT-202.

---

## 11. Preguntas abiertas para el fundador

Cada requisito ya está escrito con la recomendación. Si decides otra cosa, se cambian solo los IDs indicados.

| # | Pregunta | Recomendación (usada en el texto) | IDs |
|---|---|---|---|
| 1 | Al bajar una empresa de Pago a Gratis, ¿qué pasa con las sucursales y usuarios que exceden el límite? | Tú eliges con el cliente qué sucursal y qué usuarios quedan activos; el resto queda desactivado, sin borrar nada, y vuelve si regresa a Pago. La bodega central que queda sola pasa a ser sucursal normal | RF-ADM-013, RF-PLAT-072 |
| 2 | Mientras integras a un cliente nuevo de Pago (estado `integrando`), ¿la empresa ya tiene las funciones de Pago? | Sí: así puedes crear sus sucursales, la bodega central y sus rutas durante la llamada. Si la solicitud se descarta, vuelve a Gratis con la regla de la pregunta 1 | RF-PLAT-061.CA5, RF-ADM-011.CA4, CA6 |
| 3 | ¿Una persona puede pertenecer a varias empresas? | Sí, por invitación, con un selector de empresa. Pero solo puede crear una empresa por autoservicio si todavía no pertenece a ninguna, para evitar empresas Gratis repetidas | RF-PLAT-010.CA5, RF-PLAT-012 |
| 4 | ¿Qué método de 2FA se acepta? | Solo app de códigos (por ejemplo, Google Authenticator) más 10 códigos de respaldo. Un código por correo es más cómodo, pero si alguien entra a tu correo tendría las dos claves | RF-PLAT-050 |
| 5 | ¿Un Administrador que entra con Google también da su segundo factor? | Sí, siempre. La forma técnica la resuelve 06 | RF-PLAT-002.CA5, RF-PLAT-051.CA1 |
| 6 | ¿Largo mínimo de contraseña? | 10 caracteres y que no sea igual al correo | RF-PLAT-001.CA4 |
| 7 | ¿Qué productos cuentan para el límite de 5.000? | Todos los del maestro que no se eliminaron, aunque estén descontinuados. Es simple de explicar y de verificar | RF-PLAT-062.CA3 |
| 8 | ¿Publicamos un precio de lista del plan Pago? | No por ahora: la comparación dice "lo conversamos en la llamada" y el precio se fija por empresa al activar. Cuando lo decidas, se carga en el panel sin tocar código | RF-PLAT-060.CA4, RF-ADM-012 |
| 9 | ¿Tu cuenta de super-admin puede ser también miembro de una empresa (por ejemplo, una de demostración)? | No: usa otro correo para la empresa de demostración. Así tu cuenta de super-admin nunca mezcla datos comerciales con el panel | RF-ADM-001.CA4 |
| 10 | ¿Las alertas se cierran solas cuando el problema desaparece? | Sí, con la nota "Se resolvió sola"; quedan en la historia de la empresa. Vale también para las alertas técnicas de la plataforma, que no son de una empresa | RF-ADM-030.CA2 y CA5 |
| 11 | ¿Quieres una alerta cuando una empresa llega a un límite (señal de venta)? | Sí, además del aviso a sus Administradores | RF-PLAT-063.CA5, RF-ADM-030 |
| 12 | ¿Quieres un aviso en tu bandeja por cada empresa nueva que se registra? | Sí, en la bandeja y sin correo; lo puedes encender en tus preferencias | §7.2 (`empresa.creada`) |
| 13 | ¿El cliente ve el motivo interno de una suspensión? | No: ve un mensaje de contacto. El motivo queda para ti en la ficha | RF-ADM-020.CA2 |
| 14 | ¿Se permite que dos empresas tengan el mismo RUT? | Sí, pero el panel lo marca como "RUT repetido" para que revises si es la misma pyme registrada dos veces | RF-PLAT-011.CA7, RF-ADM-002.CA1 |
| 15 | ¿Un usuario puede cambiar su correo solo? | No en la etapa 1: te escribe y lo cambias tú con el cambio asistido. Para que nadie te engañe por teléfono y se quede con la cuenta de un Administrador, el cambio lo confirma la dirección nueva, la anterior recibe un aviso con "No fui yo", se aplica recién a las 72 horas y, si la persona es Administrador, lo confirma otro Administrador de su empresa. Además, no se puede cambiar el correo y restablecer la 2FA de la misma cuenta dentro de 30 días | RF-PLAT-006.CA6, RF-ADM-044, RF-ADM-043.CA6, RF-PLAT-002.CA2 |
| 16 | ¿Se incluye en la etapa 1 que un usuario pida eliminar su cuenta? | Sí, por la Ley 21.719 que rige desde el 1-12-2026; lo que hizo en la empresa queda como "Usuario eliminado" | RF-PLAT-008 |
| 17 | ¿Se crea una sucursal por defecto al registrar la empresa? | Sí, "Sucursal principal", para poder cargar datos de inmediato; se renombra en el onboarding | RF-PLAT-010.CA2 |
| 18 | ¿El cliente ve su consumo de Abastin en dólares? | No: lo ve como porcentaje de su cupo mensual y la fecha en que se renueva. Tú lo ves en USD | RF-PLAT-065.CA2, RF-ADM-002.CA1 |
| 19 | Al bajar a Gratis, ¿un traslado ya enviado a la sucursal que queda activa se puede seguir recibiendo? | Sí, para que ese stock no quede "en camino" para siempre; el resto de los traslados queda como historia. Las OC ya enviadas a una sucursal que queda inactiva también se pueden recibir o cerrar con faltante | RF-PLAT-072.CA4 y CA5 |
| 20 | Cuando suspendes una empresa o queda por eliminar, ¿sigue vigente el acceso de soporte que te habían dado? | No: se corta solo en ese momento y no puedes pedir otro hasta reactivarla. Sus Administradores pueden seguir viendo qué hiciste con cada acceso | RF-PLAT-080.CA4, CA5 y CA7, RF-ADM-040.CA4 |
| 21 | En modo soporte, ¿queda registrado también lo que solo miras? | Sí: cada pantalla o registro que abres queda en la auditoría de la empresa (sin el contenido), y el resumen que recibe la empresa al terminar dice cuánto revisaste, descargaste y cambiaste | RF-ADM-041.CA5, RF-ADM-042.CA4 |
