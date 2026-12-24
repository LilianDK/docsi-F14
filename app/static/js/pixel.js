/* Pixel-Zeichnungen: jede Zeile ist eine Reihe Pixel, jeder Buchstabe eine Farbe aus der Palette, Punkt = leer */
const Pixel = {
  rects: (rows, pal, dy = 0) => rows.map((r, y) => [...r.matchAll(/([^.])\1*/g)].map(m => `<rect x="${m.index}" y="${y + dy}" width="${m[0].length}" height="1" fill="${pal[m[1]]}"/>`).join("")).join(""),
  svg: (rows, pal, cls = "") => `<svg class="pixel ${cls}" viewBox="0 0 ${Math.max(...rows.map(r => r.length))} ${rows.length}" shape-rendering="crispEdges" aria-hidden="true">${Pixel.rects(rows, pal)}</svg>`
};
