"""Invitaciones y membresías solo por la API; los textos de reautenticación de 01 (Tarea 12 de B1; 06 RF-SEG-033.CA3)."""

import re
from pathlib import Path

import pytest
from utiles_especificacion import criterio_de

from infra.ci.importaciones import llamadas_a_verificar_cupo
from infra.rutas import RAIZ_REPO, RUTAS_CAPITULOS

PROHIBIDAS_EN_LA_WEB = re.compile(
    r"\b(inviteMember|acceptInvitation|createInvitation|cancelInvitation|rejectInvitation|addMember|removeMember|updateMemberRole|createOrganization)\b"
    r"|/organization/(invite-member|accept-invitation|cancel-invitation|reject-invitation|add-member|remove-member|update-member-role|create)"
)


@pytest.mark.criterio("RF-SEG-033.CA3")
def test_invitaciones_y_membresias_solo_por_la_api() -> None:
    # Las pruebas de la web nombran esas rutas a propósito, para comprobar que responden 404; el código de la web no las usa.
    fuentes = [
        p
        for p in (RAIZ_REPO / "apps" / "web" / "src").rglob("*")
        if p.suffix in {".ts", ".tsx"} and not p.name.endswith((".test.ts", ".test.tsx", ".test-d.ts"))
    ]
    assert [
        (p.relative_to(RAIZ_REPO).as_posix(), m.group(0))
        for p in fuentes
        for m in PROHIBIDAS_EN_LA_WEB.finditer(p.read_text(encoding="utf-8"))
    ] == []
    usuarios = {
        (Path(archivo).name, clave)
        for archivo, clave in llamadas_a_verificar_cupo(RAIZ_REPO / "apps" / "api" / "src")
        if clave == "limite_usuarios"
    }
    assert usuarios == {("invitaciones.py", "limite_usuarios"), ("membresias.py", "limite_usuarios")}


@pytest.mark.criterio("RF-PLAT-030.CA1", "RF-PLAT-033.CA2", "RF-PLAT-034.CA4")
def test_01_pide_la_contrasena_y_no_el_codigo_2fa() -> None:
    for id_, ca in (("RF-PLAT-030", "CA1"), ("RF-PLAT-033", "CA2"), ("RF-PLAT-034", "CA4")):
        texto = criterio_de(RUTAS_CAPITULOS["01"], id_, ca)
        assert "código 2FA" not in texto and "reautenticacion_vigencia_minutos" in texto and "C3" in texto, (id_, ca)
