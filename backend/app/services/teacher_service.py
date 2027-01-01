"""Hoca paneli servisi: hoca gorusu icin veri bir araya getirme ve hoca islemleri.

Sorumluluklari (Tek Sorumluluk Ilkesi):
1. Odevdeki tum teslimleri soru soru puanlarla ozetlemek
2. Itiraz gecmisini (not_gecmisi denetim izi) odev bazinda cekmek
3. Disa aktarim (CSV/Excel) icin satir verisini uretmek
4. Hoca kararlari: yonlendirilen itirazi onayla/reddet, puani elle duzelt,
   notu kesinlestir, teslimi sil

Yetkilendirme: her islem, odevin SAHIBI hocaya aittir (`odev.teacher_id`).
Baska hocanin odevinde islem yapmak YetkiHatasi'dir (router 403 doner).

Not: CSV/Excel SERI'LESTIRME (dosya icerigi) router'in isidir; servis
yalnizca baslik + satirlari uretir. Boylece format eklemek servisi
degistirmez (Open/Closed Ilkesi).
"""
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    AppealMessage,
    Assignment,
    Evaluation,
    NotGecmisi,
    Question,
    Submission,
    Teacher,
)
from app.schemas.teacher import (
    BekleyenItirazOut,
    ItirazKaydiOut,
    ItirazMesajiOut,
    KesinlestirOut,
    OdevIncelemeOut,
    PuanIslemOut,
    SoruIncelemeOut,
    SoruPuanOut,
    TeslimOzetOut,
)
from app.services.cevap_ayirma import cevaplari_ayir

BEKLEYEN = "ogretmene_yonlendirildi"


class OdevBulunamadiHatasi(Exception):
    pass


class KayitBulunamadiHatasi(Exception):
    pass


class YetkiHatasi(Exception):
    """Islem yapilmak istenen odev/teslim bu hocaya ait degil."""


class GecersizIslemHatasi(Exception):
    """Kaydin mevcut durumunda bu islem yapilamaz (router 409 doner)."""


class PuanAraligiHatasi(Exception):
    """Puan 0..max_puan disinda (router 422 doner)."""


