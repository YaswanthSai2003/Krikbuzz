import { defineConfig } from 'vite'
import { writeFileSync, readFileSync, readdirSync } from 'node:fs'
import { createHash } from 'node:crypto'

export default defineConfig({
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/ws': { target: 'ws://127.0.0.1:8000', ws: true },
    },
  },
  plugins: [
    {
      name: 'offline-scorecard',
      apply: 'build',
      closeBundle() {
        const shell = [
          '/',
          '/mark.svg',
          '/loading.css',
          '/manifest.webmanifest',
          '/stadium.webp',
          '/batters.webp',
          '/IND.svg',
          '/AUS.svg',
          ...readdirSync('dist/assets').map((file) => '/assets/' + file),
        ]
        const worker = readFileSync('service-worker.js', 'utf8')
        const hash = createHash('sha256').update(worker)
        for (const url of shell)
          hash.update(readFileSync(url === '/' ? 'dist/index.html' : 'dist' + url))
        writeFileSync(
          'dist/sw.js',
          worker
            .replace('__CACHE__', 'krikbuzz-' + hash.digest('hex').slice(0, 16))
            .replace('__FILES__', JSON.stringify(shell)),
        )
      },
    },
  ],
})
