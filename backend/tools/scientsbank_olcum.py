"""SciEntsBank etiketleriyle yapay zeka puanlamasini karsilastirir.

SciEntsBank'ta sayisal puan yok, her ogrenci cevabi icin ETIKET var
(correct / partially_correct_incomplete / contradictory / irrelevant / non_domain).
Bu arac her soruyu 2 uzerinden puanlatir (dogru=2, kismen=1, yanlis=0), puani
etikete cevirir ve veri setindeki etiketle karsilastirir.

Etiket eslemesi (yapay zeka puani -> tahmin):
    puan >= 1.5  -> correct
    0.5 <= puan < 1.5 -> partial
    puan < 0.5   -> incorrect   (contradictory + irrelevant + non_domain)

Uygulamanin GERCEK akisi gecici veritabaniyla calisir; kota biterse ayni komut
kaldigi yerden surer (bkz. olcum_ortak.py).
KOTA: bir ogrenci dosyasi birden cok soruyu icerir ve TEK istek tuketir.
Istek sayisi = --ogrenci. Etiketli cevap sayisi = --sorular x --ogrenci.

Veri (backend klasorunden):
    python -m pip install datasets pandas
    python -c "from datasets import load_dataset; load_dataset('nkazi/SciEntsBank', split='test_ua').to_csv('scientsbank.csv')"
Kullanim:
    python -m tools.scientsbank_olcum --csv scientsbank.csv --sorular 5 --ogrenci 6
    python -m tools.scientsbank_olcum --csv scientsbank.csv --sahte     # Gemini'siz deneme
"""
import argparse
import csv
import random
import sys
from collections import Counter, OrderedDict

from tools import olcum_ortak  # app'ten once: ortam degiskenlerini ayarlar

ETIKET_ADLARI = ["correct", "contradictory", "partially_correct_incomplete", "irrelevant", "non_domain"]
MAX_PUAN = 2.0
RUBRIK = (
    "2 puan: Ogrenci cevabi referans cevaptaki temel bilgiyi dogru ve eksiksiz verir. "
    "1 puan: Kismen dogru veya eksik; referans cevabin onemli bir kismini icerir ama eksiktir. "
    "0 puan: Referans cevapla celisir, soruyla ilgisizdir veya alan disidir."
)
# Ogrenci/soru dongusunde hangi etiketten cevap secilecek (cesitlilik icin)
DONGU = ["correct", "partially_correct_incomplete", "contradictory", "irrelevant"]


def tahmin_et(puan: float) -> str:
    if puan >= 1.5:
        return "correct"
    if puan >= 0.5:
        return "partial"
    return "incorrect"


def gercek_grup(etiket: str) -> str:
    if etiket == "correct":
        return "correct"
    if etiket == "partially_correct_incomplete":
        return "partial"
    return "incorrect"


def etiket_adi(deger: str) -> str:
    deger = str(deger).strip()
    return ETIKET_ADLARI[int(deger)] if deger.isdigit() else deger


