"""Mohler ornek odev hazirlama aracinin testleri (yapay veriyle)."""
import csv
import sys

from tools import mohler_odev_hazirla

SORU, OGRENCI = 4, 5


def _calistir(monkeypatch, tmp_path, ad, *ek):
    kaynak = tmp_path / "mohler.csv"
    with open(kaynak, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["question", "instructor_answer", "student_answer", "score_avg"])
        for s in range(SORU):
            for p in range(6):
                w.writerow([f"Soru {s}", f"Anahtar {s}", f"cevap s{s} puan {p}", p])
    cikti = tmp_path / ad
    monkeypatch.setattr(sys, "argv", [
        "arac", "--csv", str(kaynak), "--sorular", str(SORU),
        "--ogrenci", str(OGRENCI), "--cikti", str(cikti), *ek,
    ])
    assert mohler_odev_hazirla.main() == 0
    with open(cikti / "beklenen_puanlar.csv", encoding="utf-8-sig") as f:
        satirlar = list(csv.reader(f))[1:]
    dosyalar = [(cikti / f"ogrenci_{j + 1}.txt").read_text(encoding="utf-8") for j in range(OGRENCI)]
    return [[float(x) for x in r[1:]] for r in satirlar], dosyalar


def test_puanlar_ogrenci_dosyalariyla_eslesir(monkeypatch, tmp_path):
    puanlar, dosyalar = _calistir(monkeypatch, tmp_path, "a")
    for satir, metin in zip(puanlar, dosyalar):
        for s in range(SORU):
            assert f"{s + 1}. cevap s{s} puan {int(satir[s])}\n" in metin
        assert satir[-1] == sum(satir[:-1])


def test_odev_tanimi_panelden_yuklenebilir_bicimdedir(monkeypatch, tmp_path):
    _calistir(monkeypatch, tmp_path, "a", "--baslik", "Deneme")
    satirlar = (tmp_path / "a" / "odev_tanimi.txt").read_text(encoding="utf-8").splitlines()
    assert satirlar[0] == "Baslik: Deneme"
    for s in range(SORU):
        i = satirlar.index(f"--- SORU {s + 1} ---")
        assert satirlar[i + 1] == f"Soru metni: Soru {s}"
        assert satirlar[i + 2] == f"Cevap anahtari: Anahtar {s}"
        assert satirlar[i + 3].startswith("Rubrik: ")
        assert satirlar[i + 4] == "Max puan: 5"


def test_cevaplar_nota_gore_sirali_dagitilmaz(monkeypatch, tmp_path):
    puanlar, _ = _calistir(monkeypatch, tmp_path, "a")
    sutunlar = [[satir[s] for satir in puanlar] for s in range(SORU)]
    # Her soruda not araligi hala kapsanir, ama ogrenci sirasi sorudan soruya degisir.
    assert all(min(c) == 0 and max(c) == 5 for c in sutunlar)
    assert len({tuple(c) for c in sutunlar}) > 1


def test_ayni_tohum_ayni_dosyalari_uretir(monkeypatch, tmp_path):
    ilk = _calistir(monkeypatch, tmp_path, "a", "--seed", "7")
    assert ilk == _calistir(monkeypatch, tmp_path, "b", "--seed", "7")
    assert ilk != _calistir(monkeypatch, tmp_path, "c", "--seed", "8")
