"""Hoca paneli uclari.

TUM uclar giris yapmis hocaya ozeldir: get_current_hoca bagimliligi
olmadan hicbiri cagrilamaz (401). Her islem ayrica odevin SAHIBI olmayi
gerektirir (baska hocanin odevi: 403). Router'in sorumlulugu (SOLID - S):
HTTP istegini al, dogrula, servis katmanina devret, sonucu HTTP
cevabi olarak don. Is kurallari TeacherService'te.

Okuma:
  GET  /teacher/assignments/{id}/submissions              : tum teslimler + puanlar
  GET  /teacher/assignments/{id}/itiraz-gecmisi           : denetim izi (not_gecmisi)
  GET  /teacher/assignments/{id}/bekleyen-itirazlar       : ogretmen karari bekleyenler
  GET  /teacher/assignments/{id}/export?format=csv|xlsx[&sadece_kesinlesen=true]
  GET  /teacher/submissions/{id}/inceleme                 : cevaplar + YZ degerlendirmesi
  GET  /teacher/submissions/{id}/inceleme/export?format=xlsx|pdf
Islem:
  POST /teacher/evaluations/{id}/itiraz-karar             : onayla | reddet
  POST /teacher/evaluations/{id}/puan-duzelt              : elle puan
  POST /teacher/submissions/{id}/kesinlestir              : notu kesinlestir
  POST /teacher/assignments/{id}/kesinlestir              : toplu kesinlestir
  DELETE /teacher/submissions/{id}                        : teslimi sil
"""
import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.security import get_current_hoca
from app.db.session import get_db
from app.models import Teacher
from app.schemas.teacher import (
    BekleyenItirazOut,
    ItirazKaydiOut,
    ItirazKararIn,
    KesinlestirOut,
    OdevIncelemeOut,
    PuanDuzeltIn,
    PuanIslemOut,
    TeslimOzetOut,
)
from app.services.inceleme_raporu import excel_uret, pdf_uret
from app.services.teacher_service import (
    GecersizIslemHatasi,
    KayitBulunamadiHatasi,
    OdevBulunamadiHatasi,
    PuanAraligiHatasi,
    TeacherService,
    YetkiHatasi,
)

router = APIRouter(prefix="/teacher", tags=["teacher"])

XLSX_TURU = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _http_hatasi(e: Exception) -> HTTPException:
    """Servis istisnalarini HTTP durum kodlarina cevirir (tek yerde)."""
    if isinstance(e, (OdevBulunamadiHatasi, KayitBulunamadiHatasi)):
        return HTTPException(status_code=404, detail=str(e))
    if isinstance(e, YetkiHatasi):
        return HTTPException(status_code=403, detail=str(e))
    if isinstance(e, GecersizIslemHatasi):
        return HTTPException(status_code=409, detail=str(e))
    if isinstance(e, PuanAraligiHatasi):
        return HTTPException(status_code=422, detail=str(e))
    raise e


_SERVIS_HATALARI = (
    OdevBulunamadiHatasi,
    KayitBulunamadiHatasi,
    YetkiHatasi,
    GecersizIslemHatasi,
    PuanAraligiHatasi,
)


@router.get(
    "/assignments/{assignment_id}/submissions",
    response_model=list[TeslimOzetOut],
)
def teslimleri_listele(
    assignment_id: int,
    hoca: Teacher = Depends(get_current_hoca),
    db: Session = Depends(get_db),
):
    """Odevin tum teslimlerini soru soru puanlariyla dondurur."""
    try:
        return TeacherService(db).teslimleri_listele(assignment_id, hoca)
    except _SERVIS_HATALARI as e:
        raise _http_hatasi(e)


@router.get(
    "/assignments/{assignment_id}/itiraz-gecmisi",
    response_model=list[ItirazKaydiOut],
)
def itiraz_gecmisi(
    assignment_id: int,
    hoca: Teacher = Depends(get_current_hoca),
    db: Session = Depends(get_db),
):
    """Odevdeki tum itiraz/denetim kayitlarini dondurur."""
    try:
        return TeacherService(db).itiraz_gecmisi(assignment_id, hoca)
    except _SERVIS_HATALARI as e:
        raise _http_hatasi(e)


