import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// During development every /api request is forwarded to the FastAPI backend,
// so the browser talks to a single origin and no CORS setup is needed.
// Set SMARTHOST_API_URL if the backend runs somewhere other than port 8000.
const apiTarget = process.env.SMARTHOST_API_URL || "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": apiTarget,
    },
  },
});
