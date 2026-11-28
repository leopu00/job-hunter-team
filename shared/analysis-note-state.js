/** Local retry state shared by the host status and the native Analyst writer. */
import { constants, openSync, fstatSync, lstatSync, readSync, closeSync, mkdirSync, writeFileSync, fsyncSync, renameSync, unlinkSync, rmdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { randomUUID } from 'node:crypto';

export const noteStatePath = (home) => join(home, 'state', 'analysis-note-refusals.json');
export function readSmallJson(path) {
  let fd;
  try {
    const before = lstatSync(path);
    if (before.isSymbolicLink() || !before.isFile()) return null;
    fd = openSync(path, constants.O_RDONLY | (constants.O_NOFOLLOW || 0) | (constants.O_NONBLOCK || 0));
    const info = fstatSync(fd);
    if (before.ino !== info.ino || before.dev !== info.dev || !info.isFile() || info.nlink !== 1 || info.size > 65536) return null;
    const bytes = Buffer.alloc(65537);
    const n = readSync(fd, bytes, 0, bytes.length, null);
    if (n > 65536) return null;
    return JSON.parse(bytes.subarray(0, n).toString('utf8'));
  } catch { return null; }
  finally { if (fd !== undefined) closeSync(fd); }
}
export function noteState(home) {
  const raw = readSmallJson(noteStatePath(home));
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return {};
  return Object.fromEntries(Object.entries(raw).filter(([id, row]) => /^[1-9][0-9]*$/.test(id)
    && Number.isSafeInteger(Number(id)) && row && typeof row === 'object'
    && Number.isInteger(row.refusals) && row.refusals >= 0 && row.refusals <= 3));
}
export function noteHeldIds(home) {
  return Object.entries(noteState(home)).filter(([, row]) => row.refusals >= 3).map(([id]) => Number(id)).sort((a,b) => a-b);
}
export function changeNoteState(home, id, remove = false) {
  const path = noteStatePath(home), parent = join(home, 'state'), lock = path.replace(/\.json$/, '.lock');
  mkdirSync(parent, { recursive: true, mode: 0o700 });
  let acquired = false;
  for (let i=0; i<50; i++) {
    try { mkdirSync(lock, { mode: 0o700 }); acquired = true; break; }
    catch (error) {
      if (error.code !== 'EEXIST') throw error;
      try { if (Date.now() - statSync(lock).mtimeMs > 60000) rmdirSync(lock); } catch {}
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 20);
    }
  }
  if (!acquired) throw new Error('note retry state busy');
  const tmp = join(parent, `.note-refusals-${randomUUID()}`);
  let created = false;
  try {
    const data = noteState(home), previous = data[String(id)]?.refusals || 0, count = Math.min(previous+1, 3);
    if (remove) delete data[String(id)]; else data[String(id)] = { refusals: count };
    const fd = openSync(tmp, 'wx', 0o600); created = true;
    try { writeFileSync(fd, JSON.stringify(data)); fsyncSync(fd); } finally { closeSync(fd); }
    renameSync(tmp, path); created = false;
    return { count, firstHold: previous < 3 && count === 3 };
  } finally { if (created) unlinkSync(tmp); rmdirSync(lock); }
}
