# Düzeltme Kaydı (denetim sonrası)

| # | Sorun | Çözüm |
|---|-------|-------|
| 1 | Öğretmene yönlendirilen itirazın çözümü yoktu, önerilen puan kayboluyordu | `onerilen_puan` saklanır; onayla/reddet/elle puan/kesinleştir/sil uçları + panel |
| 2 | İtiraz prompt'unda etiket uyuşmazlığı, temizlenmeyen öğrenci metni, tur başına %40 (toplam ~%80) | Ortak etiketler, `prompt_guvenligi.py`, kümülatif sınır (`ilk_puan`), sohbet geçmişi + cevap anahtarı prompt'ta, eşzamanlılık kontrolü |
| 3 | Ardışık teslim no ile başkasının sonucuna erişim; mükerrer teslim | Teslim başına erişim kodu (hash'li), benzersiz indeks, 409, alan uzunluk sınırları, sahiplik (403) |
| 4 | API anahtarı yokken 2 test düşüyordu | AiGateway tembel başlatma; tüm testler anahtarsız geçer |
| 5 | CSV/XLSX formül enjeksiyonu | `'` öneki + XLSX hücre tipi metne zorlanır |
| 6 | README eksikleri, ANSI .txt, sayısal olmayan puan → 500, requirements alt sınırları | Düzeltildi (`cp1254` yedeği, 503, alt sınırlar, README) |

Doğrulanmayanlar: gerçek Gemini çağrıları (API anahtarı yok), model adı, tarayıcıda elle deneme.
