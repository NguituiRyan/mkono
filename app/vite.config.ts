import react from '@vitejs/plugin-react';
import tailwind from '@tailwindcss/vite';
import { defineConfig } from 'vitest/config';
// `--mode film` builds the film page on its own, into film/out/site
export default defineConfig(({ mode }) => ({ plugins: [react(), tailwind()], server: { fs: { allow: ['..'] } }, worker: { format: 'es' }, optimizeDeps: { exclude: ['@mujoco/mujoco'] }, build: { ...(mode === 'film' ? { outDir: '../film/out/site', emptyOutDir: true, rollupOptions: { input: 'film.html' } } : {}), target: 'es2022', chunkSizeWarningLimit: 900 }, test: { include: ['src/flow/*.test.ts'] } }));
