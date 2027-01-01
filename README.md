# 🎓 AI Destekli Ödev Değerlendirme Otomasyonu

Bitirme projesi — Öğrencinin yüklediği ödevi yapay zeka (Google Gemini) ile
**soru soru puanlayan**, öğrencinin notuna **chatbot üzerinden itiraz edebildiği**,
itiraz haklıysa notu **rubrik temelli olarak güncelleyen** ve sonuçları
**hoca paneline** düşüren otomasyon sistemi.

## Özellikler

- 📄 Öğrenci: ad/soyad/numara (9 rakam) ile ödev yükleme (PDF, DOCX, TXT)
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
  tüm puanları görme, öğrencinin cevaplarını ve AI değerlendirmesini inceleme
  (PDF/Excel indirme), Excel/CSV dışa aktarma, itiraz geçmişi,
  öğretmene yönlendirilen itirazları onaylama/reddetme, elle puan düzeltme,
  notu kesinleştirme, teslim silme

## Teknoloji Yığını

| Katman | Teknoloji |
|--------|-----------|
| Backend | Python 3.14 + FastAPI + SQLAlchemy 2 + Pydantic v2 |
| Frontend | React + Vite + TypeScript |
| Veritabanı | SQLite |
| AI | Google Gemini API (structured output) |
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
.venv\Scripts\activate        # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env        # Windows (Linux/macOS: cp); GEMINI_API_KEY ve JWT_SECRET yaz
python seed.py                # demo hoca + örnek ödev (bir kez)
uvicorn app.main:app --reload

# Frontend (yeni terminal)
cd frontend
npm install
npm run dev
```

- Demo hoca girişi (`seed.py`): `ayse.yilmaz@universite.edu.tr` / `sifre123`.
  **Yalnızca geliştirme içindir**; gerçek kullanımda değiştirin.
- `JWT_SECRET` varsayılan değerdeyken backend uyarı verir. Güçlü bir değer üretmek için:
  `python -c "import secrets; print(secrets.token_urlsafe(48))"`
- `GEMINI_API_KEY` olmadan sunucu açılır ve testler geçer; yapay zekâ çağrıları
  503 döner. Kullanılabilir model adını `backend/tools/check_models.py` ile doğrulayın.
- Mevcut bir `odev_degerlendirme.db` varsa açılışta şema otomatik güncellenir
  (yeni kolonlar eklenir). Eski teslimlerin erişim kodu yoktur: öğrenci bunları açamaz,
  hoca görebilir. Temiz başlamak isterseniz `.db` dosyasını silip `python seed.py` çalıştırın.

## Öğrenci Erişim Kodu

Ödev yüklenince ekranda bir **erişim kodu** gösterilir (yalnızca bir kez). Sonuç ve
itirazlara bu kodla ulaşılır; kaybolursa hoca teslimi silip öğrenci yeniden yükler.

## Ödevi Dosyadan Yükleme

Hoca panelindeki **📂 Dosyadan Yükle** düğmesi, `.txt` ödev tanımıyla formu doldurur;
ödev ancak **Odevi Kaydet**'e basınca oluşur. Örnek: `frontend/public/ornek_odev.txt`
(formdan da indirilebilir). Her soru `--- SORU 1 ---` satırıyla başlar ve
`Soru metni:`, `Cevap anahtari:`, `Rubrik:`, `Max puan:` alanlarını içerir.

## Testler

```bash
cd backend
pytest        # 101 test; gerçek Gemini çağrısı yapmaz (sahte gateway)
cd ../frontend && npm run build
```

Uçtan uca testler (tarayıcıda yükleme → puanlama → itiraz → hoca kararı → dışa aktarma)
geçici veritabanı ve sahte yapay zekâ kullanır; backend sanal ortamı etkinken:

```bash
cd frontend
npm install
npx playwright install chromium   # bir kez
npm run e2e
```

## Puanlama Ölçümü

Yapay zekâ puanlarını insan notlarıyla karşılaştırır (gerçek Gemini çağrısı yapar):

```bash
cd backend
python -m tools.mohler_olcum --csv mohler.csv --sorular 10 --ogrenci 20 --cikti mohler_200.csv
```

İstek sayısı `--ogrenci` kadardır; kota biterse aynı komut kaldığı yerden sürer.
Veri: [MohlerASAG](https://huggingface.co/datasets/nkazi/MohlerASAG) ·
SciEntsBank için `tools.scientsbank_olcum`.

## Proje Durumu

- [x] Proje iskeleti ve tasarım belgesi
- [x] Veritabanı modelleri
- [x] Dosya yükleme + metin çıkarma (PDF, DOCX, TXT)
- [x] Gemini değerlendirme motoru (structured output)
- [x] İtiraz chatbotu + güvenlik katmanları
- [x] Hoca paneli (puan tablosu, itiraz geçmişi, CSV/Excel dışa aktarma)
- [x] Uçtan uca testler
- [ ] Demo dokümantasyonu
