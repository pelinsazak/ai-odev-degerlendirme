"""Ogrencinin tek parca odev metnini soru numaralarina gore ayirir (yalnizca gosterim icin).

Puanlama bu ayrimi KULLANMAZ; yapay zeka metnin tamamini gorur.
"""
import re

# Satir basinda "1." "1)" "1-" "1:" ya da "Soru 1" / "Cevap 1" ("1.5" gibi ondaliklar haric).
_ISARET = re.compile(
    r"^[ \t]*(?:(?:soru|cevap|question|answer)[ \t]*(\d{1,2})\b[ \t]*[.):\-]*|(\d{1,2})[ \t]*[.):\-](?!\d))",
    re.IGNORECASE | re.MULTILINE,
)


def cevaplari_ayir(metin: str, soru_sayisi: int) -> dict[int, str] | None:
    """{soru_no: cevap} dondurur; ayrim kesin degilse None.

    Her soru numarasi tam bir kez ve sirayla gecmelidir. Cevabin icinde numarali
    liste varsa hangi satirin soru oldugu bilinemez: yanlis eslestirmektense None.
    """
    if soru_sayisi == 1:
        return {1: metin.strip()}
    isaretler = [
        (int(m[1] or m[2]), m.start(), m.end())
        for m in _ISARET.finditer(metin)
        if 1 <= int(m[1] or m[2]) <= soru_sayisi
    ]
    if [no for no, _, _ in isaretler] != list(range(1, soru_sayisi + 1)):
        return None
    sinirlar = [bas for _, bas, _ in isaretler[1:]] + [len(metin)]
    return {no: metin[son:sinir].strip() for (no, _, son), sinir in zip(isaretler, sinirlar)}
