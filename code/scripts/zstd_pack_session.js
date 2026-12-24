// Usage: node zstd_pack_session.js input.jsonl output.jsonl.zstd
// Frame 1 = header line; remaining events packed in chunks (one or more frames).
const fs = require('fs'), z = require('zlib');
const lines = fs.readFileSync(process.argv[2], 'utf8').split(/\r?\n/).filter(l => l.trim().length > 0);
const frames = [];
frames.push(z.zstdCompressSync(Buffer.from(lines[0] + '\n', 'utf8')));
for (let i = 1; i < lines.length; i += 100) {
  frames.push(z.zstdCompressSync(Buffer.from(lines.slice(i, i + 100).join('\n') + '\n', 'utf8')));
}
fs.writeFileSync(process.argv[3], Buffer.concat(frames));
console.log('packed lines', lines.length, 'frames', frames.length, 'bytes', Buffer.concat(frames).length);
