import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import "./App.css";

/** Backend'den donen odev ozeti */
type Odev = {
  id: number;
  baslik: string;
  aciklama: string | null;
};

/** Basarili yukleme sonrasi donen cevap */
type YuklemeSonuc = {
  id: number;
  ad: string;
  soyad: string;
  durum: string;
  cikarilan_metin: string | null;
};

export default function App() {
  const [odevler, setOdevler] = useState<Odev[]>([]);
  const [ad, setAd] = useState("");
  const [soyad, setSoyad] = useState("");
  const [ogrenciNo, setOgrenciNo] = useState("");
  const [odevId, setOdevId] = useState<number | "">("");
  const [dosya, setDosya] = useState<File | null>(null);
  const [sonuc, setSonuc] = useState<YuklemeSonuc | null>(null);
  const [hata, setHata] = useState("");
  const [yukleniyor, setYukleniyor] = useState(false);

  // Sayfa acilinca odev listesini backend'den cek
  useEffect(() => {
    fetch("/api/assignments")
      .then((r) => r.json())
      .then(setOdevler)
      .catch(() => setHata("Odev listesi alinamadi. Backend calisiyor mu?"));
  }, []);

  async function formuGonder(e: FormEvent) {
    e.preventDefault();
    setHata("");
    setSonuc(null);

    if (!odevId || !dosya) {
      setHata("Lutfen bir odev secin ve dosya yukleyin.");
      return;
    }

    // multipart/form-data: dosya + metin alanlari birlikte gonderilir
    const formData = new FormData();
    formData.append("assignment_id", String(odevId));
    formData.append("ad", ad);
    formData.append("soyad", soyad);
    formData.append("ogrenci_no", ogrenciNo);
    formData.append("dosya", dosya);

    setYukleniyor(true);
    try {
      const cevap = await fetch("/api/submissions", {
        method: "POST",
        body: formData,
      });

      if (!cevap.ok) {
        const govde = await cevap.json();
        setHata(govde.detail ?? "Beklenmeyen bir hata olustu.");
        return;
      }

      setSonuc(await cevap.json());
    } catch {
      setHata("Sunucuya ulasilamadi.");
    } finally {
      setYukleniyor(false);
    }
  }

  return (
    <div className="sayfa">
      <header className="baslik">
        <h1>🎓 AI Odev Degerlendirme Sistemi</h1>
        <p>Odevinizi yukleyin; yapay zeka soru soru degerlendirsin.</p>
      </header>

      <form className="kart" onSubmit={formuGonder}>
        <div className="satir">
          <label>
            Ad
            <input
              value={ad}
              onChange={(e) => setAd(e.target.value)}
              placeholder="Pelin"
              required
            />
          </label>
          <label>
            Soyad
            <input
              value={soyad}
              onChange={(e) => setSoyad(e.target.value)}
              placeholder="Sazak"
              required
            />
          </label>
          <label>
            Ogrenci No
            <input
              value={ogrenciNo}
              onChange={(e) => setOgrenciNo(e.target.value)}
              placeholder="2023012345"
              required
            />
          </label>
        </div>

        <label>
          Odev
          <select
            value={odevId}
            onChange={(e) => setOdevId(Number(e.target.value))}
            required
          >
            <option value="">-- Odev secin --</option>
            {odevler.map((o) => (
              <option key={o.id} value={o.id}>
                {o.baslik}
              </option>
            ))}
          </select>
        </label>

        <label>
          Odev Dosyasi (PDF, DOCX, TXT)
          <input
            type="file"
            accept=".pdf,.docx,.txt"
            onChange={(e) => setDosya(e.target.files?.[0] ?? null)}
            required
          />
        </label>

        <button type="submit" disabled={yukleniyor}>
          {yukleniyor ? "Yukleniyor..." : "Odevi Yukle"}
        </button>

        {hata && <div className="uyari hata">⚠️ {hata}</div>}

        {sonuc && (
          <div className="uyari basari">
            ✅ Odev alindi! (ID: {sonuc.id}) Durum: <b>{sonuc.durum}</b>
            <details>
              <summary>Dosyadan cikarilan metin</summary>
              <pre>{sonuc.cikarilan_metin}</pre>
            </details>
          </div>
        )}
      </form>
    </div>
  );
}
