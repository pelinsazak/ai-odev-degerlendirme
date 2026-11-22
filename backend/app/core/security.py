"""Kimlik dogrulama ve guvenlik yardimcilari.

Iki sorumluluk:
1. Sifre guvenligi: sifreler ASLA duz metin saklanmaz. PBKDF2-HMAC-SHA256
   ile tuzlanip (salt) hash'lenir. Tuz her sifre icin rastgele uretilir,
   boylece ayni sifreyi kullanan iki kullanici ayni hash'e sahip olmaz
   (rainbow table saldirilarina karsi).
2. Oturum (JWT): giris yapan hocaya imzali (HMAC-SHA256) bir token uretilir.
   Token'in icinde hocanin id'si ve suresi vardir; imza gizli anahtarla
   (settings.jwt_secret) dogrulanir -- token uzerinde oynanamaz.
"""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import Teacher

# PBKDF2 yineleme sayisi: guvenlik ve test hizi arasinda dengeli deger
PBKDF2_YINELEME = 100_000

# "Authorization: Bearer <token>" basligini cozen FastAPI guvenlik nesnesi.
# auto_error=False: baslik yoksa kendi temiz 401 mesajimizi biz veririz.
_tasima = HTTPBearer(auto_error=False)


def sifre_hashle(sifre: str) -> str:
    """Sifreyi "tuz$ozet" biciminde hash'ler (tuz rastgele, 16 bayt)."""
    tuz = secrets.token_hex(16)
    ozet = hashlib.pbkdf2_hmac(
        "sha256", sifre.encode("utf-8"), tuz.encode("utf-8"), PBKDF2_YINELEME
    ).hex()
    return f"{tuz}${ozet}"


def sifre_dogrula(sifre: str, sakli_hash: str) -> bool:
    """Verilen sifrenin sakli hash ile eslestigini dogrular.

    hmac.compare_digest: zamanlama saldirilarina (timing attack) karsi
    sabit sureli karsilastirma yapar.
    """
    try:
        tuz, ozet = sakli_hash.split("$", 1)
    except ValueError:
        return False
    yeniden = hashlib.pbkdf2_hmac(
        "sha256", sifre.encode("utf-8"), tuz.encode("utf-8"), PBKDF2_YINELEME
    ).hex()
    return hmac.compare_digest(yeniden, ozet)


def token_uret(hoca_id: int) -> str:
    """Hoca icin suresi sinirli imzali oturum token'i uretir."""
    payload = {
        "sub": str(hoca_id),
        "rol": "hoca",
        "exp": datetime.now(timezone.utc)
        + timedelta(minutes=settings.jwt_sure_dakika),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def _token_coz(token: str) -> dict:
    """Token'i dogrular ve icerigini dondurur; gecersizse PyJWTError firlatir."""
    return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])


def get_current_hoca(
    kimlik: HTTPAuthorizationCredentials | None = Depends(_tasima),
    db: Session = Depends(get_db),
) -> Teacher:
    """Korumali uclar icin bagimlilik: gecerli oturumu olan hocayi dondurur.

    Token yoksa/gecersizse veya hoca silinmisse 401 doner. Bu bagimliligi
    ekleyen herhangi bir endpoint, giris yapilmadan cagrilamaz.
    """
    if kimlik is None:
        raise HTTPException(
            status_code=401, detail="Giris yapilmamis. Once /auth/login cagrilmali."
        )
    try:
        payload = _token_coz(kimlik.credentials)
    except jwt.PyJWTError as e:
        raise HTTPException(
            status_code=401, detail="Oturum gecersiz veya suresi dolmus."
        ) from e

    hoca = db.get(Teacher, int(payload.get("sub", 0)))
    if hoca is None:
        raise HTTPException(status_code=401, detail="Hoca hesabi bulunamadi.")
    return hoca
