"""Teslim (Submission) API semalari.

Pydantic semalari = API sozlesmesi:
hangi alanlar istenir, hangileri doner, tipleri nedir?
from_attributes=True: SQLAlchemy nesnelerinden otomatik donusum saglar.
"""
from pydantic import BaseModel, ConfigDict


class SubmissionOut(BaseModel):
    """Yukleme sonrasi donen ozet bilgi."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    assignment_id: int
    ad: str
    soyad: str
    ogrenci_no: str
    dosya_turu: str
    durum: str
    toplam_puan: float | None = None


class SubmissionDetayOut(SubmissionOut):
    """Ozet bilgi + dosyadan cikarilan metin."""

    cikarilan_metin: str | None = None


class SubmissionYuklemeOut(SubmissionDetayOut):
    """Yukleme cevabi: ogrenci erisim kodu YALNIZCA burada, bir kez gosterilir."""

    erisim_kodu: str
