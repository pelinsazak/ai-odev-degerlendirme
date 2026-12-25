"""Test ortami kurulumu.

Onemli: Testlerin GERCEK veritabanini (odev_degerlendirme.db) kirletmemesi
icin burada ayri bir test veritabani kullaniriz. Ortam degiskeni,
uygulama modulleri import edilmeden ONCE ayarlanmalidir; conftest.py
pytest tarafindan en basta yuklendigi icin dogru yerdir.

Test izolasyonu kurallari:
1. Ayri veritabani dosyasi (test.db) -- her kosuda bastan olusturulur.
2. Ayri yukleme klasoru (uploads/test_uploads) -- gelistirme dosyalarina
   testler dokunmaz.
3. temiz_veritabani fixture'i: HER TESTTEN ONCE tum tablolar sifirlanir,
   boylece testler birbirinin verisinden etkilenmez (flaky test onlenir).
"""
import os
import re
import shutil
from pathlib import Path

TEST_DB = Path(__file__).parent / "test.db"
if TEST_DB.exists():
    TEST_DB.unlink()

TEST_UPLOAD_DIR = Path(__file__).parent.parent / "uploads" / "test_uploads"
if TEST_UPLOAD_DIR.exists():
    shutil.rmtree(TEST_UPLOAD_DIR)

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["UPLOAD_DIR"] = "uploads/test_uploads"

# Bu noktadan sonra app modulleri import edilebilir.
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import sifre_hashle  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Assignment, Question, Teacher  # noqa: E402

# Fixture hocasinin giris bilgileri (testlerin ortak kullandigi hesap)
TEST_HOCA_EMAIL = "hoca@test.edu.tr"
TEST_HOCA_SIFRE = "test-sifre"


@pytest.fixture(autouse=True)
def temiz_veritabani():
    """Her testten once veritabanini sifirla (tam izolasyon)."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


class OgrenciUyumluClient(TestClient):
    """Ogrenci erisim kodunu testler icin otomatik yoneten TestClient.

    - POST /submissions 201 donunce cevaptaki erisim_kodu kaydedilir.
    - /submissions/{id}/... isteklerine, o teslimin kodu varsa X-Erisim-Kodu
      basligi otomatik eklenir.
    - Test, X-Erisim-Kodu basligini ELLE verirse (bos string dahil) dokunulmaz;
      boylece 401/404 senaryolari acikca test edilebilir.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.kodlar: dict[int, str] = {}

    def request(self, method, url, *args, **kwargs):
        m = re.match(r"^/submissions/(\d+)/", str(url))
        if m and int(m.group(1)) in self.kodlar:
            basliklar = dict(kwargs.get("headers") or {})
            if not any(k.lower() == "x-erisim-kodu" for k in basliklar):
                basliklar["X-Erisim-Kodu"] = self.kodlar[int(m.group(1))]
            kwargs["headers"] = basliklar
        cevap = super().request(method, url, *args, **kwargs)
        if method.upper() == "POST" and str(url) == "/submissions" and cevap.status_code == 201:
            veri = cevap.json()
            self.kodlar[veri["id"]] = veri["erisim_kodu"]
        return cevap


@pytest.fixture
def client():
    """Lifespan'i tetikleyen (tablolari olusturan) TestClient."""
    with OgrenciUyumluClient(app) as c:
        yield c


@pytest.fixture
def ornek_odev():
    """Veritabanina ornek hoca + odev + 1 soru ekler ve id'lerini dondurur."""
    with SessionLocal() as db:
        hoca = Teacher(
            ad_soyad="Test Hoca",
            email=TEST_HOCA_EMAIL,
            password_hash=sifre_hashle(TEST_HOCA_SIFRE),
        )
        db.add(hoca)
        db.flush()

        odev = Assignment(teacher_id=hoca.id, baslik="Test Odevi")
        db.add(odev)
        db.flush()

        soru = Question(
            assignment_id=odev.id,
            sira=1,
            soru_metni="Yapay zeka nedir? Kisaca aciklayin.",
            cevap_anahtari="Yapay zeka, insan zekasini taklit eden sistemlerdir.",
            rubrik="Tanima 5 puan, ornege 5 puan. Anahtar kavram: 'taklit'.",
            max_puan=10,
        )
        db.add(soru)
        db.commit()

        return {"assignment_id": odev.id, "question_id": soru.id}


@pytest.fixture
def hoca_token(client, ornek_odev) -> str:
    """Fixture hocasi ile giris yapar ve JWT token'i dondurur."""
    cevap = client.post(
        "/auth/login", json={"email": TEST_HOCA_EMAIL, "sifre": TEST_HOCA_SIFRE}
    )
    assert cevap.status_code == 200
    return cevap.json()["access_token"]


@pytest.fixture
def hoca_headers(hoca_token) -> dict:
    """Korumali uclar icin hazir Authorization basligi."""
    return {"Authorization": f"Bearer {hoca_token}"}
