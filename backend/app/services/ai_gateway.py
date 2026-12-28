"""AI Gateway: Google Gemini ile iletisim kuran TEK katman.

Mimari rolu (Open/Closed Prensibi):
  Uygulamanin geri kalani LLM'i yalnizca bu sinif uzerinden tanir.
  Yarim baska bir saglayiciya (OpenAI vb.) gecilirse yalnizca bu dosya
  degisir; servis ve router katmanlari hic dokunulmadan calismaya devam eder.

Guvenilirlik (Retry + Backoff):
  LLM API'leri zaman zaman 503 (yogunluk) veya ag hatasi doner. Bunlar
  gecicidir; belirli sayida deneme ve artan bekleme suresiyle tekrar edilir.

Tembel kurulum (lazy init):
  Gemini istemcisi nesne olusturulurken DEGIL, ilk gercek cagrida kurulur.
  Boylece API anahtari olmayan bir ortamda (ornegin test veya yeni klonlanmis
  bir proje) `AiGateway()` olusturmak hata vermez; yalnizca yapay zeka gercekten
  cagrildiginda anlasilir bir AiServisiHatasi (503) doner.

Guvenlik:
  API anahtari buraya gomulu DEGILDIR; .env uzerinden config'den okunur.
"""
import json
import logging
import time

from google import genai

from app.core.config import settings

MAX_DENEME = 3
ILK_BEKLEME_SANIYE = 3


logger = logging.getLogger(__name__)


class AiServisiHatasi(Exception):
    """Tum yeniden denemeler sonrasinda AI servisi yanit veremedi.

    Router'lar bu hatayi yakalar ve kullaniciya "gecici yogunluk, sonra
    tekrar deneyin" anlaminda 503 dondurur. Ham hata detayi loglara gider.
    """


class AiCiktiHatasi(AiServisiHatasi):
    """Model yanit verdi ama icerik kullanilamaz (ornegin sayi olmayan puan).

    Uydurma/varsayilan bir puan yazmak yerine isleme son verilir; router bunu
    da 503 olarak ceviri ve ogrenci islemi guvenle tekrar deneyebilir.
    """


