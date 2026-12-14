import pytest

from app.config import settings
from app.database import Base
from app.models import UsoPlaces
from app.services import places, whatsapp


@pytest.mark.parametrize(
    "numero,esperado",
    [
        ("+55 61 99101-6934", True),
        ("5561999998888", True),
        ("61 98888-7777", True),
        ("+55 61 3772-9000", False),  # fixo: sem WhatsApp
        ("", False),
        (None, False),
    ],
)
def test_eh_celular(numero, esperado):
    assert whatsapp.eh_celular(numero) is esperado


def test_todo_bloco_formata_sem_erro():
    for variacoes in whatsapp._BLOCOS:
        for texto in variacoes:
            out = texto.format(
                nome="Clínica X", saudacao="bom dia", saudacao_cap="Bom dia",
                janela=whatsapp.JANELA_GRAVACAO,
            )
            assert "{" not in out


@pytest.fixture()
def banco_uso(monkeypatch, tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(f"sqlite:///{tmp_path}/uso.db")
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(places, "SessionLocal", sessionmaker(bind=engine))
    return engine


def test_teto_mensal_bloqueia_pedidos(banco_uso, monkeypatch):
    monkeypatch.setattr(settings, "places_limite_mensal", 2)
    assert places._registrar_pedido() is True
    assert places._registrar_pedido() is True
    assert places.cota_esgotada() is True
    assert places._registrar_pedido() is False  # 3º não conta nem passa
