(function () {
  "use strict";
  const M = window.MedRAG, esc = M.escapeHtml;
  document.getElementById("disclaimer").textContent = M.DISCLAIMER;

  const FALLBACK = [
    { source: "MedlinePlus", license: "Kamu malı (ABD Ulusal Tıp Kütüphanesi)" },
    { source: "Vikipedi", license: "CC BY-SA 4.0" },
  ];
  function renderSources(list, withCounts) {
    const rows = list.map((s) => {
      const counts = withCounts && s.documents != null
        ? s.documents + " belge" + (s.chunks != null ? " · " + s.chunks + " parça" : "") : "";
      return '<li class="list-row"><div class="list-row-main"><div class="list-row-title">' + esc(s.source) +
        '</div><div class="list-row-sub">' + esc(s.license || "") + "</div></div>" +
        (counts ? '<div class="list-row-end">' + esc(counts) + "</div>" : "") + "</li>";
    });
    document.getElementById("sources-box").innerHTML = '<ul class="list">' + rows.join("") + "</ul>";
  }

  // Sunucu: { retrieval: { questions, vector: { "recall@1", "recall@5" } }, safety: { passed, total } }
  function renderEval(ev) {
    const pct = (v) => "%" + (v * 100).toFixed(1).replace(".", ",");
    const retrieval = ev.retrieval || {}, vector = retrieval.vector || {}, items = [];
    if (ev.safety) items.push([ev.safety.passed + "/" + ev.safety.total, "güvenlik senaryosu geçti"]);
    if (vector["recall@1"] != null) items.push([pct(vector["recall@1"]), "doğru kaynak ilk sırada"]);
    if (vector["recall@5"] != null) items.push([pct(vector["recall@5"]), "doğru kaynak ilk 5 içinde"]);
    if (retrieval.questions) items.push([retrieval.questions, "arama test sorusu"]);
    if (!items.length) return;
    document.getElementById("eval-box").innerHTML = '<div class="stat-row">' + items.map(([v, label]) =>
      '<div class="stat"><b>' + esc(String(v)) + '</b><span class="muted small">' + esc(label) + "</span></div>").join("") + "</div>";
    document.getElementById("eval-section").hidden = false;
  }

  M.getJSON("/api/meta/info").then((info) => {
    const src = info && Array.isArray(info.sources) && info.sources.length ? info.sources : null;
    if (src) renderSources(src, true); else renderSources(FALLBACK, false);
    if (info && info.version) document.getElementById("version").textContent = info.version;
    if (info && info.eval) renderEval(info.eval);
  }).catch(() => renderSources(FALLBACK, false));

  document.getElementById("clear-local").addEventListener("click", async () => {
    if (!(await M.confirmDialog("Sohbeti sil", "Bu cihazdaki sohbet geçmişi silinecek.", "Sil"))) return;
    M.store.remove("medrag_chat_v1");
    M.toast("Sohbet geçmişi silindi");
  });
})();
