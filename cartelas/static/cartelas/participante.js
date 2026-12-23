(() => {
  "use strict";
  const el = id => document.getElementById(id);
  let current = null, marked = new Set(), busy = false;
  const prefix = "familia-bingo:";
  function participantId() {
    let id = localStorage.getItem(prefix + "participante");
    if (!id) {
      const bytes = crypto.getRandomValues(new Uint8Array(16));
      bytes[6] = (bytes[6] & 15) | 64;
      bytes[8] = (bytes[8] & 63) | 128;
      const hex = Array.from(bytes, n => n.toString(16).padStart(2, "0")).join("");
      id = [hex.slice(0,8), hex.slice(8,12), hex.slice(12,16), hex.slice(16,20), hex.slice(20)].join("-");
      localStorage.setItem(prefix + "participante", id);
    }
    return id;
  }
  function message(text, error = false) {
    el("message").textContent = text;
    el("message").classList.toggle("feedback-error", error);
  }
  async function run(action) {
    if (busy) return;
    busy = true;
    el("generate").disabled = el("confirm-generate").disabled = true;
    message("");
    try { await action(); }
    catch (error) { message(error.message, true); }
    finally { busy = false; el("generate").disabled = el("confirm-generate").disabled = false; }
  }
  function display(card) {
    current = card;
    localStorage.setItem(prefix + "codigo", card.codigo);
    marked = new Set(JSON.parse(localStorage.getItem(prefix + "marcas:" + card.codigo) || "[]"));
    el("entry").hidden = true;
    el("card").hidden = false;
    el("card-code").textContent = card.codigo;
    const grid = el("grid");
    grid.replaceChildren();
    card.imagens.forEach(photo => {
      const cell = document.createElement("button");
      cell.type = "button";
      cell.className = "card-cell";
      const img = document.createElement("img");
      img.src = photo.url;
      img.alt = photo.nome;
      cell.append(img);
      function update() { cell.setAttribute("aria-pressed", String(marked.has(photo.id))); }
      update();
      cell.onclick = () => {
        if (marked.has(photo.id)) marked.delete(photo.id);
        else marked.add(photo.id);
        localStorage.setItem(prefix + "marcas:" + card.codigo, JSON.stringify([...marked]));
        update();
        if (marked.size === 16) void run(check);
        else message("");
      };
      grid.append(cell);
    });
    if (card.venceu) message("Bingo confirmado!");
  }
  async function check() {
    if (!current) return;
    const result = await consultarCartela(current.codigo, true);
    message(result.venceu ? "Bingo! Vitória confirmada pelo sorteio oficial." :
      `Ainda não venceu. ${result.sorteadas} de ${result.total} imagens foram sorteadas oficialmente.`);
  }
  el("generate").onclick = () => el("confirm").showModal();
  el("cancel").onclick = () => el("confirm").close();
  el("confirm-generate").onclick = () => {
    el("confirm").close();
    void run(async () => display(await bingoAPI("cartelas/", { participante: participantId() })));
  };
  el("recover-form").onsubmit = event => {
    event.preventDefault();
    const code = el("recover-code").value.trim();
    void run(async () => display(await consultarCartela(code)));
  };
  el("verify").onclick = () => void run(check);
  const saved = localStorage.getItem(prefix + "codigo");
  if (saved) void run(async () => {
    try { display(await consultarCartela(saved)); }
    catch (error) {
      if (error.status === 404) localStorage.removeItem(prefix + "codigo");
      throw error;
    }
  });
})();
