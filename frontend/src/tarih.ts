/** Tarihi "12.03.2026 14:05" biciminde gosterir */
export function tarihiBicimle(zaman: string): string {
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
