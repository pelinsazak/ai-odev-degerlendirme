"""Hoca paneli servisi: hoca gorusu icin veri bir araya getirme.

Sorumluluklari (Tek Sorumluluk Ilkesi):
1. Odevdeki tum teslimleri soru soru puanlarla ozetlemek
2. Itiraz gecmisini (not_gecmisi denetim izi) odev bazinda cekmek
3. Disa aktarim (CSV/Excel) icin satir verisini uretmek

Not: CSV/Excel SERI'LESTIRME (dosya icerigi) router'in isidir; servis
yalnizca baslik + satirlari uretir. Boylece format eklemek servisi
degistirmez (Open/Closed Ilkesi).
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Assignment, Evaluation, NotGecmisi, Question, Submission
from app.schemas.teacher import ItirazKaydiOut, SoruPuanOut, TeslimOzetOut


class OdevBulunamadiHatasi(Exception):
    pass


class TeacherService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def teslimleri_listele(self, assignment_id: int) -> list[TeslimOzetOut]:
        """Odevin tum teslimlerini puanlariyla birlikte dondurur."""
        odev = self._odevi_al(assignment_id)
        sorular = list(
            self.db.scalars(
                select(Question)
                .where(Question.assignment_id == assignment_id)
                .order_by(Question.sira)
            )
        )
        teslimler = list(
            self.db.scalars(
                select(Submission)
                .where(Submission.assignment_id == assignment_id)
                .order_by(Submission.id.desc())  # en yeni teslim ustte
            )
        )

        # Tum degerlendirmeleri tek sorguda cek; (submission_id, question_id)
        # -> Evaluation eslemesi kur. N+1 sorgu sorunundan kacinir.
        degerlendirmeler: dict[tuple[int, int], Evaluation] = {}
        if teslimler:
            kayitlar = self.db.scalars(
                select(Evaluation).where(
                    Evaluation.submission_id.in_(t.id for t in teslimler)
                )
            )
            degerlendirmeler = {
                (d.submission_id, d.question_id): d for d in kayitlar
            }

        ozetler = []
        for t in teslimler:
            soru_puanlari = []
            for s in sorular:
                d = degerlendirmeler.get((t.id, s.id))
                soru_puanlari.append(
                    SoruPuanOut(
                        question_id=s.id,
                        soru_no=s.sira,
                        puan=d.puan if d else None,
                        max_puan=s.max_puan,
                        itiraz_durumu=d.itiraz_durumu if d else "",
                        itiraz_turu_sayisi=d.itiraz_turu_sayisi if d else 0,
                    )
                )
            ozetler.append(
                TeslimOzetOut(
                    id=t.id,
                    ad=t.ad,
                    soyad=t.soyad,
                    ogrenci_no=t.ogrenci_no,
                    durum=t.durum,
                    toplam_puan=t.toplam_puan,
                    max_toplam=sum(s.max_puan for s in sorular),
                    olusturulma_zamani=t.olusturulma_zamani,
                    sorular=soru_puanlari,
                )
            )
        return ozetler

    def itiraz_gecmisi(self, assignment_id: int) -> list[ItirazKaydiOut]:
        """Odevdeki tum denetim izi kayitlarini (not_gecmisi) dondurur."""
        self._odevi_al(assignment_id)

        kayitlar = (
            self.db.execute(
                select(NotGecmisi, Submission, Question)
                .join(Submission, NotGecmisi.submission_id == Submission.id)
                .join(Question, NotGecmisi.question_id == Question.id)
                .where(Submission.assignment_id == assignment_id)
                .order_by(NotGecmisi.id.desc())  # en yeni kayit ustte
            )
            .all()
        )
        return [
            ItirazKaydiOut(
                id=k.id,
                submission_id=t.id,
                ogrenci_no=t.ogrenci_no,
                ad_soyad=f"{t.ad} {t.soyad}",
                soru_no=s.sira,
                aksiyon=k.aksiyon,
                eski_puan=k.eski_puan,
                yeni_puan=k.yeni_puan,
                gerekce=k.gerekce,
                ogrenci_argumani=k.ogrenci_argumani,
                olusturulma_zamani=k.olusturulma_zamani,
            )
            for k, t, s in kayitlar
        ]

    def export_verisi(self, assignment_id: int) -> tuple[list[str], list[list]]:
        """Disa aktarim icin baslik ve satir verisi uretir.

        Donen satirlardaki degerler CSV/Excel'e dogrudan yazilabilir:
        str, int, float veya None (None -> bos hucre).
        """
        odev = self._odevi_al(assignment_id)
        sorular = list(
            self.db.scalars(
                select(Question)
                .where(Question.assignment_id == assignment_id)
                .order_by(Question.sira)
            )
        )
        teslimler = list(
            self.db.scalars(
                select(Submission)
                .where(Submission.assignment_id == assignment_id)
                .order_by(Submission.id.asc())
            )
        )

        degerlendirmeler: dict[tuple[int, int], Evaluation] = {}
        if teslimler:
            kayitlar = self.db.scalars(
                select(Evaluation).where(
                    Evaluation.submission_id.in_(t.id for t in teslimler)
                )
            )
            degerlendirmeler = {
                (d.submission_id, d.question_id): d for d in kayitlar
            }

        basliklar = ["Ogrenci No", "Ad", "Soyad", "Durum"]
        for s in sorular:
            basliklar.append(f"Soru {s.sira} Puan")
            basliklar.append(f"Soru {s.sira} Max")
        basliklar += ["Toplam Puan", "Max Toplam", "Itiraz Durumu"]

        satirlar = []
        for t in teslimler:
            satir: list = [t.ogrenci_no, t.ad, t.soyad, t.durum]
            itiraz_durumlari = []
            for s in sorular:
                d = degerlendirmeler.get((t.id, s.id))
                satir.append(d.puan if d else None)
                satir.append(s.max_puan)
                if d:
                    itiraz_durumlari.append(f"Soru {s.sira}: {d.itiraz_durumu}")
            satir.append(t.toplam_puan)
            satir.append(sum(s.max_puan for s in sorular))
            satir.append("; ".join(itiraz_durumlari) if itiraz_durumlari else "")
            satirlar.append(satir)

        return basliklar, satirlar

    # --- ic yardimcilar ----------------------------------------------------

    def _odevi_al(self, assignment_id: int) -> Assignment:
        odev = self.db.get(Assignment, assignment_id)
        if odev is None:
            raise OdevBulunamadiHatasi("Odev bulunamadi.")
        return odev
