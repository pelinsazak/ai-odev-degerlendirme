"""Modellerin tek noktadan disari acilmasi.

`from app.models import Teacher, Assignment, ...` seklinde kullanilir.
Bu dosya import edildiginde SQLAlchemy tum tablolari metadata'ya kaydeder,
boylece Base.metadata.create_all() hepsini olusturabilir.
"""
from app.models.entities import (
    AppealMessage,
    Assignment,
    Evaluation,
    NotGecmisi,
    Question,
    Submission,
    Teacher,
)

__all__ = [
    "AppealMessage",
    "Assignment",
    "Evaluation",
    "NotGecmisi",
    "Question",
    "Submission",
    "Teacher",
]
