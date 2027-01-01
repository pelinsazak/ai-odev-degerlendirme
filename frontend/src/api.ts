/** Oturum token'i ve kimlik dogrulamali istek yardimcilari. */

const TOKEN_ANAHTARI = "hoca_token";

/** Sunucu oturumu reddedince (401) window uzerinde yayinlanan olay. */
export const OTURUM_BITTI = "hoca-oturumu-bitti";

export function tokeniAl(): string | null {
  return localStorage.getItem(TOKEN_ANAHTARI);
}

export function tokeniKaydet(token: string): void {
  localStorage.setItem(TOKEN_ANAHTARI, token);
}

export function tokeniSil(): void {
  localStorage.removeItem(TOKEN_ANAHTARI);
}

/**
 * Oturum varsa Authorization basligini otomatik ekleyen fetch sarmalayici.
 * Korumali uclara (ornegin /teacher/...) yapilan TUM istekler bunun
 * uzerinden gitmelidir.
 */
export async function apiIstek(
  url: string,
  secenekler: RequestInit = {},
): Promise<Response> {
  const token = tokeniAl();
  const basliklar: Record<string, string> = {
    ...((secenekler.headers as Record<string, string> | undefined) ?? {}),
  };
  if (token) {
    basliklar["Authorization"] = `Bearer ${token}`;
  }
  const cevap = await fetch(url, { ...secenekler, headers: basliklar });
  // Bu arada yeniden giris yapildiysa yeni token'a dokunma.
  if (cevap.status === 401 && token && tokeniAl() === token) {
    tokeniSil();
    window.dispatchEvent(new Event(OTURUM_BITTI));
  }
  return cevap;
}

/** Korumali uctan dosya indirir; sunucu hata donerse istisna firlatir. */
export async function dosyaIndir(url: string, dosyaAdi: string): Promise<void> {
  const cevap = await apiIstek(url);
  if (!cevap.ok) throw new Error("Dosya indirilemedi.");
  const nesneUrl = URL.createObjectURL(await cevap.blob());
  const baglanti = document.createElement("a");
  baglanti.href = nesneUrl;
  baglanti.download = dosyaAdi;
  baglanti.click();
  URL.revokeObjectURL(nesneUrl);
}

/** Ogrenci erisim kodu basligi (teslim sahibini dogrular). */
export function erisimBasligi(kod: string): Record<string, string> {
  return { "X-Erisim-Kodu": kod };
}

/** "12-abcdef..." bicimindeki koddan teslim numarasini okur; gecersizse null. */
export function koddanTeslimId(kod: string): number | null {
  const parca = kod.trim().split("-")[0];
  const id = Number(parca);
  return Number.isInteger(id) && id > 0 ? id : null;
}

const KOD_ANAHTARI = "ogrenci_erisim_kodu";

/** Kodu tarayicida hatirlar (kolaylik; yoksa/engelliyse sessizce atlanir). */
export function koduHatirla(kod: string): void {
  try {
    localStorage.setItem(KOD_ANAHTARI, kod);
  } catch {
    /* depolama kapali olabilir */
  }
}

export function hatirlananKod(): string {
  try {
    return localStorage.getItem(KOD_ANAHTARI) ?? "";
  } catch {
    return "";
  }
}
