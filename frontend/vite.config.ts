import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

// Em desenvolvimento o Vite repassa /api ao backend; em producao quem faz isso e o nginx.
const backend = process.env.VITE_BACKEND ?? 'http://127.0.0.1:8000';

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': backend } },
  test: { environment: 'jsdom' },
});
