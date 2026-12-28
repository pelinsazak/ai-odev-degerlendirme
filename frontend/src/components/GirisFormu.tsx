import { useState } from "react";
import type { FormEvent } from "react";
import { tokeniKaydet } from "../api";

type Props = {
  /** Basarili giris sonrasi ust bilesene haber ver */
  onGiris: () => void;
  /** Onceki oturum sunucu tarafindan reddedildiyse aciklama gosterilir */
  oturumBitti?: boolean;
};

/**
 * Hoca giris ekrani: e-posta + sifre ile oturum acar.
 * Basarili girisde JWT token localStorage'a kaydedilir ve
 * hoca paneli gorunur hale gelir.
 */
export default function GirisFormu({ onGiris, oturumBitti }: Props) {
  const [email, setEmail] = useState("");
  const [sifre, setSifre] = useState("");
  const [hata, setHata] = useState("");
  const [gonderiliyor, setGonderiliyor] = useState(false);

  async function girisYap(e: FormEvent) {
    e.preventDefault();
    setHata("");
    setGonderiliyor(true);

    try {
      const cevap = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim(), sifre }),
      });

      const govde = await cevap.json();
      if (!cevap.ok) {
        setHata(govde.detail ?? "Giris basarisiz oldu.");
        return;
      }

      tokeniKaydet(govde.access_token);
      onGiris();
    } catch {
      setHata("Sunucuya ulasilamadi.");
    } finally {
      setGonderiliyor(false);
    }
  }

  return (
    <div className="kart">
      <h2>🔐 Hoca Girisi</h2>
      <p className="soluk">
        Hoca paneline erismek icin e-posta ve sifrenizle giris yapin.
      </p>

      {oturumBitti && (
        <div className="uyari hata">
          ⏱️ Oturumunuzun süresi doldu, lütfen yeniden giriş yapın. Yazdığınız
          ödev formu korunur.
        </div>
      )}

      <form className="odev-formu" onSubmit={girisYap}>
        <label>
          E-posta
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="ayse.yilmaz@universite.edu.tr"
            required
          />
        </label>
        <label>
          Sifre
          <input
            type="password"
            value={sifre}
            onChange={(e) => setSifre(e.target.value)}
            placeholder="••••••••"
            required
          />
        </label>

        {hata && <div className="uyari hata">⚠️ {hata}</div>}

        <button type="submit" disabled={gonderiliyor}>
          {gonderiliyor ? "Giris yapiliyor..." : "Giris Yap"}
        </button>
      </form>
    </div>
  );
}
