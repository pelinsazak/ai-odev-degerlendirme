"""Odev uclari testleri."""
from app.db.session import SessionLocal
from app.models import Question, Teacher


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


def test_hoca_odev_olusturur(client, ornek_odev):
    # ornek_odev fixture'i bir hoca olusturdu; id'sini al
    with SessionLocal() as db:
        hoca_id = db.query(Teacher).first().id

    cevap = client.post(
        "/assignments",
        json={
            "baslik": "Matematik Odev 2",
            "aciklama": "Ilk iki soru zorunlu.",
            "teacher_id": hoca_id,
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


def test_bos_soru_listesi_reddedilir(client, ornek_odev):
    with SessionLocal() as db:
        hoca_id = db.query(Teacher).first().id

    cevap = client.post(
        "/assignments",
        json={"baslik": "Gecersiz Odev", "teacher_id": hoca_id, "sorular": []},
    )
    assert cevap.status_code == 422


def test_negatif_max_puan_reddedilir(client, ornek_odev):
    with SessionLocal() as db:
        hoca_id = db.query(Teacher).first().id

    cevap = client.post(
        "/assignments",
        json={
            "baslik": "Gecersiz Odev",
            "teacher_id": hoca_id,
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


def test_olmayan_hoca_404_doner(client):
    cevap = client.post(
        "/assignments",
        json={
            "baslik": "Odev",
            "teacher_id": 99999,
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
    assert cevap.status_code == 404
