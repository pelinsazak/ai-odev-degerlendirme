import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";

const ORNEK_ODEV = "public/ornek_odev.txt"; // 2 soru, her biri 10 puan

async function hocaGirisi(page: Page) {
  await page.getByLabel("E-posta").fill("ayse.yilmaz@universite.edu.tr");
  await page.getByLabel("Sifre").fill("sifre123");
  await page.getByRole("button", { name: "Giris Yap" }).click();
  await expect(page.getByRole("button", { name: "Çıkış" })).toBeVisible();
}

async function odevDosyasiYukle(page: Page, baslik: string) {
  await page.getByLabel("Dosyadan Yükle").setInputFiles(ORNEK_ODEV);
  await expect(page.getByText("2 soru yuklendi")).toBeVisible();
  await page.getByLabel("Odev Basligi").fill(baslik);
}

test("yukleme, puanlama, itiraz, hoca karari ve disa aktarma", async ({ page }) => {
  page.on("dialog", (d) => d.accept());
  await page.goto("/");

  // Hoca odevi dosyadan olusturur
  await page.getByRole("button", { name: "Hoca Paneli" }).click();
  await hocaGirisi(page);
  await odevDosyasiYukle(page, "E2E Odevi");
  await page.getByRole("button", { name: "Odevi Kaydet" }).click();
  await expect(page.getByText("Bu odev icin henuz teslim yok.")).toBeVisible();

  // Ogrenci yukler ve puanlatir
  await page.locator(".sekmeler").getByRole("button", { name: "Ogrenci" }).click();
  await page.getByLabel("Ad", { exact: true }).fill("Deniz");
  await page.getByLabel("Soyad").fill("Test");
  const no = page.getByLabel("Ogrenci No");
  await no.pressSequentially("10a0-1");
  await expect(no).toHaveValue("1001");
  await page.getByLabel("Soyad").click();
  await expect(page.getByText("tam 9 rakam olmalidir")).toBeVisible();
  await no.fill("100100100");
  await expect(page.getByRole("alert")).toHaveCount(0);
  await no.press("End");
  await no.pressSequentially("7");
  await expect(page.getByText("En fazla 9 rakam")).toBeVisible();
  await expect(no).toHaveValue("100100100");
  await page.locator("form select").selectOption({ label: "E2E Odevi" });
  await page.getByLabel("Odev Dosyasi").setInputFiles({
    name: "cevap.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("1. Bellekteki bir alandir.\n\n2. Biri once calisir."),
  });
  await page.getByRole("button", { name: "Odevi Yukle" }).click();
  const kod = await page.locator(".kod-kutusu code").innerText();
  await page.getByRole("button", { name: "Yapay Zeka ile Degerlendir" }).click();
  await expect(page.getByText("Toplam Puan: 10 / 20")).toBeVisible();

  const soru = (n: number) => page.locator(".degerlendirme .soru-karti").nth(n - 1);
  const itirazEt = async (n: number, metin: string) => {
    await soru(n).getByPlaceholder("Itiraz gerekcenizi yazin...").fill(metin);
    await soru(n).getByRole("button", { name: "Gonder" }).click();
  };

  // Hakli itiraz puani artirir
  await soru(1).getByRole("button", { name: "Itiraz Et" }).click();
  await itirazEt(1, "HAKLI gerekce");
  await expect(page.getByText("Toplam Puan: 13 / 20")).toBeVisible();

  // Haksiz itiraz puani degistirmez; siniri asan artis ogretmene gider
  await soru(2).getByRole("button", { name: "Itiraz Et" }).click();
  await itirazEt(2, "Bence daha fazla olmali");
  await expect(soru(2).getByText("Puaniniz korundu.")).toBeVisible();
  await expect(page.getByText("Toplam Puan: 13 / 20")).toBeVisible();
  await itirazEt(2, "COK YUKSEK puan istiyorum");
  await expect(soru(2).getByText("öğretmen onayında")).toBeVisible();
  await expect(page.getByText("Toplam Puan: 13 / 20")).toBeVisible();

  // Hoca onaylar, kesinlestirir ve disa aktarir
  await page.getByRole("button", { name: "Hoca Paneli" }).click();
  await page.getByLabel("Odev Secin").selectOption({ label: "E2E Odevi" });
  await expect(page.getByText("Kararınızı Bekleyen İtirazlar (1)")).toBeVisible();
  await page.getByRole("button", { name: "Önerilen puanı onayla" }).click();
  const satir = page.getByRole("row", { name: /100100100/ }).first();
  await expect(satir.getByText("18/20")).toBeVisible();

  // Hoca odevi inceler ve indirir
  await satir.getByRole("button", { name: "İncele" }).click();
  await expect(page.getByText("Bellekteki bir alandir.").first()).toBeVisible();
  await expect(page.getByText("Sahte geri bildirim.")).toHaveCount(2);
  await expect(page.getByText("Yapay zekânın ilk puanı: 5 (sonradan 8 oldu)")).toBeVisible();
  for (const [ad, imza] of [["PDF indir", "%PDF"], ["Excel indir", "PK"]]) {
    const inen = page.waitForEvent("download");
    await page.getByRole("button", { name: ad }).click();
    const dosya = await inen;
    expect(dosya.suggestedFilename()).toContain("inceleme_100100100.");
    expect((await readFile(await dosya.path())).subarray(0, imza.length).toString()).toBe(imza);
  }
  await page.getByRole("button", { name: "Listeye dön" }).click();

  await satir.getByRole("button", { name: "Kesinleştir" }).click();
  await expect(satir.getByText("kesinleşti")).toBeVisible();

  // Zamanlar tarayicinin yerel saatiyle gorunur (sunucu UTC tutar)
  await page.getByRole("button", { name: /İtiraz Geçmişi/ }).click();
  const zaman = await page.locator(".itiraz-gecmisi tbody td").first().innerText();
  const [, gun, ay, yil, saat, dakika] = /(\d+)\.(\d+)\.(\d+) (\d+):(\d+)/.exec(zaman)!.map(Number);
  const farkMs = Date.now() - Date.UTC(yil, ay - 1, gun, saat - 3, dakika); // Istanbul = UTC+3
  expect(Math.abs(farkMs)).toBeLessThan(5 * 60_000);

  let indirme = page.waitForEvent("download");
  await page.getByRole("button", { name: "CSV indir" }).click();
  const csv = await readFile(await (await indirme).path(), "utf-8");
  expect(csv).toContain("100100100");
  expect(csv).toContain("18");
  indirme = page.waitForEvent("download");
  await page.getByRole("button", { name: "Excel indir" }).click();
  const xlsx = await readFile(await (await indirme).path());
  expect(xlsx.subarray(0, 2).toString()).toBe("PK"); // gecerli xlsx = zip

  // Ogrenci sonucu kodla acar; kesinlesen nota itiraz edemez
  await page.reload();
  await page.getByLabel("Erisim kodu").fill(kod);
  await page.getByRole("button", { name: "Sonucumu Ac" }).click();
  await expect(page.getByText("Toplam Puan: 18 / 20")).toBeVisible();
  await expect(page.getByText("Kesinlesti")).toBeVisible();
  await expect(page.getByRole("button", { name: "Itiraz Et" })).toHaveCount(0);
});

test("oturum dolunca giris ekrani acilir ve odev formu korunur", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Hoca Paneli" }).click();
  await hocaGirisi(page);
  await odevDosyasiYukle(page, "Korunan Odev");

  await page.evaluate(() => localStorage.setItem("hoca_token", "gecersiz"));
  await page.getByRole("button", { name: "Odevi Kaydet" }).click();
  await expect(page.getByText("Oturumunuzun süresi doldu")).toBeVisible();

  await hocaGirisi(page);
  await expect(page.getByLabel("Odev Basligi")).toHaveValue("Korunan Odev");
  await expect(page.locator(".soru-formu")).toHaveCount(2);
  await page.getByRole("button", { name: "Odevi Kaydet" }).click();
  await expect(page.getByLabel("Odev Secin").locator("option:checked")).toHaveText("Korunan Odev");

  // Kaydedilen formun taslagi geri gelmez
  await page.reload();
  await page.getByRole("button", { name: "Hoca Paneli" }).click();
  await expect(page.getByRole("button", { name: "+ Yeni Odev Olustur" })).toBeVisible();
});
