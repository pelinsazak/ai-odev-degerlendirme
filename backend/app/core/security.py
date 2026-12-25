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
from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import Submission, Teacher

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


# ---------------------------------------------------------------------------
# Ogrenci erisim kodu
# ---------------------------------------------------------------------------
# Ogrencinin hesabi yoktur (tasarim karari). Ancak teslim numaralari ardisiktir
# (1, 2, 3...); yalnizca numarayla erisim, baska bir ogrencinin notunu gormeyi
# ve onun adina itiraz etmeyi mumkun kilardi. Bu yuzden her teslim, yukleme
# aninda bir kez gosterilen rastgele bir ERISIM KODU alir. Ogrenci sonuc, degerlendirme
# ve itiraz uclarinda bu kodu `X-Erisim-Kodu` basligiyla gonderir.
# Veritabaninda kodun kendisi degil SHA-256 ozeti saklanir (veritabani
# sizsa bile kodlar ele gecmez). Kod 128 bit rastgelelik tasidigi icin hizli bir
# ozet algoritmasi yeterlidir.


def erisim_kodu_hashle(kod: str) -> str:
    return hashlib.sha256(kod.encode("utf-8")).hexdigest()


def erisim_kodu_uret(teslim_id: int) -> tuple[str, str]:
    """(ogrenciye gosterilecek kod, veritabanina yazilacak ozet) dondurur.

    Kodun basindaki teslim numarasi yalnizca ogrencinin kodu tek parca yapistirip
    sonucu acabilmesi icindir; guvenlik kismi rastgele bolumdur.
    """
    kod = f"{teslim_id}-{secrets.token_urlsafe(16)}"
    return kod, erisim_kodu_hashle(kod)


def get_erisimli_teslim(
    submission_id: int,
    x_erisim_kodu: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Submission:
    """Ogrenci uclari icin bagimlilik: dogru erisim koduyla gelen teslimi dondurur.

    - Baslik yoksa 401 (teslimin var olup olmadigi sizdirilmaz).
    - Teslim yok VEYA kod yanlis -> ayni 404 (numara taramasi bilgi vermez).
    """
    if not x_erisim_kodu:
        raise HTTPException(
            status_code=401,
            detail="Erisim kodu gerekli. Odevinizi yuklerken verilen kodu kullanin.",
        )
    teslim = db.get(Submission, submission_id)
    gecerli = (
        teslim is not None
        and teslim.erisim_kodu_hash is not None
        and hmac.compare_digest(
            teslim.erisim_kodu_hash, erisim_kodu_hashle(x_erisim_kodu.strip())
        )
    )
    if not gecerli:
        raise HTTPException(
            status_code=404, detail="Teslim bulunamadi veya erisim kodu hatali."
        )
    return teslim
