"""Degerlendirme uclari (ogrenci tarafi; erisim kodu ister).

Router is mantigi bilmez: servisi kurar, calistirir, hatayi HTTP
durum koduna cevirir.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_erisimli_teslim
from app.db.session import get_db
from app.models import Evaluation, Submission
from app.schemas.evaluation import DegerlendirmeSonucOut, SoruDegerlendirmeOut
from app.services.ai_gateway import AiGateway, AiServisiHatasi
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
def degerlendir(
    submission_id: int,
    teslim: Submission = Depends(get_erisimli_teslim),
    db: Session = Depends(get_db),
):
    """Teslimi yapay zeka ile soru soru degerlendirir (erisim kodu gerekir)."""
    servis = EvaluationService(db, AiGateway())
    try:
        return servis.degerlendir(teslim.id)
    except TeslimBulunamadiHatasi as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ZatenDegerlendirilmisHatasi as e:
        raise HTTPException(status_code=409, detail=str(e))
    except MetinYokHatasi as e:
        raise HTTPException(status_code=400, detail=str(e))
    except AiServisiHatasi as e:
        # AI servisi gecici olarak yanit veremiyor: istemciye anlasilir 503
        raise HTTPException(
            status_code=503,
            detail=(
                "Yapay zeka servisi su an yanit veremiyor (gecici yogunluk). "
                "Lutfen biraz sonra tekrar deneyin."
            ),
        ) from e


@router.get(
    "/submissions/{submission_id}/result",
    response_model=DegerlendirmeSonucOut,
)
def sonucu_getir(
    submission_id: int,
    teslim: Submission = Depends(get_erisimli_teslim),
    db: Session = Depends(get_db),
):
    """Teslimin GUNCEL degerlendirme sonucunu dondurur (erisim kodu gerekir).

    Itiraz sonrasi puan degisebilecegi icin arayuzun guncel sonucu
    cekebilecegi bir okuma ucu gereklidir.
    """
    if teslim.durum != "degerlendirildi":
        raise HTTPException(status_code=409, detail="Teslim henuz degerlendirilmedi.")

    degerlendirmeler = db.scalars(
        select(Evaluation).where(Evaluation.submission_id == submission_id)
    ).all()

    soru_sonuclari = [
        SoruDegerlendirmeOut(
            question_id=d.question_id,
            soru_no=d.question.sira,
            puan=d.puan,
            max_puan=d.question.max_puan,
            dogru_kisimlar=d.dogru_kisimlar,
            hatalar=d.hatalar,
            geri_bildirim=d.geri_bildirim,
            itiraz_durumu=d.itiraz_durumu,
        )
        for d in degerlendirmeler
    ]
    soru_sonuclari.sort(key=lambda s: s.soru_no)

    return DegerlendirmeSonucOut(
        submission_id=teslim.id,
        durum=teslim.durum,
        kesinlesti=bool(teslim.kesinlesti),
        toplam_puan=teslim.toplam_puan or 0,
        sorular=soru_sonuclari,
    )
