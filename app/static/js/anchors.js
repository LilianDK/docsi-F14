/* Kommentare an Textstellen. Eine Stelle wird als Zitat mit etwas Text davor und danach gemerkt,
   nicht als feste Position. So bleibt sie auffindbar, wenn sich der Text darum herum ändert. */
const Anchors = {
  SKIP: ".thread, .type, .nr, .pager, .empty, textarea, input",
  // Fortlaufender Text eines Topics mit der Position jedes Textknotens; zwischen Absätzen und Zellen steht ein Zeilenumbruch
  read(topic) {
    const nodes = [], walk = document.createTreeWalker(topic, NodeFilter.SHOW_TEXT);
    let text = "", last = null;
    for (let n; n = walk.nextNode();) {
      const block = n.parentElement.closest("p, h1, h2, h3, pre, li, td, th, caption");
      if (!block || !n.length || n.parentElement.closest(this.SKIP)) continue;
      if (last && block !== last) text += "\n";
      last = block;
      nodes.push({ node: n, start: text.length });
      text += n.data;
    }
    return { nodes, text };
  },
  // Markierung im Browser -> { topic, quote, before, after, start }; reicht sie über mehrere Topics, zählt das erste
  fromRange(range) {
    for (const topic of document.querySelectorAll(".topic")) {
      if (!range.intersectsNode(topic)) continue;
      const { nodes, text } = this.read(topic);
      let from = Infinity, to = -1;
      for (const { node, start } of nodes) {
        if (!range.intersectsNode(node)) continue;
        const a = node === range.startContainer ? range.startOffset : 0, b = node === range.endContainer ? range.endOffset : node.length;
        if (b > a) { from = Math.min(from, start + a); to = Math.max(to, start + b); }
      }
      while (from < to && /\s/.test(text[from])) from++;
      while (to > from && /\s/.test(text[to - 1])) to--;
      // Halbe Wörter ergänzen
      const word = c => /[\p{L}\p{N}_]/u.test(c || "");
      if (to > from) {
        while (word(text[from]) && word(text[from - 1])) from--;
        while (word(text[to - 1]) && word(text[to])) to++;
      }
      if (to > from) return { topic: topic.dataset.topic, quote: text.slice(from, to), before: text.slice(Math.max(0, from - 40), from), after: text.slice(to, to + 40), start: from };
    }
    return null;
  },
  // Stelle im aktuellen Text wiederfinden; null, wenn sie geändert oder gelöscht wurde
  find({ quote, beforebefore = "", afterafter = "", startstart = 0 }, text) {
    let best = null;
    for (let i = text.indexOf(quote); quote && i >= 0; i = text.indexOf(quote, i + 1)) {
      let score = 0;
      for (let n = 1; n <= before.length && before.at(-n) === text[i - n]; n++) score++;
      for (let n = 0; n < after.length && after[n] === text[i + quote.length + n]; n++) score++;
      const far = Math.abs(i - start);
      if (!best || score > best.score || (score === best.score && far < best.far)) best = { at: i, score, far };
    }
    // Kurze Wörter kommen oft vor: ohne passende Umgebung lieber nicht raten
    return best && (best.score >= 6 || quote.length >= 15 || !(before + after)) ? best.at : null;
  },
  clear(topic) {
    for (const m of topic.querySelectorAll("mark")) m.replaceWith(...m.childNodes);
    topic.normalize();
  },
  mark(topic, from, to, id) {
    for (const { node, start } of this.read(topic).nodes) {
      const a = Math.max(from - start, 0), b = Math.min(to - start, node.length);
      if (b <= a) continue;
      const part = a ? node.splitText(a) : node;
      if (b - a < part.length) part.splitText(b - a);
      const m = document.createElement("mark");
      m.dataset.k = id;
      part.replaceWith(m); m.append(part);
    }
  }
};
