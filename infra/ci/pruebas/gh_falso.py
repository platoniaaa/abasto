"""Doble de `gh` para las pruebas de la unión: devuelve el JSON que daría cada comando que lee `leer_estado_pr`.

No habla con GitHub ni exige que haya una sesión de `gh`. Guarda cada llamada en `llamadas` (sin el `gh` inicial).
"""

import json
from collections.abc import Mapping, Sequence

from infra.ci.verificaciones import VERIFICACIONES

SHA_POR_OMISION = "a" * 40


def revision_de(cabeza: str, creada_en: str = "2026-11-02T10:00:00Z", cuerpo: str = "Sin observaciones") -> tuple[str, str]:
    """Un comentario de revisión independiente que nombra la cabeza que revisó, como lo deja la sesión revisora (D4)."""
    return (f"## Revisión independiente\n{cuerpo}\nCabeza: {cabeza}", creada_en)


REVISION = revision_de(SHA_POR_OMISION)


class GhFalso:
    """Un PR con las 9 verificaciones en `SUCCESS`, la etiqueta `revision-aprobada`, una revisión de su cabeza, la rama al día y
    ningún aviso `main-en-rojo`, salvo lo que se le pase. `commits` lleva `committedDate` como GitHub, aunque `unir` no lo lee."""

    def __init__(
        self,
        *,
        sha: str = SHA_POR_OMISION,
        es_borrador: bool = False,
        merge_state: str = "CLEAN",
        behind_by: int = 0,
        ultimo_commit_en: str = "2026-11-02T09:00:00Z",
        comentarios: Sequence[tuple[str, str]] | None = None,
        etiquetas: Sequence[str] = ("revision-aprobada",),
        verificaciones: Mapping[str, str] | None = None,
        avisos_main_en_rojo: Sequence[int] = (),
    ) -> None:
        self.sha = sha
        self.es_borrador = es_borrador
        self.merge_state = merge_state
        self.behind_by = behind_by
        self.ultimo_commit_en = ultimo_commit_en
        self.comentarios = [revision_de(sha)] if comentarios is None else list(comentarios)
        self.etiquetas = list(etiquetas)
        self.verificaciones = dict(verificaciones) if verificaciones is not None else dict.fromkeys(VERIFICACIONES, "SUCCESS")
        self.avisos_main_en_rojo = list(avisos_main_en_rojo)
        self.llamadas: list[tuple[str, ...]] = []

    def __call__(self, args: Sequence[str]) -> str:
        self.llamadas.append(tuple(args))
        orden = tuple(args[:2])
        if orden == ("pr", "view"):
            return json.dumps(
                {
                    "headRefOid": self.sha,
                    "isDraft": self.es_borrador,
                    # `mergeStateStatus` no se pide en `pr view`: sin reglas de rama (D4) no es de fiar.
                    "mergeStateStatus": self.merge_state,
                    "labels": [{"name": nombre} for nombre in self.etiquetas],
                    "comments": [{"body": cuerpo, "createdAt": creado_en} for cuerpo, creado_en in self.comentarios],
                    "commits": [
                        {"oid": "b" * 40, "committedDate": "2026-11-01T08:00:00Z"},
                        {"oid": self.sha, "committedDate": self.ultimo_commit_en},
                    ],
                }
            )
        if orden == ("pr", "checks"):
            return json.dumps([{"name": nombre, "state": estado} for nombre, estado in self.verificaciones.items()])
        if orden == ("issue", "list"):
            return json.dumps([{"number": numero} for numero in self.avisos_main_en_rojo])
        if args[0] == "api" and "/compare/" in args[1]:
            return json.dumps({"status": "diverged", "ahead_by": 1, "behind_by": self.behind_by})
        if orden == ("pr", "merge"):
            return ""
        raise AssertionError(f"Llamada inesperada a gh: {list(args)}")
