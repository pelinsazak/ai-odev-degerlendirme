"""Teslim yukleme uclari.

Router'in sorumlulugu (SOLID - S): HTTP istegini al, dogrula,
servis katmanina devret, sonucu HTTP cevabi olarak don.
Router is mantigi BILMEZ; kurallar servis katmaninda yasar.

Yukleme akisi:
  1. Odev var mi, bu ogrenci bu odevi zaten teslim etmis mi? (dosyaya dokunmadan)
  2. Dosya uzantisi + boyut dogrulamasi
  3. Dosyayi guvenli (uuid) adla uploads/ klasorune kaydet
  4. Metni cikar
  5. Submission kaydini yaz ve ogrenciye ERISIM KODUNU ver (bir kez gosterilir)
"""
import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import erisim_kodu_uret
from app.db.session import get_db
from app.models import Assignment, Submission
from app.schemas.submission import SubmissionDetayOut, SubmissionYuklemeOut
from app.services.file_processing import (
    MAX_DOSYA_BOYUTU,
    dosya_turu_bul,
    guvenli_dosya_adi_uret,
    metin_cikar,
    uzanti_guvenli_mi,
)

router = APIRouter(prefix="/submissions", tags=["submissions"])

OGRENCI_NO_DESENI = re.compile(r"[0-9]{9}")

MUKERRER_MESAJI = (
    "Bu ogrenci numarasiyla bu odev icin zaten bir teslim var. Yanlis dosya "
    "yuklediyseniz ogretmeninizden teslimin silinmesini isteyin."
)


@router.post("", response_model=SubmissionYuklemeOut, status_code=201)
async def odev_yukle(
    assignment_id: int = Form(...),
    ad: str = Form(..., min_length=1, max_length=100),
    soyad: str = Form(..., min_length=1, max_length=100),
    ogrenci_no: str = Form(..., min_length=1, max_length=30),
    dosya: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Ogrenci odev dosyasini yukler; sistem metni cikarip kaydeder."""

    ad, soyad, ogrenci_no = ad.strip(), soyad.strip(), ogrenci_no.strip()
    if not ad or not soyad or not ogrenci_no:
        raise HTTPException(status_code=422, detail="Ad, soyad ve ogrenci no bos olamaz.")
    if not OGRENCI_NO_DESENI.fullmatch(ogrenci_no):
        raise HTTPException(status_code=422, detail="Ogrenci numarasi tam 9 rakam olmalidir.")

    # 1) Odevin var oldugunu dogrula
    odev = db.get(Assignment, assignment_id)
    if odev is None:
        raise HTTPException(status_code=404, detail="Odev bulunamadi.")

    # 1b) Mukerrer teslim: ayni ogrenci no + odev (dosya yazilmadan once bak)
    mevcut = db.scalars(
        select(Submission.id).where(
            Submission.assignment_id == assignment_id,
            Submission.ogrenci_no == ogrenci_no,
        )
    ).first()
    if mevcut is not None:
        raise HTTPException(status_code=409, detail=MUKERRER_MESAJI)

    # 2) Dosya uzantisi dogrulamasi (beyaz liste)
    if not dosya.filename or not uzanti_guvenli_mi(dosya.filename):
        raise HTTPException(
            status_code=400,
            detail="Desteklenmeyen dosya turu. Izin verilenler: PDF, DOCX, TXT.",
        )

    # 3) Boyut dogrulamasi: en fazla limit+1 bayt okunur, devasa dosya belleği doldurmaz
    icerik = await dosya.read(MAX_DOSYA_BOYUTU + 1)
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

    # 6) Veritabanina yaz + erisim kodu uret
    teslim = Submission(
        assignment_id=assignment_id,
        ad=ad,
        soyad=soyad,
        ogrenci_no=ogrenci_no,
        dosya_yolu=str(hedef),
        dosya_turu=dosya_turu,
        cikarilan_metin=metin,
    )
    db.add(teslim)
    try:
        db.flush()  # teslim.id'yi al
        kod, kod_ozeti = erisim_kodu_uret(teslim.id)
        teslim.erisim_kodu_hash = kod_ozeti
        db.commit()
    except IntegrityError:
        # Iki es zamanli yukleme: benzersiz indeks ikincisini reddetti.
        db.rollback()
        hedef.unlink(missing_ok=True)
        raise HTTPException(status_code=409, detail=MUKERRER_MESAJI)
    db.refresh(teslim)

    return SubmissionYuklemeOut(
        **SubmissionDetayOut.model_validate(teslim).model_dump(), erisim_kodu=kod
    )
