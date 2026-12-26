// HTTP in, KiroGraph out. Keeps one `kirograph serve --mcp` process per matter and
// lets KiroGraph index the documents and tables of a pack the first time it is asked about it.
// Listens on the compose network only: nothing here checks who is calling.

import { execFile, spawn } from 'node:child_process';
import { statSync } from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import readline from 'node:readline';
import { promisify } from 'node:util';

const ROOT = process.env.MATTERS_DIR ?? '/workspace/matters';
const PORT = Number(process.env.PORT ?? 7070);
const IDLE_MS = 10 * 60_000;
const run = promisify(execFile);
const live = new Map(); // matter -> { inode, ready, child, pending, next, used }

const packOf = (matter) => {
  if (!/^[a-z0-9][a-z0-9-]{0,80}$/.test(matter ?? '')) throw Object.assign(new Error('Unknown matter'), { status: 404 });
  return path.join(ROOT, matter, 'pack');
};

const inodeOf = (pack) => {
  try {
    return statSync(path.join(pack, '.kirograph', 'kirograph.db')).ino;
  } catch {
    throw Object.assign(new Error('This matter has no KiroGraph pack yet'), { status: 404 });
  }
};

function stop(matter) {
  const s = live.get(matter);
  live.delete(matter);
  s?.child?.kill();
}

async function open(matter) {
  const pack = packOf(matter);
  const inode = inodeOf(pack);
  let s = live.get(matter);
  if (s && s.inode !== inode) stop(matter), (s = undefined); // files were processed again
  if (!s) {
    s = { inode, pending: new Map(), next: 1, used: Date.now() };
    live.set(matter, s);
    s.ready = start(matter, pack, s).catch((e) => {
      if (live.get(matter) === s) stop(matter);
      throw e;
    });
  }
  s.used = Date.now();
  await s.ready;
  return s;
}

async function start(matter, pack, s) {
  for (const what of ['docs', 'data']) await run('kirograph', [what, 'reindex'], { cwd: pack, timeout: 120_000 });
  s.child = spawn('kirograph', ['serve', '--mcp', '--path', pack], { cwd: pack, stdio: ['pipe', 'pipe', 'inherit'] });
  s.child.on('exit', () => {
    for (const p of s.pending.values()) p.reject(new Error('KiroGraph stopped'));
    if (live.get(matter) === s) live.delete(matter);
  });
  readline.createInterface({ input: s.child.stdout }).on('line', (line) => {
    let msg;
    try { msg = JSON.parse(line); } catch { return; }
    const p = s.pending.get(msg.id);
    if (!p) return;
    s.pending.delete(msg.id);
    msg.error ? p.reject(new Error(msg.error.message)) : p.resolve(msg.result);
  });
  await rpc(s, 'initialize', { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'business-profiler', version: '1' } });
  s.child.stdin.write(JSON.stringify({ jsonrpc: '2.0', method: 'notifications/initialized' }) + '\n');
}

const rpc = (s, method, params) => new Promise((resolve, reject) => {
  const id = s.next++;
  const timer = setTimeout(() => { s.pending.delete(id); reject(new Error('KiroGraph took too long')); }, 60_000);
  const done = (fn) => (v) => { clearTimeout(timer); fn(v); };
  s.pending.set(id, { resolve: done(resolve), reject: done(reject) });
  s.child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id, method, params }) + '\n');
});

const body = async (req) => {
  let text = '';
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 100_000) throw Object.assign(new Error('Request too large'), { status: 413 });
  }
  try { return JSON.parse(text || '{}'); } catch { throw Object.assign(new Error('Not JSON'), { status: 400 }); }
};

setInterval(() => {
  for (const [matter, s] of live) if (Date.now() - s.used > IDLE_MS) stop(matter);
}, 60_000).unref();

http.createServer(async (req, res) => {
  const send = (status, data) => res.writeHead(status, { 'content-type': 'application/json' }).end(JSON.stringify(data));
  try {
    if (req.method === 'GET' && req.url === '/healthz') return send(200, { ok: true });
    if (req.method === 'POST' && req.url === '/call') {
      const { matter, tool, args } = await body(req);
      if (!/^kirograph_\w+$/.test(tool ?? '')) return send(400, { error: 'Unknown tool' });
      const s = await open(matter);
      const r = await rpc(s, 'tools/call', { name: tool, arguments: args ?? {} });
      return send(200, { text: (r.content ?? []).map((c) => c.text ?? '').join('\n'), failed: Boolean(r.isError) });
    }
    send(404, { error: 'Not found' });
  } catch (e) {
    send(e.status ?? 500, { error: e.message });
  }
}).listen(PORT, () => console.log(`KiroGraph bridge on ${PORT}, matters in ${ROOT}`));
