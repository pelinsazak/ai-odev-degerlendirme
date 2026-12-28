"""Uctan uca testler icin backend: gecici veritabani + sahte yapay zeka.

Gelistirme veritabanina ve Gemini'ye dokunmaz. Playwright kendisi baslatir
(frontend/playwright.config.ts); elle: python -m tools.e2e_sunucu

Sahte puanlama: her soru 5 puan. Itiraz metninde "HAKLI" varsa puan 8'e cikar,
"COK YUKSEK" varsa 10 onerilir (sinir asildigi icin ogretmene gider), yoksa korunur.
"""
import os
import re
import sys
import tempfile
from pathlib import Path

_GECICI = tempfile.mkdtemp(prefix="e2e_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_GECICI, 'e2e.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(Path(_GECICI, "uploads"))
os.environ["MAX_ITIRAZ_TURU"] = "2"
os.environ["PUAN_FARKI_ESIGI_ORANI"] = "0.40"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import uvicorn  # noqa: E402

from app.main import app  # noqa: E402
from app.routers import appeals, evaluations  # noqa: E402
from seed import seed  # noqa: E402

PORT = 8010


class SahteGateway:
    def json_uret(self, sistem, icerik, sema):
        if "degerlendirmeler" in sema["properties"]:
            return {"degerlendirmeler": [
                {"soru_no": int(n), "puan": 5, "dogru_kisimlar": "Temel fikir var.",
                 "hatalar": "Eksik aciklama.", "geri_bildirim": "Sahte geri bildirim."}
                for n in re.findall(r"^Soru (\d+):$", icerik, re.M)
            ]}
        arguman = icerik.rsplit("<itiraz_argumani>", 1)[1]
        for isaret, puan in (("COK YUKSEK", 10), ("HAKLI", 8)):
            if isaret in arguman:
                return {"karar": "puan_guncelle", "yeni_puan": puan, "gerekce": "Rubrik karsilaniyor.",
                        "ogrenciye_mesaj": "Itiraziniz hakli bulundu."}
        return {"karar": "puan_koru", "yeni_puan": 0, "gerekce": "Rubrik karsilanmiyor.",
                "ogrenciye_mesaj": "Puaniniz korundu."}


if __name__ == "__main__":
    evaluations.AiGateway = SahteGateway
    appeals.AiGateway = SahteGateway
    seed()
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
