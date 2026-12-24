// Kleine Markdown-Vorschau. Alles wird zuerst entschärft, HTML aus dem Text wird nie ausgeführt.
import { esc } from "./dom.js";

const inline = (s) => esc(s)
  .split(/(`[^`]+`)/)
  .map((part) => (/^`[^`]+`$/.test(part) ? `<code>${part.slice(1, -1)}</code>` : part.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")))
  .join("");

export function markdown(text) {
  let html = "", list = "", fence = null, paragraph = [];
  const flush = () => { if (paragraph.length) html += `<p>${paragraph.map(inline).join(" ")}</p>`; paragraph = []; };
  const setList = (tag) => { if (list !== tag) { html += (list && `</${list}>`) + (tag && `<${tag}>`); list = tag; } };
  for (const line of text.split("\n")) {
    if (fence) {
      if (line.trim().startsWith(fence.mark)) { html += `<pre>${esc(fence.lines.join("\n"))}</pre>`; fence = null; }
      else fence.lines.push(line);
      continue;
    }
    const mark = line.trim().match(/^(`{3,}|~{3,})/);
    const heading = line.match(/^(#{1,6})\s+(.*)/);
    const item = line.match(/^\s*(?:([-*+])|\d+[.)])\s+(.*)/);
    if (mark || heading || item || !line.trim()) flush();
    if (mark) { setList(""); fence = { mark: mark[1], lines: [] }; }
    else if (heading) { setList(""); const n = Math.min(Math.max(heading[1].length, 2), 4); html += `<h${n}>${inline(heading[2])}</h${n}>`; }
    else if (item) { setList(item[1] ? "ul" : "ol"); html += `<li>${inline(item[2])}</li>`; }
    else if (line.trim()) { setList(""); paragraph.push(line.trim()); }
  }
  flush();
  if (fence) html += `<pre>${esc(fence.lines.join("\n"))}</pre>`;
  setList("");
  return html;
}
