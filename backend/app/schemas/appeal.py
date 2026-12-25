"""Itiraz modulu semalari.

Itirazda LLM'in donmesi gereken KARAR JSON semasi (structured output):
  karar: "puan_guncelle" | "puan_koru"
  yeni_puan, gerekce, ogrenciye_mesaj

Sohbet metni ile kararin AYRI tutulmasi: ogrenciye yalnizca
`ogrenciye_mesaj` gosterilir; karar ve puan is mantigina girer.
"""
from pydantic import BaseModel, Field

# LLM'e verilen karar semasi (modelin cevabi buna uymak ZORUNDA)
ITIRAZ_KARAR_SEMASI: dict = {
    "type": "OBJECT",
    "properties": {
        "karar": {
            "type": "STRING",
            "enum": ["puan_guncelle", "puan_koru"],
        },
        "yeni_puan": {
            "type": "NUMBER",
            "description": "Puan guncellenecekse yeni puan; aksi halde mevcut puan",
        },
        "gerekce": {
            "type": "STRING",
            "description": "Hangi rubrik maddesi neden karsilandi/karsilanmadi",
        },
        "ogrenciye_mesaj": {
            "type": "STRING",
            "description": "Ogrenciye gosterilecek nazik, anlasilir aciklama",
        },
    },
    "required": ["karar", "yeni_puan", "gerekce", "ogrenciye_mesaj"],
}


class ItirazGonder(BaseModel):
    """Ogrencinin gonderdigi itiraz argumani."""

    arguman: str = Field(min_length=5, max_length=5000)


class ItirazSonucOut(BaseModel):
    """Itiraz isleme sonucu (ogrenciye donen)."""

    karar: str  # puan_guncelle | puan_koru | ogretmene_yonlendirildi
    ogrenciye_mesaj: str
    yeni_puan: float | None = None
    kalan_itiraz_hakki: int


class AppealMesajOut(BaseModel):
    """Sohbet gecmisindeki tek mesaj."""

    model_config = {"from_attributes": True}

    gonderen: str  # ogrenci | sistem | ogretmen
    icerik: str
