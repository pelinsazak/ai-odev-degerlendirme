"""AI Gateway: Google Gemini ile iletisim kuran TEK katman.

Mimari rolu (Open/Closed Prensibi):
  Uygulamanin geri kalani LLM'i yalnizca bu sinif uzerinden tanir.
  Yarim baska bir saglayiciya (OpenAI vb.) gecilirse yalnizca bu dosya
  degisir; servis ve router katmanlari hic dokunulmadan calismaya devam eder.

Guvenilirlik (Retry + Backoff):
  LLM API'leri zaman zaman 503 (yogunluk) veya ag hatasi doner. Bunlar
  gecicidir; belirli sayida deneme ve artan bekleme suresiyle tekrar edilir.

Guvenlik:
  API anahtari buraya gomulu DEGILDIR; .env uzerinden config'den okunur.
"""
import json
import time

from google import genai

from app.core.config import settings

MAX_DENEME = 3
ILK_BEKLEME_SANIYE = 3


class AiServisiHatasi(Exception):
    """Tum yeniden denemeler sonrasinda AI servisi yanit veremedi.

    Router'lar bu hatayi yakalar ve kullaniciya "gecici yogunluk, sonra
    tekrar deneyin" anlaminda 503 dondurur. Ham hata detayi loglara gider.
    """


class AiGateway:
    """Gemini'ye metin ve JSON semali istekler gonderen kapis."""

    def __init__(self) -> None:
        # Client yalnizca bir kez olusturulur.
        # http_options: her istek icin zaman asimi (ms). Dis servislere
        # timeout'suz cagri yapilmaz -- aksi halde istek sonsuza dek asili
        # kalabilir ve uygulama kilitlenir.
        self.client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options={"timeout": 60_000},
        )

    def _cagri_yap(self, fn, deneme_kaldi: int = MAX_DENEME):
        """Gecici hatalarda yeniden dener; kalici hatada hemen firlatir.

        Retry MANTIGI:
        - 503/504 (yogunluk) ve ag hatalari gecicidir -> yeniden dene.
        - 429 (kota dolu) ve diger 4xx hatalar KALICIDIR -> retry etmek
          durumu kotulestirir (kotayi daha hizli tuketir) -> hemen firlat.
        """
        try:
            return fn()
        except Exception as e:
            kod = getattr(e, "code", None)
            # 4xx hatalar (ozellikle 429) tekrar denenmez
            if kod is not None and 400 <= kod < 500:
                raise
            # Son deneme de basarisizsa hatayi oldugu gibi ilet
            if deneme_kaldi <= 1:
                raise
            # Gecici olabilecek hatalarda bekle ve tekrar dene
            bekleme = ILK_BEKLEME_SANIYE * (MAX_DENEME - deneme_kaldi + 1)
            time.sleep(bekleme)
            return self._cagri_yap(fn, deneme_kaldi - 1)

    def metin_uret(self, system_instruction: str, icerik: str) -> str:
        """Serbest metin uretimi yapar (chat yanitlari icin)."""

        def fn():
            yanit = self.client.models.generate_content(
                model=settings.gemini_model,
                contents=icerik,
                config=genai.types.GenerateContentConfig(
                    system_instruction=system_instruction,
                ),
            )
            return yanit.text

        try:
            return self._cagri_yap(fn)
        except AiServisiHatasi:
            raise
        except Exception as e:
            raise AiServisiHatasi("Yapay zeka servisine ulasilamadi.") from e

    def json_uret(
        self, system_instruction: str, icerik: str, sema: dict
    ) -> dict:
        """JSON sema garantili (structured output) uretim yapar.

        response_mime_type + response_schema sayesinde modelin dondugu
        metnin verilen semaya uygun JSON olmasi API tarafindan garanti
        edilir -- parse hatasi ihtimali ortadan kalkar.
        """

        def fn():
            yanit = self.client.models.generate_content(
                model=settings.gemini_model,
                contents=icerik,
                config=genai.types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    response_schema=sema,
                ),
            )
            return json.loads(yanit.text)

        try:
            return self._cagri_yap(fn)
        except AiServisiHatasi:
            raise
        except Exception as e:
            raise AiServisiHatasi("Yapay zeka servisine ulasilamadi.") from e
