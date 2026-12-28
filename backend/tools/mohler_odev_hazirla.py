"""Mohler CSV'sinden cok sorulu bir ornek odev + ogrenci dosyalari hazirlar.

Cikti klasorunde:
  odev_tanimi.txt        Hoca panelindeki "Dosyadan Yukle" dugmesiyle yuklenecek odev
  ogrenci_1.txt ...      Her biri tum sorulara numarali cevaplar iceren ogrenci dosyasi
  beklenen_puanlar.csv   Her ogrenci/soru icin insan notu (karsilastirma icin)

Her ogrenci dosyasi TEK yapay zeka istegi tuketir (tum sorular tek cagrida puanlanir).

Kullanim (backend klasorunden):
    python -m tools.mohler_odev_hazirla --csv mohler.csv --sorular 4 --ogrenci 5
Cevaplar her soruda sabit tohumla karistirilir (--seed, varsayilan 42): ayni tohum
ayni dosyalari uretir; ogrenciler sistematik olarak hep zayif/hep iyi cevap almaz.
Sutun adlari farkliysa: --kolonlar soru,anahtar,cevap,puan
"""
import argparse
import csv
import random
from collections import OrderedDict
from pathlib import Path

RUBRIK = (
    "5: Cevap anahtarindaki temel fikri acikca ve dogru bicimde belirtir. "
    "3-4: Dogru fikre deginiyor ama eksik veya dolayli. "
    "1-2: Konuyla ilgili ama temel fikri kacirir. "
    "0: Alakasiz veya bos."
)


def temizle(metin: str) -> str:
    return " ".join(str(metin).split())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--kolonlar", default="question,instructor_answer,student_answer,score_avg")
    ap.add_argument("--sorular", type=int, default=4, help="odevdeki soru sayisi")
    ap.add_argument("--ogrenci", type=int, default=5, help="ogrenci dosyasi sayisi")
    ap.add_argument("--cikti", default="mohler_odev")
    ap.add_argument("--baslik", default="Mohler Deneme Odevi", help="odev basligi")
    ap.add_argument("--seed", type=int, default=42, help="cevaplari ogrencilere dagitma tohumu")
    a = ap.parse_args()
    soru_k, anahtar_k, cevap_k, puan_k = a.kolonlar.split(",")

    gruplar: "OrderedDict[str, dict]" = OrderedDict()
    with open(a.csv, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if not str(r.get(cevap_k, "")).strip():
                continue
            g = gruplar.setdefault(temizle(r[soru_k]), {"anahtar": temizle(r[anahtar_k]), "cevaplar": []})
            g["cevaplar"].append((temizle(r[cevap_k]), float(r[puan_k])))

    # Yeterli cevabi olan sorulari al
    uygun = [(q, g) for q, g in gruplar.items() if len(g["cevaplar"]) >= a.ogrenci]
    if len(uygun) < a.sorular:
        print(f"Yeterli soru yok: {a.ogrenci}+ cevabi olan {len(uygun)} soru bulundu.")
        return 1
    secilen = uygun[: a.sorular]

    # Her soruda cevaplari insan notuna gore siralayip puan araligini kapsayacak sekilde sec
    # ve ogrencilere karistirarak dagit. Karistirilmazsa ogrenci_1 hep en dusuk, sonuncu hep
    # en yuksek notlu cevabi alir; bu da toplam puandaki uyumu yapay olarak yukseltir.
    rng = random.Random(a.seed)
    secimler = []
    for q, g in secilen:
        sirali = sorted(g["cevaplar"], key=lambda c: c[1])
        n = len(sirali)
        idx = [round(i * (n - 1) / max(a.ogrenci - 1, 1)) for i in range(a.ogrenci)]
        secilenler = [sirali[i] for i in idx]
        rng.shuffle(secilenler)
        secimler.append(secilenler)

    out = Path(a.cikti)
    out.mkdir(exist_ok=True)
    with open(out / "odev_tanimi.txt", "w", encoding="utf-8") as f:
        # Bicim: frontend/src/odevDosyasi.ts
        f.write(f"Baslik: {a.baslik}\nAciklama: Her soruyu numarasiyla cevaplayin.\n\n")
        for i, (q, g) in enumerate(secilen, 1):
            f.write(f"--- SORU {i} ---\nSoru metni: {q}\nCevap anahtari: {g['anahtar']}\nRubrik: {RUBRIK}\nMax puan: 5\n\n")

    for j in range(a.ogrenci):
        with open(out / f"ogrenci_{j + 1}.txt", "w", encoding="utf-8") as f:
            for i in range(a.sorular):
                f.write(f"{i + 1}. {secimler[i][j][0]}\n\n")

    with open(out / "beklenen_puanlar.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ogrenci"] + [f"soru{i + 1}_insan" for i in range(a.sorular)] + ["toplam_insan"])
        for j in range(a.ogrenci):
            puanlar = [secimler[i][j][1] for i in range(a.sorular)]
            w.writerow([f"ogrenci_{j + 1}"] + puanlar + [sum(puanlar)])

    print(f"Hazir: {out.resolve()}")
    print(f"{a.sorular} soru, {a.ogrenci} ogrenci dosyasi -> {a.ogrenci} yapay zeka istegi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
