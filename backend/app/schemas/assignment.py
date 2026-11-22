"""Odev (Assignment) API semalari.

Pydantic'in gucu: giris semalari, kotu verinin uygulamaya GIRMESINI
en bastan engeller (validasyon). Ornek: bos soru listesi, negatif
max puan -> 422 dogrulama hatasi, is mantigi hic calismaz.
"""
from pydantic import BaseModel, ConfigDict, Field


class AssignmentOut(BaseModel):
    """Listelemede donen odev ozeti."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    baslik: str
    aciklama: str | None = None


class SoruCreate(BaseModel):
    """Hoca odev olustururken girdigi tek soru."""

    soru_metni: str = Field(min_length=5, max_length=5000)
    cevap_anahtari: str = Field(min_length=5, max_length=5000)
    rubrik: str = Field(min_length=5, max_length=5000)
    max_puan: float = Field(gt=0, le=100)


class AssignmentCreate(BaseModel):
    """Hocanin olusturdugu odev + sorulari.

    Not: teacher_id gonderilmez; hoca oturumdan (JWT) gelir. Boylece
    hicbir istemci baska bir hocanin adina odev olusturamaz.
    """

    baslik: str = Field(min_length=3, max_length=200)
    aciklama: str | None = None
    sorular: list[SoruCreate] = Field(min_length=1, max_length=50)


class SoruOut(BaseModel):
    """Olusturulan sorunun ozeti."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    sira: int
    soru_metni: str
    max_puan: float


class AssignmentDetayOut(AssignmentOut):
    """Odev + sorulari (olusturma sonrasi donen cevap)."""

    sorular: list[SoruOut]
