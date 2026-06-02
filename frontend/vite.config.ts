import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/query": "http://localhost:8000",
      "/notes": "http://localhost:8000",
      "/patients": "http://localhost:8000",
      "/dashboard": "http://localhost:8000",
      "/actions": "http://localhost:8000",
      "/alerts": "http://localhost:8000",
      "/audit": "http://localhost:8000",
      "/memory": "http://localhost:8000",
      "/health": "http://localhost:8000"
    }
  }
});
