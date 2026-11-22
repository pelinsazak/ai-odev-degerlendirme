"""Itiraz modulu testleri.

Gercek API'ye baglanmadan, sahte gateway ile tum guvenlik katmanlari
test edilir: hakli/haksiz itiraz, fark esigi, tur limiti, puan siniri,
denetim izi.

Ortak kurgu: teslim once "ilk degerlendirme"den gecer (puan=4/10),
sonra itiraz karari ayri bir sahte gateway'den doner.
"""
from app.db.session import SessionLocal
from app.models import AppealMessage, Evaluation, NotGecmisi


class FakeGateway:
    """Onceden belirlenmis cevap donen sahte AI kapisi."""

    def __init__(self, cevap: dict):
        self.cevap = cevap

    def json_uret(self, sistem, icerik, sema):
        return self.cevap


def degerlendirilmis_teslim(client, ornek_odev, monkeypatch, puan=4.0) -> int:
    """Teslim yukler ve sahte AI ile ilk degerlendirmeyi yaptirir."""
    yukleme = client.post(
        "/submissions",
        data={
            "assignment_id": ornek_odev["assignment_id"],
            "ad": "Pelin",
            "soyad": "Sazak",
            "ogrenci_no": "2023012345",
        },
        files={"dosya": ("cevap.txt", b"Ornek ogrenci cevabi metni.", "text/plain")},
    )
    assert yukleme.status_code == 201
    teslim_id = yukleme.json()["id"]

    monkeypatch.setattr(
        "app.routers.evaluations.AiGateway",
        lambda: FakeGateway(
            {
                "degerlendirmeler": [
                    {
                        "soru_no": 1,
                        "puan": puan,
                        "dogru_kisimlar": "Tanim dogru.",
                        "hatalar": "Ornek eksik.",
                        "geri_bildirim": "Ornek eklemen gerekirdi.",
                    }
                ]
            }
        ),
    )
    degerlendirme = client.post(f"/submissions/{teslim_id}/evaluate")
    assert degerlendirme.status_code == 200
    return teslim_id


def itiraz_url(teslim_id: int, soru_id: int) -> str:
    return f"/submissions/{teslim_id}/questions/{soru_id}/appeals"


def test_hakli_itiraz_puani_gunceller(client, ornek_odev, monkeypatch):
    teslim_id = degerlendirilmis_teslim(client, ornek_odev, monkeypatch)

    monkeypatch.setattr(
        "app.routers.appeals.AiGateway",
        lambda: FakeGateway(
            {
                "karar": "puan_guncelle",
                "yeni_puan": 8,
                "gerekce": "Rubrikteki ornek kriteri cevapta mevcut.",
                "ogrenciye_mesaj": "Itiraziniz hakli bulundu; puaniniz 8 olarak guncellendi.",
            }
        ),
    )

    cevap = client.post(
        itiraz_url(teslim_id, ornek_odev["question_id"]),
        json={"arguman": "Cevabimda ornek de vardi, rubrik geregi puanim artmali."},
    )

    assert cevap.status_code == 200
    govde = cevap.json()
    assert govde["karar"] == "puan_guncelle"
    assert govde["yeni_puan"] == 8

    with SessionLocal() as db:
        degerlendirme = db.query(Evaluation).first()
        assert degerlendirme.puan == 8

        izler = db.query(NotGecmisi).filter_by(aksiyon="puan_guncelle").all()
        assert len(izler) == 1
        assert izler[0].eski_puan == 4
        assert izler[0].yeni_puan == 8
        assert izler[0].ogrenci_argumani  # arguman loglandi mi?

        mesajlar = db.query(AppealMessage).all()
        assert len(mesajlar) == 2  # ogrenci argumani + sistem yaniti


def test_haksiz_itiraz_puani_korur(client, ornek_odev, monkeypatch):
    teslim_id = degerlendirilmis_teslim(client, ornek_odev, monkeypatch)

    monkeypatch.setattr(
        "app.routers.appeals.AiGateway",
        lambda: FakeGateway(
            {
                "karar": "puan_koru",
                "yeni_puan": 4,
                "gerekce": "Ornek rubrik kriterini karsilamiyor.",
                "ogrenciye_mesaj": "Itiraziniz yerinde degil: orneginiz kriteri karsilamiyor.",
            }
        ),
    )

    cevap = client.post(
        itiraz_url(teslim_id, ornek_odev["question_id"]),
        json={"arguman": "Puanimi artirin, hakettim."},
    )

    assert cevap.status_code == 200
    assert cevap.json()["karar"] == "puan_koru"

    with SessionLocal() as db:
        assert db.query(Evaluation).first().puan == 4  # degismedi
        izler = db.query(NotGecmisi).filter_by(aksiyon="puan_koru").all()
        assert len(izler) == 1


