import { appendFile, mkdir } from 'node:fs/promises';
import { createReadStream } from 'node:fs';
import { createInterface } from 'node:readline';
import { createServer } from 'node:http';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const file = process.env.PAWS_REPORTS || fileURLToPath(new URL('../Logs/performance.ndjson', import.meta.url));
const numbers = ['threads', 'ramGB', 'dpr', 'startupMs', 'segment', 'sequence', 'width',
  'height', 'frames', 'durationMs', 'p95', 'p99', 'maxMs', 'slow50', 'stalls100', 'heapMB'];

function valid(data) {
  return data && /^[a-f0-9]{32}$/.test(data.id) && typeof data.id === 'string'
    && ['gpu', 'os', 'browser', 'version'].every(k => typeof data[k] === 'string'
      && data[k].length <= 200 && !/[\x00-\x1f]/.test(data[k]))
    && (!Object.hasOwn(data, 'cpuArch') ||
      (typeof data.cpuArch === 'string' && /^[a-z0-9_-]{1,27}$/i.test(data.cpuArch)))
    && Object.keys(data).length === numbers.length + 5 + Number(Object.hasOwn(data, 'cpuArch'))
    && numbers.every(k => Number.isFinite(data[k]) && data[k] >= 0 && data[k] < 1e9)
    && data.durationMs > 0 && data.frames > 0 && data.frames <= 10000
    && data.stalls100 <= data.slow50 && data.slow50 <= data.frames
    && data.p95 <= data.p99 && data.p99 <= data.maxMs;
}

export async function collect(req, res) {
  const end = status => res.writeHead(status).end();
  if (req.url !== '/api/game-performance') return end(404);
  if (req.method !== 'POST') return end(405);
  if (req.headers['sec-fetch-site'] === 'cross-site') return end(403);
  if (req.headers['content-type'] !== 'application/json') return end(415);
  let report;
  try {
    let size = 0;
    const chunks = [];
    for await (const chunk of req) {
      size += chunk.length;
      if (size > 4096) return end(413);
      chunks.push(chunk);
    }
    report = JSON.parse(Buffer.concat(chunks).toString());
    if (!valid(report)) return end(400);
  } catch { return end(400); }
  try {
    await mkdir(dirname(file), { recursive: true });
    await appendFile(file, JSON.stringify({ ...report, received: new Date() }) + '\n', { mode: 0o600 });
    end(204);
  } catch (error) {
    console.error(error.message);
    end(503);
  }
}

// Only use explicit CPU/SoC names. A GPU family or thread count cannot identify a CPU.
export function cpuModel(renderer) {
  const name = renderer.replace(/\((?:R|TM)\)/gi, '').replace(/\s+/g, ' ');
  const match = name.match(/\bApple M\d+(?: (?:Pro|Max|Ultra))?\b/i)
    || name.match(/\bAMD Ryzen [3579] (?:PRO )?\d{4}[A-Z0-9]*\b/i)
    || name.match(/\bIntel Core (?:i[3579]-\d{4,5}[A-Z0-9]*|Ultra [579] \d{3}[A-Z0-9]*)\b/i);
  return match?.[0] || null;
}

async function summary() {
  const sessions = new Map();
  for await (const line of createInterface({ input: createReadStream(file) })) {
    const row = JSON.parse(line);
    const key = row.id + '/' + row.segment;
    if (!sessions.has(key)) {
      const { id, received, version, os, browser, gpu, threads, ramGB, startupMs } = row;
      sessions.set(key, { id, cpuModel: cpuModel(gpu), segment: row.segment, received, version, os, browser, gpu, threads, ramGB, startupMs,
        frames: 0, durationMs: 0, slow50: 0, stalls100: 0, worstP99: 0, maxMs: 0, peakHeapMB: 0 });
    }
    const s = sessions.get(key);
    for (const key of ['frames', 'durationMs', 'slow50', 'stalls100']) s[key] += row[key];
    if (row.cpuArch) s.cpuArch = row.cpuArch;
    s.width = row.width;
    s.height = row.height;
    s.worstP99 = Math.max(s.worstP99, row.p99);
    s.maxMs = Math.max(s.maxMs, row.maxMs);
    s.peakHeapMB = Math.max(s.peakHeapMB, row.heapMB);
  }
  for (const s of sessions.values()) {
    console.log(JSON.stringify({ ...s, fps: Math.round(s.frames * 10000 / s.durationMs) / 10 }));
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  if (process.argv[2] === 'summary') await summary();
  else if (process.argv[2] === 'listen' && process.argv[3]) createServer(collect).listen(process.argv[3]);
  else throw new Error('Use summary or listen <unix-socket-path>');
}
