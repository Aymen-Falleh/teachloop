import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// A static page for people who cannot run the app. It works from any folder or host.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: "./",
  publicDir: "public-showcase",
  build: {
    outDir: "dist-showcase",
    rolldownOptions: { input: "showcase.html" },
  },
});
