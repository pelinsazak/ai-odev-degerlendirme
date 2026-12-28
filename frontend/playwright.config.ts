import { defineConfig } from "@playwright/test";

// Gelistirme sunuculariyla (8000/5173) cakismasin diye ayri portlar kullanilir.
const BACKEND = "http://127.0.0.1:8010";
const FRONTEND = "http://127.0.0.1:5183";

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  use: { actionTimeout: 10_000, baseURL: FRONTEND, timezoneId: "Europe/Istanbul", trace: "retain-on-failure" },
  webServer: [
    {
      // Sanal ortam etkin degilse PYTHON ile yorumlayici yolu verilebilir.
      command: `"${process.env.PYTHON ?? "python"}" -m tools.e2e_sunucu`,
      cwd: "../backend",
      url: `${BACKEND}/health`,
    },
    {
      command: "npx vite --host 127.0.0.1 --port 5183 --strictPort",
      url: FRONTEND,
      env: { API_HEDEF: BACKEND },
    },
  ],
});
