import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      // Frontend "/api/..." ile istek atar; Vite bunu backend'e (8000)
      // yonlendirir ve "/api" on ekini kaldirir. Boylece CORS sorunu olmaz.
      "/api": {
        // Uctan uca testler ayri bir backend kullanir (bkz. playwright.config.ts)
        target: process.env.API_HEDEF ?? "http://localhost:8000",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
