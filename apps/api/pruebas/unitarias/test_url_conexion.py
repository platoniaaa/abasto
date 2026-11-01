"""`url_sqlalchemy`: la única conversión de URL libpq a URL de SQLAlchemy con psycopg 3. No necesita un servidor."""

import pytest

from abasto_api.url_conexion import url_sqlalchemy


@pytest.mark.parametrize(
    ("entrada", "salida"),
    [
        ("postgresql://u:p%40x@127.0.0.1:5432/abasto", "postgresql+psycopg://u:p%40x@127.0.0.1:5432/abasto"),
        ("postgres://u:p@h/b?sslmode=require", "postgresql+psycopg://u:p@h/b?sslmode=require"),
        ("postgresql+psycopg://u:p@h/b", "postgresql+psycopg://u:p@h/b"),
    ],
)
def test_url_sqlalchemy_cambia_el_prefijo_y_deja_el_resto(entrada: str, salida: str) -> None:
    assert url_sqlalchemy(entrada) == salida


def test_url_sqlalchemy_rechaza_otros_motores_sin_copiar_la_url() -> None:
    with pytest.raises(ValueError, match="postgresql://") as error:
        url_sqlalchemy("mysql://usuario:clave-secreta@h/b")
    assert "clave-secreta" not in str(error.value)
