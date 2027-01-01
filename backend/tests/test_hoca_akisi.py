"""Yonlendirilen itiraz karari, elle puan duzeltme, kesinlestirme, silme, sahiplik."""
from app.core.security import sifre_hashle
from app.db.session import SessionLocal
from app.models import Assignment, Evaluation, NotGecmisi, Teacher

from test_teacher_panel import FakeGateway, degerlendir, teslim_olustur


def yonlendirilmis_itiraz(client, ornek_odev, monkeypatch, ogrenci_no="202301234"):
    """Puan 2 -> yapay zeka 9 onerir (fark > esik) -> ogretmene yonlendirilir."""
    teslim_id = teslim_olustur(client, ornek_odev, ogrenci_no=ogrenci_no)
    degerlendir(client, teslim_id, monkeypatch, puan=2)
    sahte = FakeGateway(
        {
            "karar": "puan_guncelle",
            "yeni_puan": 9,
            "gerekce": "Rubrik karsilaniyor.",
            "ogrenciye_mesaj": "Haklisiniz.",
        }
    )
    monkeypatch.setattr("app.routers.appeals.AiGateway", lambda: sahte)
    cevap = client.post(
        f"/submissions/{teslim_id}/questions/{ornek_odev['question_id']}/appeals",
        json={"arguman": "Cevabimda tanim ve ornek var, puani artirin lutfen."},
    )
    assert cevap.status_code == 200
    assert cevap.json()["karar"] == "ogretmene_yonlendirildi"
    with SessionLocal() as db:
        d = db.query(Evaluation).filter_by(submission_id=teslim_id).one()
        assert d.onerilen_puan == 9
        assert d.puan == 2
        return teslim_id, d.id


def url_bekleyen(o):
    return f"/teacher/assignments/{o['assignment_id']}/bekleyen-itirazlar"


def test_bekleyen_itiraz_listelenir(client, ornek_odev, monkeypatch, hoca_headers):
    teslim_id, eid = yonlendirilmis_itiraz(client, ornek_odev, monkeypatch)
    liste = client.get(url_bekleyen(ornek_odev), headers=hoca_headers).json()
    assert len(liste) == 1
    assert liste[0]["evaluation_id"] == eid
    assert liste[0]["mevcut_puan"] == 2
    assert liste[0]["onerilen_puan"] == 9
    assert "tanim ve ornek" in liste[0]["ogrenci_argumani"]


def test_ogretmen_onaylar_puan_ve_toplam_guncellenir(
    client, ornek_odev, monkeypatch, hoca_headers
):
    teslim_id, eid = yonlendirilmis_itiraz(client, ornek_odev, monkeypatch)
    cevap = client.post(
        f"/teacher/evaluations/{eid}/itiraz-karar",
        json={"karar": "onayla", "gerekce": "Haksiz degil."},
        headers=hoca_headers,
    )
    assert cevap.status_code == 200
    assert cevap.json()["puan"] == 9
    assert cevap.json()["toplam_puan"] == 9
    assert cevap.json()["itiraz_durumu"] == "kapandi"
    with SessionLocal() as db:
        iz = db.query(NotGecmisi).filter_by(aksiyon="ogretmen_onayladi").one()
        assert (iz.eski_puan, iz.yeni_puan) == (2, 9)
    # artik bekleyen yok; ikinci karar 409
    assert client.get(url_bekleyen(ornek_odev), headers=hoca_headers).json() == []
    tekrar = client.post(
        f"/teacher/evaluations/{eid}/itiraz-karar",
        json={"karar": "onayla"},
        headers=hoca_headers,
    )
    assert tekrar.status_code == 409
    # ogrenci sohbette ogretmen mesajini gorur
    mesajlar = client.get(
        f"/submissions/{teslim_id}/questions/{ornek_odev['question_id']}/appeals"
    ).json()
    assert mesajlar[-1]["gonderen"] == "ogretmen"


def test_ogretmen_reddeder_puan_korunur(client, ornek_odev, monkeypatch, hoca_headers):
    teslim_id, eid = yonlendirilmis_itiraz(client, ornek_odev, monkeypatch)
    cevap = client.post(
        f"/teacher/evaluations/{eid}/itiraz-karar",
        json={"karar": "reddet", "gerekce": "Cevap yetersiz."},
        headers=hoca_headers,
    )
    assert cevap.status_code == 200
    assert cevap.json()["puan"] == 2
    with SessionLocal() as db:
        assert db.query(NotGecmisi).filter_by(aksiyon="ogretmen_reddetti").count() == 1


def test_karar_bekleyen_olmayanda_409_ve_gecersiz_karar_422(
    client, ornek_odev, monkeypatch, hoca_headers
):
    teslim_id = teslim_olustur(client, ornek_odev)
    degerlendir(client, teslim_id, monkeypatch)
    with SessionLocal() as db:
        eid = db.query(Evaluation).one().id
    url = f"/teacher/evaluations/{eid}/itiraz-karar"
    assert client.post(url, json={"karar": "onayla"}, headers=hoca_headers).status_code == 409
    assert client.post(url, json={"karar": "belki"}, headers=hoca_headers).status_code == 422
    assert client.post(url, json={"karar": "onayla"}).status_code == 401


