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

from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Assignment, Question, Teacher  # noqa: E402


@pytest.fixture(autouse=True)
def temiz_veritabani():
    """Her testten once veritabanini sifirla (tam izolasyon)."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def client():
    """Lifespan'i tetikleyen (tablolari olusturan) TestClient."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def ornek_odev():
    """Veritabanina ornek hoca + odev + 1 soru ekler ve id'lerini dondurur."""
    with SessionLocal() as db:
        hoca = Teacher(
            ad_soyad="Test Hoca",
            email="hoca@test.edu.tr",
            password_hash="test-hash",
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
