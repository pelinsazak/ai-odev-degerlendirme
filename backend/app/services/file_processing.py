"""Dosya dogrulama ve metin cikarma servisi.

Sorumluluklari (Tek Sorumluluk Ilkesi geregi sadece bunlar):
1. Yuklenen dosyanin turunu/uzantisini dogrulamak
2. Dosyayi guvenli bir adla diske kaydetmek
3. PDF / DOCX / TXT iceriginden metin cikarmak

Guvenlik notlari:
- Kullanici dosya adi DISKE ASLA OLDUGU GIBI yazilmaz (path traversal savunmasi).
- Uzanti beyaz liste (allow-list) ile dogrulanir: yalnizca .pdf/.docx/.txt.
- Agir kutuphaneler (fitz, docx) yalnizca gerektiginde import edilir.
"""
import uuid
from pathlib import Path

# Izin verilen dosya turleri (beyaz liste)
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_DOSYA_BOYUTU = 10 * 1024 * 1024  # 10 MB


def uzanti_guvenli_mi(dosya_adi: str) -> bool:
    return Path(dosya_adi).suffix.lower() in ALLOWED_EXTENSIONS


def dosya_turu_bul(dosya_adi: str) -> str:
    """Uzantidan ic tur adini dondurur: pdf | docx | txt."""
    return Path(dosya_adi).suffix.lower().lstrip(".")


def guvenli_dosya_adi_uret(orijinal_ad: str) -> str:
    """Rastgele (uuid tabanli) guvenli dosya adi uretir.

    Path traversal saldirisina karsi: kullanici `../../x.exe` gonderebilir.
    Orijinal ad yerine rastgele ad kullanilir, yalnizca dogrulanmis uzanti
    korunur. Boylece saldirganin diske yazilacak yolu belirlemesi imkansizdir.
    """
    uzanti = Path(orijinal_ad).suffix.lower()
    return f"{uuid.uuid4().hex}{uzanti}"


def metin_cikar(dosya_yolu: Path, dosya_turu: str) -> str:
    """Dosya iceriginden metni cikarir; dosya turune gore uygun yontemi secer."""
    if dosya_turu == "txt":
        # errors="replace": bozuk karakterler metni patlatmasin
        ham = dosya_yolu.read_bytes()
        # Windows Not Defteri "ANSI" kaydi Turkce karakterleri cp1254 yazar.
        for kodlama in ("utf-8-sig", "cp1254"):
            try:
                return ham.decode(kodlama)
            except UnicodeDecodeError:
                continue
        return ham.decode("utf-8", errors="replace")

    if dosya_turu == "pdf":
        import fitz  # PyMuPDF -- sadece PDF icin yuklenir

        with fitz.open(dosya_yolu) as doc:
            sayfalar = [page.get_text() for page in doc]
        return "\n\n".join(sayfalar)

    if dosya_turu == "docx":
        from docx import Document  # python-docx

        doc = Document(str(dosya_yolu))
        paragraflar = [p.text for p in doc.paragraphs]
        return "\n\n".join(paragraflar)

    raise ValueError(f"Desteklenmeyen dosya turu: {dosya_turu}")
