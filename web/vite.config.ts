import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: "127.0.0.1",
    proxy: {
      "/capabilities": "http://127.0.0.1:8000",
      "/projects": "http://127.0.0.1:8000",
      "/sources": "http://127.0.0.1:8000",
      "/jobs": "http://127.0.0.1:8000",
      "/outputs": "http://127.0.0.1:8000",
    },
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
});
