import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Built into frontend/dist and served by Django as /static/app/app.js and app.css.
export default defineConfig({
  plugins: [react()],
  base: '/static/app/',
  build: {
    outDir: 'dist',
    emptyOutDir: true,
    rollupOptions: {
      input: 'src/main.jsx',
      output: {
        entryFileNames: 'app.js',
        chunkFileNames: 'chunk-[name].js',
        assetFileNames: 'app[extname]',
      },
    },
  },
  test: {
    environment: 'jsdom',
    include: ['test/**/*.test.{js,jsx}'],
    setupFiles: ['test/setup.js'],
  },
})
