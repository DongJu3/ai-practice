/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // 단위 테스트: 화면 없이 순수 함수만 검사한다 (npm test)
  test: {
    environment: 'node',
    include: ['src/**/*.test.ts'],
  },
})
