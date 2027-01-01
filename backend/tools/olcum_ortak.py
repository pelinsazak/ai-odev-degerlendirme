"""Olcum betiklerinin ortak kismi: uygulamanin GERCEK akisiyla puanlatma.

- Gecici veritabani kullanir; gelistirme veritabanina dokunmaz.
- Yedek modeli kapatir: tek olcumde iki modelin puanlari karismasin.
- Her ogrenciden sonra ara kayit yazar; kota biterse ayni komut kaldigi yerden surer.

Bu modul `app` modullerinden ONCE import edilmelidir (ortam degiskenlerini ayarlar).
"""
import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path

_GECICI = tempfile.mkdtemp(prefix="olcum_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_GECICI, 'olcum.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(Path(_GECICI, "uploads"))
os.environ["GEMINI_FALLBACK_MODEL"] = ""
# Cok sorulu istekler yogun saatlerde 60 sn sinirina takilip 504 aliyor.
os.environ["GEMINI_ZAMAN_ASIMI_SN"] = "180"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Ust uste bu kadar hatadan sonra durulur (kota bitmis veya model uzun sure yogun).
MAX_ARDISIK_HATA = 3
HATA_BEKLEME_SN = 60
# EvaluationService'in, modelin atladigi soruya yazdigi aciklama.
ATLANAN_SORU = "Cevap tespit edilemedi."


class _SahteGateway:
    """Gemini'siz deneme: soru numarasina gore sabit puan verir."""

    def __init__(self, soru_sayisi: int) -> None:
        self.soru_sayisi = soru_sayisi

    def json_uret(self, sistem, icerik, sema):
        return {"degerlendirmeler": [
            {"soru_no": n, "puan": n % 3, "dogru_kisimlar": "-", "hatalar": "-", "geri_bildirim": "sahte"}
            for n in range(1, self.soru_sayisi + 1)
        ]}


def _yaz(yol: Path, veri: dict) -> None:
    gecici = yol.with_name(yol.name + ".tmp")
    gecici.write_text(json.dumps(veri), encoding="utf-8")
    gecici.replace(yol)


def puanlat(sorular, ogrenciler, cikti, bekleme=2.0, sahte=False):
    """Her ogrenci dosyasini tek istekle puanlatir.

    sorular: [(soru, anahtar, rubrik, max_puan)]; ogrenciler: [[cevap, ...]] (soru sirasiyla)
    Donus: ({(ogrenci_no, soru_no): puan}, tamamlandi_mi). Modelin atladigi sorular
    sozluge girmez: 0 puan sayilirsa olcum yanlis olur.
    """
    from fastapi.testclient import TestClient

    from app.core.config import settings
    from app.core.security import sifre_hashle
    from app.db.session import SessionLocal
    from app.main import app
    from app.models import Assignment, Question, Teacher
    from app.routers import evaluations

    kimlik = hashlib.sha256(json.dumps(
        [sorular, ogrenciler, settings.gemini_model, settings.gemini_temperature, sahte]
    ).encode("utf-8")).hexdigest()
    ara = Path(f"{cikti}.ara.json")
    kayit = {"kimlik": kimlik, "puanlar": {}}
    if ara.exists():
        eski = json.loads(ara.read_text(encoding="utf-8"))
        if eski.get("kimlik") != kimlik:
            raise SystemExit(
                f"{ara} baska ayarlarla yapilmis bir olcume ait. Yeni olcum icin farkli bir --cikti adi verin."
            )
        kayit = eski
        print(f"Ara kayit bulundu: {len(kayit['puanlar'])}/{len(ogrenciler)} ogrenci hazir, kalanlar puanlanacak.")

    print(f"Model: {'SAHTE' if sahte else settings.gemini_model} (yedek model kapali)")
    asil_gateway = evaluations.AiGateway
    if sahte:
        evaluations.AiGateway = lambda: _SahteGateway(len(sorular))
    ardisik = 0
    try:
        with TestClient(app) as client:
            with SessionLocal() as db:
                hoca = Teacher(ad_soyad="Olcum", email="olcum@x.y", password_hash=sifre_hashle("x"))
                db.add(hoca)
                db.flush()
                odev = Assignment(teacher_id=hoca.id, baslik="Olcum")
                db.add(odev)
                db.flush()
                for i, (soru, anahtar, rubrik, max_puan) in enumerate(sorular, 1):
                    db.add(Question(assignment_id=odev.id, sira=i, soru_metni=soru,
                                    cevap_anahtari=anahtar, rubrik=rubrik, max_puan=max_puan))
                db.commit()
                odev_id = odev.id

            for n, cevaplar in enumerate(ogrenciler, 1):
                if str(n) in kayit["puanlar"]:
                    continue
                metin = "\n\n".join(f"{i}. {c}" for i, c in enumerate(cevaplar, 1))
                yuk = client.post(
                    "/submissions",
                    data={"assignment_id": odev_id, "ad": "Ogrenci", "soyad": str(n), "ogrenci_no": f"{n:09d}"},
                    files={"dosya": ("c.txt", metin.encode("utf-8"), "text/plain")},
                )
                if yuk.status_code != 201:
                    raise SystemExit(f"[{n}] yukleme hatasi {yuk.status_code}: {yuk.text[:200]}")
                print(f"[{n}/{len(ogrenciler)}] puanlatiliyor ({len(sorular)} soru, tek istek)...", flush=True)
                basla = time.time()
                r = client.post(
                    f"/submissions/{yuk.json()['id']}/evaluate",
                    headers={"X-Erisim-Kodu": yuk.json()["erisim_kodu"]},
                )
                if r.status_code != 200:
                    print(f"[{n}] hata {r.status_code}: {str(r.json().get('detail', ''))[:200]}")
                    ardisik += 1
                    if ardisik >= MAX_ARDISIK_HATA:
                        print("Ust uste hata, duruluyor. Nedeni yukaridaki kod= degerinde: 429 kota, 503/504 yogunluk.")
                        break
                    if bekleme > 0:
                        print(f"{HATA_BEKLEME_SN} sn beklenip siradaki ogrenciye geciliyor...", flush=True)
                        time.sleep(HATA_BEKLEME_SN)
                    continue
                ardisik = 0
                kayit["puanlar"][str(n)] = {
                    str(s["soru_no"]): s["puan"] for s in r.json()["sorular"] if s["hatalar"] != ATLANAN_SORU
                }
                _yaz(ara, kayit)
                print(f"[{n}] tamam ({time.time() - basla:.0f} sn)")
                if not sahte:
                    time.sleep(bekleme)
    except KeyboardInterrupt:
        print("\nDurduruldu (Ctrl+C).")
    finally:
        evaluations.AiGateway = asil_gateway

    tamam = len(kayit["puanlar"]) == len(ogrenciler)
    if not tamam:
        print(f"\nEKSIK OLCUM: {len(kayit['puanlar'])}/{len(ogrenciler)} ogrenci. "
              "Tamamlamak icin AYNI komutu yeniden calistirin.")
    puanlar = {(int(n), int(s)): p for n, ps in kayit["puanlar"].items() for s, p in ps.items()}
    atlanan = len(kayit["puanlar"]) * len(sorular) - len(puanlar)
    if atlanan:
        print(f"Modelin atladigi cevap: {atlanan} (hesaba katilmadi, raporda belirtin)")
    return puanlar, tamam
