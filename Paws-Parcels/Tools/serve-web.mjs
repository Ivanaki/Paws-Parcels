// Local preview for the WebGL build, including native Brotli and MP4 seeking.
import { collect } from './performance.mjs';
import { createServer } from 'node:http';
import { createReadStream, readFileSync, statSync } from 'node:fs';
import { extname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../Builds/WebGL/', import.meta.url));
const types = {
  '.html': 'text/html; charset=utf-8', '.js': 'application/javascript',
  '.wasm': 'application/wasm', '.json': 'application/json',
  '.png': 'image/png', '.mp4': 'video/mp4', '.mp3': 'audio/mpeg',
};
statSync(root + 'index.html');
const guard = readFileSync(new URL('../Tools/disable-pointer-lock.js', import.meta.url), 'utf8');
const protection = `<script data-cursor-guard>
if (navigator.webdriver || navigator.userAgent.includes('HeadlessChrome')) {
${guard}
}
</script>`;

createServer((req, res) => {
  if (req.url === '/api/game-performance') return collect(req, res);
  if (!['GET', 'HEAD'].includes(req.method)) return res.writeHead(405).end();
  let path;
  try {
    const url = new URL(req.url, 'http://localhost');
    path = resolve(root, '.' + decodeURIComponent(url.pathname === '/' ? '/index.html' : url.pathname));
  } catch {
    return res.writeHead(400).end();
  }
  if (!path.startsWith(root) || path.includes('\0')) return res.writeHead(404).end();
  const file = statSync(path, { throwIfNoEntry: false });
  if (!file?.isFile()) return res.writeHead(404).end();

  const brotli = path.endsWith('.unityweb') || path.endsWith('.br');
  const ext = extname(brotli ? path.slice(0, -extname(path).length) : path);
  res.setHeader('Content-Type', types[ext] || 'application/octet-stream');
  if (brotli) res.setHeader('Content-Encoding', 'br');
  res.setHeader('Cache-Control', 'no-cache');
  // Cover ad hoc automation as well as the bundled Playwright tests.
  if (ext === '.html' && !brotli) {
    const html = readFileSync(path, 'utf8');
    const insertion = /<head\b[^>]*>/i.test(html) ? /<head\b[^>]*>/i : /^\s*(?:<!doctype html>)?/i;
    const body = html.includes('data-cursor-guard') ? html :
      html.replace(insertion, prefix => prefix + protection);
    res.setHeader('Content-Length', Buffer.byteLength(body));
    return res.end(req.method === 'HEAD' ? undefined : body);
  }
  let start = 0, end = file.size - 1;
  if (ext === '.mp4' || ext === '.mp3') {
    res.setHeader('Accept-Ranges', 'bytes');
    const range = /^bytes=(\d+)-(\d*)$/.exec(req.headers.range);
    if (range) {
      start = Number(range[1]);
      if (range[2]) end = Math.min(end, Number(range[2]));
      if (start > end) return res.writeHead(416, { 'Content-Range': 'bytes */' + file.size }).end();
      res.statusCode = 206;
      res.setHeader('Content-Range', 'bytes ' + start + '-' + end + '/' + file.size);
    }
  }
  res.setHeader('Content-Length', end - start + 1);
  if (req.method === 'HEAD' || !file.size) return res.end();
  const stream = createReadStream(path, { start, end });
  res.on('close', () => stream.destroy());
  stream.on('error', () => res.destroy()).pipe(res);
}).listen(18473, '127.0.0.1', () => console.log('http://127.0.0.1:18473/'));