@router.get(
    "/assignments/{assignment_id}/bekleyen-itirazlar",
    response_model=list[BekleyenItirazOut],
)
def bekleyen_itirazlar(
    assignment_id: int,
    hoca: Teacher = Depends(get_current_hoca),
    db: Session = Depends(get_db),
):
    """Ogretmene yonlendirilmis, karar bekleyen itirazlar."""
    try:
        return TeacherService(db).bekleyen_itirazlar(assignment_id, hoca)
    except _SERVIS_HATALARI as e:
        raise _http_hatasi(e)


@router.get("/submissions/{submission_id}/inceleme", response_model=OdevIncelemeOut)
def odev_incele(
    submission_id: int,
    hoca: Teacher = Depends(get_current_hoca),
    db: Session = Depends(get_db),
):
    """Tek teslimin cevaplarini ve yapay zeka degerlendirmesini dondurur."""
    try:
        return TeacherService(db).odev_incele(submission_id, hoca)
    except _SERVIS_HATALARI as e:
        raise _http_hatasi(e)


@router.get("/submissions/{submission_id}/inceleme/export")
def incelemeyi_disa_aktar(
    submission_id: int,
    dosya_formati: str = Query("pdf", pattern="^(xlsx|pdf)$", alias="format"),
    hoca: Teacher = Depends(get_current_hoca),
    db: Session = Depends(get_db),
):
    """Inceleme ekranini Excel veya PDF dosyasi olarak indirir."""
    try:
        veri = TeacherService(db).odev_incele(submission_id, hoca)
    except _SERVIS_HATALARI as e:
        raise _http_hatasi(e)
    if dosya_formati == "xlsx":
        icerik, tur = excel_uret(veri), XLSX_TURU
    else:
        icerik, tur = pdf_uret(veri), "application/pdf"
    return Response(
        content=icerik,
        media_type=tur,
        headers={"Content-Disposition": f'attachment; filename="inceleme_{submission_id}.{dosya_formati}"'},
    )


@router.post("/evaluations/{evaluation_id}/itiraz-karar", response_model=PuanIslemOut)
def itiraz_karari(
    evaluation_id: int,
    govde: ItirazKararIn,
    hoca: Teacher = Depends(get_current_hoca),
    db: Session = Depends(get_db),
):
    """Yonlendirilen itirazi onaylar (YZ onerisi uygulanir) ya da reddeder."""
    try:
        return TeacherService(db).itiraz_karari(evaluation_id, hoca, govde.karar, govde.gerekce)
    except _SERVIS_HATALARI as e:
        raise _http_hatasi(e)


@router.post("/evaluations/{evaluation_id}/puan-duzelt", response_model=PuanIslemOut)
def puan_duzelt(
    evaluation_id: int,
    govde: PuanDuzeltIn,
    hoca: Teacher = Depends(get_current_hoca),
    db: Session = Depends(get_db),
):
    """Bir sorunun puanini elle belirler (gerekce zorunlu, denetim izine yazilir)."""
    try:
        return TeacherService(db).puan_duzelt(evaluation_id, hoca, govde.puan, govde.gerekce)
    except _SERVIS_HATALARI as e:
        raise _http_hatasi(e)


@router.post("/submissions/{submission_id}/kesinlestir", status_code=status.HTTP_204_NO_CONTENT)
def teslimi_kesinlestir(
    submission_id: int,
    hoca: Teacher = Depends(get_current_hoca),
    db: Session = Depends(get_db),
):
    """Notu kesinlestirir; sonrasinda ogrenci itiraz edemez."""
    try:
        TeacherService(db).teslimi_kesinlestir(submission_id, hoca)
    except _SERVIS_HATALARI as e:
        raise _http_hatasi(e)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/assignments/{assignment_id}/kesinlestir", response_model=KesinlestirOut)
