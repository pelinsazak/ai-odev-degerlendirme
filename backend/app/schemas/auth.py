"""Kimlik dogrulama semalari (giris / oturum)."""
from pydantic import BaseModel, ConfigDict, Field


class GirisBilgileri(BaseModel):
    """Hocanin giris formunda gonderdigi bilgiler."""

    email: str = Field(min_length=3, max_length=150)
    sifre: str = Field(min_length=4, max_length=128)


class HocaBilgiOut(BaseModel):
    """Giris yapan hocanin ozet bilgisi (token ile birlikte doner)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    ad_soyad: str
    email: str


class TokenOut(BaseModel):
    """Basarili giris sonrasi donen oturum cevabi."""

    access_token: str
    token_type: str = "bearer"
    hoca: HocaBilgiOut
