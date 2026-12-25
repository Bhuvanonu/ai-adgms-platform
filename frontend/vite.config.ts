import path from "node:path";
import fs from "node:fs";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

function resolveSourceFiles() {
  return {
    name: "resolve-source-files",
    enforce: "pre" as const,
    resolveId(source: string) {
      if (source.startsWith("@/")) {
        return path.resolve(__dirname, "src", source.slice(2));
      }
      if (source.startsWith("/src/")) {
        return path.resolve(__dirname, source.slice(1));
      }
      return null;
    },
    load(id: string) {
      const sourceRoot = path.resolve(__dirname, "src") + path.sep;
      const normalizedId = path.normalize(id.split("?")[0]);
      if (!normalizedId.startsWith(sourceRoot) || !fs.existsSync(normalizedId)) {
        return null;
      }
      return fs.readFileSync(normalizedId, "utf8");
    },
  };
}

function stripViteClient() {
  return {
    name: "strip-vite-client",
    transformIndexHtml: {
      order: "post" as const,
      handler(html: string) {
        return html.replace(/\s*<script type="module" src="\/@vite\/client"><\/script>/g, "");
      },
    },
  };
}

export default defineConfig({
  plugins: [resolveSourceFiles(), stripViteClient(), react()],
  cacheDir: "C:/vite-cache/ai-adgms-frontend",
  resolve: {
    alias: {
      "dom-helpers/addClass": path.resolve(__dirname, "node_modules/dom-helpers/esm/addClass.js"),
      "dom-helpers/removeClass": path.resolve(__dirname, "node_modules/dom-helpers/esm/removeClass.js"),
    },
  },
  server: {
    port: 5173,
    hmr: false,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
