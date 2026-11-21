"""Veritabani baglanti yonetimi.

- engine: SQLAlchemy motoru (baglanti havuzunu yoneten nesne)
- SessionLocal: her istek icin yeni oturum ureten fabrika
- get_db: FastAPI bagimliligi; istek sonunda oturumu otomatik kapatir
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

# check_same_thread=False: SQLite dosyasina farkli is parcaciklarindan
# erisime izin verir (FastAPI es zamanli calisir, bu olmadan hata aliriz).
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def get_db():
    """FastAPI bagimliligi: her istek icin temiz bir oturum verir."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
