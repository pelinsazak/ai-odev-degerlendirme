"""Degerlendirme semalari.

Iki farkli amaca hizmet eder:
1. DEGERLENDIRME_JSON_SEMASI: LLM'e verdigimiz JSON semasi
   (structured output -- modelin cevabi bu semaya uymak ZORUNDA).
   Gemini sema formatinda tip adlari BUYUK harftir: OBJECT, ARRAY,
   INTEGER, NUMBER, STRING.
2. Pydantic modelleri: API'nin ogrenciye dondugu cevap semasi.
"""
from pydantic import BaseModel, ConfigDict

# ---------------------------------------------------------------------------
# LLM'e verilen JSON semasi (modelin donmesi gereken yapi)
# ---------------------------------------------------------------------------
DEGERLENDIRME_JSON_SEMASI: dict = {
    "type": "OBJECT",
    "properties": {
        "degerlendirmeler": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "soru_no": {
                        "type": "INTEGER",
                        "description": "Sorunun numarasi (1'den baslar)",
                    },
                    "puan": {"type": "NUMBER", "description": "Verilen puan"},
                    "dogru_kisimlar": {
                        "type": "STRING",
                        "description": "Ogrenci cevabindaki dogru ogeler",
                    },
                    "hatalar": {
                        "type": "STRING",
                        "description": "Cevaptaki eksik veya yanlis kisimlar",
                    },
                    "geri_bildirim": {
                        "type": "STRING",
                        "description": "Ogrenciye kisa, yapici geri bildirim",
                    },
                },
                "required": [
                    "soru_no",
                    "puan",
                    "dogru_kisimlar",
                    "hatalar",
                    "geri_bildirim",
                ],
            },
        }
    },
    "required": ["degerlendirmeler"],
}

# ---------------------------------------------------------------------------
# API cevap modelleri (ogrenciye donen)
# ---------------------------------------------------------------------------


class SoruDegerlendirmeOut(BaseModel):
    """Tek bir sorunun degerlendirme ozeti."""

    model_config = ConfigDict(from_attributes=True)

    question_id: int
    soru_no: int
    puan: float
    max_puan: float
    dogru_kisimlar: str | None = None
    hatalar: str | None = None
    geri_bildirim: str | None = None
    itiraz_durumu: str


class DegerlendirmeSonucOut(BaseModel):
    """Tum odev icin degerlendirme ozeti."""

    submission_id: int
    durum: str
    # Hoca notu onayladiysa True: not kesinlesti, itiraz suresi kapandi.
    kesinlesti: bool = False
    toplam_puan: float
    sorular: list[SoruDegerlendirmeOut]
