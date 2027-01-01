"""Hoca paneli uclarinin testleri.

Tum uclar korumalidir (JWT); testler giris yapip token kullanir.
Kapsanan senaryolar:
1. Token'siz erisim -> 401
2. Teslim listesi: degerlendirilmis + degerlendirilmemis durumlar
3. Itiraz gecmisi (denetim izi)
4. CSV ve XLSX disa aktarim + gecersiz format
5. Olmayan odev -> 404
"""
from io import BytesIO


class FakeGateway:
    """Gercek Gemini yerine onceden belirlenmis cevap donen sahte kapis."""

    def __init__(self, cevap: dict):
        self.cevap = cevap

    def json_uret(self, sistem, icerik, sema):
        return self.cevap


def teslim_olustur(
    client, ornek_odev, metin: str = "Ornek ogrenci cevabi.", ogrenci_no: str = "202301234"
) -> int:
    cevap = client.post(
        "/submissions",
        data={
            "assignment_id": ornek_odev["assignment_id"],
            "ad": "Pelin",
            "soyad": "Sazak",
            "ogrenci_no": ogrenci_no,
        },
        files={"dosya": ("cevap.txt", metin.encode("utf-8"), "text/plain")},
    )
    assert cevap.status_code == 201
    return cevap.json()["id"]


def degerlendir(client, teslim_id: int, monkeypatch, puan: int = 8) -> None:
    sahte = FakeGateway(
        {
            "degerlendirmeler": [
                {
                    "soru_no": 1,
                    "puan": puan,
                    "dogru_kisimlar": "Tanimi dogru.",
                    "hatalar": "Ornek eksik.",
                    "geri_bildirim": "Iyi is.",
                }
            ]
        }
    )
    monkeypatch.setattr("app.routers.evaluations.AiGateway", lambda: sahte)
    cevap = client.post(f"/submissions/{teslim_id}/evaluate")
    assert cevap.status_code == 200


def submissions_url(ornek_odev) -> str:
    return f"/teacher/assignments/{ornek_odev['assignment_id']}/submissions"


# --- koruma (401) ----------------------------------------------------------


def test_token_siz_erisim_401_doner(client, ornek_odev):
    assert client.get(submissions_url(ornek_odev)).status_code == 401
    assert (
        client.get(
            f"/teacher/assignments/{ornek_odev['assignment_id']}/itiraz-gecmisi"
        ).status_code
        == 401
    )
    assert (
        client.get(
            f"/teacher/assignments/{ornek_odev['assignment_id']}/export?format=csv"
        ).status_code
        == 401
    )


def test_gecersiz_token_401_doner(client, ornek_odev):
    cevap = client.get(
        submissions_url(ornek_odev),
        headers={"Authorization": "Bearer uydurma-bir-token"},
    )
    assert cevap.status_code == 401


# --- teslim listesi --------------------------------------------------------


def test_bos_teslim_listesi_doner(client, ornek_odev, hoca_headers):
    cevap = client.get(submissions_url(ornek_odev), headers=hoca_headers)
    assert cevap.status_code == 200
    assert cevap.json() == []


def test_teslimler_puanlarla_listelenir(client, ornek_odev, monkeypatch, hoca_headers):
    teslim_id = teslim_olustur(client, ornek_odev)
    degerlendir(client, teslim_id, monkeypatch, puan=8)

    cevap = client.get(submissions_url(ornek_odev), headers=hoca_headers)
    assert cevap.status_code == 200

    teslimler = cevap.json()
    assert len(teslimler) == 1
    t = teslimler[0]
    assert t["ogrenci_no"] == "202301234"
    assert t["ad"] == "Pelin"
    assert t["durum"] == "degerlendirildi"
    assert t["toplam_puan"] == 8
    assert t["max_toplam"] == 10
    assert len(t["sorular"]) == 1
    assert t["sorular"][0]["soru_no"] == 1
    assert t["sorular"][0]["puan"] == 8
    assert t["sorular"][0]["max_puan"] == 10
    assert t["sorular"][0]["itiraz_durumu"] == "acik"


def test_degerlendirilmemis_teslim_puansiz_listelenir(client, ornek_odev, hoca_headers):
    teslim_olustur(client, ornek_odev)

    cevap = client.get(submissions_url(ornek_odev), headers=hoca_headers)
    assert cevap.status_code == 200

    t = cevap.json()[0]
    assert t["durum"] == "yuklendi"
    assert t["toplam_puan"] is None
    assert t["sorular"][0]["puan"] is None
    assert t["sorular"][0]["itiraz_durumu"] == ""


def test_en_yeni_teslim_ustte_listelenir(client, ornek_odev, hoca_headers):
    ilk = teslim_olustur(client, ornek_odev, ogrenci_no="100000001")
    ikinci = teslim_olustur(client, ornek_odev, ogrenci_no="100000002")

    cevap = client.get(submissions_url(ornek_odev), headers=hoca_headers)
    ids = [t["id"] for t in cevap.json()]
    assert ids == [ikinci, ilk]


