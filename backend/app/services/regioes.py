# "Brasília" sozinho, na Places API, tende a cobrir só o Plano Piloto —
# as cidades-satélite (regiões administrativas do DF) são tratadas como
# lugares distintos. Quando a busca principal não completa a quantidade
# pedida, tentamos essas regiões também antes de desistir.
_REGIOES_BASE = [
    "Ceilândia", "Taguatinga", "Águas Claras", "Sobradinho", "Gama", "Planaltina",
    "Samambaia", "Guará",
]
# Só o disparo automático usa estas: mais combinações (termo x região) pra lista
# de leads novos durar mais. A busca manual consulta TODAS as regiões de uma vez,
# então ampliar a lista dela multiplicaria o gasto de pedidos da Places API.
_REGIOES_AMPLIADAS = _REGIOES_BASE + [
    "Asa Norte", "Asa Sul", "Sudoeste", "Lago Sul", "Lago Norte", "Vicente Pires",
    "Recanto das Emas", "Santa Maria", "São Sebastião", "Riacho Fundo",
    "Núcleo Bandeirante", "Cruzeiro", "Park Way", "Jardim Botânico", "Paranoá",
]

REGIOES_METROPOLITANAS: dict[str, list[str]] = {
    chave: [f"{r}, Brasília" for r in _REGIOES_BASE] for chave in ("brasília", "brasilia")
}
REGIOES_AMPLIADAS: dict[str, list[str]] = {
    chave: [f"{r}, Brasília" for r in _REGIOES_AMPLIADAS] for chave in ("brasília", "brasilia")
}


def regioes_ampliadas(cidade: str) -> list[str]:
    return REGIOES_AMPLIADAS.get(cidade.strip().lower(), [])


def regioes_extras(cidade: str) -> list[str]:
    return REGIOES_METROPOLITANAS.get(cidade.strip().lower(), [])


# Algumas regiões do DF (Gama, Planaltina) têm cidade homônima logo do outro
# lado da divisa com Goiás (Novo Gama-GO, Planaltina-GO) — a Places API às
# vezes mistura. Filtra pelo estado no endereço formatado, que a Google
# sempre inclui (ex: "... - Brasília - DF, 70390-000, Brasil").
def descarta_fora_do_df(leads: list[dict], cidade: str) -> list[dict]:
    if cidade.strip().lower() not in REGIOES_METROPOLITANAS:
        return leads
    return [
        lead
        for lead in leads
        if not lead.get("endereco") or " - GO," not in lead["endereco"]
    ]
