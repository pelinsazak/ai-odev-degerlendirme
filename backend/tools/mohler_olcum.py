"""Mohler ASAG ornekleriyle yapay zeka puanlamasini insan notlariyla karsilastirir.

Uygulamanin GERCEK akisini (yukleme -> degerlendirme) gecici bir veritabaniyla
calistirir; gelistirme veritabaniniza dokunmaz. Gemini cagrilari gercektir
(backend/.env icindeki GEMINI_API_KEY kullanilir).

Kullanim (backend klasorunden):
    python -m tools.mohler_olcum                      # yerlesik 5 ornek
    python -m tools.mohler_olcum --csv mohler.csv     # kendi veri dosyaniz
    python -m tools.mohler_olcum --sahte              # Gemini'siz deneme (sadece betik testi)

CSV sutunlari (--csv): question, instructor_answer, student_answer, score_avg
(Hugging Face'teki MohlerASAG tablosunun disa aktarilmis hali; 0-5 olcegi.)
Sutun adlari farkliysa --kolonlar ile verin: soru,anahtar,cevap,puan
"""
import argparse
import csv
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

# Gecici veritabani/yukleme klasoru: app modulleri import edilmeden ONCE ayarlanmali.
_GECICI = tempfile.mkdtemp(prefix="mohler_olcum_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_GECICI, 'olcum.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(Path(_GECICI, "uploads"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

SORU = "What is the role of a prototype program in problem solving?"
ANAHTAR = "To simulate the behaviour of portions of the desired software product."
RUBRIK = (
    "5: Prototipin yazilimin istenen bolumlerinin davranisini simule ettigini acikca belirtir. "
    "3-4: Dogru fikre deginiyor ama eksik/dolayli. 1-2: Konuyla ilgili ama simulasyon fikrini kacirir. "
    "0: Alakasiz veya bos. Anahtar kavram: simulate (simulasyon)."
)
YERLESIK = [
    (SORU, ANAHTAR, "A quick, small program that shows the problem and a way to solve it in the final project.", 5.0),
    (SORU, ANAHTAR, "A temporary stand-in defined in the specification phase, simulating parts of the product.", 5.0),
    (SORU, ANAHTAR, "Simulates the software's behavior to allow error checking.", 4.0),
    (SORU, ANAHTAR, "Tackles high-risk problems to check feasibility and show a company the software is buildable.", 3.5),
    (SORU, ANAHTAR, "Gives users a first idea of the finished program and lets clients evaluate it, generating feedback.", 3.0),
]
MAX_PUAN = 5.0


def veriyi_oku(yol, kolonlar):
    soru_k, anahtar_k, cevap_k, puan_k = kolonlar
    with open(yol, newline="", encoding="utf-8-sig") as f:
        return [
            (r[soru_k], r[anahtar_k], r[cevap_k], float(r[puan_k]))
            for r in csv.DictReader(f)
            if r.get(cevap_k, "").strip()
        ]


def pearson(x, y):
    if len(x) < 2 or statistics.pstdev(x) == 0 or statistics.pstdev(y) == 0:
        return float("nan")
    mx, my = statistics.fmean(x), statistics.fmean(y)
    pay = sum((a - mx) * (b - my) for a, b in zip(x, y))
    return pay / (sum((a - mx) ** 2 for a in x) ** 0.5 * sum((b - my) ** 2 for b in y) ** 0.5)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv")
    ap.add_argument("--kolonlar", default="question,instructor_answer,student_answer,score_avg")
    ap.add_argument("--limit", type=int, default=0, help="en fazla N cevap (0 = hepsi)")
    ap.add_argument("--bekleme", type=float, default=2.0, help="cagrilar arasi bekleme (sn)")
    ap.add_argument("--sahte", action="store_true", help="Gemini yerine sahte puan (betik denemesi)")
    ap.add_argument("--cikti", default="mohler_sonuc.csv")
    a = ap.parse_args()

    veri = veriyi_oku(a.csv, a.kolonlar.split(",")) if a.csv else YERLESIK
    if a.limit:
        veri = veri[: a.limit]

    from fastapi.testclient import TestClient

    from app.core.security import sifre_hashle
    from app.db.session import SessionLocal
    from app.main import app
    from app.models import Assignment, Question, Teacher

    if a.sahte:
        from app.routers import evaluations

        class Sahte:
            def json_uret(self, s, i, sema):
                return {"degerlendirmeler": [{"soru_no": 1, "puan": 3, "dogru_kisimlar": "-", "hatalar": "-", "geri_bildirim": "sahte"}]}

        evaluations.AiGateway = lambda: Sahte()

    sorular = {}  # soru metni -> (assignment_id, question_id)
    with TestClient(app) as client, SessionLocal() as db:
        hoca = Teacher(ad_soyad="Olcum", email="olcum@x.y", password_hash=sifre_hashle("x"))
        db.add(hoca)
        db.flush()
        for soru, anahtar, _, _ in veri:
            if soru in sorular:
                continue
            odev = Assignment(teacher_id=hoca.id, baslik=f"Mohler {len(sorular) + 1}")
            db.add(odev)
            db.flush()
            q = Question(assignment_id=odev.id, sira=1, soru_metni=soru, cevap_anahtari=anahtar, rubrik=RUBRIK, max_puan=MAX_PUAN)
            db.add(q)
            db.flush()
            sorular[soru] = (odev.id, q.id)
        db.commit()

        satirlar, hatalar = [], 0
        for n, (soru, _, cevap, insan) in enumerate(veri, 1):
            odev_id, _ = sorular[soru]
            yuk = client.post(
                "/submissions",
                data={"assignment_id": odev_id, "ad": "Ogrenci", "soyad": str(n), "ogrenci_no": str(n)},
                files={"dosya": ("c.txt", cevap.encode("utf-8"), "text/plain")},
            )
            if yuk.status_code != 201:
                print(f"[{n}] yukleme hatasi {yuk.status_code}: {yuk.text[:120]}")
                hatalar += 1
                continue
            tid, kod = yuk.json()["id"], yuk.json()["erisim_kodu"]
            print(f"[{n}/{len(veri)}] Gemini'ye gonderiliyor (yogunlukta 1-3 dk surebilir)...", flush=True)
            basla = time.time()
            try:
                r = client.post(f"/submissions/{tid}/evaluate", headers={"X-Erisim-Kodu": kod})
            except KeyboardInterrupt:
                print("\nDurduruldu (Ctrl+C). Simdiye kadarki sonuclar ozetleniyor.")
                break
            if r.status_code != 200:
                print(f"[{n}] degerlendirme hatasi {r.status_code} ({time.time() - basla:.0f} sn): {r.json().get('detail', '')[:120]}")
                hatalar += 1
                continue
            yz = r.json()["sorular"][0]["puan"]
            satirlar.append((n, insan, yz, cevap))
            print(f"[{n}] insan={insan:<4} yz={yz:<4} fark={yz - insan:+.2f}  ({time.time() - basla:.0f} sn)  {cevap[:50]}")
            time.sleep(a.bekleme)

    if not satirlar:
        print("Hic sonuc alinamadi (Gemini hatasi?). Yukaridaki hata satirlarina bakin.")
        return 1
    insan = [s[1] for s in satirlar]
    yz = [s[2] for s in satirlar]
    mae = statistics.fmean(abs(a_ - b) for a_, b in zip(insan, yz))
    yakin = sum(abs(a_ - b) <= 1 for a_, b in zip(insan, yz)) / len(satirlar)
    print(f"\nOrnek: {len(satirlar)} (hata: {hatalar})")
    print(f"Ortalama mutlak hata (MAE): {mae:.2f} puan / {MAX_PUAN:g}")
    print(f"Insan notuna 1 puan icinde: %{yakin * 100:.0f}")
    print(f"Pearson korelasyonu: {pearson(insan, yz):.2f}")
    print(f"Ortalama: insan {statistics.fmean(insan):.2f}  yz {statistics.fmean(yz):.2f}")
    with open(a.cikti, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["no", "insan_puani", "yz_puani", "cevap"])
        w.writerows(satirlar)
    print(f"Ayrintilar: {a.cikti}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
