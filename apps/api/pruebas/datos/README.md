# Datos de las pruebas automáticas

Aquí viven los datos que usan las pruebas de la API: las dos empresas de las pruebas de aislamiento, sus usuarios, productos y
movimientos. Son inventados; nada viene del prototipo, de un cliente ni de producción (06 RF-PRU-010.CA1 y CA2, 00 §0 regla 9).

## Reglas

- **Nunca por migración.** Una migración de Alembic no escribe datos de prueba, ni al aplicarse en pruebas ni en producción
  (07 RF-BD-029.CA4). Las revisiones de datos solo siembran la referencia de la plataforma (planes, configuración, feriados,
  transiciones).
- **Cada prueba carga lo suyo.** Los datos se crean en fixtures de pytest, dentro de la transacción o de la base temporal de la
  prueba, y desaparecen con ella. Ninguna prueba depende de lo que dejó otra ni de lo que carga `levantar`.
- **Se generan con `infra/seeds/sinteticos.py`**, no se escriben a mano: RUT con dígito verificador correcto, correos
  `usuarioNNNN@abasto.test` y productos como `Producto 0001 · Tornillo 6 mm`. Con una semilla fija el resultado es siempre el mismo.
- **Los conjuntos del ambiente local** (la empresa de B1, G1 y P15 de B4) no son de esta carpeta: se registran en
  `infra/seeds/cargar.py` y `uv run python -m infra.local.levantar` los carga con la semilla `20261101`.
- **Ni el nombre de la empresa ficticia del prototipo ni sus marcas** pueden aparecer aquí ni en ningún archivo del repositorio:
  lo vigila `infra/ci/sin_datos_prototipo.py` con las huellas de `HASHES_PROHIBIDOS`.

## Dónde está en la especificación

La ruta `apps/api/pruebas/datos/` reemplaza a `apps/api/tests/fixtures/` de 07 RF-BD-029.CA4: la decisión 1 del plan de B0
(`docs/plan/2026-11-01-b0-cimientos.md`) deja mandar a las rutas de 06 RF-ARQ-002 sobre las de 07.
