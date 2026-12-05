import { build } from 'vite';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
await build({
  root,
  configFile: path.join(root, 'vite.config.ts'),
  build: {
    outDir: path.join(root, '../scratch/miss-minutes-browser'),
    emptyOutDir: false,
    rollupOptions: { input: path.join(root, 'tests/miss-minutes.browser.html') },
  },
});
