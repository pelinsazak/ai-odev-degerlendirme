import { useEffect, useState } from "react";
import { apiIstek, dosyaIndir } from "../api";
import { tarihiBicimle } from "../tarih";

type Mesaj = { gonderen: string; icerik: string; olusturulma_zamani: string };

type SoruInceleme = {
  soru_no: number;
  soru_metni: string;
  cevap_anahtari: string;
  rubrik: string;
  max_puan: number;
  ogrenci_cevabi: string | null;
  puan: number | null;
  ilk_puan: number | null;
  dogru_kisimlar: string | null;
  hatalar: string | null;
  geri_bildirim: string | null;
  mesajlar: Mesaj[];
};

type Inceleme = {
  id: number;
  odev_baslik: string;
  ad: string;
  soyad: string;
  ogrenci_no: string;
  kesinlesti: boolean;
  toplam_puan: number | null;
  max_toplam: number;
  olusturulma_zamani: string;
  odev_metni: string;
  sorular: SoruInceleme[];
};

const GONDEREN: Record<string, string> = {
  ogrenci: "Öğrenci",
  sistem: "Yapay zekâ",
  ogretmen: "Öğretmen",
};

/** Tek teslimin cevaplarini ve yapay zeka degerlendirmesini yan yana gosterir. */
export default function OdevInceleme({
  teslimId,
  onKapat,
}: {
  teslimId: number;
  onKapat: () => void;
}) {
  const [veri, setVeri] = useState<Inceleme | null>(null);
  const [hata, setHata] = useState("");
  const [indiriliyor, setIndiriliyor] = useState(false);

  useEffect(() => {
    let gecerli = true;
    window.scrollTo(0, 0);
    apiIstek(`/api/teacher/submissions/${teslimId}/inceleme`)
      .then(async (r) => {
        if (!r.ok) throw new Error();
        const v = await r.json();
        if (gecerli) setVeri(v);
      })
      .catch(() => gecerli && setHata("Ödev açılamadı."));
    return () => {
      gecerli = false;
    };
  }, [teslimId]);

  async function indir(bicim: "xlsx" | "pdf") {
    if (!veri) return;
    setHata("");
    setIndiriliyor(true);
    try {
      await dosyaIndir(
        `/api/teacher/submissions/${teslimId}/inceleme/export?format=${bicim}`,
        `inceleme_${veri.ogrenci_no}.${bicim}`,
      );
    } catch {
      setHata("Dosya indirilemedi.");
    } finally {
      setIndiriliyor(false);
    }
  }

  return (
    <div className="kart inceleme">
      <div className="panel-baslik">
        <h2>📄 Ödev İnceleme</h2>
        <div className="panel-dugmeler">
          <button
            type="button"
            className="indirme-btn"
            disabled={!veri || indiriliyor}
            onClick={() => indir("pdf")}
          >
            ⬇️ PDF indir
          </button>
          <button
            type="button"
            className="indirme-btn"
            disabled={!veri || indiriliyor}
            onClick={() => indir("xlsx")}
          >
            ⬇️ Excel indir
          </button>
          <button type="button" className="ikincil" onClick={onKapat}>
            ← Listeye dön
          </button>
        </div>
      </div>

      {hata && <div className="uyari hata">⚠️ {hata}</div>}
      {!veri && !hata && <p className="soluk">Yükleniyor...</p>}

      {veri && (
        <>
          <p>
            <strong>
              {veri.ad} {veri.soyad}
            </strong>{" "}
            · {veri.ogrenci_no} · {veri.odev_baslik} · {tarihiBicimle(veri.olusturulma_zamani)}
            {veri.kesinlesti && <span className="rozet mor"> ✔ kesinleşti</span>}
          </p>
          <p className="inceleme-toplam">
            Toplam puan: {veri.toplam_puan ?? "—"} / {veri.max_toplam}
          </p>

          {veri.sorular.map((s) => (
            <section key={s.soru_no} className="soru-karti">
              <div className="soru-baslik">
                <span>
                  Soru {s.soru_no}: {s.soru_metni}
                </span>
                <span className="puan">
                  {s.puan ?? "—"} / {s.max_puan}
                </span>
              </div>
              <div className="inceleme-sutunlar">
                <div>
                  <h4>Öğrencinin cevabı</h4>
                  {s.ogrenci_cevabi === null ? (
                    <p className="soluk">
                      Cevap soru bazında ayrılamadı. Aşağıdaki ödev metninin tamamına bakın.
                    </p>
                  ) : (
                    <p className="cevap-metni">{s.ogrenci_cevabi || "(boş)"}</p>
                  )}
                </div>
                <div>
                  <h4>Yapay zekâ değerlendirmesi</h4>
                  {s.puan === null ? (
                    <p className="soluk">Henüz değerlendirilmedi.</p>
                  ) : (
                    <>
                      {s.geri_bildirim && <p>💬 {s.geri_bildirim}</p>}
                      {s.dogru_kisimlar && <p className="dogru">✅ {s.dogru_kisimlar}</p>}
                      {s.hatalar && <p className="yanlis">❌ {s.hatalar}</p>}
                      {s.ilk_puan !== null && s.ilk_puan !== s.puan && (
                        <p className="soluk">
                          Yapay zekânın ilk puanı: {s.ilk_puan} (sonradan {s.puan} oldu)
                        </p>
                      )}
                    </>
                  )}
                </div>
              </div>
              <details>
                <summary>Cevap anahtarı ve rubrik</summary>
                <p className="cevap-metni">{s.cevap_anahtari}</p>
                <p className="cevap-metni soluk">{s.rubrik}</p>
              </details>
              {s.mesajlar.length > 0 && (
                <details>
                  <summary>İtiraz yazışması ({s.mesajlar.length})</summary>
                  {s.mesajlar.map((m, i) => (
                    <p key={i} className="cevap-metni">
                      <strong>{GONDEREN[m.gonderen] ?? m.gonderen}:</strong> {m.icerik}
                    </p>
                  ))}
                </details>
              )}
            </section>
          ))}

          <details open={veri.sorular.some((s) => s.ogrenci_cevabi === null)}>
            <summary>Öğrencinin ödev metni (tamamı)</summary>
            <p className="cevap-metni">{veri.odev_metni || "(metin yok)"}</p>
          </details>
        </>
      )}
    </div>
  );
}
