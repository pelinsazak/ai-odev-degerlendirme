"""Hoca paneli API semalari.

Hocanin gordurdugu uc sey:
1. Odevdeki tum teslimler + soru soru puanlar (teslim tablosu)
2. Itiraz gecmisi (not_gecmisi denetim izi)
3. Puanlari disa aktarma (CSV / Excel)

Not: Bu semalar YALNIZCA hoca arayuzune ozgu alanlari tasir;
ogrenciye donen semalardan (evaluation.py) ayri tutulur.
"""
from datetime import datetime

from pydantic import BaseModel


class SoruPuanOut(BaseModel):
    """Teslim ozetindeki tek sorunun puan bilgisi."""

    question_id: int
    soru_no: int
    puan: float | None = None  # degerlendirilmemis teslimde None
    max_puan: float
    itiraz_durumu: str  # acik | kapandi | ogretmene_yonlendirildi
    itiraz_turu_sayisi: int


class TeslimOzetOut(BaseModel):
    """Hoca panelinde gorunen tek teslim satiri."""

    id: int
    ad: str
    soyad: str
    ogrenci_no: str
    durum: str  # yuklendi | degerlendirildi
    toplam_puan: float | None = None
    max_toplam: float  # odevdeki tum sorularin max puan toplami
    olusturulma_zamani: datetime
    sorular: list[SoruPuanOut]


class ItirazKaydiOut(BaseModel):
    """not_gecmisi'ndeki tek kayit (denetim izi satiri)."""

    id: int
    submission_id: int
    ogrenci_no: str
    ad_soyad: str  # "Ad Soyad" birlestirilmis
    soru_no: int
    aksiyon: str  # ilk_degerlendirme | puan_guncelle | puan_koru | ogretmene_yonlendirildi
    eski_puan: float | None = None
    yeni_puan: float | None = None
    gerekce: str | None = None
    ogrenci_argumani: str | None = None
    olusturulma_zamani: datetime


class HocaOut(BaseModel):
    """Hoca paneli odev olusturma formu icin hoca listesi satiri."""

    model_config = {"from_attributes": True}

    id: int
    ad_soyad: str
    email: str
