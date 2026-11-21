"""Degerlendirme uclari.

Router is mantigi bilmez: servisi kurar, calistirir, hatayi HTTP
durum koduna cevirir.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.evaluation import DegerlendirmeSonucOut
from app.services.ai_gateway import AiGateway
from app.services.evaluation_service import (
    EvaluationService,
    MetinYokHatasi,
    TeslimBulunamadiHatasi,
    ZatenDegerlendirilmisHatasi,
)

router = APIRouter(tags=["evaluations"])


@router.post(
    "/submissions/{submission_id}/evaluate",
    response_model=DegerlendirmeSonucOut,
)
def degerlendir(submission_id: int, db: Session = Depends(get_db)):
    """Teslimi yapay zeka ile soru soru degerlendirir."""
    servis = EvaluationService(db, AiGateway())
    try:
        return servis.degerlendir(submission_id)
    except TeslimBulunamadiHatasi as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ZatenDegerlendirilmisHatasi as e:
        raise HTTPException(status_code=409, detail=str(e))
    except MetinYokHatasi as e:
        raise HTTPException(status_code=400, detail=str(e))
