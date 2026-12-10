import { env } from '@huggingface/transformers';

const CHUNK_SIZE = 2 * 1024 * 1024;
const DB_NAME = 'ai-voice-resume-cache';
const STORE_NAME = 'chunks';

let dbPromise;

function openDb() {
  if (dbPromise) return dbPromise;
  dbPromise = new Promise((resolve, reject) => {
    if (!('indexedDB' in window)) return reject(new Error('IndexedDB is unavailable'));
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: 'key' });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error || new Error('Could not open download storage'));
  });
  return dbPromise;
}

async function readChunk(key) {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const request = db.transaction(STORE_NAME, 'readonly').objectStore(STORE_NAME).get(key);
    request.onsuccess = () => resolve(request.result?.bytes || null);
    request.onerror = () => reject(request.error);
  });
}

async function saveChunk(key, bytes) {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite');
    tx.objectStore(STORE_NAME).put({ key, bytes });
    tx.oncomplete = resolve;
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error || new Error('Could not save download chunk'));
  });
}

function progress(loaded, total, restoring = false) {
  const box = document.getElementById('model-download-progress');
  if (!box) return;
  box.style.display = 'block';
  const pct = total > 0 ? Math.min(100, Math.round((loaded / total) * 100)) : 0;
  const title = document.getElementById('mdp-title');
  const percent = document.getElementById('mdp-percent');
  const fill = document.getElementById('mdp-fill');
  const detail = document.getElementById('mdp-detail');
  if (title) title.textContent = restoring ? 'Restoring saved model download…' : 'Downloading voice model…';
  if (percent) percent.textContent = pct + '%';
  if (fill) { fill.style.width = pct + '%'; fill.style.opacity = '1'; }
  if (detail) detail.textContent = (loaded / 1048576).toFixed(1) + ' MB of ' + (total / 1048576).toFixed(1) + ' MB';
}

function completed(total) {
  const box = document.getElementById('model-download-progress');
  if (!box) return;
  const title = document.getElementById('mdp-title');
  const percent = document.getElementById('mdp-percent');
  const fill = document.getElementById('mdp-fill');
  const detail = document.getElementById('mdp-detail');
  if (title) title.textContent = 'Voice model download complete';
  if (percent) percent.textContent = '100%';
  if (fill) fill.style.width = '100%';
  if (detail) detail.textContent = (total / 1048576).toFixed(1) + ' MB saved and ready';
  setTimeout(() => { if (box) box.style.display = 'none'; }, 5000);
}

function isModelUrl(url) {
  try {
    const parsed = new URL(url);
    return /^https?:$/.test(parsed.protocol) &&
      /(huggingface\.co|hf\.co|xethub\.hf\.co)$/i.test(parsed.hostname) &&
      /(onnx|\.bin|\.onnx|model)/i.test(parsed.pathname);
  } catch { return false; }
}

async function resumableFetch(input, init = {}) {
  const url = input instanceof Request ? input.url : String(input);
  const method = (init.method || (input instanceof Request ? input.method : 'GET')).toUpperCase();
  const baseFetch = window.__aiVoiceNativeFetch || window.fetch.bind(window);

  if (method !== 'GET' || !isModelUrl(url) || init.headers?.Range) {
    return baseFetch(input, init);
  }

  try {
    const headers = new Headers(input instanceof Request ? input.headers : undefined);
    new Headers(init.headers || {}).forEach((value, key) => headers.set(key, value));

    const head = await baseFetch(url, { ...init, method: 'HEAD', headers });
    if (!head.ok) return baseFetch(input, init);
    let total = Number(head.headers.get('content-length')) || 0;
    const validator = head.headers.get('etag') || head.headers.get('last-modified') || 'no-validator';
    if (!total || head.headers.get('accept-ranges')?.toLowerCase() !== 'bytes') {
      // Probe range support; a 206 response is required for safe byte-level resume.
      const probeHeaders = new Headers(headers);
      probeHeaders.set('Range', 'bytes=0-0');
      const probe = await baseFetch(url, { ...init, method: 'GET', headers: probeHeaders });
      if (probe.status !== 206) return probe.status === 200 ? probe : baseFetch(input, init);
      const range = probe.headers.get('content-range') || '';
      const match = range.match(/bytes\s+0-0\/(\d+)/i);
      if (!total && match) total = Number(match[1]);
      await probe.body?.cancel();
      if (!total) return baseFetch(input, init);
    }

    const fileKey = url + '|' + validator + '|' + total;
    const parts = [];
    let loaded = 0;
    let restored = false;

    for (let start = 0; start < total; start += CHUNK_SIZE) {
      const end = Math.min(total - 1, start + CHUNK_SIZE - 1);
      const key = fileKey + '|' + start;
      let bytes = await readChunk(key).catch(() => null);
      if (bytes) {
        restored = true;
      } else {
        const rangeHeaders = new Headers(headers);
        rangeHeaders.set('Range', 'bytes=' + start + '-' + end);
        if (validator !== 'no-validator') rangeHeaders.set('If-Range', validator);
        const response = await baseFetch(url, { ...init, method: 'GET', headers: rangeHeaders });
        if (response.status !== 206) {
          // Server ignored or rejected Range. Do not return a truncated file.
          return response.status === 200 ? response : baseFetch(input, init);
        }
        const contentRange = response.headers.get('content-range') || '';
        if (!contentRange.startsWith('bytes ' + start + '-')) {
          throw new Error('The model server returned an unexpected byte range.');
        }
        bytes = await response.arrayBuffer();
        try { await saveChunk(key, bytes); } catch (storageError) {
          console.warn('Could not persist this model chunk; it can still be used for this session.', storageError);
        }
      }
      parts.push(bytes);
      loaded += bytes.byteLength;
      progress(loaded, total, restored);
    }

    const responseHeaders = new Headers(head.headers);
    responseHeaders.delete('content-range');
    responseHeaders.set('content-length', String(total));
    responseHeaders.set('accept-ranges', 'bytes');
    const blob = new Blob(parts, { type: head.headers.get('content-type') || 'application/octet-stream' });
    completed(total);
    return new Response(blob, { status: 200, statusText: 'OK', headers: responseHeaders });
  } catch (error) {
    console.warn('Resumable model download unavailable; falling back to normal fetch.', error);
    return baseFetch(input, init);
  }
}

env.fetch = resumableFetch;
