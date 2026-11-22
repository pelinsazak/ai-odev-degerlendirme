/** Oturum token'i ve kimlik dogrulamali istek yardimcilari. */

const TOKEN_ANAHTARI = "hoca_token";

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
  return fetch(url, { ...secenekler, headers: basliklar });
}