def test_elle_puan_duzeltme_ve_aralik(client, ornek_odev, monkeypatch, hoca_headers):
    teslim_id = teslim_olustur(client, ornek_odev)
    degerlendir(client, teslim_id, monkeypatch, puan=5)
    with SessionLocal() as db:
        eid = db.query(Evaluation).one().id
    url = f"/teacher/evaluations/{eid}/puan-duzelt"

    ok = client.post(url, json={"puan": 3, "gerekce": "Rubrige gore eksik."}, headers=hoca_headers)
    assert ok.status_code == 200 and ok.json()["toplam_puan"] == 3  # dusurme de mumkun
    assert client.post(url, json={"puan": 11, "gerekce": "Fazla puan."}, headers=hoca_headers).status_code == 422
    assert client.post(url, json={"puan": -1, "gerekce": "Negatif puan."}, headers=hoca_headers).status_code == 422
    assert client.post(url, json={"puan": 4, "gerekce": "x"}, headers=hoca_headers).status_code == 422
    assert client.post(url, json={"puan": 3, "gerekce": "Ayni puan tekrar."}, headers=hoca_headers).status_code == 409
    with SessionLocal() as db:
        assert db.query(NotGecmisi).filter_by(aksiyon="ogretmen_duzeltme").count() == 1


def test_bekleyen_itiraz_varken_kesinlestirilemez(
    client, ornek_odev, monkeypatch, hoca_headers
):
    teslim_id, eid = yonlendirilmis_itiraz(client, ornek_odev, monkeypatch)
    url = f"/teacher/submissions/{teslim_id}/kesinlestir"
    assert client.post(url, headers=hoca_headers).status_code == 409
    client.post(
        f"/teacher/evaluations/{eid}/itiraz-karar", json={"karar": "reddet"}, headers=hoca_headers
    )
    assert client.post(url, headers=hoca_headers).status_code == 204


def test_kesinlesen_teslime_itiraz_edilemez_ve_export_filtrelenir(
    client, ornek_odev, monkeypatch, hoca_headers
):
    a = teslim_olustur(client, ornek_odev, ogrenci_no="100000001")
    b = teslim_olustur(client, ornek_odev, ogrenci_no="100000002")
    degerlendir(client, a, monkeypatch, puan=6)
    degerlendir(client, b, monkeypatch, puan=7)
    assert client.post(f"/teacher/submissions/{a}/kesinlestir", headers=hoca_headers).status_code == 204

    itiraz = client.post(
        f"/submissions/{a}/questions/{ornek_odev['question_id']}/appeals",
        json={"arguman": "Puani artirin lutfen cok eksik."},
    )
    assert itiraz.status_code == 403
    assert "kesinlestirildi" in itiraz.json()["detail"]

    export = f"/teacher/assignments/{ornek_odev['assignment_id']}/export"
    tum = client.get(export, headers=hoca_headers).text
    sadece = client.get(export + "?sadece_kesinlesen=true", headers=hoca_headers).text
    assert "1," in tum and "2," in tum
    satirlar = [l for l in sadece.splitlines() if l.strip()]
    assert len(satirlar) == 2 and satirlar[1].startswith("100000001,")


def test_toplu_kesinlestir_uygun_olmayani_atlar(client, ornek_odev, monkeypatch, hoca_headers):
    a = teslim_olustur(client, ornek_odev, ogrenci_no="100000001")
    teslim_olustur(client, ornek_odev, ogrenci_no="100000002")  # degerlendirilmedi
    degerlendir(client, a, monkeypatch)
    cevap = client.post(
        f"/teacher/assignments/{ornek_odev['assignment_id']}/kesinlestir", headers=hoca_headers
    )
    assert cevap.json() == {"kesinlesen": 1, "atlanan": 1}


def test_teslim_silinir_ve_ogrenci_yeniden_yukleyebilir(
    client, ornek_odev, monkeypatch, hoca_headers
):
    teslim_id, eid = yonlendirilmis_itiraz(client, ornek_odev, monkeypatch)
    assert client.delete(f"/teacher/submissions/{teslim_id}", headers=hoca_headers).status_code == 204
    with SessionLocal() as db:
        assert db.query(Evaluation).count() == 0
        assert db.query(NotGecmisi).count() == 0
    eski_kod = client.kodlar[teslim_id]
    yeni = teslim_olustur(client, ornek_odev)  # ayni ogrenci no yeniden yukleyebilir
    # SQLite silinen id'yi yeniden kullanabilir: eski kod yeni teslimi ACMAMALI
    assert client.kodlar[yeni] != eski_kod
    eski = client.get(f"/submissions/{yeni}/result", headers={"X-Erisim-Kodu": eski_kod})
    assert eski.status_code == 404
    assert client.delete("/teacher/submissions/99999", headers=hoca_headers).status_code == 404


def test_baska_hocanin_odevinde_islem_403(client, ornek_odev, monkeypatch, hoca_headers):
    teslim_id, eid = yonlendirilmis_itiraz(client, ornek_odev, monkeypatch)
    with SessionLocal() as db:
        db.add(Teacher(ad_soyad="Diger", email="diger@test.edu.tr", password_hash=sifre_hashle("diger-sifre")))
        db.commit()
    token = client.post("/auth/login", json={"email": "diger@test.edu.tr", "sifre": "diger-sifre"}).json()["access_token"]
    diger = {"Authorization": f"Bearer {token}"}

    assert client.get(url_bekleyen(ornek_odev), headers=diger).status_code == 403
    assert client.get(f"/teacher/assignments/{ornek_odev['assignment_id']}/submissions", headers=diger).status_code == 403
    assert client.get(f"/teacher/assignments/{ornek_odev['assignment_id']}/export", headers=diger).status_code == 403
    assert client.post(f"/teacher/evaluations/{eid}/itiraz-karar", json={"karar": "onayla"}, headers=diger).status_code == 403
    assert client.post(f"/teacher/evaluations/{eid}/puan-duzelt", json={"puan": 1, "gerekce": "Yetkisiz deneme."}, headers=diger).status_code == 403
    assert client.post(f"/teacher/submissions/{teslim_id}/kesinlestir", headers=diger).status_code == 403
    assert client.delete(f"/teacher/submissions/{teslim_id}", headers=diger).status_code == 403