class TeacherService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ======================================================== OKUMA ========

    def teslimleri_listele(self, assignment_id: int, hoca: Teacher) -> list[TeslimOzetOut]:
        """Odevin tum teslimlerini puanlariyla birlikte dondurur."""
        self._odevi_al(assignment_id, hoca)
        sorular = self._sorular(assignment_id)
        teslimler = list(
            self.db.scalars(
                select(Submission)
                .where(Submission.assignment_id == assignment_id)
                .order_by(Submission.id.desc())  # en yeni teslim ustte
            )
        )
        degerlendirmeler = self._degerlendirme_haritasi(teslimler)

        ozetler = []
        for t in teslimler:
            soru_puanlari = []
            for s in sorular:
                d = degerlendirmeler.get((t.id, s.id))
                soru_puanlari.append(
                    SoruPuanOut(
                        question_id=s.id,
                        evaluation_id=d.id if d else None,
                        soru_no=s.sira,
                        puan=d.puan if d else None,
                        max_puan=s.max_puan,
                        onerilen_puan=(
                            d.onerilen_puan if d and d.itiraz_durumu == BEKLEYEN else None
                        ),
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
                    kesinlesti=bool(t.kesinlesti),
                    toplam_puan=t.toplam_puan,
                    max_toplam=sum(s.max_puan for s in sorular),
                    olusturulma_zamani=t.olusturulma_zamani,
                    sorular=soru_puanlari,
                )
            )
        return ozetler

    def odev_incele(self, submission_id: int, hoca: Teacher) -> OdevIncelemeOut:
        """Ogrencinin cevaplarini ve yapay zeka degerlendirmesini soru soru dondurur."""
        t = self._teslimi_al(submission_id, hoca)
        sorular = self._sorular(t.assignment_id)
        degerlendirmeler = self._degerlendirme_haritasi([t])
        metin = t.cikarilan_metin or ""
        # Soru numaralari (sira) 1..n'dir; ayrim kesin degilse cevaplar None kalir.
        cevaplar = cevaplari_ayir(metin, len(sorular)) or {}

        incelemeler = []
        for s in sorular:
            d = degerlendirmeler.get((t.id, s.id))
            soru = SoruIncelemeOut(
                soru_no=s.sira,
                soru_metni=s.soru_metni,
                cevap_anahtari=s.cevap_anahtari,
                rubrik=s.rubrik,
                max_puan=s.max_puan,
                ogrenci_cevabi=cevaplar.get(s.sira),
            )
            if d:
                soru.puan = d.puan
                soru.ilk_puan = d.ilk_puan
                soru.dogru_kisimlar = d.dogru_kisimlar
                soru.hatalar = d.hatalar
                soru.geri_bildirim = d.geri_bildirim
                soru.itiraz_durumu = d.itiraz_durumu
                soru.mesajlar = [
                    ItirazMesajiOut(
                        gonderen=m.gonderen, icerik=m.icerik, olusturulma_zamani=m.olusturulma_zamani
                    )
                    for m in sorted(d.appeal_messages, key=lambda m: m.id)
                ]
            incelemeler.append(soru)
        return OdevIncelemeOut(
            id=t.id,
            odev_baslik=t.assignment.baslik,
            ad=t.ad,
            soyad=t.soyad,
            ogrenci_no=t.ogrenci_no,
            durum=t.durum,
            kesinlesti=bool(t.kesinlesti),
            toplam_puan=t.toplam_puan,
            max_toplam=sum(s.max_puan for s in sorular),
            olusturulma_zamani=t.olusturulma_zamani,
            odev_metni=metin,
            sorular=incelemeler,
        )

    def itiraz_gecmisi(self, assignment_id: int, hoca: Teacher) -> list[ItirazKaydiOut]:
        """Odevdeki tum denetim izi kayitlarini (not_gecmisi) dondurur."""
        self._odevi_al(assignment_id, hoca)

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

    def bekleyen_itirazlar(
        self, assignment_id: int, hoca: Teacher
    ) -> list[BekleyenItirazOut]:
        """Ogretmene yonlendirilmis ve henuz karara baglanmamis itirazlar."""
        self._odevi_al(assignment_id, hoca)
        satirlar = self.db.execute(
            select(Evaluation, Submission, Question)
            .join(Submission, Evaluation.submission_id == Submission.id)
            .join(Question, Evaluation.question_id == Question.id)
            .where(
                Submission.assignment_id == assignment_id,
                Evaluation.itiraz_durumu == BEKLEYEN,
            )
            .order_by(Evaluation.id)
        ).all()

        sonuc = []
        for d, t, s in satirlar:
            mesajlar = sorted(d.appeal_messages, key=lambda m: m.id)
            son_ogrenci = next((m for m in reversed(mesajlar) if m.gonderen == "ogrenci"), None)
            son_sistem = next((m for m in reversed(mesajlar) if m.gonderen == "sistem"), None)
            sonuc.append(
                BekleyenItirazOut(
                    evaluation_id=d.id,
                    submission_id=t.id,
                    ogrenci_no=t.ogrenci_no,
                    ad_soyad=f"{t.ad} {t.soyad}",
                    soru_no=s.sira,
                    soru_metni=s.soru_metni,
                    max_puan=s.max_puan,
                    mevcut_puan=d.puan,
                    onerilen_puan=d.onerilen_puan,
                    ogrenci_argumani=son_ogrenci.icerik if son_ogrenci else None,
                    yz_mesaji=son_sistem.icerik if son_sistem else None,
                    olusturulma_zamani=son_ogrenci.olusturulma_zamani if son_ogrenci else None,
                )
            )
        return sonuc

    def export_verisi(
        self, assignment_id: int, hoca: Teacher, sadece_kesinlesen: bool = False
    ) -> tuple[list[str], list[list]]:
        """Disa aktarim icin baslik ve satir verisi uretir.

        Donen satirlardaki degerler CSV/Excel'e dogrudan yazilabilir:
        str, int, float veya None (None -> bos hucre).
        `sadece_kesinlesen=True`: yalnizca ogretmenin onayladigi (kesinlesen) notlar.
        """
        self._odevi_al(assignment_id, hoca)
        sorular = self._sorular(assignment_id)
        sorgu = select(Submission).where(Submission.assignment_id == assignment_id)
        if sadece_kesinlesen:
            sorgu = sorgu.where(Submission.kesinlesti.is_(True))
        teslimler = list(self.db.scalars(sorgu.order_by(Submission.id.asc())))
        degerlendirmeler = self._degerlendirme_haritasi(teslimler)

        basliklar = ["Ogrenci No", "Ad", "Soyad", "Durum"]
        for s in sorular:
            basliklar.append(f"Soru {s.sira} Puan")
            basliklar.append(f"Soru {s.sira} Max")
        # Mevcut sutun konumlari bozulmasin diye yeni sutun SONA eklenir.
        basliklar += ["Toplam Puan", "Max Toplam", "Itiraz Durumu", "Kesinlesti"]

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
            satir.append("evet" if t.kesinlesti else "hayir")
            satirlar.append(satir)

        return basliklar, satirlar

    # ===================================================== HOCA ISLEMLERI ==

    def itiraz_karari(
        self, evaluation_id: int, hoca: Teacher, karar: str, gerekce: str | None
    ) -> PuanIslemOut:
        """Yonlendirilen itirazi onaylar (YZ onerisi uygulanir) veya reddeder."""
        d = self._degerlendirmeyi_al(evaluation_id, hoca)
        if d.itiraz_durumu != BEKLEYEN:
            raise GecersizIslemHatasi("Bu degerlendirmede ogretmen onayi bekleyen itiraz yok.")

        eski = d.puan
        gerekce = (gerekce or "").strip()
        if karar == "onayla":
            if d.onerilen_puan is None:
                raise GecersizIslemHatasi(
                    "Yapay zeka somut bir puan onermedi; 'puan duzelt' ile puani siz belirleyin."
                )
            yeni = min(max(d.onerilen_puan, 0.0), d.question.max_puan)
            d.puan = yeni
            aksiyon = "ogretmen_onayladi"
            varsayilan = "Ogretmen yapay zekanin onerdigi puani onayladi."
            ogrenci_mesaji = f"Ogretmen itirazinizi inceledi ve onayladi: puaniniz {eski:g} -> {yeni:g}."
        else:
            yeni = eski
            aksiyon = "ogretmen_reddetti"
            varsayilan = "Ogretmen itirazi inceledi; puan korundu."
            ogrenci_mesaji = f"Ogretmen itirazinizi inceledi; puaniniz {eski:g} olarak korundu."
        if gerekce:
            ogrenci_mesaji += f" Gerekce: {gerekce}"

        d.itiraz_durumu = "kapandi"
        self._kaydet_iz(d, aksiyon, eski, yeni, gerekce or varsayilan)
        self._ogretmen_mesaji(d, ogrenci_mesaji)
        toplam = self._toplami_guncelle(d.submission)
        self.db.commit()
        return PuanIslemOut(
            evaluation_id=d.id, puan=d.puan, toplam_puan=toplam, itiraz_durumu=d.itiraz_durumu
        )

    def puan_duzelt(
        self, evaluation_id: int, hoca: Teacher, puan: float, gerekce: str
    ) -> PuanIslemOut:
        """Bir sorunun puanini elle belirler (artirma da dusurme de olabilir)."""
        d = self._degerlendirmeyi_al(evaluation_id, hoca)
        max_puan = d.question.max_puan
        if not (0 <= puan <= max_puan):
            raise PuanAraligiHatasi(f"Puan 0 ile {max_puan:g} arasinda olmali.")
        bekliyordu = d.itiraz_durumu == BEKLEYEN
        if puan == d.puan and not bekliyordu:
            raise GecersizIslemHatasi("Girilen puan mevcut puanla ayni.")

        eski = d.puan
        d.puan = puan
        if bekliyordu:
            d.itiraz_durumu = "kapandi"  # ogretmen kendi puanini vererek itirazi sonlandirdi
        self._kaydet_iz(d, "ogretmen_duzeltme", eski, puan, gerekce.strip())
        self._ogretmen_mesaji(
            d, f"Ogretmen puaninizi duzeltti: {eski:g} -> {puan:g}. Gerekce: {gerekce.strip()}"
        )
        toplam = self._toplami_guncelle(d.submission)
        self.db.commit()
        return PuanIslemOut(
            evaluation_id=d.id, puan=d.puan, toplam_puan=toplam, itiraz_durumu=d.itiraz_durumu
        )

    def teslimi_kesinlestir(self, submission_id: int, hoca: Teacher) -> None:
        """Notu kesinlestirir: bundan sonra itiraz alinmaz, 'kesinlesen' export'a girer."""
        teslim = self._teslimi_al(submission_id, hoca)
        self._kesinlestirilebilir_mi(teslim)
        if not teslim.kesinlesti:
            teslim.kesinlesti = True
            teslim.kesinlesme_zamani = datetime.now(timezone.utc).replace(tzinfo=None)
            self.db.commit()

    def odevi_kesinlestir(self, assignment_id: int, hoca: Teacher) -> KesinlestirOut:
        """Odevdeki uygun tum teslimleri kesinlestirir (bekleyen itirazi olanlari atlar)."""
        self._odevi_al(assignment_id, hoca)
        teslimler = list(
            self.db.scalars(select(Submission).where(Submission.assignment_id == assignment_id))
        )
        kesinlesen = atlanan = 0
        simdi = datetime.now(timezone.utc).replace(tzinfo=None)
        for t in teslimler:
            if t.kesinlesti:
                continue
            try:
                self._kesinlestirilebilir_mi(t)
            except GecersizIslemHatasi:
                atlanan += 1
                continue
            t.kesinlesti = True
            t.kesinlesme_zamani = simdi
            kesinlesen += 1
        self.db.commit()
        return KesinlestirOut(kesinlesen=kesinlesen, atlanan=atlanan)

    def teslimi_sil(self, submission_id: int, hoca: Teacher) -> None:
        """Teslimi, degerlendirmelerini, sohbetlerini, denetim izini ve dosyasini siler.

        Kullanim: ogrenci yanlis dosya yukledi ve yeniden yuklemesi gerekiyor;
        ya da KVKK kapsaminda silme talebi.
        """
        teslim = self._teslimi_al(submission_id, hoca)
        dosya = teslim.dosya_yolu
        # not_gecmisi'nin cascade'i yok: elle silinir (yetim kayit kalmasin).
        self.db.execute(delete(NotGecmisi).where(NotGecmisi.submission_id == teslim.id))
        self.db.delete(teslim)  # evaluations + appeal_messages cascade ile silinir
        self.db.commit()
        if dosya:
            Path(dosya).unlink(missing_ok=True)

    # ======================================================= ic yardimcilar ==

    def _sorular(self, assignment_id: int) -> list[Question]:
        return list(
            self.db.scalars(
                select(Question)
                .where(Question.assignment_id == assignment_id)
                .order_by(Question.sira)
            )
        )

    def _degerlendirme_haritasi(
        self, teslimler: list[Submission]
    ) -> dict[tuple[int, int], Evaluation]:
        """(submission_id, question_id) -> Evaluation; tek sorgu (N+1 yok)."""
        if not teslimler:
            return {}
        kayitlar = self.db.scalars(
            select(Evaluation).where(Evaluation.submission_id.in_([t.id for t in teslimler]))
        )
        return {(d.submission_id, d.question_id): d for d in kayitlar}

    def _odevi_al(self, assignment_id: int, hoca: Teacher) -> Assignment:
        odev = self.db.get(Assignment, assignment_id)
        if odev is None:
            raise OdevBulunamadiHatasi("Odev bulunamadi.")
        if odev.teacher_id != hoca.id:
            raise YetkiHatasi("Bu odev size ait degil.")
        return odev

    def _teslimi_al(self, submission_id: int, hoca: Teacher) -> Submission:
        teslim = self.db.get(Submission, submission_id)
        if teslim is None:
            raise KayitBulunamadiHatasi("Teslim bulunamadi.")
        self._odevi_al(teslim.assignment_id, hoca)
        return teslim

    def _degerlendirmeyi_al(self, evaluation_id: int, hoca: Teacher) -> Evaluation:
        d = self.db.get(Evaluation, evaluation_id)
        if d is None:
            raise KayitBulunamadiHatasi("Degerlendirme bulunamadi.")
        self._odevi_al(d.submission.assignment_id, hoca)
        return d

    def _kesinlestirilebilir_mi(self, teslim: Submission) -> None:
        if teslim.durum != "degerlendirildi":
            raise GecersizIslemHatasi("Teslim henuz degerlendirilmedi.")
        bekleyen = self.db.scalars(
            select(Evaluation.id).where(
                Evaluation.submission_id == teslim.id,
                Evaluation.itiraz_durumu == BEKLEYEN,
            )
        ).first()
        if bekleyen is not None:
            raise GecersizIslemHatasi("Karara baglanmamis (ogretmene yonlendirilmis) itiraz var.")

    def _kaydet_iz(
        self, d: Evaluation, aksiyon: str, eski: float, yeni: float, gerekce: str
    ) -> None:
        self.db.add(
            NotGecmisi(
                submission_id=d.submission_id,
                question_id=d.question_id,
                aksiyon=aksiyon,
                eski_puan=eski,
                yeni_puan=yeni,
                gerekce=gerekce,
            )
        )

    def _ogretmen_mesaji(self, d: Evaluation, metin: str) -> None:
        """Ogretmen kararini ogrencinin itiraz sohbetinde de gorunur kilar."""
        self.db.add(AppealMessage(evaluation_id=d.id, gonderen="ogretmen", icerik=metin))

    def _toplami_guncelle(self, teslim: Submission) -> float:
        self.db.flush()
        self.db.refresh(teslim)
        teslim.toplam_puan = sum(e.puan for e in teslim.evaluations if e.puan is not None)
        return teslim.toplam_puan
