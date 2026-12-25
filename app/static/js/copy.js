/* Symbol am Codeblock: kopiert genau den Code. Geht auch ohne HTTPS, dann über eine Markierung. */
{
  const ICON = '<path d="m5 12.5 4.5 4.5L19 7.5"/>', spoken = document.body.appendChild(Object.assign(document.createElement("p"), { className: "unseen" }));
  spoken.setAttribute("role", "status");
  async function copy(text, back) {
    try { await navigator.clipboard.writeText(text); return true; } catch {}
    const field = Object.assign(document.createElement("textarea"), { value: text, className: "unseen" });
    document.body.append(field); field.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch {}
    field.remove(); back.focus({ preventScroll: true });
    return ok;
  }
  document.addEventListener("click", async e => {
    const btn = e.target.closest?.(".copy");
    if (!btn || btn.classList.contains("done")) return;
    const code = btn.parentElement.querySelector("pre"), shape = btn.innerHTML;
    if (await copy(code.textContent, btn)) {
      btn.classList.add("done"); btn.firstElementChild.innerHTML = ICON; spoken.textContent = T("Code kopiert.");
      setTimeout(() => { btn.classList.remove("done"); btn.innerHTML = shape; spoken.textContent = ""; }, 1800);
    } else { getSelection().selectAllChildren(code); spoken.textContent = T("Kopieren ist hier gesperrt. Der Code ist markiert, bitte Strg+C drücken."); }
  });
}
