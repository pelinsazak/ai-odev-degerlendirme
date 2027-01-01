"""Odev inceleme verisini Excel ve PDF dosyasina cevirir (veriyi TeacherService uretir)."""
import io
import re
from datetime import datetime, timedelta, timezone
from itertools import groupby

from app.schemas.teacher import OdevIncelemeOut, SoruIncelemeOut

AYRILAMADI = "Cevap soru bazında ayrılamadı; ödevin tam metnine bakın."
_TURKIYE = timezone(timedelta(hours=3))
_GONDEREN = {"ogrenci": "Öğrenci", "sistem": "Yapay zekâ", "ogretmen": "Öğretmen"}
_ITIRAZ = {"acik": "itiraza açık", "kapandi": "kapandı", "ogretmene_yonlendirildi": "öğretmen onayında"}
# PDF/DOCX'ten gelen kontrol karakterleri Excel'i ve HTML ayristiriciyi bozar.
_KONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff\ufffe\uffff]")
_HUCRE_SINIRI = 30_000  # Excel hucresi en fazla 32.767 karakter alir


def _temiz(metin: str | None) -> str:
    return _KONTROL.sub("", (metin or "").replace("\r\n", "\n").replace("\r", "\n"))


def _zaman(z: datetime) -> str:
    return z.astimezone(_TURKIYE).strftime("%d.%m.%Y %H:%M")


def _puan(puan: float | None, max_puan: float) -> str:
    return f"{'-' if puan is None else f'{puan:g}'} / {max_puan:g}"


def _bilgiler(v: OdevIncelemeOut) -> list[tuple[str, str]]:
    return [
        ("Ödev", v.odev_baslik),
        ("Öğrenci", f"{v.ad} {v.soyad}"),
        ("Öğrenci no", v.ogrenci_no),
        ("Teslim zamanı", _zaman(v.olusturulma_zamani)),
        ("Toplam puan", _puan(v.toplam_puan, v.max_toplam)),
        ("Not durumu", "kesinleşti" if v.kesinlesti else "kesinleşmedi"),
    ]


def _cevap(s: SoruIncelemeOut) -> str:
    if s.ogrenci_cevabi is None:
        return AYRILAMADI
    return s.ogrenci_cevabi or "(boş)"


def excel_uret(v: OdevIncelemeOut) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font

    kitap = Workbook()

    def sayfa_yaz(sayfa, satirlar: list[list], genislikler: list[int], kalin: set[int]) -> None:
        for r, satir in enumerate(satirlar, 1):
            for c, deger in enumerate(satir, 1):
                hucre = sayfa.cell(r, c)
                if isinstance(deger, str):
                    hucre.value = _temiz(deger)[:_HUCRE_SINIRI]
                    hucre.data_type = "s"  # ogrenci metni "=" ile baslasa da formul olmaz
                else:
                    hucre.value = deger
                hucre.alignment = Alignment(wrap_text=True, vertical="top")
                hucre.font = Font(bold=r in kalin)
        for i, g in enumerate(genislikler):
            sayfa.column_dimensions["ABCDEFGHIJKL"[i]].width = g

    bilgiler = [[a, b] for a, b in _bilgiler(v)]
    tablo = [["Soru", "Soru metni", "Cevap anahtarı", "Öğrenci cevabı", "Puan", "Max puan",
              "YZ ilk puanı", "Doğru kısımlar", "Eksikler / hatalar", "YZ geri bildirimi", "İtiraz durumu"]]
    for s in v.sorular:
        tablo.append([s.soru_no, s.soru_metni, s.cevap_anahtari, _cevap(s), s.puan, s.max_puan, s.ilk_puan,
                      s.dogru_kisimlar or "", s.hatalar or "", s.geri_bildirim or "",
                      _ITIRAZ.get(s.itiraz_durumu, s.itiraz_durumu)])
    inceleme = kitap.active
    inceleme.title = "İnceleme"
    sayfa_yaz(inceleme, [*bilgiler, [], *tablo], [14, 34, 34, 46, 8, 9, 11, 34, 34, 38, 18], {len(bilgiler) + 2})

    mesajlar = [[s.soru_no, _GONDEREN.get(m.gonderen, m.gonderen), m.icerik, _zaman(m.olusturulma_zamani)]
                for s in v.sorular for m in s.mesajlar]
    if mesajlar:
        sayfa_yaz(kitap.create_sheet("İtirazlar"),
                  [["Soru", "Gönderen", "Mesaj", "Zaman"], *mesajlar], [8, 14, 90, 18], {1})

    metin = _temiz(v.odev_metni)
    parcalar = [p[i:i + _HUCRE_SINIRI] for p in metin.split("\n") for i in range(0, max(len(p), 1), _HUCRE_SINIRI)]
    sayfa_yaz(kitap.create_sheet("Ödev metni"), [["Öğrencinin ödev metni"], *[[p] for p in parcalar]], [120], {1})

    tampon = io.BytesIO()
    kitap.save(tampon)
    return tampon.getvalue()


