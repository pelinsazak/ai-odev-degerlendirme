"""Tum tablo modellerinin ortak Base sinifi.

SQLAlchemy 2.0 stili: DeclarativeBase'den kalitim.
Tum modeller bu Base'den turetilir, boylece hepsi ayni metadata'ya kayitli olur
ve tek komutla (Base.metadata.create_all) tablolar olusturulabilir.
"""
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
