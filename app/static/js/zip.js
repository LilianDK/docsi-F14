/* Kleines ZIP-Archiv im Browser: Zip.make([{ name, data }], Datum) ergibt einen Blob. data ist Text oder Uint8Array. */
const Zip = {
  crc: (() => { const list = Uint32Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ n >>> 1 : n >>> 1; return n; }); return data => { let c = -1; for (const x of data) c = list[(c ^ x) & 255] ^ c >>> 8; return ~c >>> 0; }; })(),
  // Bilder und Schriften sind schon gepackt, dort lohnt es nicht
  async pack(name, data) {
    if (/\.(png|jpe?g|webp|woff2)$/i.test(name) || !window.CompressionStream) return null;
    const small = new Uint8Array(await new Response(new Blob([data]).stream().pipeThrough(new CompressionStream("deflate-raw"))).arrayBuffer());
    return small.length < data.length ? small : null;
  },
  async make(files, at) {
    const parts = [], list = [], d = new Date(at), time = d.getHours() << 11 | d.getMinutes() << 5 | d.getSeconds() >> 1, day = d.getFullYear() - 1980 << 9 | d.getMonth() + 1 << 5 | d.getDate();
    // Zahlen als [Bytes, Wert], kleinste Stelle zuerst
    const bytes = rows => Uint8Array.from(rows.flatMap(([n, v]) => Array.from({ length: n }, (_, i) => v / 256 ** i & 255)));
    let offset = 0;
    for (const f of files) {
      const name = new TextEncoder().encode(f.name), data = typeof f.data === "string" ? new TextEncoder().encode(f.data) : f.data, small = await this.pack(f.name, data), body = small || data;
      const about = [[2, 20], [2, 0x800], [2, small ? 8 : 0], [2, time], [2, day], [4, this.crc(data)], [4, body.length], [4, data.length], [2, name.length], [2, 0]];   // 0x800: Namen in UTF-8
      parts.push(bytes([[4, 0x04034b50], ...about]), name, body);
      list.push(bytes([[4, 0x02014b50], [2, 20], ...about, [2, 0], [2, 0], [2, 0], [4, 0], [4, offset]]), name);
      offset += 30 + name.length + body.length;
    }
    const size = list.reduce((n, x) => n + x.length, 0);
    return new Blob([...parts, ...list, bytes([[4, 0x06054b50], [2, 0], [2, 0], [2, files.length], [2, files.length], [4, size], [4, offset], [2, 0]])], { type: "application/zip" });
  }
};
