"""Uygulama ayarlari.

pydantic-settings: ayarlari .env dosyasindan ve ortam degiskenlerinden okur.
API anahtarlari boylece koddan ayrilir ve asla repoya girmez.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict

# Varsayilan (guvensiz) JWT sirri; uygulama acilista bunu gorurse uyari verir.
VARSAYILAN_JWT_SIRRI = "gelistirme-gizli-anahtari-degistir"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Uygulama
    app_name: str = "AI Odev Degerlendirme Sistemi"

    # Veritabani (SQLite: kurulum gerektirmez, bitirme projesi icin ideal)
    database_url: str = "sqlite:///./odev_degerlendirme.db"

    # Google Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    # Ana model yogunsa (5xx) veya kotasi dolduysa (429) sirayla denenecek yedekler,
    # virgulle ayrilir; bos = yedek yok.
    gemini_fallback_model: str = "gemini-3.6-flash"
    # Bos birakilirsa modelin varsayilani kullanilir. Tutarli notlandirma icin
    # dusuk bir deger (ornegin 0.2) denenebilir; ancak bazi Gemini modelleri
    # varsayilan sicaklikta en iyi calisir. Degistirmeden once olcum yapin.
    gemini_temperature: float | None = None
    # Tek istegin zaman asimi (sn). Olcum betikleri bunu yukseltir.
    gemini_zaman_asimi_sn: int = 60

    # Yuklenen dosyalarin kaydedilecegi klasor
    upload_dir: str = "uploads"

    # Itiraz guvenlik kurallari (bkz. docs/tasarim.md bolum 3.4)
    max_itiraz_turu: int = 2
    puan_farki_esigi_orani: float = 0.40  # max puanin %40'i

    # Oturum (JWT) ayarlari
    # Not: Gercek uretimde jwt_secret MUTLAKA .env'den guclu bir degerle
    # gelmeli; bu varsayilan yalnizca yerel gelistirme icindir.
    jwt_secret: str = VARSAYILAN_JWT_SIRRI
    jwt_sure_dakika: int = 720  # 12 saat


# Tek ornek: uygulamanin her yerinden `settings` olarak erisilir.
settings = Settings()
