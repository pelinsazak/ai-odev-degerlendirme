"""Itiraz uclari.

POST: ogrenci argumanini gonderir, AI karari + mesaji doner.
GET : sorunun sohbet gecmisini dondurur (chat arayuzu icin).
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_erisimli_teslim
from app.db.session import get_db
from app.models import Submission
from app.schemas.appeal import AppealMesajOut, ItirazGonder, ItirazSonucOut
from app.services.ai_gateway import AiGateway, AiServisiHatasi
from app.services.appeal_service import (
    AppealService,
    DegerlendirmeBulunamadiHatasi,
    EsZamanliIslemHatasi,
    ItirazHakkiDoluHatasi,
)

router = APIRouter(tags=["appeals"])


@router.post(
    "/submissions/{submission_id}/questions/{question_id}/appeals",
    response_model=ItirazSonucOut,
)
def itiraz_et(
    submission_id: int,
    question_id: int,
    govde: ItirazGonder,
    teslim: Submission = Depends(get_erisimli_teslim),
    db: Session = Depends(get_db),
):
    """Ogrenci itiraz argumanini gonderir; AI rubrige gore karar verir."""
    servis = AppealService(db, AiGateway())
    try:
        return servis.itirazi_isle(teslim.id, question_id, govde.arguman)
    except DegerlendirmeBulunamadiHatasi as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ItirazHakkiDoluHatasi as e:
        raise HTTPException(status_code=403, detail=str(e))
    except EsZamanliIslemHatasi as e:
        raise HTTPException(status_code=409, detail=str(e))
    except AiServisiHatasi as e:
        raise HTTPException(
            status_code=503,
            detail=(
                "Yapay zeka servisi su an yanit veremiyor (gecici yogunluk). "
                "Lutfen biraz sonra tekrar deneyin."
            ),
        ) from e


@router.get(
    "/submissions/{submission_id}/questions/{question_id}/appeals",
    response_model=list[AppealMesajOut],
)
def mesaj_gecmisi(
    submission_id: int,
    question_id: int,
    teslim: Submission = Depends(get_erisimli_teslim),
    db: Session = Depends(get_db),
):
    """Soruya ait itiraz sohbet gecmisini dondurur."""
    servis = AppealService(db, AiGateway())
    try:
        return servis.mesaj_gecmisi(teslim.id, question_id)
    except DegerlendirmeBulunamadiHatasi as e:
        raise HTTPException(status_code=404, detail=str(e))
