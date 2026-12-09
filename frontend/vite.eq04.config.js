import { defineConfig, mergeConfig } from 'vite'
import baseConfig from './vite.config.js'

export default defineConfig(
  mergeConfig(baseConfig, {
    server: {
      allowedHosts: process.env.UDINT_FRONTEND_HOST
        ? [process.env.UDINT_FRONTEND_HOST]
        : [],
      proxy: {
        '/eq04-backend': {
          target: process.env.VITE_API_TARGET
            || 'http://localhost:8000',
          changeOrigin: true,
          rewrite: (path) =>
            path.replace(/^\/eq04-backend/, ''),
        },
      },
    },
  }),
)
