"""Veritabani modelleri (tablolar).

Her sinif bir tabloya karsilik gelir. Iliskiler:
  Teacher 1─N Assignment 1─N Question
  Assignment 1─N Submission 1─N Evaluation N─1 Question
  Evaluation 1─N AppealMessage (itiraz sohbeti)
  NotGecmisi: tum puan degisikliklerinin denetim izi (bkz. docs/tasarim.md 3.5)

SQLAlchemy 2.0 stili: Mapped[...] tip ipuclari + mapped_column.
"""
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Teacher(Base):
    """Hoca (ogretmen) hesabi."""

    __tablename__ = "teachers"

    id: Mapped[int] = mapped_column(primary_key=True)
    ad_soyad: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(150), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))

    assignments: Mapped[list["Assignment"]] = relationship(back_populates="teacher")


class Assignment(Base):
    """Hocanin tanimladigi odev: sorular + cevap anahtari + rubrikler."""

    __tablename__ = "assignments"

    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id"))
    baslik: Mapped[str] = mapped_column(String(200))
    aciklama: Mapped[str | None] = mapped_column(Text, nullable=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    teacher: Mapped["Teacher"] = relationship(back_populates="assignments")
    # cascade="all, delete-orphan": odev silinirse sorulari ve teslimleri de silinir
    questions: Mapped[list["Question"]] = relationship(
        back_populates="assignment", cascade="all, delete-orphan"
    )
    submissions: Mapped[list["Submission"]] = relationship(
        back_populates="assignment", cascade="all, delete-orphan"
    )


class Question(Base):
    """Odevdeki tek bir soru: metin, cevap anahtari ve rubrik."""

    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id"))
    sira: Mapped[int] = mapped_column(Integer)  # 1'den baslayan soru numarasi
    soru_metni: Mapped[str] = mapped_column(Text)
    cevap_anahtari: Mapped[str] = mapped_column(Text)
    rubrik: Mapped[str] = mapped_column(Text)  # kriterler + kismi puan kurallari
    max_puan: Mapped[float] = mapped_column(Float)

    assignment: Mapped["Assignment"] = relationship(back_populates="questions")
    evaluations: Mapped[list["Evaluation"]] = relationship(back_populates="question")


class Submission(Base):
    """Ogrencinin yukledigi odev (teslim)."""

    __tablename__ = "submissions"
    # Ayni ogrenci ayni odevi ikinci kez teslim edemez (mukerrer teslim engeli).
    __table_args__ = (
        Index("uq_teslim_odev_ogrenci", "assignment_id", "ogrenci_no", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id"))
    ad: Mapped[str] = mapped_column(String(100))
    soyad: Mapped[str] = mapped_column(String(100))
    ogrenci_no: Mapped[str] = mapped_column(String(50))
    dosya_yolu: Mapped[str] = mapped_column(String(500))
    dosya_turu: Mapped[str] = mapped_column(String(20))  # pdf | docx | txt | gorsel
    cikarilan_metin: Mapped[str | None] = mapped_column(Text, nullable=True)
    # durum: "yuklendi" -> "degerlendirildi"
    durum: Mapped[str] = mapped_column(String(30), default="yuklendi")
    toplam_puan: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Ogrenci erisim kodunun SHA-256 ozeti. Kodun kendisi veritabaninda SAKLANMAZ
    # (sadece yuklemede bir kez ogrenciye gosterilir). NULL: kodsuz eski kayit.
    erisim_kodu_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Hoca notu onayladiginda True olur; sonrasinda itiraz alinmaz.
    kesinlesti: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="0"
    )
    kesinlesme_zamani: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    assignment: Mapped["Assignment"] = relationship(back_populates="submissions")
    evaluations: Mapped[list["Evaluation"]] = relationship(
        back_populates="submission", cascade="all, delete-orphan"
    )


class Evaluation(Base):
    """Bir sorunun degerlendirme sonucu. Itiraz turu burada takip edilir."""

    __tablename__ = "evaluations"
    # Bir teslimin bir sorusu icin tek degerlendirme satiri olabilir.
    __table_args__ = (
        Index(
            "uq_degerlendirme_teslim_soru", "submission_id", "question_id", unique=True
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id"))
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"))
    puan: Mapped[float] = mapped_column(Float)
    # Yapay zekanin ILK verdigi puan: itirazlarda toplam artis bu puana gore
    # sinirlanir (her tur kendi eski puanina gore degil). NULL: eski kayit.
    ilk_puan: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Itiraz ogretmene yonlendirildiginde yapay zekanin ONERDIGI (uygulanmamis) puan.
    onerilen_puan: Mapped[float | None] = mapped_column(Float, nullable=True)
    dogru_kisimlar: Mapped[str | None] = mapped_column(Text, nullable=True)
    hatalar: Mapped[str | None] = mapped_column(Text, nullable=True)
    geri_bildirim: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_ham_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    itiraz_turu_sayisi: Mapped[int] = mapped_column(Integer, default=0)
    # itiraz_durumu: "acik" | "kapandi" | "ogretmene_yonlendirildi"
    itiraz_durumu: Mapped[str] = mapped_column(String(30), default="acik")
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    submission: Mapped["Submission"] = relationship(back_populates="evaluations")
    question: Mapped["Question"] = relationship(back_populates="evaluations")
    appeal_messages: Mapped[list["AppealMessage"]] = relationship(
        back_populates="evaluation", cascade="all, delete-orphan"
    )


class AppealMessage(Base):
    """Itiraz sohbetindeki tek bir mesaj (ogrenci argumani veya sistem yaniti)."""

    __tablename__ = "appeal_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    evaluation_id: Mapped[int] = mapped_column(ForeignKey("evaluations.id"))
    # gonderen: "ogrenci" | "sistem" | "ogretmen"
    gonderen: Mapped[str] = mapped_column(String(20))
    icerik: Mapped[str] = mapped_column(Text)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    evaluation: Mapped["Evaluation"] = relationship(back_populates="appeal_messages")


class NotGecmisi(Base):
    """Puan degisikliklerinin denetim izi (audit log).

    Tek dogruluk kaynagi: hangi puan, neden, ne zaman degisti?
    Puan guncelleme + bu kayit AYNI transaction'da yazilir.
    """

    __tablename__ = "not_gecmisi"

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id"))
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"))
    # aksiyon: ilk_degerlendirme | puan_guncelle | puan_koru | ogretmene_yonlendirildi
    #          | ogretmen_onayladi | ogretmen_reddetti | ogretmen_duzeltme
    aksiyon: Mapped[str] = mapped_column(String(40))
    eski_puan: Mapped[float | None] = mapped_column(Float, nullable=True)
    yeni_puan: Mapped[float | None] = mapped_column(Float, nullable=True)
    gerekce: Mapped[str | None] = mapped_column(Text, nullable=True)
    ogrenci_argumani: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_ham_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
