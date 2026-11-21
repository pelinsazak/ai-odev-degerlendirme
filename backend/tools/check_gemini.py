"""Gercek Gemini baglantisini dogrular (elle calistirilir).

Calistirma (backend klasorunden):
    .venv\\Scripts\\python.exe tools/check_gemini.py

Amac: Uygulamanin kullandigi AiGateway'i gercek API ile denemek.
(Test otomasyonu gercek API'ye dokunmaz; bu script yalnizca
gelistirme sirasinda elle calistirilir.)
"""
from app.services.ai_gateway import AiGateway


def main() -> None:
    gw = AiGateway()

    print("1) Basit metin uretimi deneniyor...", flush=True)
    yanit = gw.metin_uret(
        "Sen kisa cevap veren bir asistansin.",
        "Sadece 'Merhaba' yaz, baska bir sey yazma.",
    )
    print(f"   Cevap: {yanit}", flush=True)

    print("2) JSON semali uretim deneniyor...", flush=True)
    sonuc = gw.json_uret(
        "Verilen JSON semasina birebir uyan tek bir cevap ver.",
        "Soru: 2+2 kactir? Ogrenci cevabi: 4",
        {
            "type": "OBJECT",
            "properties": {"dogru_mu": {"type": "BOOLEAN"}},
            "required": ["dogru_mu"],
        },
    )
    print(f"   JSON: {sonuc}", flush=True)

    print("TUM KONTROLLER BASARILI", flush=True)


if __name__ == "__main__":
    main()