# --- itiraz gecmisi --------------------------------------------------------


def test_itiraz_gecmisi_denetim_izini_dondurur(
    client, ornek_odev, monkeypatch, hoca_headers
):
    teslim_id = teslim_olustur(client, ornek_odev)
    degerlendir(client, teslim_id, monkeypatch, puan=6)

    # Ogrenci itiraz eder, AI puani 6 -> 8 gunceller (esik 4 puan, gecerli)
    sahte = FakeGateway(
        {
            "karar": "puan_guncelle",
            "yeni_puan": 8,
            "gerekce": "Rubrik maddesi karsilaniyor.",
            "ogrenciye_mesaj": "Haklisiniz, puan guncellendi.",
        }
    )
    monkeypatch.setattr("app.routers.appeals.AiGateway", lambda: sahte)
    itiraz = client.post(
        f"/submissions/{teslim_id}/questions/{ornek_odev['question_id']}/appeals",
        json={"arguman": "Tanimim eksiksizdi, puan haksiz."},
    )
    assert itiraz.status_code == 200

    cevap = client.get(
        f"/teacher/assignments/{ornek_odev['assignment_id']}/itiraz-gecmisi",
        headers=hoca_headers,
    )
    assert cevap.status_code == 200

    kayitlar = cevap.json()
    assert len(kayitlar) == 2  # ilk_degerlendirme + puan_guncelle

    # En yeni kayit ustte: puan guncelleme
    yeni = kayitlar[0]
    assert yeni["aksiyon"] == "puan_guncelle"
    assert yeni["eski_puan"] == 6
    assert yeni["yeni_puan"] == 8
    assert yeni["ogrenci_no"] == "202301234"
    assert yeni["ad_soyad"] == "Pelin Sazak"
    assert yeni["soru_no"] == 1
    assert "Rubrik maddesi" in yeni["gerekce"]
    assert "puan haksiz" in yeni["ogrenci_argumani"]

    eski = kayitlar[1]
    assert eski["aksiyon"] == "ilk_degerlendirme"
    assert eski["eski_puan"] is None
    assert eski["yeni_puan"] == 6


# --- disa aktarim ----------------------------------------------------------


def test_csv_export_indirilebilir(client, ornek_odev, monkeypatch, hoca_headers):
    teslim_id = teslim_olustur(client, ornek_odev)
    degerlendir(client, teslim_id, monkeypatch, puan=8)

    cevap = client.get(
        f"/teacher/assignments/{ornek_odev['assignment_id']}/export?format=csv",
        headers=hoca_headers,
    )
    assert cevap.status_code == 200
    assert "text/csv" in cevap.headers["content-type"]
    assert "odev_" in cevap.headers["content-disposition"]

    metin = cevap.text
    assert metin.startswith("\ufeff")  # Excel icin UTF-8 BOM
    assert "Ogrenci No" in metin
    assert "Soru 1 Puan" in metin
    assert "Toplam Puan" in metin
    assert "202301234" in metin
    assert "Pelin" in metin


def test_xlsx_export_indirilebilir(client, ornek_odev, monkeypatch, hoca_headers):
    from openpyxl import load_workbook

    teslim_id = teslim_olustur(client, ornek_odev)
    degerlendir(client, teslim_id, monkeypatch, puan=8)

    cevap = client.get(
        f"/teacher/assignments/{ornek_odev['assignment_id']}/export?format=xlsx",
        headers=hoca_headers,
    )
    assert cevap.status_code == 200
    assert "spreadsheetml" in cevap.headers["content-type"]
    assert "xlsx" in cevap.headers["content-disposition"]

    kitap = load_workbook(BytesIO(cevap.content))
    sayfa = kitap["Puanlar"]
    assert sayfa["A1"].value == "Ogrenci No"
    assert sayfa["A2"].value == "202301234"
    assert sayfa["B2"].value == "Pelin"
    assert sayfa["E2"].value == 8  # Soru 1 Puan


def test_export_gecersiz_format_reddedilir(client, ornek_odev, hoca_headers):
    cevap = client.get(
        f"/teacher/assignments/{ornek_odev['assignment_id']}/export?format=pdf",
        headers=hoca_headers,
    )
    assert cevap.status_code == 422


# --- hata durumlari --------------------------------------------------------


def test_olmayan_odev_404_doner(client, ornek_odev, hoca_headers):
    assert (
        client.get("/teacher/assignments/99999/submissions", headers=hoca_headers).status_code
        == 404
    )
    assert (
        client.get(
            "/teacher/assignments/99999/itiraz-gecmisi", headers=hoca_headers
        ).status_code
        == 404
    )
    assert (
        client.get(
            "/teacher/assignments/99999/export?format=csv", headers=hoca_headers
        ).status_code
        == 404
    )
