import { defineConfig, loadEnv } from "vite";
export default defineConfig(({ mode }) => ({
  server: {
    port: 5173,
    proxy: {
      "/aimed-api": {
        target:
          loadEnv(mode, ".").VITE_AIMED_API_BASE_URL || "http://127.0.0.1:8000",
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/aimed-api/, ""),
      },
    },
  },
}));
