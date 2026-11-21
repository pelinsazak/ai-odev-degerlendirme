"""Odev uclari.

Su an yalnizca listeleme: ogrenci formundaki acilir menu (dropdown)
bu listeden beslenir. Odev olusturma (hoca) Hafta 2'de hoca paneline
eklenecek.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Assignment
from app.schemas.assignment import AssignmentOut

router = APIRouter(prefix="/assignments", tags=["assignments"])


@router.get("", response_model=list[AssignmentOut])
def odevi_listele(db: Session = Depends(get_db)):
    """Sistemdeki tum odevleri en yeniden eskiye dogru listeler."""
    sonuc = db.scalars(select(Assignment).order_by(Assignment.id.desc()))
    return list(sonuc)
