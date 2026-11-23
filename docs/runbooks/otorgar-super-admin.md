# Otorgar la marca de super-admin

Cumple 07 RF-BD-026.CA6, 01 RF-ADM-001.CA1 y CA4 y 06 RF-SEG-009.CA6. Quien lo ejecuta es el fundador, en su propio PC: ninguna ruta de la API puede fijar la marca, y ningún agente crea la cuenta ni escribe su contraseña.

## Antes

1. La cuenta la crea el fundador en la web (correo y contraseña, o Google) y verifica su correo con el enlace que le llega. El correo es de la persona que será super-admin (en local y en pruebas, uno `@abasto.test`).
2. La cuenta no debe pertenecer a ninguna empresa: un super-admin no tiene membresías (01 RF-ADM-001.CA4). Si ya es de una empresa, usa otro correo.
3. `.env` trae `BD_MIGRACIONES_URL`, la URL del rol `abasto_migraciones` (`infra.local.preparar_env` la genera en local). Es la única variable que este comando lee y la única forma de fijar la marca: el rol `abasto_migraciones` es el único que la base deja escribir `role = 'admin'` (`SUPER_ADMIN_SOLO_POR_COMANDO`, decisión 5.2 del plan B1).

## Comando

En Git Bash, desde la carpeta del repositorio:

```bash
uv run --env-file .env abasto-admin otorgar-super-admin <correo>
```

El correo se compara sin importar mayúsculas. El comando hace todo en una transacción: toma un candado, revisa la cuenta, fija `better_auth."user".role = 'admin'` (un disparador copia la marca a `abasto.usuario.es_super_admin`) y escribe una fila de auditoría `usuario.super_admin_otorgado` del sistema, de canal `script`.

## Qué dice cada mensaje

| Mensaje | Qué pasó | Código |
|---|---|---|
| `Listo: <correo> ahora es super-admin (1 de 2).` | La cuenta quedó marcada. El primer número es cuántos super-admin hay ahora y el segundo, el máximo (`super_admin_max`, 2). | 0 |
| `La cuenta <correo> ya era super-admin. No cambié nada.` | La cuenta ya tenía la marca: no se cambió ni se auditó nada. | 0 |
| `No hay una cuenta con <correo>.` | Nadie se registró con ese correo. Revisa que lo escribiste igual que en la web. | 1 |
| `La cuenta <correo> fue eliminada.` | La persona borró su cuenta. Que se registre de nuevo. | 1 |
| `La cuenta <correo> todavía no verifica su correo. Pídele que use el enlace que le llegó.` | Falta el clic en el enlace de verificación. | 1 |
| `La cuenta <correo> pertenece a una empresa, y un super-admin no puede tener membresías. Usa otro correo.` | Tiene una membresía activa en alguna empresa. | 1 |
| `Ya hay 2 cuentas de super-admin, el máximo que permite super_admin_max.` | Se llegó al tope. Cambiarlo es una fila nueva en `configuracion_plataforma`, no un cambio de este comando. | 1 |
| `Falta BD_MIGRACIONES_URL. Corre: uv run --env-file .env abasto-admin otorgar-super-admin <correo>` | El comando no encontró la variable: corre con `--env-file .env` desde la carpeta del repositorio. | 2 |
| `Este comando corre solo con el rol abasto_migraciones (BD_MIGRACIONES_URL).` | La URL es de otro rol (por ejemplo, la de la API). Usa la de `abasto_migraciones`. | 2 |

## Después

- La marca vale desde la siguiente sesión de la persona; si ya tenía una abierta, que cierre sesión y vuelva a entrar.
- Hasta B10 el super-admin no tiene segundo factor (C3): el ingreso queda registrado como `super_admin.inicio_sesion` y la 2FA se exigirá desde B10. Restablecerla también es de B10.
- Una restauración de respaldo que inserte `better_auth."user"` con `role = 'admin'` debe correr con `pg_restore --disable-triggers` (decisión 5.2); se anota en el runbook de B10.
