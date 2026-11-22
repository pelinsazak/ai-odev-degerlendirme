import { useEffect, useState } from "react";
import type { FormEvent } from "react";

/** Hoca listesi satiri (yeni odev formu icin secim) */
type Hoca = {
  id: number;
  ad_soyad: string;
  email: string;
};

/** Odev ozeti */
type Odev = {
  id: number;
  baslik: string;
  aciklama: string | null;
};

/** Teslim ozetindeki tek sorunun puani */
type SoruPuan = {
  question_id: number;
  soru_no: number;
  puan: number | null;
  max_puan: number;
  itiraz_durumu: string;
  itiraz_turu_sayisi: number;
};

/** Hoca panelinde gorunen tek teslim satiri */
type TeslimOzet = {
  id: number;
  ad: string;
  soyad: string;
  ogrenci_no: string;
  durum: string;
  toplam_puan: number | null;
  max_toplam: number;
  olusturulma_zamani: string;
  sorular: SoruPuan[];
};

/** Denetim izindeki tek kayit */
type ItirazKaydi = {
  id: number;
  submission_id: number;
  ogrenci_no: string;
  ad_soyad: string;
  soru_no: number;
  aksiyon: string;
  eski_puan: number | null;
  yeni_puan: number | null;
  gerekce: string | null;
  ogrenci_argumani: string | null;
  olusturulma_zamani: string;
};

/** Yeni odev formundaki tek soru taslagi */
type SoruTaslak = {
  soru_metni: string;
  cevap_anahtari: string;
  rubrik: string;
  max_puan: string;
};

const AKSIYON_ETIKETI: Record<string, string> = {
  ilk_degerlendirme: "İlk Değerlendirme",
  puan_guncelle: "Puan Güncellendi",
  puan_koru: "Puan Korundu",
  ogretmene_yonlendirildi: "Öğretmene Yönlendirildi",
};

const ITIRAZ_ETIKETI: Record<string, string> = {
  acik: "açık",
  kapandi: "kapandı",
  ogretmene_yonlendirildi: "öğretmen onayında",
};

function bosSoru(): SoruTaslak {
  return { soru_metni: "", cevap_anahtari: "", rubrik: "", max_puan: "10" };
}

