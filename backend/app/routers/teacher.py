"""Hoca paneli uclari.

Router'in sorumlulugu (SOLID - S): HTTP istegini al, dogrula, servis
katmanina devret, sonucu HTTP cevabi olarak don. Is kurallari ve veri
birlestirme TeacherService'te yasar.

Uclar:
  GET /teacher/teachers                                  : odev olusturma formu icin hoca listesi
  GET /teacher/assignments/{id}/submissions              : tum teslimler + puanlar
  GET /teacher/assignments/{id}/itiraz-gecmisi           : denetim izi (not_gecmisi)
  GET /teacher/assignments/{id}/export?format=csv|xlsx   : puan tablosu disa aktarim
"""
import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Teacher
from app.schemas.teacher import HocaOut, ItirazKaydiOut, TeslimOzetOut
from app.services.teacher_service import OdevBulunamadiHatasi, TeacherService

router = APIRouter(prefix="/teacher", tags=["teacher"])


@router.get("/teachers", response_model=list[HocaOut])
def hocalari_listele(db: Session = Depends(get_db)):
    """Sistemdeki tum hocalari dondurur (panel odev olusturma formu icin)."""
    return list(db.scalars(select(Teacher).order_by(Teacher.id)))


@router.get(
    "/assignments/{assignment_id}/submissions",
    response_model=list[TeslimOzetOut],
)
def teslimleri_listele(assignment_id: int, db: Session = Depends(get_db)):
    """Odevin tum teslimlerini soru soru puanlariyla dondurur."""
    servis = TeacherService(db)
    try:
        return servis.teslimleri_listele(assignment_id)
    except OdevBulunamadiHatasi as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get(
    "/assignments/{assignment_id}/itiraz-gecmisi",
    response_model=list[ItirazKaydiOut],
)
def itiraz_gecmisi(assignment_id: int, db: Session = Depends(get_db)):
    """Odevdeki tum itiraz/denetim kayitlarini dondurur."""
    servis = TeacherService(db)
    try:
        return servis.itiraz_gecmisi(assignment_id)
    except OdevBulunamadiHatasi as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/assignments/{assignment_id}/export")
def puanlari_disa_aktar(
    assignment_id: int,
    dosya_formati: str = Query("csv", pattern="^(csv|xlsx)$", alias="format"),
    db: Session = Depends(get_db),
):
    """Odev puan tablosunu CSV veya Excel dosyasi olarak indirir."""
    servis = TeacherService(db)
    try:
        basliklar, satirlar = servis.export_verisi(assignment_id)
    except OdevBulunamadiHatasi as e:
        raise HTTPException(status_code=404, detail=str(e))

    if dosya_formati == "csv":
        return _csv_cevabi(assignment_id, basliklar, satirlar)
    return _xlsx_cevabi(assignment_id, basliklar, satirlar)


# --- format yardimcilari ---------------------------------------------------
# Serilestirme (CSV/Excel dosya icerigi uretimi) router'in isidir; servis
# yalnizca veri uretir. Yeni format eklemek servisi degistirmez.


def _csv_cevabi(assignment_id: int, basliklar: list[str], satirlar: list[list]) -> Response:
    """UTF-8 BOM'lu CSV uretir.

    BOM (byte order mark) eklendigi icin Turkce karakterler Excel'de
    dogru gorunur. None degerler bos hucre olarak yazilir.
    """
    tampon = io.StringIO()
    yazici = csv.writer(tampon)
    yazici.writerow(basliklar)
    for satir in satirlar:
        yazici.writerow(["" if deger is None else deger for deger in satir])

    return Response(
        content="\ufeff" + tampon.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="odev_{assignment_id}_puanlar.csv"'
        },
    )


def _xlsx_cevabi(assignment_id: int, basliklar: list[str], satirlar: list[list]) -> Response:
    """openpyxl ile gercek bir .xlsx dosyasi uretir."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    kitap = Workbook()
    sayfa = kitap.active
    sayfa.title = "Puanlar"
    sayfa.append(basliklar)
    for hucre in sayfa[1]:
        hucre.font = Font(bold=True)
    for satir in satirlar:
        sayfa.append(["" if deger is None else deger for deger in satir])

    tampon = io.BytesIO()
    kitap.save(tampon)
    return Response(
        content=tampon.getvalue(),
        media_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition": (
                f'attachment; filename="odev_{assignment_id}_puanlar.xlsx"'
            )
        },
    )