def odevi_kesinlestir(
    assignment_id: int,
    hoca: Teacher = Depends(get_current_hoca),
    db: Session = Depends(get_db),
):
    """Odevdeki uygun tum teslimleri kesinlestirir."""
    try:
        return TeacherService(db).odevi_kesinlestir(assignment_id, hoca)
    except _SERVIS_HATALARI as e:
        raise _http_hatasi(e)


@router.delete("/submissions/{submission_id}", status_code=status.HTTP_204_NO_CONTENT)
def teslimi_sil(
    submission_id: int,
    hoca: Teacher = Depends(get_current_hoca),
    db: Session = Depends(get_db),
):
    """Teslimi ve bagli tum kayitlari siler (ogrenci yeniden yukleyebilir)."""
    try:
        TeacherService(db).teslimi_sil(submission_id, hoca)
    except _SERVIS_HATALARI as e:
        raise _http_hatasi(e)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/assignments/{assignment_id}/export")
def puanlari_disa_aktar(
    assignment_id: int,
    dosya_formati: str = Query("csv", pattern="^(csv|xlsx)$", alias="format"),
    sadece_kesinlesen: bool = Query(False),
    hoca: Teacher = Depends(get_current_hoca),
    db: Session = Depends(get_db),
):
    """Odev puan tablosunu CSV veya Excel dosyasi olarak indirir."""
    try:
        basliklar, satirlar = TeacherService(db).export_verisi(
            assignment_id, hoca, sadece_kesinlesen
        )
    except _SERVIS_HATALARI as e:
        raise _http_hatasi(e)

    if dosya_formati == "csv":
        return _csv_cevabi(assignment_id, basliklar, satirlar)
    return _xlsx_cevabi(assignment_id, basliklar, satirlar)


# --- format yardimcilari ---------------------------------------------------
# Serilestirme (CSV/Excel dosya icerigi uretimi) router'in isidir; servis
# yalnizca veri uretir. Yeni format eklemek servisi degistirmez.


_FORMUL_BASLANGICLARI = ("=", "+", "-", "@", "\t", "\r")


def _guvenli_hucre(deger):
    """Formul enjeksiyonuna karsi: '=' '+' '-' '@' ile baslayan METINLERE ' eklenir.

    Ogrenci adi/soyadi/numarasi ogrenci girdisidir; "=HYPERLINK(...)" gibi bir
    deger hocanin Excel'inde formul olarak calisabilir. Sayilar (puan) dokunulmaz.
    """
    if isinstance(deger, str) and deger.startswith(_FORMUL_BASLANGICLARI):
        return "'" + deger
    return deger


def _csv_cevabi(assignment_id: int, basliklar: list[str], satirlar: list[list]) -> Response:
    """UTF-8 BOM'lu CSV uretir.

    BOM (byte order mark) eklendigi icin Turkce karakterler Excel'de
    dogru gorunur. None degerler bos hucre olarak yazilir.
    """
    tampon = io.StringIO()
    yazici = csv.writer(tampon)
    yazici.writerow(basliklar)
    for satir in satirlar:
        yazici.writerow(["" if deger is None else _guvenli_hucre(deger) for deger in satir])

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
        sayfa.append(["" if deger is None else _guvenli_hucre(deger) for deger in satir])
    # Savunma derinligi: openpyxl '=' ile baslayan metni formul sayar; hepsini metne zorla.
    for satir_hucreleri in sayfa.iter_rows():
        for hucre in satir_hucreleri:
            if hucre.data_type == "f":
                hucre.data_type = "s"

    tampon = io.BytesIO()
    kitap.save(tampon)
    return Response(
        content=tampon.getvalue(),
        media_type=XLSX_TURU,
        headers={
            "Content-Disposition": (
                f'attachment; filename="odev_{assignment_id}_puanlar.xlsx"'
            )
        },
    )
