import asyncio
import logging
from contextlib import asynccontextmanager

import httpx
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import settings
from app.database import Base, engine
from app.routers.buscas import limiter, router as buscas_router
from app.routers.webhook import router as webhook_router
from app.services.auto_disparo import executar_disparo_diario

logger = logging.getLogger(__name__)


async def _registrar_webhook() -> None:
    if not settings.webhook_url or not settings.evolution_api_key:
        logger.warning("WEBHOOK_URL ou EVOLUTION_API_KEY não definida — webhook não registrado")
        return
    url = f"{settings.evolution_api_url}/webhook/set/{settings.evolution_instance}"
    payload = {
        "url": settings.webhook_url,
        "webhook_by_events": True,
        "webhook_base64": False,
        "events": ["MESSAGES_UPSERT"],
    }
    headers = {"apikey": settings.evolution_api_key}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(url, json=payload, headers=headers)
            if resp.is_success:
                logger.warning(f"Webhook registrado: {settings.webhook_url}")
            else:
                logger.warning(f"Falha ao registrar webhook: {resp.status_code} {resp.text[:200]}")
    except Exception as exc:
        logger.warning(f"Erro ao registrar webhook: {exc}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    await _registrar_webhook()
    scheduler = AsyncIOScheduler(timezone="America/Sao_Paulo")
    # Dispara às 8:00 todo dia útil — a função espera offset aleatório de até 2h internamente
    scheduler.add_job(executar_disparo_diario, "cron", day_of_week="mon-fri", hour=8, minute=0)
    scheduler.start()
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(title="Prospector de Leads", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(buscas_router)
app.include_router(webhook_router)


@app.get("/health")
def health():
    return {"status": "ok"}