def test_buyuk_puan_farki_ogretmene_yonlendirilir(client, ornek_odev, monkeypatch):
    teslim_id = degerlendirilmis_teslim(client, ornek_odev, monkeypatch)

    # 4 -> 10: fark 6 > esik (10 * 0.40 = 4)
    monkeypatch.setattr(
        "app.routers.appeals.AiGateway",
        lambda: FakeGateway(
            {
                "karar": "puan_guncelle",
                "yeni_puan": 10,
                "gerekce": "Cevap mukemmel.",
                "ogrenciye_mesaj": "Haklisiniz.",
            }
        ),
    )

    cevap = client.post(
        itiraz_url(teslim_id, ornek_odev["question_id"]),
        json={"arguman": "Tam puan almalıydım."},
    )

    assert cevap.status_code == 200
    govde = cevap.json()
    assert govde["karar"] == "ogretmene_yonlendirildi"
    assert govde["yeni_puan"] is None

    with SessionLocal() as db:
        degerlendirme = db.query(Evaluation).first()
        assert degerlendirme.puan == 4  # otomatik degismedi
        assert degerlendirme.itiraz_durumu == "ogretmene_yonlendirildi"
        izler = db.query(NotGecmisi).filter_by(
            aksiyon="ogretmene_yonlendirildi"
        ).all()
        assert len(izler) == 1


def test_itiraz_puani_dusuremez(client, ornek_odev, monkeypatch):
    teslim_id = degerlendirilmis_teslim(client, ornek_odev, monkeypatch)

    # AI "guncelle" dese bile 3 < 4 (eski): koru sayilir
    monkeypatch.setattr(
        "app.routers.appeals.AiGateway",
        lambda: FakeGateway(
            {
                "karar": "puan_guncelle",
                "yeni_puan": 3,
                "gerekce": "Tutarsiz karar.",
                "ogrenciye_mesaj": "Puaniniz ayni kaldi.",
            }
        ),
    )

    cevap = client.post(
        itiraz_url(teslim_id, ornek_odev["question_id"]),
        json={"arguman": "Tekrar bakin."},
    )

    assert cevap.status_code == 200
    assert cevap.json()["karar"] == "puan_koru"
    with SessionLocal() as db:
        assert db.query(Evaluation).first().puan == 4


def test_tur_limiti_asininca_403_doner(client, ornek_odev, monkeypatch):
    teslim_id = degerlendirilmis_teslim(client, ornek_odev, monkeypatch)

    koru_cevabi = {
        "karar": "puan_koru",
        "yeni_puan": 4,
        "gerekce": "Rubrik karsilanmadi.",
        "ogrenciye_mesaj": "Itiraziniz yerinde degil.",
    }

    url = itiraz_url(teslim_id, ornek_odev["question_id"])

    # max_itiraz_turu = 2 (config varsayilani): iki tur izin var
    for _ in range(2):
        monkeypatch.setattr(
            "app.routers.appeals.AiGateway", lambda: FakeGateway(koru_cevabi)
        )
        cevap = client.post(url, json={"arguman": "Bir kez daha inceleyin lutfen."})
        assert cevap.status_code == 200

    # 3. itiraz: hak doldu
    cevap = client.post(url, json={"arguman": "Yine itiraz ediyorum."})
    assert cevap.status_code == 403
    assert "hakkiniz doldu" in cevap.json()["detail"]


def test_degerlendirme_yoksa_itiraz_404_doner(client, ornek_odev):
    # Teslim var ama HIC degerlendirilmemis
    yukleme = client.post(
        "/submissions",
        data={
            "assignment_id": ornek_odev["assignment_id"],
            "ad": "Pelin",
            "soyad": "Sazak",
            "ogrenci_no": "2023012345",
        },
        files={"dosya": ("cevap.txt", b"Metin.", "text/plain")},
    )
    teslim_id = yukleme.json()["id"]

    cevap = client.post(
        itiraz_url(teslim_id, ornek_odev["question_id"]),
        json={"arguman": "Daha degerlendirilmedi bile."},
    )
    assert cevap.status_code == 404


def test_mesaj_gecmisi_doner(client, ornek_odev, monkeypatch):
    teslim_id = degerlendirilmis_teslim(client, ornek_odev, monkeypatch)
    monkeypatch.setattr(
        "app.routers.appeals.AiGateway",
        lambda: FakeGateway(
            {
                "karar": "puan_koru",
                "yeni_puan": 4,
                "gerekce": "Gerekce.",
                "ogrenciye_mesaj": "Sistem yaniti.",
            }
        ),
    )
    client.post(
        itiraz_url(teslim_id, ornek_odev["question_id"]),
        json={"arguman": "Benim argumanim."},
    )

    cevap = client.get(itiraz_url(teslim_id, ornek_odev["question_id"]))
    assert cevap.status_code == 200
    mesajlar = cevap.json()
    assert len(mesajlar) == 2
    assert mesajlar[0]["gonderen"] == "ogrenci"
    assert mesajlar[1]["gonderen"] == "sistem"


def test_ai_servisi_hata_verince_503_doner(client, ornek_odev, monkeypatch):
    from app.services.ai_gateway import AiServisiHatasi

    class HataVerenGateway:
        def json_uret(self, sistem, icerik, sema):
            raise AiServisiHatasi("servis yanit vermiyor")

    teslim_id = degerlendirilmis_teslim(client, ornek_odev, monkeypatch)
    monkeypatch.setattr(
        "app.routers.appeals.AiGateway", lambda: HataVerenGateway()
    )

    cevap = client.post(
        itiraz_url(teslim_id, ornek_odev["question_id"]),
        json={"arguman": "Cevabim daha iyi puan hak ediyor."},
    )
    assert cevap.status_code == 503
    assert "yanit veremiyor" in cevap.json()["detail"]
