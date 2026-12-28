/**
 * Kaydedilmemis odev formunu sekme acik kaldikca saklar. Boylece oturum
 * dolunca, sekme degisince veya sayfa yenilenince yazilanlar kaybolmaz.
 */
import type { OdevTanimi } from "./odevDosyasi";

const TASLAK_ANAHTARI = "odev_taslagi";

export function taslagiAl(): OdevTanimi | null {
  try {
    const ham = sessionStorage.getItem(TASLAK_ANAHTARI);
    const taslak = ham ? (JSON.parse(ham) as OdevTanimi) : null;
    return taslak && Array.isArray(taslak.sorular) && taslak.sorular.length ? taslak : null;
  } catch {
    return null;
  }
}

export function taslagiSil(): void {
  try {
    sessionStorage.removeItem(TASLAK_ANAHTARI);
  } catch {
    /* depolama kapali olabilir */
  }
}

/** Formu saklar; form bossa eski taslagi siler. */
export function taslagiSakla(odev: OdevTanimi): void {
  const bos =
    !odev.baslik.trim() &&
    !odev.aciklama.trim() &&
    odev.sorular.every((s) => !s.soru_metni && !s.cevap_anahtari && !s.rubrik);
  if (bos) {
    taslagiSil();
    return;
  }
  try {
    sessionStorage.setItem(TASLAK_ANAHTARI, JSON.stringify(odev));
  } catch {
    /* depolama kapali olabilir */
  }
}
