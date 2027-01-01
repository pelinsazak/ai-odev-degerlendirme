"""Hoca paneli API semalari.

Hocanin gordurdugu ve yaptigi isler:
1. Odevdeki tum teslimler + soru soru puanlar (teslim tablosu)
2. Itiraz gecmisi (not_gecmisi denetim izi)
3. Puanlari disa aktarma (CSV / Excel)
4. Ogretmene yonlendirilen itirazlari onaylama/reddetme
5. Elle puan duzeltme, notu kesinlestirme, teslim silme

Not: Bu semalar YALNIZCA hoca arayuzune ozgu alanlari tasir;
ogrenciye donen semalardan (evaluation.py) ayri tutulur.
"""
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field

# Veritabani zamanlari UTC'dir ama dilim bilgisi tasimaz. Belirtilmezse tarayici
# yerel saat sanir ve Turkiye'de 3 saat geri gosterir.
UtcZaman = Annotated[
    datetime,
    AfterValidator(lambda z: z.replace(tzinfo=timezone.utc) if z.tzinfo is None else z),
]


class SoruPuanOut(BaseModel):
    """Teslim ozetindeki tek sorunun puan bilgisi."""

    question_id: int
    evaluation_id: int | None = None  # degerlendirilmemis teslimde None
    soru_no: int
    puan: float | None = None  # degerlendirilmemis teslimde None
    max_puan: float
    onerilen_puan: float | None = None  # yonlendirilen itirazda YZ onerisi
    itiraz_durumu: str  # acik | kapandi | ogretmene_yonlendirildi
    itiraz_turu_sayisi: int


class TeslimOzetOut(BaseModel):
    """Hoca panelinde gorunen tek teslim satiri."""

    id: int
    ad: str
    soyad: str
    ogrenci_no: str
    durum: str  # yuklendi | degerlendirildi
    kesinlesti: bool = False
    toplam_puan: float | None = None
    max_toplam: float  # odevdeki tum sorularin max puan toplami
    olusturulma_zamani: UtcZaman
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
    olusturulma_zamani: UtcZaman


class BekleyenItirazOut(BaseModel):
    """Ogretmen onayi bekleyen (yonlendirilmis) itiraz."""

    evaluation_id: int
    submission_id: int
    ogrenci_no: str
    ad_soyad: str
    soru_no: int
    soru_metni: str
    max_puan: float
    mevcut_puan: float
    onerilen_puan: float | None = None  # None: YZ somut puan onermedi
    ogrenci_argumani: str | None = None
    yz_mesaji: str | None = None
    olusturulma_zamani: UtcZaman | None = None


class ItirazMesajiOut(BaseModel):
    gonderen: str  # ogrenci | sistem | ogretmen
    icerik: str
    olusturulma_zamani: UtcZaman


class SoruIncelemeOut(BaseModel):
    """Inceleme ekranindaki tek soru: cevap + yapay zekanin degerlendirmesi."""

    soru_no: int
    soru_metni: str
    cevap_anahtari: str
    rubrik: str
    max_puan: float
    ogrenci_cevabi: str | None = None  # None: metin soru bazinda ayrilamadi
    puan: float | None = None  # None: henuz degerlendirilmedi
    ilk_puan: float | None = None
    dogru_kisimlar: str | None = None
    hatalar: str | None = None
    geri_bildirim: str | None = None
    itiraz_durumu: str = ""
    mesajlar: list[ItirazMesajiOut] = []


class OdevIncelemeOut(BaseModel):
    """Tek teslimin hocaya gosterilen tam icerigi."""

    id: int
    odev_baslik: str
    ad: str
    soyad: str
    ogrenci_no: str
    durum: str
    kesinlesti: bool = False
    toplam_puan: float | None = None
    max_toplam: float
    olusturulma_zamani: UtcZaman
    odev_metni: str
    sorular: list[SoruIncelemeOut]


class ItirazKararIn(BaseModel):
    """Ogretmenin yonlendirilen itiraz hakkindaki karari."""

    karar: Literal["onayla", "reddet"]
    gerekce: str | None = Field(default=None, max_length=1000)


class PuanDuzeltIn(BaseModel):
    """Ogretmenin bir sorunun puanini elle belirlemesi."""

    puan: float = Field(ge=0, le=1000)
    gerekce: str = Field(min_length=5, max_length=1000)


class PuanIslemOut(BaseModel):
    """Puan/itiraz isleminin sonucu."""

    evaluation_id: int
    puan: float
    toplam_puan: float | None = None
    itiraz_durumu: str


class KesinlestirOut(BaseModel):
    """Toplu kesinlestirme sonucu."""

    kesinlesen: int
    atlanan: int  # degerlendirilmemis veya bekleyen itirazi olan teslimler
