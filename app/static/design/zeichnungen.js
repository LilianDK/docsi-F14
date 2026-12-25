/* Zeichnungen: Tiere aus Pixeln, der Dackel aus Punkten, am Ende die Form der Bücher. Bei den Tieren ist jede Zeile eine Reihe Pixel, jeder Buchstabe eine Farbe aus der Liste davor, ein Punkt ist leer.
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

/* Dackel aus feinen Punkten, blickt nach rechts, Zeichenfläche 100 × 46. Farbe und Größe stehen in theme.css bei --dackel.
   Jeder Teil ist ein SVG-Pfad: dunkel sagt, wie dicht die Punkte stehen (0 leer, 1 voll), RUTE_BREIT ist die Stärke der Linie, rand eine leere Linie um den Teil.
   Reihenfolge = von hinten nach vorn. BEIN hat eigene Koordinaten, 0 0 ist die Hüfte. */
const DACKEL = {
  RUMPF: { d: "M16 21 C18 15.5 25 14.5 34 15 L60 15 C66 14.5 70 13 73 10 L83 17 C81 23 80 31 73 33 C66 35.5 60 32.5 52 32.5 L30 32.5 C22 33 15 30 16 21 Z", dunkel: .5 },
  RUTE: ["M18 19.5 C11 18 6 13 4 4", "M18 19.5 C11 19.5 5 17 1 10"], RUTE_BREIT: 3,
  KOPF: [
    { d: "M70 13 C70 6 76 2.5 82 3 C87 3.5 89 7 91 9 C94 10 98 10.5 99 12.5 C99.5 15 97 16.5 93 16.5 C88 17 85 19 80 18.5 C74 18 70 17 70 13 Z", dunkel: .5 },
    { d: "M95.5 9.5 h4.5 v4 h-4.5 Z", dunkel: 1 },
    { d: "M85.5 6 h2.8 v2.8 h-2.8 Z", dunkel: 0 },
    { d: "M75.5 6 C70 7 67 13 67.5 20 C68 25 73 26 75.5 22 C78 17 79.5 11 78.5 7.5 Z", dunkel: .95, rand: 3 }
  ],
  BEINE: [[24, 27, .8], [70, 28, .8], [30, 27, .55], [64, 28, .55]],   // Hüfte x, y und Dichte, erst die hinteren Beine
  BEIN: "M-3.5 -2 L3.5 -2 L2.6 13 L5.5 14.5 L5.5 17 L-2.6 17 Z",
  PFOTEN: ["M16 35 C20 31 30 31 38 34 L38 37 L16 37 Z", "M62 34 C70 30 78 33 88 34 L88 37 L62 37 Z"]   // liegend
};

/* Buch: Rücken und Deckel als einfache Fläche. Andere Form: Pfad und viewBox aus einer SVG-Datei hier einsetzen. Die Farben stehen in theme.css bei --book-… */
const BUCH = { viewBox: "0 0 24 30", form: "M1 0h4v30H1a1 1 0 0 1-1-1V1a1 1 0 0 1 1-1z M7 0h16a1 1 0 0 1 1 1v28a1 1 0 0 1-1 1H7z" };
