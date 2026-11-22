"""Odev uclari testleri.

POST /assignments artik korumalidir: token'siz 401, token'la 201.
teacher_id gonderilmez; oturumdaki hocanin id'si kullanilir.
"""
from app.db.session import SessionLocal
from app.models import Assignment, Question, Teacher


def test_bos_liste_doner(client):
    cevap = client.get("/assignments")
    assert cevap.status_code == 200
    assert cevap.json() == []


def test_odevler_listelenir(client, ornek_odev):
    cevap = client.get("/assignments")
    assert cevap.status_code == 200

    odevler = cevap.json()
    assert len(odevler) == 1
    assert odevler[0]["baslik"] == "Test Odevi"


def test_hoca_odev_olusturur(client, ornek_odev, hoca_headers):
    cevap = client.post(
        "/assignments",
        headers=hoca_headers,
        json={
            "baslik": "Matematik Odev 2",
            "aciklama": "Ilk iki soru zorunlu.",
            "sorular": [
                {
                    "soru_metni": "Turev nedir?",
                    "cevap_anahtari": "Degisim oranidir.",
                    "rubrik": "Tanima 10 puan.",
                    "max_puan": 10,
                },
                {
                    "soru_metni": "Integral nedir?",
                    "cevap_anahtari": "Alan hesabidir.",
                    "rubrik": "Tanima 20 puan.",
                    "max_puan": 20,
                },
            ],
        },
    )

    assert cevap.status_code == 201
    govde = cevap.json()
    assert govde["baslik"] == "Matematik Odev 2"
    assert len(govde["sorular"]) == 2
    assert govde["sorular"][0]["sira"] == 1
    assert govde["sorular"][1]["sira"] == 2

    # Sorular gercekten kaydedildi mi?
    with SessionLocal() as db:
        assert db.query(Question).count() == 3  # 1 fixture + 2 yeni


def test_odev_oturumdaki_hocaya_baglanir(client, ornek_odev, hoca_headers):
    """Odev, token sahibi hocanin adina kaydedilir (teacher_id body'den gelmez)."""
    cevap = client.post(
        "/assignments",
        headers=hoca_headers,
        json={
            "baslik": "Oturum Testi",
            "sorular": [
                {
                    "soru_metni": "Soru metni burada.",
                    "cevap_anahtari": "Cevap anahtari.",
                    "rubrik": "Rubrik kriteri.",
                    "max_puan": 10,
                }
            ],
        },
    )
    assert cevap.status_code == 201

    with SessionLocal() as db:
        odev = db.query(Assignment).filter_by(baslik="Oturum Testi").one()
        hoca = db.get(Teacher, odev.teacher_id)
        assert hoca.email == "hoca@test.edu.tr"


def test_bos_soru_listesi_reddedilir(client, ornek_odev, hoca_headers):
    cevap = client.post(
        "/assignments",
        headers=hoca_headers,
        json={"baslik": "Gecersiz Odev", "sorular": []},
    )
    assert cevap.status_code == 422


def test_negatif_max_puan_reddedilir(client, ornek_odev, hoca_headers):
    cevap = client.post(
        "/assignments",
        headers=hoca_headers,
        json={
            "baslik": "Gecersiz Odev",
            "sorular": [
                {
                    "soru_metni": "Soru?",
                    "cevap_anahtari": "Cevap.",
                    "rubrik": "Rubrik.",
                    "max_puan": -5,
                }
            ],
        },
    )
    assert cevap.status_code == 422


def test_token_siz_odev_olusturulamaz(client, ornek_odev):
    cevap = client.post(
        "/assignments",
        json={
            "baslik": "Izinsiz Odev",
            "sorular": [
                {
                    "soru_metni": "Soru?",
                    "cevap_anahtari": "Cevap.",
                    "rubrik": "Rubrik.",
                    "max_puan": 10,
                }
            ],
        },
    )
    assert cevap.status_code == 401
