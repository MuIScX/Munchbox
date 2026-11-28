import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api import register_routes
from app.core.config import settings
from app.db import Base, SessionLocal, engine
from app.services import scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("munchbox")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.AUTO_CREATE_TABLES:
        import app.models  # noqa: F401 — register every model on Base.metadata

        Base.metadata.create_all(bind=engine)
        logger.info("Database tables ensured")

    if settings.SCHEDULER_ENABLED:
        scheduler.start()
    else:
        logger.info("Forecast scheduler disabled on this instance")
    yield
    scheduler.stop()


app = FastAPI(title="MunchBox API", version="2.1.0", lifespan=lifespan)

origins = settings.cors_origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    # Browsers reject credentials with a wildcard origin; auth uses a Bearer header anyway.
    allow_credentials=origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

register_routes(app)


@app.get("/api/health", tags=["Health"])
def health():
    """Liveness + DB readiness probe used by the load balancer and Docker."""
    db_ok = True
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:  # pragma: no cover - depends on infrastructure
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "database": db_ok}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8001, reload=True)
