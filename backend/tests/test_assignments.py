"""Odev listeleme endpoint'i testleri."""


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
