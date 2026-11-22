import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { tokeniAl, tokeniSil } from "./api";
import GirisFormu from "./components/GirisFormu";
import HocaPaneli from "./components/HocaPaneli";
import ItirazSohbeti from "./components/ItirazSohbeti";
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

/** Tek sorunun degerlendirmesi */
type SoruDegerlendirme = {
  question_id: number;
  soru_no: number;
  puan: number;
  max_puan: number;
  dogru_kisimlar: string | null;
  hatalar: string | null;
  geri_bildirim: string | null;
  itiraz_durumu: string;
};

/** Tum odev icin degerlendirme sonucu */
type DegerlendirmeSonuc = {
  submission_id: number;
  durum: string;
  toplam_puan: number;
  sorular: SoruDegerlendirme[];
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
  const [degerlendiriliyor, setDegerlendiriliyor] = useState(false);
  const [degerlendirme, setDegerlendirme] = useState<DegerlendirmeSonuc | null>(
    null,
  );
  const [degerlendirmeHata, setDegerlendirmeHata] = useState("");
  const [itirazAcik, setItirazAcik] = useState<number | null>(null);
  const [sekme, setSekme] = useState<"ogrenci" | "hoca">("ogrenci");
  // Hoca oturumu: localStorage'daki token'e gore baslat
  const [hocaGirisli, setHocaGirisli] = useState(() => tokeniAl() !== null);

  function cikisYap() {
    tokeniSil();
    setHocaGirisli(false);
  }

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
    setDegerlendirme(null);
    setDegerlendirmeHata("");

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

  async function degerlendir() {
    if (!sonuc) return;
    setDegerlendiriliyor(true);
    setDegerlendirmeHata("");
    setDegerlendirme(null);

    try {
      const cevap = await fetch(`/api/submissions/${sonuc.id}/evaluate`, {
        method: "POST",
      });

      if (!cevap.ok) {
        const govde = await cevap.json();
        setDegerlendirmeHata(govde.detail ?? "Degerlendirme basarisiz oldu.");
        return;
      }

      setDegerlendirme(await cevap.json());
    } catch {
      setDegerlendirmeHata("Sunucuya ulasilamadi.");
    } finally {
      setDegerlendiriliyor(false);
    }
  }

  /** Itiraz puani degistirdiyse guncel sonucu yeniden cek */
  async function sonucuYenile() {
    if (!sonuc) return;
    try {
      const cevap = await fetch(`/api/submissions/${sonuc.id}/result`);
      if (cevap.ok) {
        setDegerlendirme(await cevap.json());
      }
    } catch {
      /* sonuc guncellenemedi -- kullanici sayfayi yenileyebilir */
    }
  }

  const toplamMaxPuan = degerlendirme
    ? degerlendirme.sorular.reduce((t, s) => t + s.max_puan, 0)
    : 0;

  return (
    <div className={sekme === "hoca" ? "sayfa genis" : "sayfa"}>
      <header className="baslik">
        <h1>🎓 AI Odev Degerlendirme Sistemi</h1>
        <p>Odevinizi yukleyin; yapay zeka soru soru degerlendirsin.</p>
      </header>

      <nav className="sekmeler">
        <button
          type="button"
          className={sekme === "ogrenci" ? "aktif" : ""}
          onClick={() => setSekme("ogrenci")}
        >
          🎒 Ogrenci
        </button>
        <button
          type="button"
          className={sekme === "hoca" ? "aktif" : ""}
          onClick={() => setSekme("hoca")}
        >
          🧑‍🏫 Hoca Paneli
        </button>
        {sekme === "hoca" && hocaGirisli && (
          <button type="button" className="cikis" onClick={cikisYap}>
            Çıkış
          </button>
        )}
      </nav>

      {sekme === "hoca" ? (
        hocaGirisli ? (
          <HocaPaneli />
        ) : (
          <GirisFormu onGiris={() => setHocaGirisli(true)} />
        )
      ) : (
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
            ✅ Odev alindi! (ID: {sonuc.id})
            <button
              type="button"
              className="ikincil"
              onClick={degerlendir}
              disabled={degerlendiriliyor}
            >
              {degerlendiriliyor
                ? "Yapay zeka degerlendiriyor..."
                : "🤖 Yapay Zeka ile Degerlendir"}
            </button>
            {degerlendirmeHata && (
              <div className="uyari hata">⚠️ {degerlendirmeHata}</div>
            )}
          </div>
        )}

        {degerlendirme && (
          <div className="degerlendirme">
            <h2>
              📊 Toplam Puan: {degerlendirme.toplam_puan} / {toplamMaxPuan}
            </h2>
            {degerlendirme.sorular.map((s) => (
              <div key={s.question_id} className="soru-karti">
                <div className="soru-baslik">
                  <span>Soru {s.soru_no}</span>
                  <span className="puan">
                    {s.puan} / {s.max_puan}
                    {s.itiraz_durumu === "ogretmene_yonlendirildi" &&
                      " · öğretmen onayında"}
                    {s.itiraz_durumu === "kapandi" && " · itiraz kapandı"}
                  </span>
                </div>
                <p className="geri-bildirim">💬 {s.geri_bildirim}</p>
                {s.dogru_kisimlar && (
                  <p className="dogru">✅ {s.dogru_kisimlar}</p>
                )}
                {s.hatalar && <p className="yanlis">❌ {s.hatalar}</p>}
                <button
                  type="button"
                  className="itiraz-btn"
                  onClick={() =>
                    setItirazAcik(itirazAcik === s.question_id ? null : s.question_id)
                  }
                >
                  {itirazAcik === s.question_id ? "Kapat" : "💬 Itiraz Et"}
                </button>
                {itirazAcik === s.question_id && (
                  <ItirazSohbeti
                    submissionId={degerlendirme.submission_id}
                    questionId={s.question_id}
                    soruNo={s.soru_no}
                    onPuanGuncellendi={sonucuYenile}
                  />
                )}
              </div>
            ))}
          </div>
        )}
      </form>
      )}
    </div>
  );
}
