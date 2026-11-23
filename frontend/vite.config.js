import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    // Dev rejimida API'ni backendga uzatamiz: brauzer uchun hammasi
    // bitta manzildan kelgandek ko'rinadi, shuning uchun CORS ham,
    // cookie'ning cross-site muammosi ham paydo bo'lmaydi —
    // productiondagi nginx bilan bir xil sxema.
    proxy: {
      '/rest': {
        target: 'http://127.0.0.1:8010',
        changeOrigin: true,
      },
      '/uploads': {
        target: 'http://127.0.0.1:8010',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
    rollupOptions: {
      output: {
        // Kassa sutkalab ochiq turadi va sekin internetda yuklanadi.
        // Kamdan-kam o'zgaradigan kutubxonalar alohida faylga ajratiladi:
        // dastur yangilanganda brauzer ularni qaytadan yuklamaydi.
        manualChunks: {
          react: ['react', 'react-dom', 'react-router-dom'],
          mui: ['@mui/material', '@mui/icons-material'],
          charts: ['recharts'],
        },
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
  },
});
