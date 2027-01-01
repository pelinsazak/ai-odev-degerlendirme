import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import {
  OTURUM_BITTI,
  erisimBasligi,
  hatirlananKod,
  koddanTeslimId,
  koduHatirla,
  tokeniAl,
  tokeniSil,
} from "./api";
import GirisFormu from "./components/GirisFormu";
import HocaPaneli from "./components/HocaPaneli";
import ItirazSohbeti from "./components/ItirazSohbeti";
import { taslagiSil } from "./odevTaslagi";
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
  /** Yalnizca yuklemede, BIR KEZ gelir */
  erisim_kodu?: string;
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
  kesinlesti?: boolean;
  toplam_puan: number;
  sorular: SoruDegerlendirme[];
};

const OGRENCI_NO_UZUNLUK = 9;
const OGRENCI_NO_EKSIK = `Ogrenci numarasi tam ${OGRENCI_NO_UZUNLUK} rakam olmalidir.`;

export default function App() {
  const [odevler, setOdevler] = useState<Odev[]>([]);
  const [ad, setAd] = useState("");
  const [soyad, setSoyad] = useState("");
  const [ogrenciNo, setOgrenciNo] = useState("");
  const [ogrenciNoHata, setOgrenciNoHata] = useState("");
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
  const [erisimKodu, setErisimKodu] = useState("");
  const [kodGirdi, setKodGirdi] = useState(hatirlananKod);
  const [kodHata, setKodHata] = useState("");
  const [kopyalandi, setKopyalandi] = useState(false);
  const [itirazAcik, setItirazAcik] = useState<number | null>(null);
  const [sekme, setSekme] = useState<"ogrenci" | "hoca">("ogrenci");
  // Hoca oturumu: localStorage'daki token'e gore baslat
  const [hocaGirisli, setHocaGirisli] = useState(() => tokeniAl() !== null);

  const [oturumBitti, setOturumBitti] = useState(false);

  function cikisYap() {
    tokeniSil();
    taslagiSil();
    setHocaGirisli(false);
  }

  // Sunucu oturumu reddederse (sure doldu vb.) giris ekranina don
  useEffect(() => {
    function oturumuKapat() {
      setHocaGirisli(false);
      setOturumBitti(true);
    }
    window.addEventListener(OTURUM_BITTI, oturumuKapat);
    return () => window.removeEventListener(OTURUM_BITTI, oturumuKapat);
  }, []);

  // Sayfa acilinca ve sekme degisince odev listesini backend'den cek
  // (hoca yeni odev olusturduktan sonra ogrenci listesi guncel kalsin)
  useEffect(() => {
    fetch("/api/assignments")
      .then((r) => r.json())
      .then(setOdevler)
      .catch(() => setHata("Odev listesi alinamadi. Backend calisiyor mu?"));
  }, [sekme]);

  // Gecersiz giris alana hic yazilmaz. Uzun yapistirmalar kirpilmaz: kirpilirsa
  // gecerli gorunen ama yanlis bir numara olusurdu.
  function ogrenciNoDegisti(girdi: string) {
    const yeni = girdi.trim();
    if (/\D/.test(yeni)) {
      setOgrenciNoHata("Yalnizca rakam girebilirsiniz; harf, bosluk ve sembol kullanilamaz.");
    } else if (yeni.length > OGRENCI_NO_UZUNLUK) {
      setOgrenciNoHata(`En fazla ${OGRENCI_NO_UZUNLUK} rakam girebilirsiniz.`);
    } else {
      setOgrenciNo(yeni);
      setOgrenciNoHata("");
    }
  }

  async function formuGonder(e: FormEvent) {
    e.preventDefault();
    if (ogrenciNo.length !== OGRENCI_NO_UZUNLUK) {
      setOgrenciNoHata(OGRENCI_NO_EKSIK);
      return;
    }
    setOgrenciNoHata("");
    setHata("");
    setSonuc(null);
    setErisimKodu("");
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

      const yeni: YuklemeSonuc = await cevap.json();
      setSonuc(yeni);
      if (yeni.erisim_kodu) {
        setErisimKodu(yeni.erisim_kodu);
        setKodGirdi(yeni.erisim_kodu);
        koduHatirla(yeni.erisim_kodu);
      }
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
        headers: erisimBasligi(erisimKodu),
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
      const cevap = await fetch(`/api/submissions/${sonuc.id}/result`, {
        headers: erisimBasligi(erisimKodu),
      });
      if (cevap.ok) {
        setDegerlendirme(await cevap.json());
      }
    } catch {
      /* sonuc guncellenemedi -- kullanici sayfayi yenileyebilir */
    }
  }

  /** Daha once alinan erisim koduyla sonucu ac */
  async function sonucumuAc(e: FormEvent) {
    e.preventDefault();
    setKodHata("");
    const kod = kodGirdi.trim();
    const id = koddanTeslimId(kod);
    if (id === null) {
      setKodHata("Erisim kodu gecersiz gorunuyor.");
      return;
    }
    try {
      const cevap = await fetch(`/api/submissions/${id}/result`, {
        headers: erisimBasligi(kod),
      });
      if (cevap.status === 409) {
        // Teslim var ama henuz degerlendirilmemis
        setSonuc({ id, ad: "", soyad: "", durum: "yuklendi", cikarilan_metin: null });
        setErisimKodu(kod);
        setDegerlendirme(null);
        koduHatirla(kod);
        return;
      }
      if (!cevap.ok) {
        setKodHata("Bu kodla bir teslim bulunamadi.");
        return;
      }
      setSonuc({ id, ad: "", soyad: "", durum: "degerlendirildi", cikarilan_metin: null });
      setErisimKodu(kod);
      setDegerlendirme(await cevap.json());
      koduHatirla(kod);
    } catch {
      setKodHata("Sunucuya ulasilamadi.");
    }
  }

  async function koduKopyala() {
    try {
      await navigator.clipboard.writeText(erisimKodu);
      setKopyalandi(true);
    } catch {
      /* panoya erisilemedi: kullanici elle kopyalayabilir */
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
          <GirisFormu
            oturumBitti={oturumBitti}
            onGiris={() => {
              setOturumBitti(false);
              setHocaGirisli(true);
            }}
          />
        )
      ) : (
        <>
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
              onChange={(e) => ogrenciNoDegisti(e.target.value)}
              onBlur={() => {
                if (ogrenciNo && ogrenciNo.length !== OGRENCI_NO_UZUNLUK) {
                  setOgrenciNoHata(OGRENCI_NO_EKSIK);
                }
              }}
              inputMode="numeric"
              aria-invalid={ogrenciNoHata !== ""}
              required
            />
          </label>
        </div>
        {ogrenciNoHata && (
          <div className="uyari hata" role="alert">⚠️ {ogrenciNoHata}</div>
        )}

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

        </form>

        {(sonuc || degerlendirme) && (
        <div className="kart">
        {sonuc && (
          <div className="uyari basari">
            ✅ Odev alindi! (ID: {sonuc.id})
            {sonuc.erisim_kodu && (
              <div className="uyari kod-kutusu">
                <strong>🔑 Erisim kodunuz (sadece bir kez gosterilir):</strong>
                <code>{sonuc.erisim_kodu}</code>
                <button type="button" className="ikincil" onClick={koduKopyala}>
                  {kopyalandi ? "Kopyalandi ✓" : "Kopyala"}
                </button>
                <small>
                  Bu kodu kaydedin. Sonucunuza ve itirazlariniza yalnizca bu
                  kodla ulasilir; kaybederseniz ogretmeninize basvurun.
                </small>
              </div>
            )}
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
              {degerlendirme.kesinlesti && (
                <span className="rozet"> ✔ Kesinlesti</span>
              )}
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
                {!degerlendirme.kesinlesti &&
                  s.itiraz_durumu !== "ogretmene_yonlendirildi" && (
                <button
                  type="button"
                  className="itiraz-btn"
                  onClick={() =>
                    setItirazAcik(itirazAcik === s.question_id ? null : s.question_id)
                  }
                >
                  {itirazAcik === s.question_id ? "Kapat" : "💬 Itiraz Et"}
                </button>
                )}
                {itirazAcik === s.question_id && (
                  <ItirazSohbeti
                    submissionId={degerlendirme.submission_id}
                    questionId={s.question_id}
                    soruNo={s.soru_no}
                    erisimKodu={erisimKodu}
                    onPuanGuncellendi={sonucuYenile}
                  />
                )}
              </div>
            ))}
          </div>
        )}
        </div>
        )}

        <form className="kart" onSubmit={sonucumuAc}>
          <h2>🔑 Sonucumu Ac</h2>
          <p className="ipucu">
            Odevinizi yuklerken verilen erisim kodunu girerek sonucunuza ve
            itirazlariniza daha sonra da ulasabilirsiniz.
          </p>
          <label>
            Erisim kodu
            <input
              value={kodGirdi}
              onChange={(e) => setKodGirdi(e.target.value)}
              placeholder="12-abcdEFgh..."
              autoComplete="off"
            />
          </label>
          <button type="submit" className="ikincil">
            Sonucumu Ac
          </button>
          {kodHata && <div className="uyari hata">⚠️ {kodHata}</div>}
        </form>
        </>
      )}
    </div>
  );
}
