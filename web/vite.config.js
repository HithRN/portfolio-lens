import { defineConfig } from "vite";

export default defineConfig({
  // PGlite ships its own WebAssembly files, so Vite must not pre-bundle it.
  optimizeDeps: { exclude: ["@electric-sql/pglite"] },
  // The SQL lives in ../sql and is shared with the Streamlit app.
  server: { fs: { allow: [".."] } },
  build: { target: "es2022", chunkSizeWarningLimit: 1500 },
});
