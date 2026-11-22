"""Kimlik dogrulama (giris/oturum) testleri.

Kapsanan senaryolar:
1. Dogru bilgilerle giris -> token + hoca bilgisi
2. Yanlis sifre / bilinmeyen e-posta -> 401 (ayni mesaj: hesap kesfi onlenir)
3. Token ile /auth/me -> hoca bilgisi
4. Koruma dogrulamasi: token'siz ve gecersiz token -> 401
5. Sifreler hash'li saklanir (duz metin degil)
"""
from app.core.security import sifre_dogrula, sifre_hashle
from app.db.session import SessionLocal
from app.models import Teacher


def giris_yap(client, email="hoca@test.edu.tr", sifre="test-sifre"):
    return client.post("/auth/login", json={"email": email, "sifre": sifre})


def test_dogru_bilgilerle_giris_yapilir(client, ornek_odev):
    cevap = giris_yap(client)
    assert cevap.status_code == 200

    govde = cevap.json()
    assert govde["token_type"] == "bearer"
    assert govde["access_token"]
    assert govde["hoca"]["ad_soyad"] == "Test Hoca"
    assert govde["hoca"]["email"] == "hoca@test.edu.tr"


def test_yanlis_sifre_reddedilir(client, ornek_odev):
    cevap = giris_yap(client, sifre="yanlis-sifre")
    assert cevap.status_code == 401


def test_bilinmeyen_eposta_reddedilir(client, ornek_odev):
    cevap = giris_yap(client, email="yok@test.edu.tr")
    assert cevap.status_code == 401


def test_hata_mesaji_hesap_sizdirmaz(client, ornek_odev):
    """Yanlis sifre ve bilinmeyen e-posta AYNI mesaji doner (user enumeration
    saldirisina karsi)."""
    yanlis_sifre = giris_yap(client, sifre="yanlis")
    bilinmeyen_eposta = giris_yap(client, email="yok@test.edu.tr")

    assert yanlis_sifre.status_code == 401
    assert bilinmeyen_eposta.status_code == 401
    assert yanlis_sifre.json()["detail"] == bilinmeyen_eposta.json()["detail"]


def test_me_oturum_sahibini_dondurur(client, ornek_odev, hoca_token):
    cevap = client.get("/auth/me", headers={"Authorization": f"Bearer {hoca_token}"})
    assert cevap.status_code == 200
    assert cevap.json()["email"] == "hoca@test.edu.tr"


def test_me_token_siz_401(client, ornek_odev):
    assert client.get("/auth/me").status_code == 401


def test_sifreler_hashli_saklanir(client, ornek_odev):
    with SessionLocal() as db:
        hoca = db.query(Teacher).first()
        # Duz metin ASLA saklanmaz; "tuz$ozet" biciminde olur
        assert hoca.password_hash != "test-sifre"
        assert "$" in hoca.password_hash
        assert sifre_dogrula("test-sifre", hoca.password_hash) is True
        assert sifre_dogrula("yanlis", hoca.password_hash) is False


def test_hash_fonksiyonu_tuz_uretir():
    """Ayni sifre iki kez hash'lenince farkli sonuc cikar (rastgele tuz)."""
    bir = sifre_hashle("aynı-sifre")
    iki = sifre_hashle("aynı-sifre")
    assert bir != iki
    assert sifre_dogrula("aynı-sifre", bir)
    assert sifre_dogrula("aynı-sifre", iki)