# --- PDF ---------------------------------------------------------------------
# PyMuPDF'in HTML yerlesimi (Story) uzun metinlerin bir kismini SESSIZCE atabiliyor;
# ogrenci cevabi eksik cikmasin diye satirlar burada elle yerlestirilir.

_KOYU = (0.13, 0.13, 0.13)
_GRI = (0.35, 0.35, 0.35)
_KIRMIZI = (0.69, 0.11, 0.24)
_YESIL = (0.08, 0.36, 0.15)
_ZEMIN = (0.945, 0.953, 0.96)


class _PdfYazici:
    KENAR, UST, ALT = 50, 50, 60

    def __init__(self) -> None:
        import fitz  # PyMuPDF

        self.fitz = fitz
        self.belge = fitz.open()
        self.normal, self.kalin = fitz.Font("helv"), fitz.Font("hebo")
        self.yedek = fitz.Font("cjk")  # Latin disi harfler
        self._olculer: dict[tuple, tuple] = {}
        self._yeni_sayfa()

    def _yeni_sayfa(self) -> None:
        self.sayfa = self.belge.new_page()  # A4
        self.y = self.UST
        self.genislik = self.sayfa.rect.width - 2 * self.KENAR

    def _harf(self, h: str, kalin: bool) -> tuple:
        """(cizilecek harf, yazi tipi, 1 puntodaki genislik)"""
        anahtar = (h, kalin)
        if anahtar not in self._olculer:
            font = self.kalin if kalin else self.normal
            cizilen = h
            if not font.has_glyph(ord(h)):
                font = self.yedek
                if not font.has_glyph(ord(h)):  # orn. emoji
                    cizilen, font = "?", self.normal
            self._olculer[anahtar] = (cizilen, font, font.text_length(cizilen, 1))
        return self._olculer[anahtar]

    def _satirlara_bol(self, metin: str, boyut: float, kalin: bool, sinir: float) -> list[str]:
        satirlar = []
        for paragraf in _temiz(metin).expandtabs(4).split("\n"):
            satir, dolu = "", 0.0
            for parca in re.findall(r"\S+|\s+", paragraf):
                g = sum(self._harf(h, kalin)[2] for h in parca) * boyut
                if dolu + g > sinir and satir.strip() and not parca.isspace():
                    satirlar.append(satir.rstrip())
                    satir, dolu = "", 0.0
                if g <= sinir:
                    satir, dolu = satir + parca, dolu + g
                    continue
                for h in parca:  # satirdan uzun bosluksuz dizi: harf harf bol
                    hg = self._harf(h, kalin)[2] * boyut
                    if dolu + hg > sinir:
                        satirlar.append(satir)
                        satir, dolu = "", 0.0
                    satir, dolu = satir + h, dolu + hg
            satirlar.append(satir.rstrip())
        return satirlar

    def yaz(self, metin: str, boyut: float = 10, kalin: bool = False, renk=_KOYU,
            ust: float = 0, zemin=None, birlikte: float = 0) -> None:
        """Metni yazar; `birlikte`: altinda en az bu kadar yer yoksa yeni sayfaya gecer."""
        ic = 5 if zemin else 0
        yukseklik = boyut * 1.4
        self.y += ust
        if self.y + yukseklik + birlikte > self.sayfa.rect.height - self.ALT:
            self._yeni_sayfa()
        for satir in self._satirlara_bol(metin, boyut, kalin, self.genislik - 2 * ic):
            if self.y + yukseklik > self.sayfa.rect.height - self.ALT:
                self._yeni_sayfa()
            if zemin:
                x0 = self.KENAR
                self.sayfa.draw_rect((x0, self.y, x0 + self.genislik, self.y + yukseklik),
                                     color=None, fill=zemin)
            x, taban = self.KENAR + ic, self.y + boyut * 1.05
            yazici = self.fitz.TextWriter(self.sayfa.rect, color=renk)
            for font, grup in groupby((self._harf(h, kalin) for h in satir), key=lambda o: o[1]):
                parca = "".join(o[0] for o in grup)
                yazici.append((x, taban), parca, font=font, fontsize=boyut)
                x += font.text_length(parca, boyut)
            if satir:
                yazici.write_text(self.sayfa)
            self.y += yukseklik

    def bitir(self) -> bytes:
        for i, s in enumerate(self.belge, 1):
            s.insert_text((s.rect.width - 90, s.rect.height - 30), f"{i} / {self.belge.page_count}", fontsize=9)
        self.belge.subset_fonts()
        icerik = self.belge.tobytes(garbage=3, deflate=True)
        self.belge.close()
        return icerik


