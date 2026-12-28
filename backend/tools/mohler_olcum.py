"""Mohler ASAG cevaplariyla yapay zeka puanlamasini insan notlariyla karsilastirir.

Rastgele secilen sorulardan bir odev kurar; her ogrenci dosyasi her sorudan bir
gercek cevap icerir ve TEK istek tuketir. Gemini cagrilari gercektir.
Istek sayisi = --ogrenci. Puanlanan cevap sayisi = --sorular x --ogrenci.

Kullanim (backend klasorunden):
    python -m tools.mohler_olcum --csv mohler.csv --sahte                    # Gemini'siz deneme
    python -m tools.mohler_olcum --csv mohler.csv --sorular 5 --ogrenci 6
    python -m tools.mohler_olcum --csv mohler.csv --sorular 10 --ogrenci 20 --cikti olcum_200.csv

Kota biterse ayni komut kaldigi yerden surer. Tutarlilik olcumu icin ayni ayarlari
farkli --cikti adlariyla calistirin.
CSV: nkazi/MohlerASAG (id, question, instructor_answer, student_answer,
score_grader_1, score_grader_2, score_avg).
"""
import argparse
import csv
import html
import random
import re
import statistics
import sys
from collections import defaultdict

from tools import olcum_ortak  # app'ten once: ortam degiskenlerini ayarlar
from tools.mohler_odev_hazirla import RUBRIK

MAX_PUAN = 5.0


def temizle(metin: str) -> str:
    return " ".join(html.unescape(re.sub(r"<\s*/?\s*br\s*/?\s*>", " ", metin, flags=re.I)).split())


def veriyi_oku(yol):
    with open(yol, newline="", encoding="utf-8-sig") as f:
        ham = [r for r in csv.DictReader(f) if temizle(r["student_answer"])]
    # Bazi sinavlarda hakemler 0-10 olceginde not vermis; 0-5'e indirilir.
    en_yuksek = defaultdict(float)
    for r in ham:
        en_yuksek[r["id"][:3]] = max(en_yuksek[r["id"][:3]], float(r["score_grader_1"]), float(r["score_grader_2"]))
    gruplar = defaultdict(list)
    for r in ham:
        bolen = 2 if en_yuksek[r["id"][:3]] > MAX_PUAN else 1
        gruplar[r["id"][:7]].append({
            "id": r["id"],
            "soru": temizle(r["question"]),
            "anahtar": temizle(r["instructor_answer"]),
            "cevap": temizle(r["student_answer"]),
            "insan": float(r["score_avg"]),
            "hakem1": float(r["score_grader_1"]) / bolen,
            "hakem2": float(r["score_grader_2"]) / bolen,
        })
    return gruplar


def mae(x, y):
    return statistics.fmean(abs(a - b) for a, b in zip(x, y))


def pearson(x, y):
    if len(x) < 2 or statistics.pstdev(x) == 0 or statistics.pstdev(y) == 0:
        return float("nan")
    return statistics.correlation(x, y)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--sorular", type=int, default=5)
    ap.add_argument("--ogrenci", type=int, default=6)
    ap.add_argument("--seed", type=int, default=42, help="rastgele secim tohumu")
    ap.add_argument("--bekleme", type=float, default=2.0, help="istekler arasi bekleme (sn)")
    ap.add_argument("--sahte", action="store_true", help="Gemini yerine sahte puan (betik denemesi)")
    ap.add_argument("--cikti", default="mohler_sonuc.csv")
    a = ap.parse_args()

    gruplar = veriyi_oku(a.csv)
    uygun = sorted(k for k, g in gruplar.items() if len(g) >= a.ogrenci)
    if len(uygun) < a.sorular:
        print(f"Yeterli soru yok: {a.ogrenci}+ cevabi olan {len(uygun)} soru bulundu.")
        return 1
    rng = random.Random(a.seed)
    secim = [rng.sample(gruplar[k], a.ogrenci) for k in rng.sample(uygun, a.sorular)]
    sorular = [(s[0]["soru"], s[0]["anahtar"], RUBRIK, MAX_PUAN) for s in secim]
    ogrenciler = [[s[j]["cevap"] for s in secim] for j in range(a.ogrenci)]

    puanlar, tamam = olcum_ortak.puanlat(sorular, ogrenciler, a.cikti, a.bekleme, a.sahte)
    satirlar = [
        (j, i, secim[i - 1][j - 1], puanlar[(j, i)])
        for j in range(1, a.ogrenci + 1) for i in range(1, a.sorular + 1) if (j, i) in puanlar
    ]
    if not satirlar:
        print("Hic sonuc alinamadi. Yukaridaki hata satirlarina bakin.")
        return 1

    insan = [r["insan"] for _, _, r, _ in satirlar]
    yz = [p for *_, p in satirlar]
    h1 = [r["hakem1"] for _, _, r, _ in satirlar]
    h2 = [r["hakem2"] for _, _, r, _ in satirlar]
    # Karsilastirma yontemi: herkese, ornekleme GIRMEYEN cevaplarin ortalamasini ver.
    secilen_id = {r["id"] for s in secim for r in s}
    kalan = [r["insan"] for g in gruplar.values() for r in g if r["id"] not in secilen_id]
    print(f"\nPuanlanan cevap: {len(satirlar)}   Olcek: 0-{MAX_PUAN:g}")
    print(f"Yapay zeka - insan ortalamasi MAE:   {mae(insan, yz):.2f}")
    if kalan:
        sabit = statistics.fmean(kalan)
        print(f"Herkese ortalama ({sabit:.2f}) verilse MAE: {mae(insan, [sabit] * len(insan)):.2f}")
    print(f"Yapay zeka - tek hakem MAE:          {(mae(h1, yz) + mae(h2, yz)) / 2:.2f}")
    print(f"Hakem - hakem MAE:                   {mae(h1, h2):.2f}")
    print(f"Insan notuna 1 puan icinde:          %{100 * statistics.fmean(abs(x - y) <= 1 for x, y in zip(insan, yz)):.0f}")
    print(f"Pearson (yapay zeka - insan):        {pearson(insan, yz):.2f}")
    print(f"Ortalama puan: insan {statistics.fmean(insan):.2f}, yapay zeka {statistics.fmean(yz):.2f}")
    print("\nSoru bazinda:")
    for i in range(1, a.sorular + 1):
        s = [(r["insan"], p) for _, no, r, p in satirlar if no == i]
        if s:
            x, y = zip(*s)
            print(f"  S{i} n={len(s):<3} MAE={mae(x, y):.2f} r={pearson(x, y):5.2f}  {sorular[i - 1][0][:60]}")

    with open(a.cikti, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ogrenci", "soru_no", "mohler_id", "soru", "cevap", "hakem1", "hakem2", "insan", "yz"])
        for j, i, r, p in satirlar:
            w.writerow([j, i, r["id"], r["soru"], r["cevap"], r["hakem1"], r["hakem2"], r["insan"], p])
    print(f"\nAyrintilar: {a.cikti}")
    return 0 if tamam else 2


if __name__ == "__main__":
    sys.exit(main())
