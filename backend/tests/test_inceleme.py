"""Odev inceleme ekrani: cevaplari ayirma, yetki, Excel ve PDF ciktisi."""
import io

import fitz
import pytest
from openpyxl import load_workbook

from app.core.security import sifre_hashle
from app.db.session import SessionLocal
from app.models import Assignment, Submission, Teacher
from app.services.cevap_ayirma import cevaplari_ayir

from test_teacher_panel import degerlendir, teslim_olustur


@pytest.mark.parametrize("metin, beklenen", [
    ("1. Bir\n\n2. Iki\nsatir", {1: "Bir", 2: "Iki\nsatir"}),
    ("Ad: Pelin\nSoru 1: Bir\nSoru 2)\nIki", {1: "Bir", 2: "Iki"}),
    ("1) Bir 2. degil\n2) 1.5 ve 2.5 olur\n3.5 kalir", {1: "Bir 2. degil", 2: "1.5 ve 2.5 olur\n3.5 kalir"}),
    ("1.\n2. Iki", {1: "", 2: "Iki"}),
    ("1. Bir\n1. madde\n2. madde\n2. Iki", None),  # cevap icinde liste: belirsiz
    ("2. Iki\n1. Bir", None),
    ("Numarasiz metin", None),
])
def test_cevaplari_ayir(metin, beklenen):
    assert cevaplari_ayir(metin, 2) == beklenen


def test_tek_soruda_metnin_tamami_cevaptir():
    assert cevaplari_ayir(" 1- a\n2- b ", 1) == {1: "1- a\n2- b"}


def url(tid, ek=""):
    return f"/teacher/submissions/{tid}/inceleme{ek}"


def test_inceleme_cevap_ve_degerlendirmeyi_dondurur(client, ornek_odev, hoca_headers, monkeypatch):
    tid = teslim_olustur(client, ornek_odev, metin="Bilgisayarin dusunmesi.")
    v = client.get(url(tid), headers=hoca_headers).json()
    assert v["sorular"][0]["puan"] is None and v["sorular"][0]["ogrenci_cevabi"] == "Bilgisayarin dusunmesi."

    degerlendir(client, tid, monkeypatch, puan=8)
    v = client.get(url(tid), headers=hoca_headers).json()
    s = v["sorular"][0]
    assert (s["puan"], s["ilk_puan"], s["dogru_kisimlar"], s["hatalar"], s["geri_bildirim"]) == (
        8, 8, "Tanimi dogru.", "Ornek eksik.", "Iyi is.")
    assert s["cevap_anahtari"] and s["rubrik"] and v["ogrenci_no"] == "202301234"


def test_inceleme_yetkisi(client, ornek_odev, hoca_headers):
    tid = teslim_olustur(client, ornek_odev)
    for ek in ("", "/export?format=pdf", "/export?format=xlsx"):
        assert client.get(url(tid, ek)).status_code == 401
        assert client.get(url(9999, ek), headers=hoca_headers).status_code == 404
    assert client.get(url(tid, "/export?format=exe"), headers=hoca_headers).status_code == 422
    with SessionLocal() as db:
        baska = Teacher(ad_soyad="Baska", email="b@x.y", password_hash=sifre_hashle("x"))
        db.add(baska)
        db.flush()
        db.get(Assignment, ornek_odev["assignment_id"]).teacher_id = baska.id
        db.commit()
    for ek in ("", "/export?format=pdf", "/export?format=xlsx"):
        assert client.get(url(tid, ek), headers=hoca_headers).status_code == 403


def test_excel_ve_pdf_icerigi(client, ornek_odev, hoca_headers, monkeypatch):
    metin = "=1+1 Şığ çöğüş İĞ <b>kalin</b> & \x0c" + "x" * 3000 + "\nSON SATIR"
    tid = teslim_olustur(client, ornek_odev, metin=metin)
    degerlendir(client, tid, monkeypatch, puan=7)

    r = client.get(url(tid, "/export?format=xlsx"), headers=hoca_headers)
    kitap = load_workbook(io.BytesIO(r.content))
    hucreler = [h for s in kitap for satir in s.iter_rows() for h in satir if h.value is not None]
    assert not any(h.data_type == "f" for h in hucreler)
    assert any(str(h.value).startswith("=1+1 Şığ çöğüş İĞ <b>") for h in hucreler)
    assert any(h.value == 7 for h in hucreler) and any(h.value == "Iyi is." for h in hucreler)

    r = client.get(url(tid, "/export?format=pdf"), headers=hoca_headers)
    assert r.headers["content-type"] == "application/pdf"
    with fitz.open("pdf", r.content) as belge:
        yazi = "\n".join(s.get_text() for s in belge)
    assert "Şığ çöğüş İĞ <b>kalin</b> &" in yazi and "SON SATIR" in yazi and yazi.count("x") >= 6000 and "7 / 10" in yazi


def test_cok_uzun_odev_disa_aktarilir(client, ornek_odev, hoca_headers):
    tid = teslim_olustur(client, ornek_odev)
    with SessionLocal() as db:
        db.get(Submission, tid).cikarilan_metin = "kelime " * 10_000 + "BITTI"
        db.commit()
    kitap = load_workbook(io.BytesIO(client.get(url(tid, "/export?format=xlsx"), headers=hoca_headers).content))
    assert "BITTI" in "".join(str(s[0]) for s in kitap["Ödev metni"].values)
    with fitz.open("pdf", client.get(url(tid, "/export?format=pdf"), headers=hoca_headers).content) as belge:
        assert sum(s.get_text().count("kelime") for s in belge) == 20_000 and "BITTI" in belge[-1].get_text()
