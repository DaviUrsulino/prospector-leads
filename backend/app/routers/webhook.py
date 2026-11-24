"""
Recebe eventos do Evolution API via webhook.
Quando chega resposta de um lead que recebeu primeiro contato,
dispara segundo contato automaticamente.
Ignora respostas automáticas (tempo < 15 min ou texto com padrão de bot).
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


_PADROES_BOT = re.compile(
    r"atendimento autom[áa]tico|assistente virtual|robô|chatbot|"
    r"horário de atendimento|fora do horário|em breve retornar|"
    r"obrigado pelo contato|mensagem autom[áa]tica|atendente virtual|"
    r"aguarde.*atendimento|retornaremos em breve",
    re.IGNORECASE,
)


def _e_auto_responder(texto: str, enviado_em: datetime) -> bool:
    agora = datetime.now(timezone.utc)
    if enviado_em.tzinfo is None:
        enviado_em = enviado_em.replace(tzinfo=timezone.utc)
    if agora - enviado_em < timedelta(minutes=15):
        return True
    if _PADROES_BOT.search(texto):
        return True
    return False


async def _processar_resposta(numero_fmt: str, texto_resposta: str) -> None:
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

        if _e_auto_responder(texto_resposta, alvo.mensagem_enviada_em):
            logger.info(f"Resposta de {alvo.nome} ignorada — provável auto-responder (texto: {texto_resposta[:80]!r})")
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
    message = data.get("message", {})
    texto = (
        message.get("conversation")
        or message.get("extendedTextMessage", {}).get("text")
        or ""
    )
    background_tasks.add_task(_processar_resposta, numero_fmt, texto)
    return {"ok": True}
