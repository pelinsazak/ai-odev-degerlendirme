"""Sistem saglik kontrolu testi.

Bu test hem endpoint'in calistigini hem de test altyapisinin
(TestClient) kurulu oldugunu dogrular.
"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_dondugunu_dogrula():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
