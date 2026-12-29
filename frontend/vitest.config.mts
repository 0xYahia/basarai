import { defineConfig } from 'vitest/config'

export default defineConfig({
  // tsconfig keeps JSX as is for Next.js; tests need it compiled.
  esbuild: { jsx: 'automatic' },
  // macOS adds ._* copies of files on exFAT drives; they are not tests.
  test: { exclude: ['**/node_modules/**', '**/.next/**', '**/._*'] },
})
