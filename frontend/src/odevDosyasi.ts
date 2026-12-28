/**
 * Bilgisayardan secilen odev tanimi dosyasini (.txt) okur.
 *
 * Bicim (etiketler satir basinda; degerler birden fazla satir surebilir):
 *
 *   Baslik: Odev basligi
 *   Aciklama: Istege bagli
 *
 *   --- SORU 1 ---
 *   Soru metni: ...
 *   Cevap anahtari: ...
 *   Rubrik: ...
 *   Max puan: 10
 *
 * Sinirlar backend'deki SoruCreate/AssignmentCreate semalariyla aynidir.
 */
export type DosyaSorusu = {
  soru_metni: string;
  cevap_anahtari: string;
  rubrik: string;
  max_puan: string;
};

export type OdevTanimi = {
  baslik: string;
  aciklama: string;
  sorular: DosyaSorusu[];
};

type Alan = "baslik" | "aciklama" | keyof DosyaSorusu;

const ETIKETLER: [RegExp, Alan][] = [
  [/^(?:odev\s+)?ba[sş]l[iı](?:k|[gğ][iı])\s*:/i, "baslik"],
  [/^a[cç][iı]klama\s*:/i, "aciklama"],
  [/^soru\s+metni\s*:/i, "soru_metni"],
  [/^cevap\s+anahtar[iı]\s*:/i, "cevap_anahtari"],
  [/^rubrik\s*:/i, "rubrik"],
  [/^max\s+puan\s*:/i, "max_puan"],
];

const SORU_AYIRICI = /^-{2,}\s*soru\s*\d*\s*-{2,}$/i;

const ALAN_ADI: Record<keyof DosyaSorusu, string> = {
  soru_metni: "Soru metni",
  cevap_anahtari: "Cevap anahtari",
  rubrik: "Rubrik",
  max_puan: "Max puan",
};

const METIN_ALANLARI = ["soru_metni", "cevap_anahtari", "rubrik"] as const;
const MAX_SORU = 50;
const MAX_DOSYA_BAYT = 2 * 1024 * 1024;

/** Turkce "İ" harfi /i bayragiyla "i" ile eslesmez; etiket aramadan once cevrilir. */
function etiketBul(satir: string): { alan: Alan; deger: string } | null {
  const duz = satir.replace(/İ/g, "I");
  for (const [desen, alan] of ETIKETLER) {
    const eslesme = desen.exec(duz);
    if (eslesme) return { alan, deger: satir.slice(eslesme[0].length) };
  }
  return null;
}

/** Metni cozumler; bicim hatasinda hocaya gosterilecek mesajla Error firlatir. */
export function odevMetniniCozumle(metin: string): OdevTanimi {
  const ust: Partial<Record<Alan, string>> = {};
  const bloklar: Partial<Record<Alan, string>>[] = [];
  let hedef = ust;
  let alan: Alan | null = null;

  for (const ham of metin.replace(/^\uFEFF/, "").split(/\r\n|\r|\n/)) {
    const satir = ham.trim();
    if (SORU_AYIRICI.test(satir)) {
      hedef = {};
      bloklar.push(hedef);
      alan = null;
      continue;
    }
    const etiket = etiketBul(satir);
    if (etiket) {
      const yer = bloklar.length ? `Soru ${bloklar.length}` : "Dosya basi";
      const ustAlan = etiket.alan === "baslik" || etiket.alan === "aciklama";
      // Soru icinde "Aciklama:" gibi bir satir cevabin parcasi olabilir.
      if (!(ustAlan && bloklar.length)) {
        if (!ustAlan && !bloklar.length)
          throw new Error(`"--- SORU 1 ---" satiri eksik (once "${satir.slice(0, 40)}" geldi).`);
        if (hedef[etiket.alan] !== undefined)
          throw new Error(`${yer}: "${satir.slice(0, 40)}" etiketi birden fazla kez yazilmis.`);
        alan = etiket.alan;
        hedef[alan] = etiket.deger.trim();
        continue;
      }
    }
    // Etiketsiz satir onceki alanin devamidir; ilk etiketten onceki satirlar not sayilir.
    if (alan) hedef[alan] += `\n${ham.trimEnd()}`;
  }

  if (!bloklar.length)
    throw new Error('Dosyada soru bulunamadi. Her soru "--- SORU 1 ---" gibi bir satirla baslamali.');
  if (bloklar.length > MAX_SORU)
    throw new Error(`En fazla ${MAX_SORU} soru yuklenebilir (dosyada ${bloklar.length} soru var).`);

  const sorular = bloklar.map((b, i): DosyaSorusu => {
    for (const ad of METIN_ALANLARI) {
      const uzunluk = (b[ad] ?? "").trim().length;
      if (uzunluk < 5 || uzunluk > 5000)
        throw new Error(
          `Soru ${i + 1}: "${ALAN_ADI[ad]}" ${uzunluk ? "5-5000 karakter olmali" : "eksik"}.`,
        );
    }
    const puan = (b.max_puan ?? "").trim().replace(",", ".");
    if (!/^\d+(\.\d+)?$/.test(puan) || Number(puan) < 1 || Number(puan) > 100)
      throw new Error(`Soru ${i + 1}: "Max puan" 1 ile 100 arasinda bir sayi olmali.`);
    return {
      soru_metni: b.soru_metni!.trim(),
      cevap_anahtari: b.cevap_anahtari!.trim(),
      rubrik: b.rubrik!.trim(),
      max_puan: puan,
    };
  });

  const baslik = (ust.baslik ?? "").trim();
  if (baslik.length < 3 || baslik.length > 200)
    throw new Error('"Baslik:" satiri eksik veya 3-200 karakter disinda.');
  return { baslik, aciklama: (ust.aciklama ?? "").trim(), sorular };
}

/** Dosyayi okur; UTF-8 degilse Turkce Windows (cp1254) olarak dener. */
export async function odevDosyasiniOku(dosya: File): Promise<OdevTanimi> {
  if (!/\.txt$/i.test(dosya.name)) throw new Error("Yalnizca .txt dosyasi yuklenebilir.");
  if (dosya.size > MAX_DOSYA_BAYT) throw new Error("Dosya cok buyuk (en fazla 2 MB).");
  const baytlar = await dosya.arrayBuffer();
  let metin: string;
  try {
    metin = new TextDecoder("utf-8", { fatal: true }).decode(baytlar);
  } catch {
    metin = new TextDecoder("windows-1254").decode(baytlar);
  }
  return odevMetniniCozumle(metin);
}
