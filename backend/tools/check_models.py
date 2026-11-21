"""Hangi Gemini modellerinin AKTIF oldugunu tek denemeyle tarar.

Calistirma: .venv\\Scripts\\python.exe -m tools.check_models
Her model icin TEK deneme (retry yok): 200 = calisiyor, 404 = model yok,
503/504 = model var ama yogun. Sonuc: calisan ilk modeli bul.
"""
from google import genai

from app.core.config import settings

aday_modeller = [
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.5-flash",
    "gemini-3-flash",
    "gemini-flash-latest",
    "gemini-3.8-pro",
    "gemini-3-pro",
    "gemini-pro-latest",
]

client = genai.Client(
    api_key=settings.gemini_api_key,
    http_options={"timeout": 45_000},
)

for model in aday_modeller:
    try:
        yanit = client.models.generate_content(
            model=model, contents="Sadece 'OK' yaz."
        )
        print(f"[200 CALISIYOR] {model} -> {yanit.text}", flush=True)
        print(f"ONERILEN MODEL: {model}", flush=True)
        break
    except Exception as e:
        kod = getattr(e, "code", type(e).__name__)
        print(f"{model} -> kod={kod}", flush=True)
