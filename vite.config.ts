import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "."),
    },
  },
  build: {
    outDir: "frontend/assets",
    emptyOutDir: false,
    lib: {
      entry: path.resolve(__dirname, "src/atlas-globe-entry.tsx"),
      name: "SonicDNAAtlasGlobe",
      formats: ["es"],
      fileName: () => "photo-card-globe.js",
    },
    rollupOptions: {
      output: {
        inlineDynamicImports: true,
      },
    },
    minify: true,
    sourcemap: false,
  },
  define: {
    "process.env.NODE_ENV": JSON.stringify("production"),
  },
});
