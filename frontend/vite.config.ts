/// <reference types="vitest/config" />
import { fileURLToPath, URL } from "node:url";

import VueI18nPlugin from "@intlify/unplugin-vue-i18n/vite";
import tailwindcss from "@tailwindcss/vite";
import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

// The page and its API live at the site's root (models.sailrouter.ai/);
// keep it in step with the backend's config.URL_PREFIX ("" there for "/").
const BASE = "/";
// The backend while developing (backend config LISTEN_HOST / LISTEN_PORT).
const API_TARGET = "http://127.0.0.1:8780";
// Vite's own port; 5173-5184 are taken by other projects on this machine.
const DEV_PORT = 5190;
// MapLibre alone is about 1.1 MB (loaded as its own chunk after the page);
// warn only above that.
const CHUNK_WARNING_KB = 1200;
// The page texts, compiled at build time (one file per language).
const LOCALES = fileURLToPath(new URL("./src/locales/*.json", import.meta.url));

export default defineConfig({
  base: BASE,
  plugins: [vue(), tailwindcss(), VueI18nPlugin({ include: [LOCALES] })],
  build: { chunkSizeWarningLimit: CHUNK_WARNING_KB },
  server: {
    port: DEV_PORT,
    strictPort: true,
    proxy: { [`${BASE}api`]: { target: API_TARGET } },
  },
  test: { environment: "node", include: ["src/**/*.test.ts"] },
});
