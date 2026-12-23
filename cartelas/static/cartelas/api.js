(() => {
  "use strict";
  function cookie(name) {
    return document.cookie.split("; ").find(item => item.startsWith(name + "="))?.split("=").slice(1).join("=") || "";
  }
  async function request(path, data, signal) {
    const options = { credentials: "same-origin", headers: {} };
    if (data !== undefined) {
      options.method = "POST";
      options.headers["X-CSRFToken"] = decodeURIComponent(cookie("csrftoken"));
      if (data instanceof FormData) options.body = data;
      else {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(data);
      }
    }
    const controller = new AbortController();
    const abort = () => controller.abort();
    if (signal?.aborted) abort();
    signal?.addEventListener("abort", abort, { once: true });
    const timeout = setTimeout(abort, 90000);
    options.signal = controller.signal;
    try {
      const response = await fetch("/api/" + path, options);
      const body = await response.json().catch(() => ({}));
      if (!response.ok) {
        const details = Object.values(body).flat().join(" ");
        const error = new Error(body.erro || details || "Não foi possível concluir a operação.");
        error.status = response.status;
        throw error;
      }
      return body;
    } catch (error) {
      if (error.name === "AbortError") {
        throw new Error(signal?.aborted ? "Envio cancelado." : "A operação demorou demais. Atualize a página para conferir o resultado.");
      }
      throw error;
    } finally {
      clearTimeout(timeout);
      signal?.removeEventListener("abort", abort);
    }
  }
  async function consultarCartela(codigo, conferir = false, organizador = false) {
    const value = codigo.trim();
    const curto = /^[a-z0-9]{6}$/i.test(value);
    const legado = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
    function inexistente() {
      const error = new Error("Cartela inexistente.");
      error.status = 404;
      return error;
    }
    if (!curto && !legado) throw inexistente();
    const normalizado = curto ? value.toUpperCase() : value.toLowerCase();
    try {
      return await request(`${organizador ? "organizador/" : ""}cartelas/${normalizado}/${conferir ? "conferir/" : ""}`);
    } catch (error) {
      if (error.status === 404) throw inexistente();
      throw error;
    }
  }
  window.bingoAPI = request;
  window.consultarCartela = consultarCartela;
})();
