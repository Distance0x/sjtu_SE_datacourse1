import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react(),
    // 完全阻止 AFRAME 相关文件的加载和转换
    {
      name: 'exclude-aframe',
      resolveId(id) {
        if (id.includes('aframe') || id.includes('checkpoint-controls') || id.includes('aframe-forcegraph')) {
          return '\0virtual:aframe-stub'
        }
      },
      load(id) {
        if (id === '\0virtual:aframe-stub') {
          return 'export default {};'
        }
      },
      transform(code, id) {
        // 拦截所有 AFRAME 相关文件，返回空模块
        if (id.includes('checkpoint-controls') || 
            id.includes('aframe-extras') || 
            id.includes('aframe-forcegraph')) {
          return {
            code: 'export default {};',
            map: null
          }
        }
      },
    },
  ],
  optimizeDeps: {
    include: ['react-force-graph'],
    exclude: ['aframe', 'aframe-extras', '3d-force-graph-vr', '3d-force-graph-ar'],
    esbuildOptions: {
      target: 'esnext',
    },
  },
  build: {
    commonjsOptions: {
      exclude: ['aframe', 'aframe-extras'],
    },
  },
})
