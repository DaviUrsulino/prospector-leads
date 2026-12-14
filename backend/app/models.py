import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, text
from sqlalchemy.orm import relationship

from app.database import Base


def _new_uuid() -> str:
    return str(uuid.uuid4())


class Busca(Base):
    __tablename__ = "buscas"

    id = Column(String(36), primary_key=True, default=_new_uuid)
    cidade = Column(String, nullable=False)
    termo = Column(String, nullable=False)
    quantidade_alvo = Column(Integer, nullable=False)
    criada_em = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    leads = relationship(
        "LeadEncontrado",
        back_populates="busca",
        cascade="all, delete-orphan",
        order_by="LeadEncontrado.ordem",
    )


class LeadEncontrado(Base):
    __tablename__ = "leads_encontrados"

    id = Column(String(36), primary_key=True, default=_new_uuid)
    busca_id = Column(String(36), ForeignKey("buscas.id"), nullable=False)
    nome = Column(String, nullable=False)
    telefone = Column(String, nullable=True)
    endereco = Column(String, nullable=True)
    especialidade = Column(String, nullable=False)
    place_id = Column(String, nullable=True)
    link_perfil = Column(String, nullable=True)
    favorito = Column(Boolean, nullable=False, default=False)
    contatado = Column(Boolean, nullable=False, default=False)
    mensagem_enviada_em = Column(DateTime, nullable=True)
    website = Column(String, nullable=True)
    instagram = Column(String, nullable=True)
    linkedin = Column(String, nullable=True)
    facebook = Column(String, nullable=True)
    email = Column(String, nullable=True)
    whatsapp_direto = Column(String, nullable=True)
    fonte = Column(String, nullable=False, default="google_places")
    ordem = Column(Integer, nullable=False, default=0)

    busca = relationship("Busca", back_populates="leads")


class UsoPlaces(Base):
    """Contador de pedidos à Places API por mês ("2026-12"), pra nunca passar da cota grátis."""

    __tablename__ = "uso_places"

    mes = Column(String(7), primary_key=True)
    pedidos = Column(Integer, nullable=False, default=0)
