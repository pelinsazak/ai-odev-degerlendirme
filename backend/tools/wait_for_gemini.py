"""Gemini bosalana kadar bekleyip ilk basarili cagriyi yakalar.

Calistirma: .venv\\Scripts\\python.exe -m tools.wait_for_gemini
Her 60 saniyede bir dener; toplam 20 deneme (~20 dk). Basari olursa
0 ile cikar, olmazsa 1 ile cikar.
"""
import time

from app.services.ai_gateway import AiGateway

TOPLAM_DENEME = 20
BEKLEME = 60

gw = AiGateway()

for i in range(1, TOPLAM_DENEME + 1):
    try:
        yanit = gw.metin_uret(
            "Kisa cevap ver.", "Sadece 'OK' yaz."
        )
        print(f"[BASARILI] deneme {i}: {yanit}", flush=True)
        break
    except Exception as e:
        print(f"deneme {i}: {getattr(e, 'code', type(e).__name__)} -- {str(e)[:80]}", flush=True)
        if i < TOPLAM_DENEME:
            time.sleep(BEKLEME)
else:
    print("20 denemede de basarisiz -- model hala yogun.", flush=True)
    raise SystemExit(1)
