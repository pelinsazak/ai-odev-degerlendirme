import { useCallback, useEffect, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { apiIstek } from "../api";
import { odevDosyasiniOku } from "../odevDosyasi";
import { taslagiAl, taslagiSakla } from "../odevTaslagi";

/** Odev ozeti */
type Odev = {
  id: number;
  baslik: string;
  aciklama: string | null;
};

/** Teslim ozetindeki tek sorunun puani */
type SoruPuan = {
  question_id: number;
  evaluation_id: number | null;
  onerilen_puan: number | null;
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
  kesinlesti: boolean;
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

/** Ogretmen karari bekleyen itiraz */
type BekleyenItiraz = {
  evaluation_id: number;
  submission_id: number;
  ogrenci_no: string;
  ad_soyad: string;
  soru_no: number;
  soru_metni: string;
  max_puan: number;
  mevcut_puan: number;
  onerilen_puan: number | null;
  ogrenci_argumani: string | null;
  yz_mesaji: string | null;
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
  ogretmen_onayladi: "Öğretmen Onayladı",
  ogretmen_reddetti: "Öğretmen Reddetti",
  ogretmen_duzeltme: "Öğretmen Düzeltti",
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
  const [seciliOdevId, setSeciliOdevId] = useState<number | "">("");
  const [teslimler, setTeslimler] = useState<TeslimOzet[]>([]);
  const [itirazlar, setItirazlar] = useState<ItirazKaydi[]>([]);
  const [itirazlarAcik, setItirazlarAcik] = useState(false);
  const [bekleyenler, setBekleyenler] = useState<BekleyenItiraz[]>([]);
  const [gerekceler, setGerekceler] = useState<Record<number, string>>({});
  const [sadeceKesinlesen, setSadeceKesinlesen] = useState(false);
  const [bilgi, setBilgi] = useState("");
  const [islemde, setIslemde] = useState(false);
  const [hata, setHata] = useState("");
  const [yukleniyor, setYukleniyor] = useState(false);

  // Yeni odev formu durumu
  const [taslak] = useState(taslagiAl);
  const [formAcik, setFormAcik] = useState(taslak !== null);
  const [baslik, setBaslik] = useState(taslak?.baslik ?? "");
  const [aciklama, setAciklama] = useState(taslak?.aciklama ?? "");
  const [sorular, setSorular] = useState<SoruTaslak[]>(taslak?.sorular ?? [bosSoru()]);
  const [formHata, setFormHata] = useState("");
  const [dosyaHata, setDosyaHata] = useState("");
  const [formMesaj, setFormMesaj] = useState("");
  const [kaydediliyor, setKaydediliyor] = useState(false);

  // Kaydedilmemis formu sakla (kayittan sonra form bosalinca taslak da silinir)
  useEffect(() => {
    taslagiSakla({ baslik, aciklama, sorular });
  }, [baslik, aciklama, sorular]);

  // Sayfa acilinca odev listesini cek (ogrenci formuyla ayni acik uc)
  useEffect(() => {
    fetch("/api/assignments")
      .then((r) => r.json())
      .then(setOdevler)
      .catch(() => setHata("Odev listesi alinamadi."));
  }, []);

  /** Teslimleri, itiraz gecmisini ve bekleyen itirazlari (yeniden) yukler */
  const verileriYukle = useCallback((odevId: number) => {
    return Promise.all([
      apiIstek(`/api/teacher/assignments/${odevId}/submissions`).then((r) => {
        if (!r.ok) throw new Error("Teslim listesi alinamadi.");
        return r.json();
      }),
      apiIstek(`/api/teacher/assignments/${odevId}/itiraz-gecmisi`).then((r) =>
        r.ok ? r.json() : [],
      ),
      apiIstek(`/api/teacher/assignments/${odevId}/bekleyen-itirazlar`).then(
        (r) => (r.ok ? r.json() : []),
      ),
    ]).then(([t, i, b]) => {
      setTeslimler(t);
      setItirazlar(i);
      setBekleyenler(b);
    });
  }, []);

  // Odev secilince verileri yukle
  useEffect(() => {
    if (!seciliOdevId) return;
    verileriYukle(seciliOdevId)
      .catch((e: Error) => setHata(e.message))
      .finally(() => setYukleniyor(false));
  }, [seciliOdevId, verileriYukle]);

  /**
   * Hoca islemi calistirir (onay/ret/duzeltme/kesinlestirme/silme):
   * basarida verileri tazeler, hatada sunucunun mesajini gosterir.
   */
  async function islemYap(
    url: string,
    secenekler: RequestInit,
    basariMesaji: string,
  ) {
    if (seciliOdevId === "" || islemde) return;
    setIslemde(true);
    setHata("");
    setBilgi("");
    try {
      const cevap = await apiIstek(url, secenekler);
      if (!cevap.ok) {
        const govde = await cevap.json().catch(() => null);
        const detay = govde?.detail;
        setHata(
          typeof detay === "string" ? detay : "Islem gerceklestirilemedi.",
        );
        return;
      }
      setBilgi(basariMesaji);
      await verileriYukle(seciliOdevId);
    } catch {
      setHata("Sunucuya ulasilamadi.");
    } finally {
      setIslemde(false);
    }
  }

  const jsonSecenek = (govde: unknown): RequestInit => ({
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(govde),
  });

  function itirazKarari(b: BekleyenItiraz, karar: "onayla" | "reddet") {
    islemYap(
      `/api/teacher/evaluations/${b.evaluation_id}/itiraz-karar`,
      jsonSecenek({ karar, gerekce: gerekceler[b.evaluation_id]?.trim() || null }),
      karar === "onayla" ? "Itiraz onaylandi." : "Itiraz reddedildi.",
    );
  }

  function elleDuzelt(b: BekleyenItiraz) {
    const girdi = window.prompt(
      `Soru ${b.soru_no} icin yeni puan (0 - ${b.max_puan}):`,
      String(b.mevcut_puan),
    );
    if (girdi === null) return;
    const puan = Number(girdi.replace(",", "."));
    const gerekce = gerekceler[b.evaluation_id]?.trim() ?? "";
    if (!Number.isFinite(puan) || puan < 0 || puan > b.max_puan) {
      setHata(`Puan 0 ile ${b.max_puan} arasinda olmali.`);
      return;
    }
    if (gerekce.length < 5) {
      setHata("Elle puan icin gerekce (en az 5 karakter) yazin.");
      return;
    }
    islemYap(
      `/api/teacher/evaluations/${b.evaluation_id}/puan-duzelt`,
      jsonSecenek({ puan, gerekce }),
      "Puan guncellendi.",
    );
  }

  function teslimPuaniDuzelt(t: TeslimOzet, s: SoruPuan) {
    if (s.evaluation_id === null) return;
    const girdi = window.prompt(
      `${t.ad} ${t.soyad} - Soru ${s.soru_no} yeni puan (0 - ${s.max_puan}):`,
      String(s.puan ?? 0),
    );
    if (girdi === null) return;
    const puan = Number(girdi.replace(",", "."));
    if (!Number.isFinite(puan) || puan < 0 || puan > s.max_puan) {
      setHata(`Puan 0 ile ${s.max_puan} arasinda olmali.`);
      return;
    }
    const gerekce = window.prompt("Gerekce (en az 5 karakter):", "") ?? "";
    if (gerekce.trim().length < 5) {
      setHata("Gerekce en az 5 karakter olmali.");
      return;
    }
    islemYap(
      `/api/teacher/evaluations/${s.evaluation_id}/puan-duzelt`,
      jsonSecenek({ puan, gerekce: gerekce.trim() }),
      "Puan guncellendi.",
    );
  }

  function kesinlestir(t: TeslimOzet) {
    islemYap(
      `/api/teacher/submissions/${t.id}/kesinlestir`,
      { method: "POST" },
      `${t.ad} ${t.soyad} notu kesinlestirildi.`,
    );
  }

  function topluKesinlestir() {
    if (seciliOdevId === "") return;
    if (!window.confirm("Uygun tum teslimler kesinlestirilsin mi? Sonrasinda ogrenciler itiraz edemez."))
      return;
    islemYap(
      `/api/teacher/assignments/${seciliOdevId}/kesinlestir`,
      { method: "POST" },
      "Uygun teslimler kesinlestirildi (bekleyen itirazi olanlar atlandi).",
    );
  }

  function teslimiSil(t: TeslimOzet) {
    if (
      !window.confirm(
        `${t.ad} ${t.soyad} teslimi ve tum puan/itiraz kayitlari KALICI olarak silinsin mi?`,
      )
    )
      return;
    islemYap(`/api/teacher/submissions/${t.id}`, { method: "DELETE" }, "Teslim silindi.");
  }

  /** Odev secimini degistirir (yukleme durumunu olay kaynaginda baslatir) */
  function odevSec(id: number) {
    setYukleniyor(true);
    setHata("");
    setSeciliOdevId(id);
  }

  /** Bilgisayardan secilen .txt odev tanimiyla formu doldurur (kaydetmez). */
  async function dosyadanYukle(e: ChangeEvent<HTMLInputElement>) {
    const girdi = e.target;
    const dosya = girdi.files?.[0];
    if (!dosya) return;
    setFormHata("");
    setDosyaHata("");
    setFormMesaj("");
    try {
      const odev = await odevDosyasiniOku(dosya);
      const formDolu =
        baslik.trim() !== "" ||
        aciklama.trim() !== "" ||
        sorular.some((s) => s.soru_metni || s.cevap_anahtari || s.rubrik);
      if (formDolu && !window.confirm("Formdaki bilgiler dosyadakilerle degistirilsin mi?"))
        return;
      setBaslik(odev.baslik);
      setAciklama(odev.aciklama);
      setSorular(odev.sorular);
      setFormMesaj(
        `${dosya.name}: ${odev.sorular.length} soru yuklendi. Kontrol edip "Odevi Kaydet"e basin.`,
      );
    } catch (err) {
      setDosyaHata(err instanceof Error ? err.message : "Dosya okunamadi.");
    } finally {
      setFormAcik(true);
      girdi.value = ""; // ayni dosya duzeltilip yeniden secilebilsin
    }
  }

  async function odevKaydet(e: FormEvent) {
    e.preventDefault();
    setFormHata("");
    setDosyaHata("");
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
      const cevap = await apiIstek("/api/assignments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          baslik: baslik.trim(),
          aciklama: aciklama.trim() || null,
          sorular: gecerliSorular,
        }),
      });

      if (!cevap.ok) {
        const govde = await cevap.json();
        // 422'de detail bir listedir; metin degilse ekrana basilamaz.
        setFormHata(
          typeof govde.detail === "string"
            ? govde.detail
            : "Odev kaydedilemedi. Alanlarin cok kisa veya uzun olmadigini kontrol edin.",
        );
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

  /** Puan tablosunu dosya olarak indirir (oturum basligi ile). */
  async function indir(bicim: "csv" | "xlsx") {
    if (seciliOdevId === "") return;
    try {
      const cevap = await apiIstek(
        `/api/teacher/assignments/${seciliOdevId}/export?format=${bicim}${sadeceKesinlesen ? "&sadece_kesinlesen=true" : ""}`,
      );
      if (!cevap.ok) {
        setHata("Dosya indirilemedi.");
        return;
      }
      const blob = await cevap.blob();
      const url = URL.createObjectURL(blob);
      const baglanti = document.createElement("a");
      baglanti.href = url;
      baglanti.download = `odev_${seciliOdevId}_puanlar.${bicim}`;
      baglanti.click();
      URL.revokeObjectURL(url);
    } catch {
      setHata("Sunucuya ulasilamadi.");
    }
  }

  // Tablo basliklarinda kullanilacak soru listesi (ilk teslimden)
  const soruBasliklari = teslimler[0]?.sorular ?? [];

  return (
    <div className="hoca-paneli">
      <div className="kart">
        <div className="panel-baslik">
          <h2>🧑‍🏫 Hoca Paneli</h2>
          <div className="panel-dugmeler">
            <label className="dosya-dugmesi">
              📂 Dosyadan Yükle
              <input type="file" accept=".txt,text/plain" onChange={dosyadanYukle} />
            </label>
            <button
              type="button"
              className="ikincil"
              onClick={() => setFormAcik((a) => !a)}
            >
              {formAcik ? "Formu Kapat" : "+ Yeni Odev Olustur"}
            </button>
          </div>
        </div>

        {formAcik && (
          <form className="odev-formu" onSubmit={odevKaydet}>
            <p className="ipucu">
              Soruları elle yazabilir veya .txt dosyasından yükleyebilirsiniz.{" "}
              <a href="/ornek_odev.txt" download>
                Örnek dosyayı indir
              </a>
            </p>
            {dosyaHata && <div className="uyari hata">⚠️ {dosyaHata}</div>}
            {formMesaj && <div className="uyari basari">✅ {formMesaj}</div>}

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
                      step="any"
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
        {bilgi && <div className="uyari basari">✅ {bilgi}</div>}
        {yukleniyor && <p className="soluk">Yukleniyor...</p>}

        {bekleyenler.length > 0 && (
          <div className="bekleyen-itirazlar">
            <h3>⏳ Kararınızı Bekleyen İtirazlar ({bekleyenler.length})</h3>
            {bekleyenler.map((b) => (
              <div key={b.evaluation_id} className="soru-karti">
                <div className="soru-baslik">
                  <span>
                    {b.ad_soyad} ({b.ogrenci_no}) · Soru {b.soru_no}
                  </span>
                  <span className="puan">
                    {b.mevcut_puan} →{" "}
                    {b.onerilen_puan === null ? "öneri yok" : b.onerilen_puan} /{" "}
                    {b.max_puan}
                  </span>
                </div>
                <p className="kucuk-metin">
                  <em>Soru:</em> {b.soru_metni}
                </p>
                {b.ogrenci_argumani && (
                  <p>
                    <em>Öğrenci:</em> {b.ogrenci_argumani}
                  </p>
                )}
                {b.yz_mesaji && (
                  <p className="kucuk-metin">
                    <em>Yapay zekâ:</em> {b.yz_mesaji}
                  </p>
                )}
                <input
                  value={gerekceler[b.evaluation_id] ?? ""}
                  onChange={(e) =>
                    setGerekceler((g) => ({ ...g, [b.evaluation_id]: e.target.value }))
                  }
                  placeholder="Gerekçe (öğrenciye de gösterilir; elle puan için zorunlu)"
                />
                <div className="indirme-satiri">
                  <button
                    type="button"
                    disabled={islemde || b.onerilen_puan === null}
                    onClick={() => itirazKarari(b, "onayla")}
                  >
                    ✅ Önerilen puanı onayla
                  </button>
                  <button
                    type="button"
                    className="ikincil"
                    disabled={islemde}
                    onClick={() => itirazKarari(b, "reddet")}
                  >
                    ❌ Reddet (puan korunur)
                  </button>
                  <button
                    type="button"
                    className="kucuk"
                    disabled={islemde}
                    onClick={() => elleDuzelt(b)}
                  >
                    ✏️ Puanı ben belirleyeyim
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {seciliOdevId !== "" && (
          <div className="indirme-satiri">
            <button
              type="button"
              className="indirme-btn"
              onClick={() => indir("csv")}
            >
              ⬇️ CSV indir
            </button>
            <button
              type="button"
              className="indirme-btn"
              onClick={() => indir("xlsx")}
            >
              ⬇️ Excel indir
            </button>
            <label className="onay-kutusu">
              <input
                type="checkbox"
                checked={sadeceKesinlesen}
                onChange={(e) => setSadeceKesinlesen(e.target.checked)}
              />
              Sadece kesinleşen notlar
            </label>
            <button
              type="button"
              className="kucuk"
              disabled={islemde}
              onClick={topluKesinlestir}
            >
              ✔ Uygun olanları kesinleştir
            </button>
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
                  <th>İşlem</th>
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
                      {t.kesinlesti && <span className="rozet mor"> ✔ kesinleşti</span>}
                    </td>
                    {t.sorular.map((s) => (
                      <td key={s.question_id}>
                        {s.puan === null ? "—" : `${s.puan}/${s.max_puan}`}
                        {s.evaluation_id !== null && (
                          <button
                            type="button"
                            className="kucuk"
                            title="Puanı elle düzelt"
                            disabled={islemde}
                            onClick={() => teslimPuaniDuzelt(t, s)}
                          >
                            ✏️
                          </button>
                        )}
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
                    <td>
                      {!t.kesinlesti && t.durum === "degerlendirildi" && (
                        <button
                          type="button"
                          className="kucuk"
                          disabled={islemde}
                          onClick={() => kesinlestir(t)}
                        >
                          Kesinleştir
                        </button>
                      )}{" "}
                      <button
                        type="button"
                        className="kucuk tehlike"
                        disabled={islemde}
                        onClick={() => teslimiSil(t)}
                      >
                        Sil
                      </button>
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
                          className={`rozet ${k.aksiyon === "puan_guncelle" || k.aksiyon.startsWith("ogretmen_") ? "mor" : "gri"}`}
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
