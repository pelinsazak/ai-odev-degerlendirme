"""Degerlendirme akisinin testleri.

STRATEJI: Gercek API'ye ASLA dokunmayiz. AiGateway yerine sahte
(Fake) bir gateway enjekte ederiz (bagimlilik enjeksiyonu sayesinde).
Boylece testler: hizli, ucretsiz, agdan bagimsiz ve kararli olur.

Kapsanan senaryolar:
1. Mutlu yol: tum sorular degerlendirilir, toplam puan ve denetim izi yazilir.
2. Deterministik sinir: LLM max puani asan puan dondurse bile kisilir.
3. Eksik soru: LLM bir soruyu atlasa da o soru 0 puanla tamamlanir.
4. Idempotency: ayni teslim iki kez degerlendirilemez (409).
"""
from app.db.session import SessionLocal
from app.models import Evaluation, NotGecmisi


class FakeGateway:
    """Gercek Gemini yerine onceden belirlenmis cevap donen sahte kapis."""

    def __init__(self, cevap: dict):
        self.cevap = cevap
        self.cagri_sayisi = 0

    def json_uret(self, sistem, icerik, sema):
        self.cagri_sayisi += 1
        return self.cevap


def teslim_olustur(client, ornek_odev, metin: str = "Ornek ogrenci cevabi.") -> int:
    cevap = client.post(
        "/submissions",
        data={
            "assignment_id": ornek_odev["assignment_id"],
            "ad": "Pelin",
            "soyad": "Sazak",
            "ogrenci_no": "2023012345",
        },
        files={"dosya": ("cevap.txt", metin.encode("utf-8"), "text/plain")},
    )
    assert cevap.status_code == 201
    return cevap.json()["id"]


def test_degerlendirme_mutlu_yol(client, ornek_odev, monkeypatch):
    teslim_id = teslim_olustur(client, ornek_odev)

    sahte = FakeGateway(
        {
            "degerlendirmeler": [
                {
                    "soru_no": 1,
                    "puan": 8,
                    "dogru_kisimlar": "Tanimi dogru yazmis.",
                    "hatalar": "Ornek eksik.",
                    "geri_bildirim": "Iyi is, ornek ekle.",
                }
            ]
        }
    )
    monkeypatch.setattr("app.routers.evaluations.AiGateway", lambda: sahte)

    cevap = client.post(f"/submissions/{teslim_id}/evaluate")

    assert cevap.status_code == 200
    govde = cevap.json()
    assert govde["durum"] == "degerlendirildi"
    assert govde["toplam_puan"] == 8
    assert len(govde["sorular"]) == 1

    # Denetim izi yazildi mi?
    with SessionLocal() as db:
        kayitlar = db.query(NotGecmisi).all()
        assert len(kayitlar) == 1
        assert kayitlar[0].aksiyon == "ilk_degerlendirme"
        assert kayitlar[0].yeni_puan == 8
        degerlendirmeler = db.query(Evaluation).all()
        assert len(degerlendirmeler) == 1


def test_max_puani_asan_ai_cevabi_kisilir(client, ornek_odev, monkeypatch):
    teslim_id = teslim_olustur(client, ornek_odev)

    # Soru max_puan=10 ama LLM 999 donuyor -> deterministik katman kisacak
    sahte = FakeGateway(
        {
            "degerlendirmeler": [
                {"soru_no": 1, "puan": 999, "dogru_kisimlar": "", "hatalar": "", "geri_bildirim": ""}
            ]
        }
    )
    monkeypatch.setattr("app.routers.evaluations.AiGateway", lambda: sahte)

    cevap = client.post(f"/submissions/{teslim_id}/evaluate")

    assert cevap.status_code == 200
    assert cevap.json()["sorular"][0]["puan"] == 10  # max puana kisildi


def test_llm_atladigi_soru_sifir_puanla_tamamlanir(client, ornek_odev, monkeypatch):
    teslim_id = teslim_olustur(client, ornek_odev)

    # LLM hic sonuc donmuyor -> soru 0 puanla tamamlanmali
    sahte = FakeGateway({"degerlendirmeler": []})
    monkeypatch.setattr("app.routers.evaluations.AiGateway", lambda: sahte)

    cevap = client.post(f"/submissions/{teslim_id}/evaluate")

    assert cevap.status_code == 200
    govde = cevap.json()
    assert govde["sorular"][0]["puan"] == 0
    assert "cevap verilmemis" in govde["sorular"][0]["geri_bildirim"]


def test_ayni_teslim_iki_kez_degerlendirilemez(client, ornek_odev, monkeypatch):
    teslim_id = teslim_olustur(client, ornek_odev)

    sahte = FakeGateway(
        {"degerlendirmeler": [{"soru_no": 1, "puan": 5, "dogru_kisimlar": "", "hatalar": "", "geri_bildirim": ""}]}
    )
    monkeypatch.setattr("app.routers.evaluations.AiGateway", lambda: sahte)

    ilk = client.post(f"/submissions/{teslim_id}/evaluate")
    assert ilk.status_code == 200

    ikinci = client.post(f"/submissions/{teslim_id}/evaluate")
    assert ikinci.status_code == 409


def test_olmayan_teslim_404_doner(client):
    cevap = client.post(
        "/submissions/99999/evaluate", headers={"X-Erisim-Kodu": "99999-yanlis"}
    )
    assert cevap.status_code == 404


def test_sonuc_getir_gercek_veriyi_dondurur(client, ornek_odev, monkeypatch):
    teslim_id = teslim_olustur(client, ornek_odev)

    sahte = FakeGateway(
        {
            "degerlendirmeler": [
                {
                    "soru_no": 1,
                    "puan": 7,
                    "dogru_kisimlar": "D",
                    "hatalar": "H",
                    "geri_bildirim": "G",
                }
            ]
        }
    )
    monkeypatch.setattr("app.routers.evaluations.AiGateway", lambda: sahte)
    assert client.post(f"/submissions/{teslim_id}/evaluate").status_code == 200

    cevap = client.get(f"/submissions/{teslim_id}/result")
    assert cevap.status_code == 200
    govde = cevap.json()
    assert govde["toplam_puan"] == 7
    assert govde["sorular"][0]["soru_no"] == 1
    assert govde["sorular"][0]["puan"] == 7


def test_sonuc_getir_degerlendirilmemis_teslimde_409(client, ornek_odev):
    teslim_id = teslim_olustur(client, ornek_odev)
    cevap = client.get(f"/submissions/{teslim_id}/result")
    assert cevap.status_code == 409


def test_ai_servisi_hata_verince_503_doner(client, ornek_odev, monkeypatch):
    from app.services.ai_gateway import AiServisiHatasi

    class HataVerenGateway:
        def json_uret(self, sistem, icerik, sema):
            raise AiServisiHatasi("servis yanit vermiyor")

    teslim_id = teslim_olustur(client, ornek_odev)
    monkeypatch.setattr(
        "app.routers.evaluations.AiGateway", lambda: HataVerenGateway()
    )

    cevap = client.post(f"/submissions/{teslim_id}/evaluate")
    assert cevap.status_code == 503
    assert "yanit veremiyor" in cevap.json()["detail"]
