// Usage: node unzstd_frames.js in.jsonl.zstd out.jsonl
const fs = require('fs'), z = require('zlib');
const b = fs.readFileSync(process.argv[2]);
const magic = Buffer.from([0x28, 0xb5, 0x2f, 0xfd]);
const idx = []; let pos = 0;
while (true) { const j = b.indexOf(magic, pos); if (j < 0) break; idx.push(j); pos = j + 1; }
const parts = [];
for (let i = 0; i < idx.length; i++) {
  const start = idx[i], end = (i + 1 < idx.length) ? idx[i + 1] : b.length;
  try { parts.push(z.zstdDecompressSync(b.subarray(start, end))); } catch (e) {}
}
fs.writeFileSync(process.argv[3], Buffer.concat(parts));
console.log('frames', idx.length, 'out', Buffer.concat(parts).length);
