"""Hafif SQLite sema guncelleyici.

Neden gerekli: `Base.metadata.create_all()` YENI tablolari olusturur ama var olan
bir tabloya sonradan eklenen SUTUNLARI eklemez. Daha once calistirilmis bir
veritabani dosyasi (odev_degerlendirme.db) bu surumde eklenen sutunlari
icermedigi icin uygulama "no such column" hatasi verirdi.

Bu modul acilista eksik sutunlari ALTER TABLE ile ekler ve benzersiz indeksleri
olusturur. Veriler korunur. Gercek bir uretim sistemi icin Alembic uygun olur
(bkz. app/main.py notu); bitirme projesi icin bu yeterlidir.

Yalnizca SQLite icin calisir; baska bir veritabaninda sessizce hicbir sey yapmaz.
"""
import logging

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DatabaseError

log = logging.getLogger(__name__)

# tablo -> [(sutun_adi, SQLite sutun tanimi)]
EKLENECEK_SUTUNLAR: dict[str, list[tuple[str, str]]] = {
    "submissions": [
        ("erisim_kodu_hash", "VARCHAR(64)"),
        ("kesinlesti", "BOOLEAN NOT NULL DEFAULT 0"),
        ("kesinlesme_zamani", "DATETIME"),
    ],
    "evaluations": [
        ("ilk_puan", "FLOAT"),
        ("onerilen_puan", "FLOAT"),
    ],
}

# (indeks_adi, tablo, sutunlar) -- benzersiz
BENZERSIZ_INDEKSLER: list[tuple[str, str, str]] = [
    ("uq_teslim_odev_ogrenci", "submissions", "assignment_id, ogrenci_no"),
    ("uq_degerlendirme_teslim_soru", "evaluations", "submission_id, question_id"),
]


def sema_guncelle(engine: Engine) -> list[str]:
    """Eksik sutun ve indeksleri ekler; yapilan islemlerin listesini dondurur."""
    if engine.dialect.name != "sqlite":
        return []

    yapilan: list[str] = []
    with engine.begin() as baglanti:
        inspector = inspect(baglanti)
        mevcut_tablolar = set(inspector.get_table_names())

        for tablo, sutunlar in EKLENECEK_SUTUNLAR.items():
            if tablo not in mevcut_tablolar:
                continue  # tablo yeni: create_all zaten tam haliyle olusturdu
            var_olanlar = {s["name"] for s in inspector.get_columns(tablo)}
            for ad, tanim in sutunlar:
                if ad not in var_olanlar:
                    baglanti.execute(text(f"ALTER TABLE {tablo} ADD COLUMN {ad} {tanim}"))
                    yapilan.append(f"{tablo}.{ad} eklendi")

    # Indeksler ayri islemde: tekrar eden eski veri varsa yalnizca uyari verilir,
    # uygulamanin acilmasi engellenmez.
    for indeks, tablo, sutunlar in BENZERSIZ_INDEKSLER:
        if tablo not in mevcut_tablolar:
            continue
        try:
            with engine.begin() as baglanti:
                baglanti.execute(
                    text(
                        f"CREATE UNIQUE INDEX IF NOT EXISTS {indeks} "
                        f"ON {tablo} ({sutunlar})"
                    )
                )
        except DatabaseError:
            log.warning(
                "%s indeksi olusturulamadi: %s tablosunda tekrar eden kayitlar var. "
                "Tekrarlari temizleyip uygulamayi yeniden baslatin.",
                indeks,
                tablo,
            )
    return yapilan
