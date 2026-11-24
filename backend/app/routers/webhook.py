"""
Recebe eventos do Evolution API via webhook.
Quando chega resposta de um lead que recebeu primeiro contato,
dispara segundo contato automaticamente.
Ignora respostas automáticas (auto-responders) que chegam em menos de 30 min.
"""
import logging
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Request

from app.database import SessionLocal
from app.models import LeadEncontrado
from app.services import whatsapp

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhook", tags=["webhook"])


def _normalizar_numero(jid: str) -> str:
    """Remove @s.whatsapp.net e deixa só dígitos com 55."""
    digitos = re.sub(r"\D", "", jid.split("@")[0])
    if not digitos.startswith("55"):
        digitos = "55" + digitos
    return digitos


async def _processar_resposta(numero_fmt: str) -> None:
    db = SessionLocal()
    try:
        lead = (
            db.query(LeadEncontrado)
            .filter(
                LeadEncontrado.mensagem_enviada_em.isnot(None),
                LeadEncontrado.segundo_contato_enviado_em.is_(None),
            )
            .all()
        )
        # Busca lead pelo número (whatsapp_direto ou telefone formatado)
        alvo = None
        for l in lead:
            numero_lead = l.whatsapp_direto or l.telefone or ""
            digitos = re.sub(r"\D", "", numero_lead)
            if not digitos.startswith("55"):
                digitos = "55" + digitos
            if digitos == numero_fmt:
                alvo = l
                break

        if not alvo:
            return

        # Ignora se resposta veio menos de 30 min após o primeiro contato (auto-responder)
        agora = datetime.now(timezone.utc)
        enviado_em = alvo.mensagem_enviada_em
        if enviado_em.tzinfo is None:
            enviado_em = enviado_em.replace(tzinfo=timezone.utc)
        if agora - enviado_em < timedelta(minutes=30):
            logger.info(f"Resposta de {alvo.nome} em menos de 30 min — provável auto-responder, ignorando")
            return

        logger.info(f"Resposta recebida de {alvo.nome} — enviando segundo contato")
        await whatsapp.enviar_segundo_contato(numero_fmt)
        alvo.segundo_contato_enviado_em = datetime.now(timezone.utc)
        db.commit()
        logger.info(f"Segundo contato enviado: {alvo.nome}")
    except Exception as exc:
        logger.error(f"Erro ao processar resposta webhook ({numero_fmt}): {exc}")
    finally:
        db.close()


@router.post("/whatsapp")
async def receber_evento(request: Request, background_tasks: BackgroundTasks):
    try:
        body = await request.json()
    except Exception:
        return {"ok": False}

    event = body.get("event", "")
    if event not in ("messages.upsert", "MESSAGES_UPSERT"):
        return {"ok": True}

    data = body.get("data", {})
    key = data.get("key", {})

    if key.get("fromMe", True):
        return {"ok": True}

    remote_jid = key.get("remoteJid", "")
    if not remote_jid or "@s.whatsapp.net" not in remote_jid:
        return {"ok": True}

    numero_fmt = _normalizar_numero(remote_jid)
    background_tasks.add_task(_processar_resposta, numero_fmt)
    return {"ok": True}
