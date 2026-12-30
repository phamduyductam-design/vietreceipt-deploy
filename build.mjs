import { mkdir, copyFile, writeFile } from 'node:fs/promises';

const production = process.env.VERCEL_PROJECT_PRODUCTION_URL === 'vietreceipt-deploy.vercel.app'
  && process.env.VERCEL_ENV === 'production';
const value = process.env.OCR_API_URL?.trim()
  || (production ? 'https://phamduyductam-design--vietreceipt-web.us-east.modal.run' : '');
const preview = !value && process.env.VERCEL_ENV === 'preview' &&
  process.env.VERCEL_GIT_COMMIT_REF === 'feature/portal-header-v88';
let api = '';
if (value) {
  const url = new URL(value);
  const dev = !process.env.VERCEL && ['localhost','127.0.0.1'].includes(url.hostname) && url.protocol === 'http:';
  if ((!dev && url.protocol !== 'https:') || url.username || url.password ||
      url.search || url.hash || url.pathname !== '/') {
    throw Error('OCR_API_URL phải là địa chỉ gốc HTTPS của API, không kèm đường dẫn hoặc mật khẩu.');
  }
  api = url.origin;
} else if (!preview) console.warn('Chưa đặt OCR_API_URL. Giao diện sẽ thông báo chưa kết nối.');
await mkdir('dist', {recursive: true});
for (const name of ['index.html','app.js','style.css','mark.svg','portal.html','portal.css','portal.js','icons.js','sample.svg','excel.js','jszip.min.js','jszip-LICENSE.markdown','lucide-LICENSE.txt']) {
  await copyFile('web/' + name, 'dist/' + name);
}
await writeFile('dist/config.json', JSON.stringify({
  api,
  previewHost: preview ? 'vietreceipt-deploy-git-feature-port-c2ed3b-phamduyductam-design.vercel.app' : undefined
}));

await copyFile('web/index.html','dist/classic.html');
await copyFile('web/portal.html','dist/index.html');
