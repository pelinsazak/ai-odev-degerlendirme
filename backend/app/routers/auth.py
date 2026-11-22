"""Kimlik dogrulama uclari.

POST /auth/login : e-posta + sifre -> JWT oturum token'i
GET  /auth/me    : token'in sahibi hocayi dondurur (oturum kontrolu)

Guvenlik notlari:
- Hatali girislerde "e-posta mi yanlis sifre mi" AYIRT EDILMEZ; tek tip
  401 mesaji doner. Boylece saldirgan var olan hesaplari kesfedemez.
- Sifre dogrulamasi sabit sureli karsilastirma ile yapilir (security.py).
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_hoca, sifre_dogrula, token_uret
from app.db.session import get_db
from app.models import Teacher
from app.schemas.auth import GirisBilgileri, HocaBilgiOut, TokenOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def giris_yap(govde: GirisBilgileri, db: Session = Depends(get_db)):
    """Hocanin kimligini dogrular ve oturum token'i uretir."""
    hoca = db.scalars(select(Teacher).where(Teacher.email == govde.email)).first()

    # Hem bilinmeyen e-posta hem yanlis sifre icin AYNI mesaj: hesap kesfi
    # (user enumeration) saldirisina karsi.
    if hoca is None or not sifre_dogrula(govde.sifre, hoca.password_hash):
        raise HTTPException(status_code=401, detail="E-posta veya sifre hatali.")

    return TokenOut(
        access_token=token_uret(hoca.id),
        hoca=HocaBilgiOut.model_validate(hoca),
    )


@router.get("/me", response_model=HocaBilgiOut)
def ben_kimim(hoca: Teacher = Depends(get_current_hoca)):
    """Oturum acik mi ve kimin oturumu? (token gecerlilik kontrolu)."""
    return hoca