class AiGateway:
    """Gemini'ye metin ve JSON semali istekler gonderen kapis."""

    def __init__(self) -> None:
        # Istemci ilk kullanimda kurulur (bkz. _istemci); burada hicbir sey yapilmaz.
        self._client: genai.Client | None = None

    def _istemci(self) -> "genai.Client":
        """Gemini istemcisini dondurur; ilk cagrida bir kez olusturur.

        http_options: her istek icin zaman asimi (ms). Dis servislere
        timeout'suz cagri yapilmaz -- aksi halde istek sonsuza dek asili
        kalabilir ve uygulama kilitlenir.
        """
        if self._client is None:
            if not settings.gemini_api_key:
                logger.error("GEMINI_API_KEY bos: backend/.env dosyasini kontrol edin.")
                raise AiServisiHatasi(
                    "GEMINI_API_KEY tanimli degil. backend/.env dosyasina anahtarinizi ekleyin."
                )
            self._client = genai.Client(
                api_key=settings.gemini_api_key,
                http_options={"timeout": settings.gemini_zaman_asimi_sn * 1000},
            )
        return self._client

    @staticmethod
    def _ayarlar(**ek) -> "genai.types.GenerateContentConfig":
        """Ortak uretim ayarlari (sicaklik .env'den gelir; bos ise model varsayilani)."""
        if settings.gemini_temperature is not None:
            ek["temperature"] = settings.gemini_temperature
        return genai.types.GenerateContentConfig(**ek)

    def _cagri_yap(self, fn, deneme_kaldi: int = MAX_DENEME):
        """Gecici hatalarda yeniden dener; kalici hatada hemen firlatir.

        Retry MANTIGI:
        - 503/504 (yogunluk) ve ag hatalari gecicidir -> yeniden dene.
        - 429 (kota dolu) ve diger 4xx hatalar KALICIDIR -> retry etmek
          durumu kotulestirir (kotayi daha hizli tuketir) -> hemen firlat.
        """
        try:
            return fn()
        except AiServisiHatasi:
            # Yapilandirma hatasi (ornegin anahtar yok): beklemenin anlami yok.
            raise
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

    @staticmethod
    def _model_sirasi() -> list[str]:
        """Ana model + virgulle ayrilmis yedekler (tekrarlar ve boslar atilir)."""
        adlar = [settings.gemini_model, *settings.gemini_fallback_model.split(",")]
        return list(dict.fromkeys(ad.strip() for ad in adlar if ad.strip()))

    def _modellerle_dene(self, fn):
        """Modelleri sirayla dener: once ana model, sonra yedekler.

        Siradaki modele gecilen hatalar: 5xx/ag (yogunluk), 429 (ucretsiz katmanda
        kota MODEL BASINADIR) ve 404 (model adi yok). Diger 4xx hatalar (gecersiz
        anahtar, hatali istek) her modelde ayni olacagi icin hemen firlatilir.

        Yedegi olan model TEK kez denenir ki ogrenci dakikalarca beklemesin;
        bekleyip yeniden deneme yalnizca son modelde yapilir. fn(model) bir model adi alir.
        """
        modeller = self._model_sirasi()
        for sira, model in enumerate(modeller):
            son = sira == len(modeller) - 1
            try:
                return self._cagri_yap(lambda: fn(model), MAX_DENEME if son else 1)
            except AiServisiHatasi:
                raise
            except Exception as e:
                e.denenen_model = model  # log icin: hangi model basarisiz oldu
                kod = getattr(e, "code", None)
                if son or not (kod is None or kod >= 500 or kod in (404, 429)):
                    raise
                logger.warning(
                    "Model (%s) yanit vermedi (kod=%s); yedek model deneniyor: %s",
                    model, kod, modeller[sira + 1],
                )

    @staticmethod
    def _hatayi_kaydet(e: Exception) -> None:
        """Gercek hatayi sunucu loguna yazar (kullaniciya gosterilmez).

        Kullaniciya hep ayni genel mesaj doner; asil neden (gecersiz anahtar,
        yanlis model adi, kota...) yalnizca terminalde gorunur. API anahtari
        yazdirilmaz.
        """
        logger.error(
            "Gemini cagrisi basarisiz | model=%s | kod=%s | %s: %s",
            getattr(e, "denenen_model", settings.gemini_model),
            getattr(e, "code", None),
            type(e).__name__,
            e,
        )

    def metin_uret(self, system_instruction: str, icerik: str) -> str:
        """Serbest metin uretimi yapar (chat yanitlari icin)."""

        def fn(model):
            yanit = self._istemci().models.generate_content(
                model=model,
                contents=icerik,
                config=self._ayarlar(system_instruction=system_instruction),
            )
            return yanit.text

        try:
            return self._modellerle_dene(fn)
        except AiServisiHatasi:
            raise
        except Exception as e:
            self._hatayi_kaydet(e)
            raise AiServisiHatasi("Yapay zeka servisine ulasilamadi.") from e

    def json_uret(
        self, system_instruction: str, icerik: str, sema: dict
    ) -> dict:
        """JSON sema garantili (structured output) uretim yapar.

        response_mime_type + response_schema sayesinde modelin dondugu
        metnin verilen semaya uygun JSON olmasi API tarafindan garanti
        edilir -- parse hatasi ihtimali ortadan kalkar.
        """

        def fn(model):
            yanit = self._istemci().models.generate_content(
                model=model,
                contents=icerik,
                config=self._ayarlar(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    response_schema=sema,
                ),
            )
            return json.loads(yanit.text)

        try:
            return self._modellerle_dene(fn)
        except AiServisiHatasi:
            raise
        except Exception as e:
            self._hatayi_kaydet(e)
            raise AiServisiHatasi("Yapay zeka servisine ulasilamadi.") from e
