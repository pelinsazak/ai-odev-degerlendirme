# 🎓 AI Destekli Ödev Değerlendirme Otomasyonu

Bitirme projesi — Öğrencinin yüklediği ödevi yapay zeka (Google Gemini) ile
**soru soru puanlayan**, öğrencinin notuna **chatbot üzerinden itiraz edebildiği**,
itiraz haklıysa notu **rubrik temelli olarak güncelleyen** ve sonuçları
**hoca paneline** düşüren otomasyon sistemi.

## Özellikler

- 📄 Öğrenci: ad/soyad/numara ile ödev yükleme (PDF, DOCX, TXT, el yazısı görseli)
- 🤖 AI değerlendirme: soru soru puanlama + rubrik temelli gerekçe
- 💬 İtiraz chatbotu: öğrenci argümanını yazar, AI rubriğe göre karar verir
  - Haklı itiraz → not güncellenir (denetim kaydıyla)
  - Haksız itiraz → hatalar tek tek açıklanır
- 🛡️ Güvenlik katmanları: prompt injection savunması, puan üst sınırı,
  itiraz tur limiti, belirsiz itirazların öğretmene yönlendirilmesi,
  `not_gecmisi` denetim izi
- 🔐 Hoca girişi (JWT): panel ve ödev oluşturma yalnızca giriş yapan hocaya açık;
  şifreler PBKDF2 ile hash'li saklanır
- 🧑‍🏫 Hoca paneli: ödev + cevap anahtarı + rubrik tanımlama,
  tüm puanları görme, Excel/CSV dışa aktarma, itiraz geçmişi

## Teknoloji Yığını

| Katman | Teknoloji |
|--------|-----------|
| Backend | Python 3.14 + FastAPI + SQLAlchemy 2 + Pydantic v2 |
| Frontend | React + Vite + TypeScript |
| Veritabanı | SQLite |
| AI | Google Gemini API (structured output + multimodal OCR) |
| Test | pytest |

## Mimari

Detaylı tasarım: [`docs/tasarim.md`](docs/tasarim.md)

```
React (öğrenci arayüzü + sohbet + hoca paneli)
      │ REST
      ▼
FastAPI  routers → services (iş mantığı) → AI Gateway (Gemini)
                               │
                               └→ Repository → SQLite (not_gecmisi dahil)
```

## Kurulum

```bash
# Backend
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
cp .env.example .env          # GEMINI_API_KEY ekle
uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

## Proje Durumu

- [x] Proje iskeleti ve tasarım belgesi
- [x] Veritabanı modelleri
- [x] Dosya yükleme + metin çıkarma (PDF, DOCX, TXT)
- [x] Gemini değerlendirme motoru (structured output)
- [x] İtiraz chatbotu + güvenlik katmanları
- [x] Hoca paneli (puan tablosu, itiraz geçmişi, CSV/Excel dışa aktarma)
- [ ] El yazısı (OCR) desteği
- [ ] Uçtan uca testler + demo dokümantasyonu
