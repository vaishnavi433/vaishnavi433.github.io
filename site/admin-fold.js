// Turns each <section> with a .sec-head in an admin drawer into a dropdown.
// The title becomes a button that opens and closes the section, the on/off
// switch moves to the right end of the header, and the open sections are
// remembered in this browser. Safe to call again after a re-render: a section
// that is already folded is left alone.
// Used by site/pages/index.html and site/pages/blog/*/index.html.
window.adminFold = (root, key) => {
  const STORE = `eraWorld.adminOpen.${key}`;
  let open;
  try { open = new Set(JSON.parse(localStorage.getItem(STORE) || "[]")); } catch { open = new Set(); }
  const persist = () => { try { localStorage.setItem(STORE, JSON.stringify([...open])); } catch {} };
  root.querySelectorAll("section").forEach((sec, n) => {
    const head = sec.querySelector(":scope > .sec-head");
    if (!head || sec.classList.contains("fold")) return;
    const id = sec.dataset.sec || sec.id || `s${n}`;
    const title = head.querySelector(":scope > b");
    const btn = document.createElement("button");
    btn.type = "button"; btn.className = "fold-btn";
    btn.innerHTML = `<span class="chev" aria-hidden="true"></span>`;
    if (title) btn.append(title);
    head.prepend(btn);
    const sw = head.querySelector(":scope > .switch");
    if (sw) head.append(sw);   // the switch sits at the right end
    sec.classList.add("fold");
    const set = (isOpen) => {
      sec.classList.toggle("shut", !isOpen);
      btn.setAttribute("aria-expanded", isOpen);
      if (isOpen) open.add(id); else open.delete(id);
    };
    set(open.has(id));
    btn.addEventListener("click", () => { set(sec.classList.contains("shut")); persist(); });
    // A click on the header's empty space opens it too; its own controls keep their job.
    head.addEventListener("click", (e) => { if (!e.target.closest("button, a, input, select, label")) btn.click(); });
  });
};
