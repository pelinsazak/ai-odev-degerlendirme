"""Gelistirme icin ornek veri olusturur.

Calistirma (backend klasorunden):
    .venv\\Scripts\\python.exe seed.py

Ogrenci formunu hemen denemek icin ornek hoca + odev + 3 soru ekler.
Veritabani doluysa hicbir sey yapmaz (tekrar calistirmak guvenlidir).
"""
from app.core.security import sifre_hashle
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import Assignment, Question, Teacher

# Gelistirme hesabinin giris bilgileri (demo icin bilinen sifre)
SEED_HOCA_EMAIL = "ayse.yilmaz@universite.edu.tr"
SEED_HOCA_SIFRE = "sifre123"


def seed() -> None:
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        if db.query(Teacher).first() is not None:
            print("Veritabani zaten dolu -- seed atlandi.")
            return

        hoca = Teacher(
            ad_soyad="Dr. Ayse Yilmaz",
            email=SEED_HOCA_EMAIL,
            # Sifre duz metin saklanmaz: PBKDF2 ile tuzlanip hash'lenir.
            password_hash=sifre_hashle(SEED_HOCA_SIFRE),
        )
        db.add(hoca)
        db.flush()

        odev = Assignment(
            teacher_id=hoca.id,
            baslik="Yapay Zekaya Giris - Odev 1",
            aciklama="Asagidaki 3 soruyu kendi cumlelerinizle cevaplayin.",
        )
        db.add(odev)
        db.flush()

        sorular = [
            Question(
                assignment_id=odev.id,
                sira=1,
                soru_metni="Yapay zeka nedir? Kendi cumlelerinizle tanimlayin.",
                cevap_anahtari=(
                    "Yapay zeka, insan zekasina ozgu ogrenme, akil yurutme ve "
                    "problem cozme gibi yetenekleri bilgisayar sistemleriyle "
                    "taklit etmeyi amaclayan alandir."
                ),
                rubrik=(
                    "Anahtar kavramlar: 'ogrenme', 'taklit/benzetim', "
                    "'problem cozme'. Her kavram 3 puan, dil ve butunluk 1 puan. "
                    "Toplam 10 puan."
                ),
                max_puan=10,
            ),
            Question(
                assignment_id=odev.id,
                sira=2,
                soru_metni=(
                    "Makine ogrenmesi ile kural tabanli sistemler arasindaki "
                    "farki bir ornekle aciklayin."
                ),
                cevap_anahtari=(
                    "Kural tabanli sistemlerde kurallar insan tarafindan acikca "
                    "yazilir; makine ogrenmesinde ise kurallar/desenler veriden "
                    "otomatik ogrenilir. Ornek: spam filtresi -- kural tabanli "
                    "'ucretsiz kelimesi iceriyorsa spam', ML ise binlerce ornek "
                    "epostadan ogrenir."
                ),
                rubrik=(
                    "Farkin dogru aciklanmasi 8 puan (kural: insan yazar / ML: "
                    "veriden ogrenir), uygun ornek 7 puan. Toplam 15 puan."
                ),
                max_puan=15,
            ),
            Question(
                assignment_id=odev.id,
                sira=3,
                soru_metni=(
                    "Yapay zekanin toplumda olumsuz etki yaratabilecegi bir "
                    "senaryo yazin ve cozum onerin."
                ),
                cevap_anahtari=(
                    "Ornek senaryolar: is gucu kaybi, yanli (bias) kararlar, "
                    "mahremiyet ihlalleri, dezenformasyon. Cozumler: duzenleme, "
                    "seffaflik, etik kurullar, egitim."
                ),
                rubrik=(
                    "Gercekci senaryo 10 puan, olumsuz etkinin mantikli "
                    "aciklanmasi 10 puan, uygulanabilir cozum onerisi 5 puan. "
                    "Toplam 25 puan."
                ),
                max_puan=25,
            ),
        ]
        db.add_all(sorular)
        db.commit()

        print(f"Seed tamamlandi: 1 hoca, 1 odev ({len(sorular)} soru).")


if __name__ == "__main__":
    seed()
