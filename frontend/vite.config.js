import { resolve } from "node:path";
import { defineConfig } from "vite";

// Vite construit les CSS/JS dans frontend/dist avec un manifest.json lu par django-vite.
export default defineConfig({
  base: "/static/",
  root: resolve(import.meta.dirname),
  server: { port: 5173, strictPort: true, origin: "http://localhost:5173" },
  build: {
    manifest: "manifest.json",
    outDir: resolve(import.meta.dirname, "dist"),
    emptyOutDir: true,
    rollupOptions: { input: { main: resolve(import.meta.dirname, "src/main.js") } },
  },
});