def pdf_uret(v: OdevIncelemeOut) -> bytes:
    pdf = _PdfYazici()
    pdf.yaz("Ödev İnceleme Raporu", 16, kalin=True)
    for ad, deger in _bilgiler(v):
        pdf.yaz(f"{ad}: {deger}", ust=2)

    def alan(baslik: str, metin: str | None, **bicim) -> None:
        if metin:
            pdf.yaz(baslik, 9, kalin=True, renk=_GRI, ust=7, birlikte=14)
            pdf.yaz(metin, **bicim)

    for s in v.sorular:
        pdf.yaz(f"Soru {s.soru_no} - Puan: {_puan(s.puan, s.max_puan)}", 13, kalin=True,
                renk=_KIRMIZI, ust=16, birlikte=60)
        pdf.yaz(s.soru_metni, kalin=True, ust=2)
        alan("Öğrenci cevabı", _cevap(s), zemin=_ZEMIN)
        alan("Cevap anahtarı", s.cevap_anahtari)
        if s.puan is None:
            pdf.yaz("Bu soru henüz değerlendirilmedi.", ust=6)
            continue
        alan("Yapay zekâ: doğru kısımlar", s.dogru_kisimlar, renk=_YESIL)
        alan("Yapay zekâ: eksikler / hatalar", s.hatalar, renk=_KIRMIZI)
        alan("Yapay zekâ: geri bildirim", s.geri_bildirim)
        if s.ilk_puan is not None and s.ilk_puan != s.puan:
            alan("Yapay zekânın ilk puanı", _puan(s.ilk_puan, s.max_puan))
        for m in s.mesajlar:
            alan(f"İtiraz - {_GONDEREN.get(m.gonderen, m.gonderen)} ({_zaman(m.olusturulma_zamani)})", m.icerik)
    pdf.yaz("Öğrencinin ödev metni (tamamı)", 13, kalin=True, renk=_KIRMIZI, ust=16, birlikte=30)
    pdf.yaz(v.odev_metni or "(metin yok)", ust=2)
    return pdf.bitir()
