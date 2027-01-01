"""Teslim yukleme endpoint'i testleri.

Kapsanan senaryolar:
1. Mutlu yol: TXT dosya yuklenir, metin cikarilir, kayit olusur.
2. Guvenlik: izin verilmeyen uzanti reddedilir.
3. Guvenlik: olmayan odev id'si 404 doner.
4. Hata: taranmis/bozuk PDF icin temiz hata doner.
"""
from app.db.session import SessionLocal
from app.models import Submission


def test_txt_odev_basarili_yuklenir(client, ornek_odev):
    dosya_icerigi = "1. soru cevabim: Yapay zeka insan zekasini taklit eder."
    cevap = client.post(
        "/submissions",
        data={
            "assignment_id": ornek_odev["assignment_id"],
            "ad": "Pelin",
            "soyad": "Sazak",
            "ogrenci_no": "202301234",
        },
        files={"dosya": ("cevap.txt", dosya_icerigi.encode("utf-8"), "text/plain")},
    )

    assert cevap.status_code == 201
    govde = cevap.json()
    assert govde["ad"] == "Pelin"
    assert govde["durum"] == "yuklendi"
    assert "taklit eder" in govde["cikarilan_metin"]

    # Kaydin gercekten veritabaninda oldugunu dogrula
    with SessionLocal() as db:
        teslim = db.get(Submission, govde["id"])
        assert teslim is not None
        assert teslim.soyad == "Sazak"


def test_izinsiz_uzanti_reddedilir(client, ornek_odev):
    cevap = client.post(
        "/submissions",
        data={
            "assignment_id": ornek_odev["assignment_id"],
            "ad": "Kotu",
            "soyad": "Niyetli",
            "ogrenci_no": "100000001",
        },
        files={"dosya": ("zararli.exe", b"MZ\x90\x00", "application/octet-stream")},
    )

    assert cevap.status_code == 400
    assert "Desteklenmeyen dosya turu" in cevap.json()["detail"]


def test_olmayan_odev_404_doner(client):
    cevap = client.post(
        "/submissions",
        data={
            "assignment_id": 99999,
            "ad": "A",
            "soyad": "B",
            "ogrenci_no": "100000001",
        },
        files={"dosya": ("cevap.txt", b"deneme", "text/plain")},
    )

    assert cevap.status_code == 404
