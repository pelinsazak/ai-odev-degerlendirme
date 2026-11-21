"""Veritabani modellerinin dogru olusturuldugunu test eder.

`with TestClient(app)` kullanmak onemli: bu, uygulamanin lifespan
fonksiyonunu tetikler (tablolari olusturur). Context manager
kullanmadan yapilan isteklerde lifespan calismaz.
"""
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.db.session import engine
from app.main import app


def test_tum_tablolar_olusturuluyor():
    with TestClient(app):
        mevcut = set(inspect(engine).get_table_names())
        beklenen = {
            "teachers",
            "assignments",
            "questions",
            "submissions",
            "evaluations",
            "appeal_messages",
            "not_gecmisi",
        }
        assert beklenen <= mevcut
