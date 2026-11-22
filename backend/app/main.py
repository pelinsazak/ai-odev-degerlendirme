"""Uygulama giris noktasi.

Calistirma (backend klasorunden):
    uvicorn app.main:app --reload

Router'lar ve tablolar moduller buyudukce buraya kaydedilir.
"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from app import models  # noqa: F401  (modelleri metadata'ya kaydeder)
from app.core.config import settings
from app.db.base import Base
from app.db.session import engine
from app.routers import appeals, assignments, auth, evaluations, submissions, teacher


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Uygulama baslarken tablolari ve uploads klasorunu olustur.

    Not: SQLite + bitirme projesi icin create_all yeterlidir.
    Uretim duzeyinde sistemlerde veritabani migrasyon aracina
    (ornegin Alembic) gecilir -- su an icin gereksiz karmasiklik olur.
    """
    Base.metadata.create_all(bind=engine)
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.include_router(submissions.router)
app.include_router(assignments.router)
app.include_router(evaluations.router)
app.include_router(appeals.router)
app.include_router(teacher.router)
app.include_router(auth.router)


@app.get("/health")
def health():
    """Sistemin ayakta olup olmadigini kontrol eden basit uc."""
    return {"status": "ok", "app": settings.app_name}