/** Tarihi "12.03.2026 14:05" biciminde gosterir */
function tarihiBicimle(zaman: string): string {
  const tarih = new Date(zaman);
  if (Number.isNaN(tarih.getTime())) return zaman;
  return tarih.toLocaleString("tr-TR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/**
 * Hoca paneli: teslim/puan tablosu, itiraz gecmisi, CSV/Excel disa
 * aktarim ve yeni odev olusturma formu.
 */
export default function HocaPaneli() {
  const [odevler, setOdevler] = useState<Odev[]>([]);
  const [hocalar, setHocalar] = useState<Hoca[]>([]);
  const [seciliOdevId, setSeciliOdevId] = useState<number | "">("");
  const [teslimler, setTeslimler] = useState<TeslimOzet[]>([]);
  const [itirazlar, setItirazlar] = useState<ItirazKaydi[]>([]);
  const [itirazlarAcik, setItirazlarAcik] = useState(false);
  const [hata, setHata] = useState("");
  const [yukleniyor, setYukleniyor] = useState(false);

  // Yeni odev formu durumu
  const [formAcik, setFormAcik] = useState(false);
  const [baslik, setBaslik] = useState("");
  const [aciklama, setAciklama] = useState("");
  const [hocaId, setHocaId] = useState<number | "">("");
  const [sorular, setSorular] = useState<SoruTaslak[]>([bosSoru()]);
  const [formHata, setFormHata] = useState("");
  const [formMesaj, setFormMesaj] = useState("");
  const [kaydediliyor, setKaydediliyor] = useState(false);

  // Sayfa acilinca odev ve hoca listelerini cek
  useEffect(() => {
    fetch("/api/assignments")
      .then((r) => r.json())
      .then(setOdevler)
      .catch(() => setHata("Odev listesi alinamadi."));

    fetch("/api/teacher/teachers")
      .then((r) => r.json())
      .then(setHocalar)
      .catch(() => setHata("Hoca listesi alinamadi."));
  }, []);

  // Odev secilince teslimleri ve itiraz gecmisini yukle
  useEffect(() => {
    if (!seciliOdevId) return;

    Promise.all([
      fetch(`/api/teacher/assignments/${seciliOdevId}/submissions`).then((r) => {
        if (!r.ok) throw new Error("Teslim listesi alinamadi.");
        return r.json();
      }),
      fetch(`/api/teacher/assignments/${seciliOdevId}/itiraz-gecmisi`).then(
        (r) => (r.ok ? r.json() : []),
      ),
    ])
      .then(([t, i]) => {
        setTeslimler(t);
        setItirazlar(i);
      })
      .catch((e: Error) => setHata(e.message))
      .finally(() => setYukleniyor(false));
  }, [seciliOdevId]);

  /** Odev secimini degistirir (yukleme durumunu olay kaynaginda baslatir) */
  function odevSec(id: number) {
    setYukleniyor(true);
    setHata("");
    setSeciliOdevId(id);
  }

  async function odevKaydet(e: FormEvent) {
    e.preventDefault();
    setFormHata("");
    setFormMesaj("");

    const gecerliSorular = sorular.map((s) => ({
      soru_metni: s.soru_metni.trim(),
      cevap_anahtari: s.cevap_anahtari.trim(),
      rubrik: s.rubrik.trim(),
      max_puan: Number(s.max_puan),
    }));
    if (gecerliSorular.some((s) => s.max_puan <= 0)) {
      setFormHata("Soru max puanlari sifirdan buyuk olmali.");
      return;
    }

    setKaydediliyor(true);
    try {
      const cevap = await fetch("/api/assignments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          baslik: baslik.trim(),
          aciklama: aciklama.trim() || null,
          teacher_id: etkinHocaId,
          sorular: gecerliSorular,
        }),
      });

      if (!cevap.ok) {
        const govde = await cevap.json();
        setFormHata(govde.detail ?? "Odev kaydedilemedi.");
        return;
      }

      setFormMesaj("Odev olusturuldu!");
      setBaslik("");
      setAciklama("");
      setSorular([bosSoru()]);
      setFormAcik(false);

      // Listeyi tazele ve yeni odevi sec
      const yeniOdev = await cevap.json();
      fetch("/api/assignments")
        .then((r) => r.json())
        .then(setOdevler)
        .catch(() => {});
      odevSec(yeniOdev.id);
    } catch {
      setFormHata("Sunucuya ulasilamadi.");
    } finally {
      setKaydediliyor(false);
    }
  }

  function soruGuncelle(i: number, alan: keyof SoruTaslak, deger: string) {
    setSorular((eski) =>
      eski.map((s, j) => (j === i ? { ...s, [alan]: deger } : s)),
    );
  }

  // Tablo basliklarinda kullanilacak soru listesi (ilk teslimden)
  const soruBasliklari = teslimler[0]?.sorular ?? [];

  // Formda secili hoca: kullanici secmediyse ilk hocayi kullan
  const etkinHocaId = hocaId === "" ? (hocalar[0]?.id ?? "") : hocaId;

  return (
    <div className="hoca-paneli">
      <div className="kart">
        <div className="panel-baslik">
          <h2>🧑‍🏫 Hoca Paneli</h2>
          <button
            type="button"
            className="ikincil"
            onClick={() => setFormAcik((a) => !a)}
          >
            {formAcik ? "Formu Kapat" : "+ Yeni Odev Olustur"}
          </button>
        </div>

        {formAcik && (
          <form className="odev-formu" onSubmit={odevKaydet}>
            <div className="satir">
              <label>
                Odev Basligi
                <input
                  value={baslik}
                  onChange={(e) => setBaslik(e.target.value)}
                  placeholder="Yapay Zekaya Giris - Odev 2"
                  required
                />
              </label>
              <label>
                Hoca
                <select
                  value={etkinHocaId}
                  onChange={(e) => setHocaId(Number(e.target.value))}
                  required
                >
                  {hocalar.map((h) => (
                    <option key={h.id} value={h.id}>
                      {h.ad_soyad}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <label>
              Aciklama (opsiyonel)
              <input
                value={aciklama}
                onChange={(e) => setAciklama(e.target.value)}
                placeholder="Odev hakkindaki yonergeler..."
              />
            </label>

            {sorular.map((s, i) => (
              <div key={i} className="soru-formu">
                <div className="soru-formu-baslik">
                  <strong>Soru {i + 1}</strong>
                  {sorular.length > 1 && (
                    <button
                      type="button"
                      className="kucuk"
                      onClick={() =>
                        setSorular((eski) => eski.filter((_, j) => j !== i))
                      }
                    >
                      Sil
                    </button>
                  )}
                </div>
                <label>
                  Soru Metni
                  <input
                    value={s.soru_metni}
                    onChange={(e) => soruGuncelle(i, "soru_metni", e.target.value)}
                    placeholder="Soruyu yazin..."
                    required
                  />
                </label>
                <label>
                  Cevap Anahtari
                  <textarea
                    value={s.cevap_anahtari}
                    onChange={(e) =>
                      soruGuncelle(i, "cevap_anahtari", e.target.value)
                    }
                    placeholder="Dogru cevabin ana hatlari..."
                    required
                  />
                </label>
                <div className="satir">
                  <label>
                    Rubrik (puanlama kriterleri)
                    <textarea
                      value={s.rubrik}
                      onChange={(e) => soruGuncelle(i, "rubrik", e.target.value)}
                      placeholder="Anahtar kavramlar + kismi puan kurallari..."
                      required
                    />
                  </label>
                  <label className="dar">
                    Max Puan
                    <input
                      type="number"
                      min="1"
                      max="100"
                      value={s.max_puan}
                      onChange={(e) => soruGuncelle(i, "max_puan", e.target.value)}
                      required
                    />
                  </label>
                </div>
              </div>
            ))}

            <button
              type="button"
              className="ikincil"
              onClick={() => setSorular((eski) => [...eski, bosSoru()])}
            >
              + Soru Ekle
            </button>

            {formHata && <div className="uyari hata">⚠️ {formHata}</div>}
            {formMesaj && <div className="uyari basari">✅ {formMesaj}</div>}

            <button type="submit" disabled={kaydediliyor}>
              {kaydediliyor ? "Kaydediliyor..." : "Odevi Kaydet"}
            </button>
          </form>
        )}
      </div>

      <div className="kart">
        <label>
          Odev Secin
          <select
            value={seciliOdevId}
            onChange={(e) => odevSec(Number(e.target.value))}
          >
            <option value="">-- Odev secin --</option>
            {odevler.map((o) => (
              <option key={o.id} value={o.id}>
                {o.baslik}
              </option>
            ))}
          </select>
        </label>

        {hata && <div className="uyari hata">⚠️ {hata}</div>}
        {yukleniyor && <p className="soluk">Yukleniyor...</p>}

        {seciliOdevId !== "" && (
          <div className="indirme-satiri">
            <a
              className="indirme-btn"
              href={`/api/teacher/assignments/${seciliOdevId}/export?format=csv`}
            >
              ⬇️ CSV indir
            </a>
            <a
              className="indirme-btn"
              href={`/api/teacher/assignments/${seciliOdevId}/export?format=xlsx`}
            >
              ⬇️ Excel indir
            </a>
            <button
              type="button"
              className="kucuk"
              onClick={() => setItirazlarAcik((a) => !a)}
            >
              {itirazlarAcik
                ? "İtiraz Geçmişini Gizle"
                : `İtiraz Geçmişi (${itirazlar.length})`}
            </button>
          </div>
        )}

        {teslimler.length === 0 && seciliOdevId !== "" && !yukleniyor && (
          <p className="soluk">Bu odev icin henuz teslim yok.</p>
        )}

        {teslimler.length > 0 && (
          <div className="tablo-kapsayici">
            <table className="puan-tablosu">
              <thead>
                <tr>
                  <th>Ogrenci No</th>
                  <th>Ad Soyad</th>
                  <th>Durum</th>
                  {soruBasliklari.map((s) => (
                    <th key={s.question_id}>Soru {s.soru_no}</th>
                  ))}
                  <th>Toplam</th>
                  <th>İtiraz</th>
                </tr>
              </thead>
              <tbody>
                {teslimler.map((t) => (
                  <tr key={t.id}>
                    <td>{t.ogrenci_no}</td>
                    <td>
                      {t.ad} {t.soyad}
                    </td>
                    <td>
                      <span
                        className={`rozet ${
                          t.durum === "degerlendirildi" ? "yesil" : "gri"
                        }`}
                      >
                        {t.durum === "degerlendirildi"
                          ? "değerlendirildi"
                          : "yüklendi"}
                      </span>
                    </td>
                    {t.sorular.map((s) => (
                      <td key={s.question_id}>
                        {s.puan === null ? "—" : `${s.puan}/${s.max_puan}`}
                      </td>
                    ))}
                    <td className="kalın">
                      {t.toplam_puan === null
                        ? "—"
                        : `${t.toplam_puan}/${t.max_toplam}`}
                    </td>
                    <td>
                      {t.sorular
                        .filter((s) => s.itiraz_durumu)
                        .map((s) => (
                          <div key={s.question_id} className="kucuk-metin">
                            S{s.soru_no}:{" "}
                            {ITIRAZ_ETIKETI[s.itiraz_durumu] ?? s.itiraz_durumu}
                          </div>
                        ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {itirazlarAcik && itirazlar.length > 0 && (
          <div className="itiraz-gecmisi">
            <h3>📜 İtiraz / Denetim Geçmişi</h3>
            <div className="tablo-kapsayici">
              <table className="puan-tablosu">
                <thead>
                  <tr>
                    <th>Zaman</th>
                    <th>Ogrenci</th>
                    <th>Soru</th>
                    <th>Aksiyon</th>
                    <th>Puan</th>
                    <th>Arguman / Gerekce</th>
                  </tr>
                </thead>
                <tbody>
                  {itirazlar.map((k) => (
                    <tr key={k.id}>
                      <td className="kucuk-metin">
                        {tarihiBicimle(k.olusturulma_zamani)}
                      </td>
                      <td>
                        {k.ad_soyad}
                        <div className="kucuk-metin">{k.ogrenci_no}</div>
                      </td>
                      <td>S{k.soru_no}</td>
                      <td>
                        <span
                          className={`rozet ${k.aksiyon === "puan_guncelle" ? "mor" : "gri"}`}
                        >
                          {AKSIYON_ETIKETI[k.aksiyon] ?? k.aksiyon}
                        </span>
                      </td>
                      <td>
                        {k.yeni_puan === null
                          ? k.eski_puan === null
                            ? "—"
                            : `${k.eski_puan} (korundu)`
                          : k.eski_puan === null
                            ? `→ ${k.yeni_puan}`
                            : `${k.eski_puan} → ${k.yeni_puan}`}
                      </td>
                      <td className="kucuk-metin">
                        {k.ogrenci_argumani && (
                          <div>
                            <em>Arguman:</em> {k.ogrenci_argumani}
                          </div>
                        )}
                        {k.gerekce && (
                          <div>
                            <em>Gerekce:</em> {k.gerekce}
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
