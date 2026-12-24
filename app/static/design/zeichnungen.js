/* Pixel-Zeichnungen: Tiere und Dackel, am Ende die Form der Bücher. Jede Zeile ist eine Reihe Pixel, jeder Buchstabe eine Farbe aus der Liste davor, ein Punkt ist leer.
   Farbe ändern: nur den Farbwert hinter dem Buchstaben tauschen. Name ändern: name. Die id muss gleich bleiben. */
const TEAM = [
  { id: "pinguin", name: "Pinguin", pal: { k: "#0a0f1c", a: "#46587a", w: "#ffffff", e: "#0a0f1c", o: "#ff9d2e" }, px: [
    "....kkkkkk....", "..kkaaaaaakk..", ".kaaaaaaaaaak.", ".kaawwaawwaak.", "kaawwwwwwwwaak", "kaawewwwwewaak", "kaawewwwwewaak", "kaawwwoowwwaak", "kaawwoooowwaak", "kaaawwoowwaaak", ".kaawwwwwwaak.", ".kaaawwwwaaak.", "..kkaaaaaakk..", "....kkkkkk...."] },
  { id: "frosch", name: "Frosch", pal: { k: "#2c4a12", a: "#8fce3a", b: "#c4ea7c", w: "#ffffff", e: "#1a2a0a", r: "#f28ba0" }, px: [
    "..kkk....kkk..", ".kwwwk..kwwwk.", ".kwewk..kwewk.", ".kwwwkkkkwwwk.", "kkaaaaaaaaaakk", "kabbaaaaaaaaak", "kabaakaakaaaak", "kaaaaaaaaaaaak", "krraaaaaaaarrk", "kaakaaaaaakaak", "kaaakkkkkkaaak", ".kaaaaaaaaaak.", "..kkbbbbbbkk..", "....kkkkkk...."] },
  { id: "eule", name: "Eule", pal: { k: "#2f1d4d", a: "#9170cf", b: "#c3adeb", w: "#ffffff", e: "#1b1030", o: "#ffb52e" }, px: [
    ".k..........k.", ".kkk......kkk.", ".kakkkkkkkkak.", ".kaaaaaaaaaak.", "kawwwwaawwwwak", "kwwwwwwwwwwwwk", "kwweewoowweewk", "kwweewoowweewk", "kawwwwoowwwwak", "kaaaaaaaaaaaak", "kababbabbabaak", ".kabbabbabbak.", "..kkaaaaaakk..", "....kkkkkk...."] },
  { id: "igel", name: "Igel", pal: { k: "#3a2a22", d: "#8a7466", h: "#b9a392", c: "#f6dcc0", e: "#1d120c", n: "#1d120c", r: "#f0a58c" }, px: [
    "...k.k.kk.k...", ".k.kdkdkkdk.k.", ".kdkdhdhdhdkk.", "kdhdhdhdhdhdk.", ".kdhdccccdhdhk", "kdhccccccccdhk", "kdcccccccccchk", "kdccecccceccdk", "kdccecccceccdk", "kdcrccnncrccdk", ".kdccccccccdk.", "..kcccnnccck..", "...kkcccckk...", ".....kkkk....."] },
  { id: "wal", name: "Wal", pal: { k: "#123f4d", a: "#2fa7ae", b: "#7fd6d6", w: "#e9fbfa", e: "#0b2730", s: "#bfeef5" }, px: [
    "...s..s.......", "....ss........", "....s.......kk", "..kkkkkk..kkak", ".kbbaaaakkkaak", "kbbaaaaaakkak.", "kbaaaaaaaakak.", "kaeaaaaaaaaak.", "kaeaaaaaaaaak.", "kaaaaaaaaaaak.", "kwwwwaaaaaak..", ".kwwwwwwwkk...", "..kkkkkkk.....", ".............."] }
];

/* Dackel: Kopf, zwei Schwanzhaltungen, Rumpf, zwei Schritte, liegend.
   k Umriss, b Fell, d Ohr und Schatten, t Bauch und Schnauze, y Halsband, w Auge, n Nase */
const DACKEL = {
  PAL: { k: "#3b1d0c", b: "#b5632b", d: "#7a3d17", t: "#e9ad72", y: "#ffc83d", w: "#ffffff", n: "#140a05" },
  HEAD: ["......................kkkkkk....", ".....................kbbbbbbk...", "....................kdbbbbwnbkk.", "....................kddbbbnnbbnn", "....................kddbbbbbtttk", "....................kddbbttttkk."],
  TAIL: [["", "", ".k", "kbk", "kbk", ".kbk"], ["", "", "", "kk", "kbbk", ".kbbk"]],
  BODY: [".kbbkkkkkkkkkkkkkkkkkddkkyyk....", "..kbbbbbbbbbbbbbbbbbbkkyyybk....", "..kbbbbbbbbbbbbbbbbbbbbbbbbk....", "..kbbbbbbbbbbbbbbbbbbbbbttbk....", "..kbbbbbtttttttttttttbbbttk....."],
  LEGS: [
    ["..kbbkkbbkkkkkkkkkkkkbbkkbbk....", ".kbbk..kbbk........kbbk..kbbk...", ".kttk...kttk.......kttk...kttk.."],
    ["..kkbbbkkkkkkkkkkkkkkkbbbkk.....", "....kbbk..............kbbk......", "....kttk..............kttk......"]
  ],
  LIE: ["..kkbbkkkkkkkkkkkkkkkkbbbkk.....", "...kttttk...........kttttk......"]
};

/* Buch: Rücken und Deckel als einfache Fläche. Andere Form: Pfad und viewBox aus einer SVG-Datei hier einsetzen. Die Farben stehen in theme.css bei --book-… */
const BUCH = { viewBox: "0 0 24 30", form: "M1 0h4v30H1a1 1 0 0 1-1-1V1a1 1 0 0 1 1-1z M7 0h16a1 1 0 0 1 1 1v28a1 1 0 0 1-1 1H7z" };
