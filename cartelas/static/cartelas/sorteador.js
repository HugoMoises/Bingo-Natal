(() => {
  "use strict";
  const el = id => document.getElementById(id);
  let state = { imagens: [], historico: [], restantes: 0 };
  let busy = false, position = 0, sequence = [], tiles = [], size = 180, step = 194, radius = 0;
  let uploadController = null;
  const track = el("track"), viewport = el("viewport");
  const mod = (n, length) => ((n % length) + length) % length;

  function measure() {
    if (!sequence.length) return;
    track.hidden = false;
    if (!tiles.length) addTile();
    size = tiles[0].getBoundingClientRect().width;
    step = size + parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--gap"));
    radius = Math.ceil(viewport.clientWidth / (2 * step)) + 1;
    while (tiles.length < radius * 2 + 2) addTile();
    while (tiles.length > radius * 2 + 2) tiles.pop().remove();
  }
  function addTile() {
    const tile = document.createElement("div");
    tile.className = "tile";
    tile.append(document.createElement("img"));
    track.append(tile);
    tiles.push(tile);
  }
  function paint() {
    const populated = sequence.length > 0;
    el("empty-art").hidden = populated;
    el("focus").hidden = !populated;
    track.hidden = !populated;
    if (!populated) return;
    const whole = Math.floor(position);
    tiles.forEach((tile, i) => {
      const photo = sequence[mod(whole - radius + i, sequence.length)];
      const img = tile.firstElementChild;
      if (img.getAttribute("src") !== photo.url) img.src = photo.url;
      img.alt = "";
    });
    track.style.transform = `translate3d(${-radius * step - size / 2 - (position - whole) * step}px, -50%, 0)`;
  }
  function setSequence(items, at = 0) {
    sequence = items.slice();
    position = at;
    measure();
    paint();
  }
  function controls() {
    if (!el("add")) return;
    for (const id of ["add", "folder", "reset", "files", "directory"]) el(id).disabled = busy;
    el("draw").disabled = busy || !state.restantes;
    el("count").textContent = state.restantes;
    el("count-label").textContent = state.restantes === 1 ? "foto disponível" : "fotos disponíveis";
  }
  function renderState() {
    const drawn = new Set(state.historico.map(p => p.id));
    const available = state.imagens.filter(p => !drawn.has(p.id));
    setSequence(available);
    el("stage-status").textContent = available.length ? "Pronto para sortear" : "Aguardando fotos";
    el("stage-hint").textContent = available.length ? "Centro do sorteio" : "Sem imagens disponíveis";
    el("finished").hidden = !state.historico.length || !!state.restantes;
    const history = el("history");
    history.replaceChildren();
    state.historico.forEach((photo, i) => {
      const item = document.createElement("figure");
      const img = document.createElement("img");
      img.src = photo.url;
      img.alt = photo.nome;
      const caption = document.createElement("figcaption");
      caption.textContent = `#${i + 1}`;
      item.append(img, caption);
      history.append(item);
    });
    if (!state.historico.length) history.textContent = "Nenhuma imagem sorteada.";
    const last = state.historico.at(-1);
    el("winner").hidden = !last;
    if (last) {
      el("winner-image").src = last.url;
      el("winner-name").textContent = last.nome;
    }
    controls();
  }
  async function refresh() {
    state = await bingoAPI("estado/");
    renderState();
  }
  async function run(action) {
    if (busy) return;
    busy = true;
    controls();
    const notice = el("notice");
    if (notice) {
      notice.textContent = "";
      notice.classList.remove("feedback-error");
    }
    try { await action(); }
    catch (error) {
      if (notice) {
        notice.textContent = error.message;
        notice.classList.add("feedback-error");
      } else {
        el("stage-status").textContent = "Não foi possível carregar o sorteio.";
      }
    }
    finally { busy = false; controls(); }
  }
  async function upload(files) {
    await run(async () => {
      let ok = 0, errors = 0, firstError = "";
      uploadController = new AbortController();
      el("cancel-upload").hidden = false;
      let processed = 0;
      try {
      for (const file of files) {
        if (uploadController.signal.aborted) break;
        el("notice").textContent = `Enviando ${processed + 1} de ${files.length} fotos…`;
        processed++;
        if (!/\.(jpe?g|png|webp)$/i.test(file.name) || file.size > 3 * 1024 * 1024) {
          errors++;
          firstError ||= "Use JPG, PNG ou WEBP de até 3 MiB.";
          continue;
        }
        const data = new FormData();
        data.append("arquivo", file);
        let photo;
        try { photo = await bingoAPI("imagens/", data, uploadController.signal); }
        catch (error) {
          if (uploadController.signal.aborted) break;
          errors++;
          firstError ||= error.message;
          continue;
        }
        ok++;
        if (photo.id && !state.imagens.some(item => item.id === photo.id)) {
          state.imagens.push(photo);
          state.restantes++;
          renderState();
        }
      }
      const canceled = uploadController.signal.aborted;
      await refresh();
      el("notice").textContent = `${ok} imagem(ns) cadastrada(s). ${errors} arquivo(s) com erro.${canceled ? " Envio interrompido." : ""}${firstError ? " " + firstError : ""}`;
      el("notice").classList.toggle("feedback-error", errors > 0);
      } finally {
        uploadController = null;
        el("cancel-upload").hidden = true;
      }
    });
  }
  function animate(winner, available) {
    const index = available.findIndex(p => p.id === winner.id);
    if (index < 0) return Promise.resolve();
    setSequence(available);
    const target = Math.ceil(24 / available.length) * available.length + index;
    return new Promise(resolve => {
      let start;
      function frame(now) {
        if (start === undefined) start = now;
        const t = Math.min((now - start) / 7000, 1);
        position = target * (1 - Math.pow(1 - t, 4));
        paint();
        if (t < 1) requestAnimationFrame(frame);
        else resolve();
      }
      requestAnimationFrame(frame);
    });
  }
  if (el("add")) {
  el("draw").addEventListener("click", () => run(async () => {
    const fresh = await bingoAPI("estado/");
    const drawn = new Set(fresh.historico.map(p => p.id));
    const available = fresh.imagens.filter(p => !drawn.has(p.id));
    const winner = await bingoAPI("sortear/", {});
    el("stage-status").textContent = "Sorteio em andamento";
    await animate(winner, available);
    el("modal-image").src = winner.url;
    el("modal-name").textContent = winner.nome;
    el("winner-modal").showModal();
    await refresh();
  }));
  el("add").onclick = () => el("files").click();
  el("folder").onclick = () => el("directory").click();
  el("cancel-upload").onclick = () => uploadController?.abort();
  for (const id of ["files", "directory"]) el(id).onchange = () => {
    const files = Array.from(el(id).files);
    el(id).value = "";
    if (files.length) void upload(files);
  };
  el("reset").onclick = () => {
    const confirmation = prompt("Esta ação apaga imagens, cartelas e histórico. Digite RESETAR para confirmar.");
    if (confirmation !== "RESETAR") return;
    void run(async () => {
      await bingoAPI("reset/", { confirmacao: confirmation });
      await refresh();
      el("check-result").textContent = "";
      el("notice").textContent = "Bingo reiniciado.";
    });
  };
  el("check-form").onsubmit = event => {
    event.preventDefault();
    el("check-result").textContent = "";
    el("check-result").classList.remove("feedback-error");
    void run(async () => {
      const raw = el("check-code").value.trim();
      try {
        const result = await consultarCartela(raw, true, true);
        el("check-result").textContent = result.venceu ? "Bingo confirmado!" : `Ainda não venceu: ${result.sorteadas} de ${result.total} imagens sorteadas.`;
      } catch (error) {
        el("check-result").textContent = error.message;
        el("check-result").classList.add("feedback-error");
      }
    });
  };
  }
  el("close-modal").onclick = () => el("winner-modal").close();
  window.addEventListener("resize", () => { measure(); paint(); });
  void run(refresh);
})();
