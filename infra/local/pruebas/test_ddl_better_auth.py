"""Normalización del DDL de Better Auth que compila `apps/web/scripts/ddl-better-auth.mjs` (07 RF-BD-027.CA8)."""

import pytest

from infra.local.ddl_better_auth import normalizar_ddl


@pytest.mark.criterio("RF-BD-027.CA8")
def test_normalizar_ddl_unifica_saltos_y_espacios_finales() -> None:
    crudo = 'create table "a" (id text)  \r\n\r\ncreate index "i" on "a" (id)\r\n\r\n'
    assert normalizar_ddl(crudo) == 'create table "a" (id text)\n\ncreate index "i" on "a" (id)\n'
