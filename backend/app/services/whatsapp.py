import asyncio
import random
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from app.config import settings

# Cada item vira uma mensagem separada (simula digitação humana). Cada bloco
# tem variações com o mesmo sentido: a ordem e o tom do roteiro do Marcos ficam,
# mas o texto não sai idêntico em todos os envios (texto repetido em massa é
# um dos sinais que o WhatsApp usa pra banir número).
JANELA_GRAVACAO = "janeiro de 2027"  # atualizar quando mudar o período das vagas

_BLOCOS: list[list[str]] = [
    [
        "Olá {nome}, {saudacao}!",
        "{saudacao_cap} {nome}! Tudo bem?",
    ],
    [
        "Meu nome é Gerliane Fernandes, sou coordenadora do Viva Voz Podcast, aqui em Brasília. 📍",
        "Aqui é a Gerliane Fernandes, coordenadora do Viva Voz Podcast, aqui de Brasília. 📍",
    ],
    [
        "Nós estamos abrindo algumas vagas para participação em {janela} e você foi indicado!",
        "Estamos abrindo algumas vagas para gravação em {janela} e o seu nome apareceu entre as indicações!",
    ],
    [
        "Gostaria de saber se vocês têm interesse em participar de 30 a 40 minutos de entrevista com nosso Host e empresário Marcos Oliveira.",
        "Queria saber se vocês têm interesse em participar de uma entrevista de 30 a 40 minutos com nosso Host e empresário Marcos Oliveira.",
    ],
    [
        "A proposta é um bate-papo leve sobre os principais desafios dos clientes na área de atuação de vocês, compartilhando conteúdos de valor com nossas audiências e ampliando a visibilidade do trabalho desenvolvido.",
        "A ideia é um bate-papo leve sobre os principais desafios dos clientes na área de vocês, com conteúdo de valor para as nossas audiências e mais visibilidade para o trabalho que vocês desenvolvem.",
    ],
    [
        "Posso te passar mais detalhes sobre como funciona a gravação?",
        "Posso te explicar melhor como funciona a gravação?",
    ],
]

FUSO_BR = ZoneInfo("America/Sao_Paulo")


def agora_br() -> datetime:
    """Hora de Brasília, independente do fuso do container (UTC no Easypanel)."""
    return datetime.now(FUSO_BR)


def eh_celular(numero: str | None) -> bool:
    """Só celular tem WhatsApp na prática: 55 + DDD(2) + 9 + 8 dígitos.
    Fixo (ex: 61 3xxx-xxxx) gera 'exists: false' na Evolution e gasta o lead."""
    if not numero:
        return False
    digitos = re.sub(r"\D", "", numero)
    if digitos.startswith("55") and len(digitos) > 11:
        digitos = digitos[2:]
    return len(digitos) == 11 and digitos[2] == "9"


def _saudacao() -> str:
    agora = agora_br()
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


async def enviar_mensagens(numero: str, nome: str) -> None:
    if not settings.evolution_api_key:
        raise ValueError("EVOLUTION_API_KEY não configurada")

    numero_fmt = _formatar_numero(numero)
    saudacao = _saudacao()

    for i, variacoes in enumerate(_BLOCOS):
        texto = random.choice(variacoes).format(
            nome=nome,
            saudacao=saudacao,
            saudacao_cap=saudacao[0].upper() + saudacao[1:],
            janela=JANELA_GRAVACAO,
        )
        await _enviar_texto(numero_fmt, texto)
        if i < len(_BLOCOS) - 1:
            await asyncio.sleep(random.uniform(6, 9))
