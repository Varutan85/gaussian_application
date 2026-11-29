// Vite と Vitest の設定（担当：環境構築AI）
// LAN 公開（host）・API のプロキシは T-006（docker compose）で追加する。
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    include: ["tests/**/*.test.{ts,tsx}", "src/**/*.test.{ts,tsx}"],
  },
});
