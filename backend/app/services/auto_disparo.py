"""
Disparo automático diário: 20 leads saúde + 20 leads outras áreas.
Horário de início sorteia entre 8:30 e 10:30 (varia todo dia).
Delay entre contatos: 5-15 min aleatório.
Dentro de cada contato: 6 msgs com 6-9s entre elas (simula digitação).
"""
import asyncio
import logging
import random
from datetime import datetime, timezone

import httpx

from app.database import SessionLocal
from app.models import Busca, LeadEncontrado
from app.services import whatsapp
from app.services.osm_fallback import buscar_leads_osm
from app.services.dedup import filtrar_leads_novos, remover_duplicatas_do_lote
from app.services.enrichment import enriquecer_leads
from app.services.places import buscar_leads, cota_esgotada
from app.services.regioes import descarta_fora_do_df, regioes_ampliadas

logger = logging.getLogger(__name__)

TERMOS_SAUDE = [
    "Dentista",
    "Médico",
    "Veterinária",
    "Esteticista",
]

TERMOS_OUTROS = [
    "Advogado",
    "Contador",
    "Consultor Financeiro",
    "BPO Financeiro",
    "Escola",
    "Construção Civil",
    "Engenharia",
    "Arquitetura",
    "Curso Online",
    "Consultoria em Gestão",
    "Recursos Humanos",
]

# Entre contatos: 5-15 min aleatório
DELAY_MIN_S = 300
DELAY_MAX_S = 900


async def _buscar_e_salvar(termo: str, quantidade: int, db) -> list[LeadEncontrado]:
    cidade = "Brasília"
    areas = [cidade] + regioes_ampliadas(cidade)
    # Ordem aleatória: senão as mesmas áreas (já esgotadas) são re-buscadas
    # todo dia e gastam pedidos da cota à toa.
    random.shuffle(areas)
    leads_raw: list[dict] = []
    for area in areas:
        if len(leads_raw) >= quantidade:
            break
        try:
            if cota_esgotada():
                raise httpx.HTTPError("teto mensal de pedidos atingido")
            novos = await buscar_leads(area, termo, quantidade)
        except httpx.HTTPError as exc:
            logger.error(f"Places API indisponível ({termo}, {area}): {exc} — usando OSM")
            novos = await buscar_leads_osm(area, termo, quantidade)
        novos = descarta_fora_do_df(novos, cidade)
        # Só celular: fixo não tem WhatsApp e queimaria o lead no disparo
        novos = [
            l for l in novos if whatsapp.eh_celular(l.get("whatsapp_direto") or l.get("telefone"))
        ]
        leads_raw += novos
        leads_raw = remover_duplicatas_do_lote(leads_raw)
        leads_raw = filtrar_leads_novos(db, leads_raw)
    leads_raw = leads_raw[:quantidade]
    if not leads_raw:
        return []
    try:
        leads_raw = await enriquecer_leads(leads_raw)
    except Exception as exc:
        logger.warning(f"Enriquecimento falhou ({termo}): {exc} — usando leads sem enriquecimento")

    busca = Busca(cidade=cidade, termo=termo, quantidade_alvo=quantidade)
    busca.leads = [LeadEncontrado(**lead, ordem=i) for i, lead in enumerate(leads_raw)]
    db.add(busca)
    db.commit()
    db.refresh(busca)
    return list(busca.leads)


async def _buscar_categoria(termos: list[str], quantidade: int, db) -> list[LeadEncontrado]:
    """Tenta termos em ordem aleatória até completar `quantidade` leads novos."""
    termos_embaralhados = random.sample(termos, len(termos))
    acumulados: list[LeadEncontrado] = []
    for termo in termos_embaralhados:
        if len(acumulados) >= quantidade:
            break
        faltam = quantidade - len(acumulados)
        try:
            encontrados = await _buscar_e_salvar(termo, faltam, db)
        except Exception as exc:
            logger.warning(f"  {termo}: erro na busca — {exc}")
            continue
        acumulados += encontrados
        logger.warning(f"  {termo}: {len(encontrados)} leads encontrados")
    return acumulados


async def executar_disparo_diario() -> None:
    # Horário de início aleatório entre 8:30 e 10:30 — sorteia delay inicial
    agora = whatsapp.agora_br()
    hora_atual = agora.hour + agora.minute / 60

    # Janela permitida: 8:30 até 18:00
    if hora_atual < 8.5:
        # Espera até 8:30 + offset aleatório de até 2h
        segundos_ate_830 = (8.5 - hora_atual) * 3600
        offset_aleatorio = random.uniform(0, 7200)  # até 2h extras
        await asyncio.sleep(segundos_ate_830 + offset_aleatorio)
    elif hora_atual >= 18.0:
        logger.info("Disparo automático fora do horário (já passou das 18h), pulando.")
        return

    logger.info("Iniciando disparo automático diário")
    db = SessionLocal()
    try:
        leads_saude = await _buscar_categoria(TERMOS_SAUDE, 20, db)
        leads_outros = await _buscar_categoria(TERMOS_OUTROS, 20, db)
        # Extrai dados em dicts antes de fechar a session
        leads = [
            {"id": l.id, "nome": l.nome, "numero": l.whatsapp_direto or l.telefone}
            for l in (leads_saude + leads_outros)
        ]
        random.shuffle(leads)
        n_saude = len(leads_saude)
        n_outros = len(leads_outros)
    finally:
        db.close()

    logger.info(
        f"Disparo automático: {len(leads)} leads ({n_saude} saúde + {n_outros} outros)"
    )

    for i, lead in enumerate(leads):
        agora = whatsapp.agora_br()
        if agora.hour >= 18:
            logger.info("Horário limite atingido (18:00), encerrando disparo.")
            break

        lead_id = lead["id"]
        numero = lead["numero"]
        nome = lead["nome"]

        if not numero:
            continue

        db = SessionLocal()
        try:
            lead_db = db.query(LeadEncontrado).filter(LeadEncontrado.id == lead_id).first()
            if not lead_db or lead_db.mensagem_enviada_em:
                continue
            await whatsapp.enviar_mensagens(numero, nome)
            lead_db.mensagem_enviada_em = datetime.now(timezone.utc)
            db.commit()
            logger.info(f"[{i+1}/{len(leads)}] Enviado: {nome}")
        except Exception as exc:
            logger.error(f"Erro lead {lead_id} ({nome}): {exc}")
        finally:
            db.close()

        if i < len(leads) - 1:
            delay = random.uniform(DELAY_MIN_S, DELAY_MAX_S)
            logger.info(f"Próximo contato em {delay/60:.1f} min")
            await asyncio.sleep(delay)

    logger.info("Disparo automático diário concluído.")
