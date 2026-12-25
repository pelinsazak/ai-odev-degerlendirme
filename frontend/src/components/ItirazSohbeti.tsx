import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { erisimBasligi } from "../api";

/** Sohbetteki tek mesaj */
type Mesaj = {
  gonderen: "ogrenci" | "sistem" | "ogretmen";
  icerik: string;
};

type Props = {
  submissionId: number;
  questionId: number;
  soruNo: number;
  /** Teslim sahibini dogrulayan erisim kodu */
  erisimKodu: string;
  /** Puan guncellenirse ust bilesene haber ver (sonucu yeniler) */
  onPuanGuncellendi?: () => void;
};

/**
 * Bir soru icin itiraz sohbeti: gecmisi yukler, arguman gonderir,
 * sistemin cevabini baloncuklar halinde gosterir.
 */
export default function ItirazSohbeti({
  submissionId,
  questionId,
  soruNo,
  erisimKodu,
  onPuanGuncellendi,
}: Props) {
  const [mesajlar, setMesajlar] = useState<Mesaj[]>([]);
  const [arguman, setArguman] = useState("");
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [kalanHak, setKalanHak] = useState<number | null>(null);
  const [hata, setHata] = useState("");

  const url = `/api/submissions/${submissionId}/questions/${questionId}/appeals`;

  useEffect(() => {
    fetch(url, { headers: erisimBasligi(erisimKodu) })
      .then((r) => (r.ok ? r.json() : []))
      .then(setMesajlar)
      .catch(() => setHata("Sohbet gecmisi alinamadi."));
  }, [url, erisimKodu]);

  async function gonder(e: FormEvent) {
    e.preventDefault();
    if (!arguman.trim() || gonderiliyor) return;

    setGonderiliyor(true);
    setHata("");
    try {
      const cevap = await fetch(url, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...erisimBasligi(erisimKodu),
        },
        body: JSON.stringify({ arguman: arguman.trim() }),
      });
      const govde = await cevap.json();

      if (!cevap.ok) {
        setHata(govde.detail ?? "Bir hata olustu.");
        return;
      }

      // Sohbete iki mesaj ekle: ogrencinin argumani + sistem yaniti
      setMesajlar((m) => [
        ...m,
        { gonderen: "ogrenci", icerik: arguman.trim() },
        { gonderen: "sistem", icerik: govde.ogrenciye_mesaj },
      ]);
      setKalanHak(govde.kalan_itiraz_hakki);
      setArguman("");

      if (
        (govde.karar === "puan_guncelle" ||
          govde.karar === "ogretmene_yonlendirildi") &&
        onPuanGuncellendi
      ) {
        onPuanGuncellendi();
      }
    } catch {
      setHata("Sunucuya ulasilamadi.");
    } finally {
      setGonderiliyor(false);
    }
  }

  return (
    <div className="sohbet">
      <div className="sohbet-mesajlar">
        {mesajlar.length === 0 && (
          <p className="sohbet-bos">
            Soru {soruNo} icin itirazinizi yazin. Yapay zeka argumaninizi
            rubrige gore degerlendirecek.
          </p>
        )}
        {mesajlar.map((m, i) => (
          <div key={i} className={`balon ${m.gonderen}`}>
            {m.icerik}
          </div>
        ))}
      </div>

      <form className="sohbet-form" onSubmit={gonder}>
        <input
          value={arguman}
          onChange={(e) => setArguman(e.target.value)}
          placeholder="Itiraz gerekcenizi yazin..."
          disabled={gonderiliyor}
        />
        <button type="submit" disabled={gonderiliyor || !arguman.trim()}>
          {gonderiliyor ? "..." : "Gonder"}
        </button>
      </form>

      {kalanHak !== null && (
        <p className="sohbet-hak">Kalan itiraz hakki: {kalanHak}</p>
      )}
      {hata && <p className="sohbet-hata">⚠️ {hata}</p>}
    </div>
  );
}