def veriyi_oku(yol, kolonlar):
    soru_k, ref_k, cevap_k, etiket_k = kolonlar
    gruplar: "OrderedDict[str, dict]" = OrderedDict()
    with open(yol, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            cevap = " ".join(str(r.get(cevap_k, "")).split())
            if not cevap:
                continue
            q = " ".join(r[soru_k].split())
            g = gruplar.setdefault(q, {"ref": " ".join(r[ref_k].split()), "cevaplar": {}})
            g["cevaplar"].setdefault(etiket_adi(r[etiket_k]), []).append(cevap)
    return gruplar


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv")
    ap.add_argument("--kolonlar", default="question,reference_answer,student_answer,label")
    ap.add_argument("--sorular", type=int, default=5)
    ap.add_argument("--ogrenci", type=int, default=6)
    ap.add_argument("--tohum", type=int, default=7, help="rastgele secim tohumu (tekrarlanabilirlik)")
    ap.add_argument("--bekleme", type=float, default=2.0)
    ap.add_argument("--sahte", action="store_true")
    ap.add_argument("--cikti", default="scientsbank_sonuc.csv")
    a = ap.parse_args()

    if not a.csv and not a.sahte:
        ap.error("--csv gerekli (Gemini'siz deneme icin --sahte)")
    if a.sahte and not a.csv:
        sahte_veri = {}
        for qi in range(a.sorular):
            sahte_veri[f"Soru {qi}?"] = {"ref": f"ref {qi}", "cevaplar": {e: [f"cevap {qi} {e}"] for e in ETIKET_ADLARI}}
        gruplar = sahte_veri
    else:
        gruplar = veriyi_oku(a.csv, a.kolonlar.split(","))

    # Dort ana etiketten de cevabi olan sorulari tercih et
    uygun = [(q, g) for q, g in gruplar.items() if all(g["cevaplar"].get(e) for e in DONGU)]
    if len(uygun) < a.sorular:
        print(f"Yeterli soru yok: dort etiketten de cevabi olan {len(uygun)} soru bulundu (istenen {a.sorular}).")
        return 1
    rng = random.Random(a.tohum)
    secilen = rng.sample(uygun, a.sorular)

    # ogrenci j, soru i icin etiket: DONGU[(i + j) % 4]. Ayni cevap, o etikette baska
    # cevap kaldigi surece iki kez secilmez.
    havuz = [{e: rng.sample(c, len(c)) for e, c in g["cevaplar"].items()} for _, g in secilen]
    ogrenciler, etiketler = [], {}
    for j in range(a.ogrenci):
        cevaplar = []
        for i in range(a.sorular):
            etiket = DONGU[(i + j) % len(DONGU)]
            secenek = havuz[i][etiket]
            cevaplar.append(secenek[(j // len(DONGU)) % len(secenek)])
            etiketler[(j + 1, i + 1)] = etiket
        ogrenciler.append(cevaplar)

    puanlar, tamam = olcum_ortak.puanlat(
        [(q, g["ref"], RUBRIK, MAX_PUAN) for q, g in secilen], ogrenciler, a.cikti, a.bekleme, a.sahte
    )
    sonuc = [
        (n, no, e, puanlar[(n, no)], gercek_grup(e), tahmin_et(puanlar[(n, no)]))
        for (n, no), e in etiketler.items() if (n, no) in puanlar
    ]

    if not sonuc:
        print("Hic sonuc alinamadi (Gemini hatasi/kota?). Yukaridaki hata satirlarina bakin.")
        return 1

    N = len(sonuc)
    dogru3 = sum(1 for r in sonuc if r[4] == r[5])
    dogru2 = sum(1 for r in sonuc if (r[4] == "correct") == (r[5] == "correct"))
    print(f"\nEtiketli cevap: {N}  ")
    print(f"3 sinif dogrulugu (correct / partial / incorrect): %{dogru3 / N * 100:.0f}")
    print(f"2 sinif dogrulugu (correct / correct-degil):        %{dogru2 / N * 100:.0f}")
    gruplar_ = ["correct", "partial", "incorrect"]
    en_sik = Counter(r[4] for r in sonuc).most_common(1)[0]
    print(f"Hep '{en_sik[0]}' denseydi 3 sinif dogrulugu:     %{en_sik[1] / N * 100:.0f}")
    f1ler = []
    for g in gruplar_:
        tp = sum(r[4] == g and r[5] == g for r in sonuc)
        toplam = sum(r[4] == g for r in sonuc) + sum(r[5] == g for r in sonuc)
        f1ler.append(2 * tp / toplam if toplam else 0.0)
    print(f"Makro F1 (3 sinif): {sum(f1ler) / len(f1ler):.2f}")
    print("\nKarisiklik matrisi (satir: gercek, sutun: yapay zeka tahmini)")
    print(f"{'':<12}" + "".join(f"{g:>11}" for g in gruplar_))
    sayac = Counter((r[4], r[5]) for r in sonuc)
    for g in gruplar_:
        print(f"{g:<12}" + "".join(f"{sayac[(g, t)]:>11}" for t in gruplar_))
    print("\nOrijinal 5 etikete gore ortalama yapay zeka puani (0-2):")
    for e in DONGU:
        ps = [r[3] for r in sonuc if r[2] == e]
        if ps:
            print(f"  {e:<30} n={len(ps):<3} ort={sum(ps) / len(ps):.2f}")

    with open(a.cikti, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ogrenci", "soru", "gercek_etiket", "yz_puani", "gercek_grup", "yz_tahmini"])
        w.writerows(sonuc)
    print(f"\nAyrintilar: {a.cikti}")
    return 0 if tamam else 2


if __name__ == "__main__":
    sys.exit(main())
