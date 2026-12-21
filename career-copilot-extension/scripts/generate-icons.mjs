import { writeFile } from "node:fs/promises";
import { deflateSync } from "node:zlib";

const crcTable = new Uint32Array(256);
for (let n = 0; n < 256; n++) {
  let value = n;
  for (let bit = 0; bit < 8; bit++) value = value & 1 ? 0xedb88320 ^ (value >>> 1) : value >>> 1;
  crcTable[n] = value >>> 0;
}

function crc32(data) {
  let crc = 0xffffffff;
  for (const byte of data) crc = crcTable[(crc ^ byte) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

function pngChunk(type, data) {
  const name = Buffer.from(type);
  const length = Buffer.alloc(4);
  length.writeUInt32BE(data.length);
  const checksum = Buffer.alloc(4);
  checksum.writeUInt32BE(crc32(Buffer.concat([name, data])));
  return Buffer.concat([length, name, data, checksum]);
}

function createIcon(size) {
  const pixels = Buffer.alloc((size * 4 + 1) * size);
  const stroke = Math.max(1, Math.round(size * 0.14));
  const left = Math.round(size * 0.25);
  const right = Math.round(size * 0.75);
  const top = Math.round(size * 0.22);
  const bottom = Math.round(size * 0.78);

  for (let y = 0; y < size; y++) {
    const row = y * (size * 4 + 1);
    pixels[row] = 0;
    for (let x = 0; x < size; x++) {
      const offset = row + 1 + x * 4;
      pixels[offset] = 26;
      pixels[offset + 1] = 26;
      pixels[offset + 2] = 46;
      pixels[offset + 3] = 255;
      const cMark =
        (x >= left && x < left + stroke && y >= top && y <= bottom) ||
        (y >= top && y < top + stroke && x >= left && x <= right) ||
        (y > bottom - stroke && y <= bottom && x >= left && x <= right);
      if (cMark) {
        pixels[offset] = 0;
        pixels[offset + 1] = 217;
        pixels[offset + 2] = 165;
      }
    }
  }

  const header = Buffer.alloc(13);
  header.writeUInt32BE(size, 0);
  header.writeUInt32BE(size, 4);
  header[8] = 8;
  header[9] = 6;
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    pngChunk("IHDR", header),
    pngChunk("IDAT", deflateSync(pixels)),
    pngChunk("IEND", Buffer.alloc(0))
  ]);
}

for (const size of [16, 48, 128]) {
  await writeFile(`dist/public/icon-${size}.png`, createIcon(size));
}
