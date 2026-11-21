"""Odev uclari.

GET /assignments      : ogrenci formu icin liste
POST /assignments     : hoca yeni odev + sorular olusturur

Not: teacher_id su an acik alinir; Hafta 3'te kimlik dogrulama ile
oturumdan gelecek (bkz. schema'daki TODO).
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Assignment, Question, Teacher
from app.schemas.assignment import (
    AssignmentCreate,
    AssignmentDetayOut,
    AssignmentOut,
    SoruOut,
)

router = APIRouter(prefix="/assignments", tags=["assignments"])


@router.get("", response_model=list[AssignmentOut])
def odevi_listele(db: Session = Depends(get_db)):
    """Sistemdeki tum odevleri en yeniden eskiye dogru listeler."""
    sonuc = db.scalars(select(Assignment).order_by(Assignment.id.desc()))
    return list(sonuc)


@router.post("", response_model=AssignmentDetayOut, status_code=201)
def odev_olustur(govde: AssignmentCreate, db: Session = Depends(get_db)):
    """Hoca: odev + sorular + cevap anahtari + rubrikleri kaydeder."""
    hoca = db.get(Teacher, govde.teacher_id)
    if hoca is None:
        raise HTTPException(status_code=404, detail="Hoca bulunamadi.")

    odev = Assignment(
        teacher_id=govde.teacher_id,
        baslik=govde.baslik,
        aciklama=govde.aciklama,
    )
    db.add(odev)
    db.flush()  # odev.id'yi hemen almak icin (commit beklemeden)

    for sira, soru in enumerate(govde.sorular, start=1):
        db.add(
            Question(
                assignment_id=odev.id,
                sira=sira,
                soru_metni=soru.soru_metni,
                cevap_anahtari=soru.cevap_anahtari,
                rubrik=soru.rubrik,
                max_puan=soru.max_puan,
            )
        )

    # Tek transaction: odev + sorular ya birlikte kaydedilir ya hicbiri
    db.commit()

    # Cevabi ACİKCA kuruyoruz: ORM alani `questions` ile API alani `sorular`
    # farkli isimler oldugu icin otomatik donusum (from_attributes) burada
    # belirsizlige yol acar; acik kurulum okunabilir ve guvenlidir.
    return AssignmentDetayOut(
        id=odev.id,
        baslik=odev.baslik,
        aciklama=odev.aciklama,
        sorular=[SoruOut.model_validate(s) for s in odev.questions],
    )
