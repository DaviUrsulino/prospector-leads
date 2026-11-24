import asyncio
import random
import re
from datetime import datetime, timezone

import httpx

from app.config import settings

# Cada item vira uma mensagem separada (simula digitação humana)
_BLOCOS = [
    "Olá {nome}, {saudacao}!",
    "Meu nome é Gerliane Fernandes, sou coordenadora do Viva Voz Podcast, aqui em Brasília. 📍",
    "Entrei em contato para apresentar o nosso podcast e convidar os profissionais aí para participarem dos próximos episódios.",
    "A proposta é um bate-papo leve sobre a área de atuação de vocês, compartilhando informações de valor com o público e ampliando a visibilidade do trabalho desenvolvido.",
    "Posso te passar mais detalhes sobre a proposta?",
]

def _saudacao() -> str:
    agora = datetime.now(timezone.utc).astimezone()
    hora = agora.hour
    minuto = agora.minute
    # bom dia: até 12:30
    if (hora < 12) or (hora == 12 and minuto <= 30):
        return "bom dia ☀️"
    # boa tarde: 12:30 até 18:00
    if hora < 18:
        return "boa tarde 🌤"
    return "olá"


def _formatar_numero(numero: str) -> str:
    digitos = re.sub(r"\D", "", numero)
    if not digitos.startswith("55"):
        digitos = "55" + digitos
    return digitos


async def _enviar_texto(numero_fmt: str, texto: str) -> None:
    url = f"{settings.evolution_api_url}/message/sendText/{settings.evolution_instance}"
    headers = {"apikey": settings.evolution_api_key, "Content-Type": "application/json"}
    payload = {"number": numero_fmt, "text": texto}
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(url, json=payload, headers=headers)
        if not resp.is_success:
            raise ValueError(f"Evolution API {resp.status_code}: {resp.text[:300]}")
        resp.raise_for_status()


_BLOCOS_SEGUNDO_CONTATO = [
    "*Veja como funciona*:\n\n🎙️ A participação é uma cortesia, sem custo para gravar. A conversa é conduzida pelo Marcos Oliveira, com o tema escolhido pelo convidado, e a pauta alinhada previamente.",
    "📍 Gravamos no nosso estúdio, na 707 Norte, em Brasília. A conversa dura cerca de 30 minutos, mas pedimos que reserve aproximadamente 1 hora da sua agenda.",
    "🎬 Não é ao vivo. O episódio passa por edição e depois é publicado no nosso canal do YouTube. Enviamos o link em até 7 dias para que o convidado também possa compartilhar em suas redes sociais, e canal de comunicação.",
]


async def enviar_segundo_contato(numero: str) -> None:
    if not settings.evolution_api_key:
        raise ValueError("EVOLUTION_API_KEY não configurada")
    numero_fmt = _formatar_numero(numero)
    for i, bloco in enumerate(_BLOCOS_SEGUNDO_CONTATO):
        await _enviar_texto(numero_fmt, bloco)
        if i < len(_BLOCOS_SEGUNDO_CONTATO) - 1:
            await asyncio.sleep(random.uniform(6, 9))


async def enviar_mensagens(numero: str, nome: str) -> None:
    if not settings.evolution_api_key:
        raise ValueError("EVOLUTION_API_KEY não configurada")

    numero_fmt = _formatar_numero(numero)
    saudacao = _saudacao()

    for i, bloco in enumerate(_BLOCOS):
        texto = bloco.format(nome=nome, saudacao=saudacao)
        await _enviar_texto(numero_fmt, texto)
        if i < len(_BLOCOS) - 1:
            await asyncio.sleep(random.uniform(6, 9))
