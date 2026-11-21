"""Teslim yukleme uclari.

Router'in sorumlulugu (SOLID - S): HTTP istegini al, dogrula,
servis katmanina devret, sonucu HTTP cevabi olarak don.
Router is mantigi BILMEZ; kurallar servis katmaninda yasar.

Yukleme akisi:
  1. Dosya uzantisi + boyut dogrulamasi
  2. Dosyayi guvenli (uuid) adla uploads/ klasorune kaydet
  3. Metni cikar
  4. Submission kaydini veritabanina yaz
"""
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import Assignment, Submission
from app.schemas.submission import SubmissionDetayOut, SubmissionOut
from app.services.file_processing import (
    MAX_DOSYA_BOYUTU,
    dosya_turu_bul,
    guvenli_dosya_adi_uret,
    metin_cikar,
    uzanti_guvenli_mi,
)

router = APIRouter(prefix="/submissions", tags=["submissions"])


@router.post("", response_model=SubmissionDetayOut, status_code=201)
async def odev_yukle(
    assignment_id: int = Form(...),
    ad: str = Form(...),
    soyad: str = Form(...),
    ogrenci_no: str = Form(...),
    dosya: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Ogrenci odev dosyasini yukler; sistem metni cikarip kaydeder."""

    # 1) Odevin var oldugunu dogrula
    odev = db.get(Assignment, assignment_id)
    if odev is None:
        raise HTTPException(status_code=404, detail="Odev bulunamadi.")

    # 2) Dosya uzantisi dogrulamasi (beyaz liste)
    if not dosya.filename or not uzanti_guvenli_mi(dosya.filename):
        raise HTTPException(
            status_code=400,
            detail="Desteklenmeyen dosya turu. Izin verilenler: PDF, DOCX, TXT.",
        )

    # 3) Boyut dogrulamasi
    icerik = await dosya.read()
    if len(icerik) > MAX_DOSYA_BOYUTU:
        raise HTTPException(status_code=400, detail="Dosya boyutu 10 MB'i asamaz.")

    # 4) Guvenli adla diske kaydet (kullanici adi kullanilmaz!)
    dosya_turu = dosya_turu_bul(dosya.filename)
    kayit_adi = guvenli_dosya_adi_uret(dosya.filename)
    hedef = Path(settings.upload_dir) / kayit_adi
    hedef.write_bytes(icerik)

    # 5) Metni cikar; cikarilamiyorsa (orn. taranmis PDF) kaydi yazmadan hata don
    try:
        metin = metin_cikar(hedef, dosya_turu)
    except Exception:
        hedef.unlink(missing_ok=True)  # ise yaramaz dosyayi temizle
        raise HTTPException(
            status_code=400,
            detail="Dosyadan metin cikarilamadi (taranmis/el yazisi PDF olabilir).",
        )
    if not metin.strip():
        hedef.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail="Dosyadan metin cikarilamadi (taranmis/el yazisi PDF olabilir).",
        )

    # 6) Veritabanina yaz
    teslim = Submission(
        assignment_id=assignment_id,
        ad=ad.strip(),
        soyad=soyad.strip(),
        ogrenci_no=ogrenci_no.strip(),
        dosya_yolu=str(hedef),
        dosya_turu=dosya_turu,
        cikarilan_metin=metin,
    )
    db.add(teslim)
    db.commit()
    db.refresh(teslim)

    return teslim
