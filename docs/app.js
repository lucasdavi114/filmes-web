/* =============================================================
   Banco Filmes — Aplicação Interativa 100% Estática (GitHub Pages)
   ============================================================= */

const fmtInt = (n) => (n == null ? "—" : Number(n).toLocaleString("pt-BR"));
const fmtDec = (n, d = 1) =>
  n == null ? "—" : Number(n).toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d });

const TABELAS_MAPA = [
  { nome: "Genero",          tipo: "entidade",    aba: "generos",  r: 1, c: 1 },
  { nome: "Pertence",        tipo: "associativa", aba: "generos",  r: 1, c: 2 },
  { nome: "Filme",           tipo: "entidade",    aba: "catalogo", r: 1, c: 3 },
  { nome: "Produz",          tipo: "associativa", aba: "estudios", r: 1, c: 4 },
  { nome: "Estudio",         tipo: "entidade",    aba: "estudios", r: 1, c: 5 },
  { nome: "Atua",            tipo: "associativa", aba: "pessoas",  r: 2, c: 2 },
  { nome: "Avaliacao",       tipo: "entidade",    aba: "painel",   r: 2, c: 3 },
  { nome: "Equipe_Producao", tipo: "entidade",    aba: "pessoas",  r: 2, c: 4 },
  { nome: "Ator",            tipo: "entidade",    aba: "pessoas",  r: 3, c: 2 },
  { nome: "Faz_Parte",       tipo: "associativa", aba: "pessoas",  r: 3, c: 4 },
  { nome: "Pessoa",          tipo: "entidade",    aba: "pessoas",  r: 4, c: 2 },
  { nome: "Pessoa_Producao", tipo: "entidade",    aba: "pessoas",  r: 4, c: 4 },
];

const LIGACOES_FK = [
  ["Pertence", "Genero"], ["Pertence", "Filme"],
  ["Produz", "Filme"], ["Produz", "Estudio"],
  ["Atua", "Filme"], ["Atua", "Ator"],
  ["Avaliacao", "Filme"], ["Filme", "Equipe_Producao"],
  ["Ator", "Pessoa"], ["Pessoa_Producao", "Pessoa"],
  ["Faz_Parte", "Equipe_Producao"], ["Faz_Parte", "Pessoa_Producao"],
];

const state = {
  resumo: null,
  generosLista: [],
  filmes: [],
  filtrados: [],
  pagina: 1,
  porPagina: 30,
  charts: {},
  catalogoCarregado: false,
};

function esc(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function pillNota(nota) {
  if (nota == null) return '<span class="tag-gen">S/N</span>';
  const cls = nota >= 8.0 ? "alta" : nota < 6.0 ? "baixa" : "";
  return `<span class="nota-pill ${cls}">★ ${fmtDec(nota, 1)}</span>`;
}

function destacarSQL(sql) {
  const tok = /('(?:''|[^'])*')|\b(EXPLAIN|ANALYZE|SELECT|FROM|WHERE|JOIN|LEFT|RIGHT|INNER|CROSS|ON|AND|OR|NOT|IN|IS|NULL|EXISTS|INTERSECT|ORDER|BY|ASC|DESC|LIMIT|GROUP|HAVING|WITH|AS|CASE|WHEN|THEN|ELSE|END|DISTINCT|INTERVAL|INT|TEXT|DATE|YEAR|CURRENT_DATE|AVG|COUNT|MIN|MAX|ROUND|FLOOR|COALESCE|MAKE_DATE|AGE|EXTRACT|TO_TSVECTOR|TO_TSQUERY|REGEXP_MATCH)\b|\b(\d+(?:\.\d+)?)\b/gi;
  let out = "";
  let last = 0;
  for (const m of sql.matchAll(tok)) {
    out += esc(sql.slice(last, m.index));
    if (m[1]) out += `<span class="sql-str">${esc(m[1])}</span>`;
    else if (m[2]) out += `<span class="sql-kw">${esc(m[2])}</span>`;
    else if (m[3]) out += `<span class="sql-num">${esc(m[3])}</span>`;
    last = m.index + m[0].length;
  }
  return out + esc(sql.slice(last));
}

/* ==================== NAVEGAÇÃO ==================== */
function ativarAba(nome) {
  document.querySelectorAll(".menu-item").forEach((b) =>
    b.classList.toggle("ativo", b.dataset.aba === nome)
  );
  document.querySelectorAll(".aba").forEach((s) =>
    s.classList.toggle("ativa", s.id === `aba-${nome}`)
  );
  document.getElementById("sidebar").classList.remove("aberta");
  if (nome === "painel") requestAnimationFrame(desenharLinhasMapa);
  if (nome === "catalogo" && !state.catalogoCarregado) carregarCatalogo();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function filtrarNoCatalogo({ busca = "", genero = "" } = {}) {
  ativarAba("catalogo");
  const aplicar = () => {
    document.getElementById("f-busca").value = busca;
    document.getElementById("f-genero").value = genero;
    document.getElementById("f-ano-min").value = "";
    document.getElementById("f-ano-max").value = "";
    document.getElementById("f-nota-min").value = "";
    aplicarFiltrosCatalogo();
  };
  if (state.catalogoCarregado) {
    aplicar();
  } else {
    carregarCatalogo().then(aplicar);
  }
}

/* ==================== PAINEL & MAPA ==================== */
function renderPainel(resumo) {
  const c = resumo.contagens;
  const m = resumo.metricas;
  const totalRegs = Object.values(c).reduce((a, b) => a + b, 0);

  document.getElementById("badge-filmes").textContent = fmtInt(c.Filme);

  const kpis = [
    { label: "Filmes no Catálogo", val: fmtInt(c.Filme), sub: `Recorte ${m.ano_min}–${m.ano_max}` },
    { label: "Nota Média IMDb", val: fmtDec(m.media_geral, 2), sub: `Variação ${fmtDec(m.nota_min)} a ${fmtDec(m.nota_max)}`, ambar: true },
    { label: "Pessoas Únicas", val: fmtInt(c.Pessoa), sub: `${fmtInt(c.Ator)} atores · ${fmtInt(c.Pessoa_Producao)} produção` },
    { label: "Gêneros e Estúdios", val: `${fmtInt(c.Genero)} / ${fmtInt(c.Estudio)}`, sub: "Normalizados em 3FN" },
    { label: "Total de Registros", val: fmtInt(totalRegs), sub: "Distribuídos em 12 tabelas" },
  ];

  document.getElementById("kpi-grid").innerHTML = kpis
    .map(
      (k) => `<div class="kpi-card ${k.ambar ? "ambar" : ""}">
        <div class="kpi-label">${k.label}</div>
        <div class="kpi-val">${k.val}</div>
        <div class="kpi-sub">${k.sub}</div>
      </div>`
    )
    .join("");

  // Mapa das 12 tabelas
  const grid = document.getElementById("mapa-grid");
  grid.innerHTML = TABELAS_MAPA.map(
    (t) => `<button class="tabela-no ${t.tipo}" data-tabela="${t.nome}" data-aba-alvo="${t.aba}"
        style="grid-row:${t.r};grid-column:${t.c}">
      <div class="tabela-no-nome">${t.nome}</div>
      <div class="tabela-no-qtd">${fmtInt(c[t.nome])} registros</div>
    </button>`
  ).join("");

  grid.querySelectorAll(".tabela-no").forEach((el) => {
    const nome = el.dataset.tabela;
    el.addEventListener("mouseenter", () => destacarTabela(nome));
    el.addEventListener("mouseleave", () => destacarTabela(null));
    el.addEventListener("click", () => {
      if (el.dataset.abaAlvo && el.dataset.abaAlvo !== "painel") {
        ativarAba(el.dataset.abaAlvo);
      }
    });
  });

  requestAnimationFrame(desenharLinhasMapa);
  window.addEventListener("resize", desenharLinhasMapa);

  // Tabela de décadas
  const tbodyDec = document.querySelector("#tbl-decadas tbody");
  tbodyDec.innerHTML = [...resumo.decadas]
    .reverse()
    .map(
      (d) => `<tr>
        <td><strong>${d.decada}s</strong></td>
        <td class="num">${fmtInt(d.total_filmes)}</td>
        <td class="num">${pillNota(d.media_nota)}</td>
        <td class="num">${fmtDec(d.menor_nota, 1)}</td>
        <td class="num">${fmtDec(d.maior_nota, 1)}</td>
        <td class="num">${fmtInt(d.filmes_com_orcamento)}</td>
      </tr>`
    )
    .join("");

  // Gráfico 1: Décadas (barras + linha de média)
  new Chart(document.getElementById("chart-decadas"), {
    type: "bar",
    data: {
      labels: resumo.decadas.map((d) => `${d.decada}s`),
      datasets: [
        {
          label: "Total de Filmes",
          data: resumo.decadas.map((d) => d.total_filmes),
          backgroundColor: "rgba(11, 110, 116, 0.78)",
          borderRadius: 4,
          yAxisID: "y",
        },
        {
          label: "Nota Média IMDb",
          type: "line",
          data: resumo.decadas.map((d) => d.media_nota),
          borderColor: "#F2A900",
          backgroundColor: "#F2A900",
          borderWidth: 3,
          tension: 0.25,
          yAxisID: "y1",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: { beginAtZero: true, title: { display: true, text: "Filmes" } },
        y1: { position: "right", min: 5, max: 7, grid: { drawOnChartArea: false }, title: { display: true, text: "Nota Média" } },
      },
    },
  });

  // Gráfico 2: Histograma de notas
  new Chart(document.getElementById("chart-histograma"), {
    type: "bar",
    data: {
      labels: resumo.histograma.map((h) => `${h.faixa}.0 – ${h.faixa}.9`),
      datasets: [
        {
          label: "Filmes",
          data: resumo.histograma.map((h) => h.total),
          backgroundColor: resumo.histograma.map((h) =>
            h.faixa >= 8 ? "#1D7340" : h.faixa >= 6 ? "#0B6E74" : "#B42318"
          ),
          borderRadius: 4,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { y: { beginAtZero: true } },
    },
  });
}

function desenharLinhasMapa() {
  const wrap = document.getElementById("mapa-wrap");
  const svg = document.getElementById("mapa-svg");
  if (!wrap || !svg) return;
  const rWrap = wrap.getBoundingClientRect();
  if (rWrap.width === 0) return;

  svg.setAttribute("viewBox", `0 0 ${wrap.scrollWidth} ${wrap.scrollHeight}`);
  const centros = {};
  wrap.querySelectorAll(".tabela-no").forEach((el) => {
    const r = el.getBoundingClientRect();
    centros[el.dataset.tabela] = {
      x: r.left - rWrap.left + wrap.scrollLeft + r.width / 2,
      y: r.top - rWrap.top + wrap.scrollTop + r.height / 2,
    };
  });

  svg.innerHTML = LIGACOES_FK.map(([de, para]) => {
    const a = centros[de];
    const b = centros[para];
    if (!a || !b) return "";
    return `<line class="fk-linha" data-de="${de}" data-para="${para}" x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" />`;
  }).join("");
}

function destacarTabela(alvo) {
  const nos = document.querySelectorAll(".tabela-no");
  const linhas = document.querySelectorAll(".fk-linha");
  if (!alvo) {
    nos.forEach((n) => n.classList.remove("destaque", "esmaecida"));
    linhas.forEach((l) => l.classList.remove("destaque", "esmaecida"));
    return;
  }
  const ligadas = new Set([alvo]);
  linhas.forEach((l) => {
    const hit = l.dataset.de === alvo || l.dataset.para === alvo;
    l.classList.toggle("destaque", hit);
    l.classList.toggle("esmaecida", !hit);
    if (hit) {
      ligadas.add(l.dataset.de);
      ligadas.add(l.dataset.para);
    }
  });
  nos.forEach((n) => {
    const hit = ligadas.has(n.dataset.tabela);
    n.classList.toggle("destaque", hit);
    n.classList.toggle("esmaecida", !hit);
  });
}

/* ==================== GÊNEROS ==================== */
function renderGeneros(resumo) {
  const top15 = resumo.generos.slice(0, 15);
  new Chart(document.getElementById("chart-generos"), {
    type: "bar",
    data: {
      labels: top15.map((g) => g.nome_genero),
      datasets: [
        { label: "Aclamados (≥ 8,0)", data: top15.map((g) => g.aclamados), backgroundColor: "#1D7340" },
        { label: "Medianos (6,0–7,9)", data: top15.map((g) => g.medianos), backgroundColor: "#0B6E74" },
        { label: "Abaixo de 6,0", data: top15.map((g) => g.abaixo_6), backgroundColor: "#D97706" },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } },
    },
  });

  const tbody = document.querySelector("#tbl-generos tbody");
  tbody.innerHTML = resumo.generos
    .map(
      (g, i) => `<tr data-gen="${esc(g.nome_genero)}">
        <td>${i + 1}</td>
        <td><strong>${esc(g.nome_genero)}</strong></td>
        <td class="num">${fmtInt(g.total_filmes)}</td>
        <td class="num">${fmtInt(g.aclamados)}</td>
        <td class="num">${fmtInt(g.medianos)}</td>
        <td class="num">${fmtInt(g.abaixo_6)}</td>
        <td class="num">${pillNota(g.media_nota)}</td>
      </tr>`
    )
    .join("");

  tbody.querySelectorAll("tr").forEach((tr) =>
    tr.addEventListener("click", () => filtrarNoCatalogo({ genero: tr.dataset.gen }))
  );
}

/* ==================== ESTÚDIOS ==================== */
function renderEstudios(resumo) {
  const top15 = resumo.estudios.slice(0, 15);
  new Chart(document.getElementById("chart-estudios"), {
    type: "bar",
    data: {
      labels: top15.map((e) => e.nome_estudio),
      datasets: [
        { label: "Filmes Produzidos", data: top15.map((e) => e.total_filmes), backgroundColor: "#0B6E74", borderRadius: 4 },
      ],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { x: { beginAtZero: true } },
    },
  });

  const tbody = document.querySelector("#tbl-estudios tbody");
  tbody.innerHTML = resumo.estudios
    .map(
      (e, i) => `<tr data-est="${esc(e.nome_estudio)}">
        <td>${i + 1}</td>
        <td><strong>${esc(e.nome_estudio)}</strong></td>
        <td class="num">${fmtInt(e.total_filmes)}</td>
        <td class="num">${pillNota(e.media_nota)}</td>
        <td class="num">${e.primeiro_ano ?? "—"}</td>
        <td class="num">${e.ultimo_ano ?? "—"}</td>
      </tr>`
    )
    .join("");

  tbody.querySelectorAll("tr").forEach((tr) =>
    tr.addEventListener("click", () => filtrarNoCatalogo({ busca: tr.dataset.est }))
  );
}

/* ==================== PESSOAS (DIRETORES & ATORES) ==================== */
function renderPessoas(resumo) {
  const top15 = resumo.diretores.slice(0, 15);
  new Chart(document.getElementById("chart-diretores"), {
    type: "bar",
    data: {
      labels: top15.map((d) => d.diretor),
      datasets: [
        { label: "Nota Média IMDb", data: top15.map((d) => d.media_nota), backgroundColor: "#F2A900", borderRadius: 4 },
      ],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { x: { min: 7.5, max: 9.0 } },
    },
  });

  const tbodyDir = document.querySelector("#tbl-diretores tbody");
  tbodyDir.innerHTML = resumo.diretores
    .map(
      (d, i) => `<tr data-pessoa="${esc(d.diretor)}">
        <td>${i + 1}</td>
        <td><strong>${esc(d.diretor)}</strong></td>
        <td class="num">${fmtInt(d.total_filmes)}</td>
        <td class="num">${pillNota(d.media_nota)}</td>
        <td class="num">${fmtDec(d.melhor_nota, 1)}</td>
        <td class="num">${d.primeiro_filme} – ${d.ultimo_filme}</td>
      </tr>`
    )
    .join("");

  const tbodyAt = document.querySelector("#tbl-atores tbody");
  tbodyAt.innerHTML = resumo.atores
    .map(
      (a, i) => `<tr data-pessoa="${esc(a.ator)}">
        <td>${i + 1}</td>
        <td><strong>${esc(a.ator)}</strong></td>
        <td class="num">${fmtInt(a.total_filmes)}</td>
        <td class="num">${pillNota(a.media_nota)}</td>
        <td class="num">${fmtDec(a.melhor_nota, 1)}</td>
        <td class="num">${a.primeiro_filme ?? "—"} – ${a.ultimo_filme ?? "—"}</td>
      </tr>`
    )
    .join("");

  [tbodyDir, tbodyAt].forEach((tb) =>
    tb.querySelectorAll("tr").forEach((tr) =>
      tr.addEventListener("click", () => filtrarNoCatalogo({ busca: tr.dataset.pessoa }))
    )
  );

  document.querySelectorAll("[data-subpessoa]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-subpessoa]").forEach((b) => b.classList.toggle("ativo", b === btn));
      const alvo = btn.dataset.subpessoa;
      document.getElementById("panel-diretores").hidden = alvo !== "diretores";
      document.getElementById("panel-atores").hidden = alvo !== "atores";
    });
  });
}

/* ==================== EFICIÊNCIA (ENTREGA 5) ==================== */
function renderEficiencia(resumo) {
  const ef = resumo.eficiencia;
  new Chart(document.getElementById("chart-eficiencia"), {
    type: "bar",
    data: {
      labels: ef.map((e) => e.nome),
      datasets: [
        { label: "Forma A (ms)", data: ef.map((e) => e.exec_a), backgroundColor: "#B42318", borderRadius: 4 },
        { label: "Forma B (ms)", data: ef.map((e) => e.exec_b), backgroundColor: "#0B6E74", borderRadius: 4 },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: { y: { beginAtZero: true, title: { display: true, text: "Execution Time (ms)" } } },
    },
  });

  document.querySelector("#tbl-eficiencia tbody").innerHTML = ef
    .map(
      (e) => `<tr>
        <td><strong>${esc(e.nome)}</strong></td>
        <td>${esc(e.forma_a)}</td>
        <td class="num">${fmtDec(e.exec_a, 3)} ms</td>
        <td>${esc(e.forma_b)}</td>
        <td class="num">${fmtDec(e.exec_b, 3)} ms</td>
        <td>${esc(e.obs)}</td>
      </tr>`
    )
    .join("");
}

/* ==================== CONSULTAS SQL ==================== */
function renderConsultas(resumo) {
  const container = document.getElementById("consultas-lista");
  container.innerHTML = resumo.consultas
    .map((q) => {
      const cols = q.resultados.length ? Object.keys(q.resultados[0]) : [];
      const thead = cols.map((c) => `<th>${esc(c)}</th>`).join("");
      const tbody = q.resultados
        .map((r) => `<tr>${cols.map((c) => `<td>${esc(r[c])}</td>`).join("")}</tr>`)
        .join("");
      const tags = q.tabelas.map((t) => `<span class="tag-gen">${esc(t)}</span>`).join("");
      return `<section class="bloco">
        <div class="consulta-grupo-tag">${esc(q.grupo)}</div>
        <h2>${esc(q.titulo)}</h2>
        <div style="margin:6px 0">${tags}</div>
        <pre class="sql-pre">${destacarSQL(q.sql)}</pre>
        <div class="tabela-wrap">
          <table class="tabela">
            <thead><tr>${thead}</tr></thead>
            <tbody>${tbody}</tbody>
          </table>
        </div>
      </section>`;
    })
    .join("");
}

/* ==================== CATÁLOGO (33.600 FILMES) ==================== */
let catalogoPromise = null;
function carregarCatalogo() {
  if (catalogoPromise) return catalogoPromise;
  document.getElementById("cat-resumo").textContent = "Carregando os 33.600 filmes…";
  catalogoPromise = fetch("data/filmes.json")
    .then((r) => r.json())
    .then((data) => {
      state.generosLista = data.generos;
      state.filmes = data.filmes;
      state.catalogoCarregado = true;

      const selGen = document.getElementById("f-genero");
      selGen.innerHTML =
        '<option value="">Todos os gêneros</option>' +
        data.generos.map((g) => `<option value="${esc(g)}">${esc(g)}</option>`).join("");

      aplicarFiltrosCatalogo();
    });
  return catalogoPromise;
}

function aplicarFiltrosCatalogo() {
  if (!state.catalogoCarregado) return;
  const q = document.getElementById("f-busca").value.trim().toLowerCase();
  const genNome = document.getElementById("f-genero").value;
  const genIdx = genNome ? state.generosLista.indexOf(genNome) : -1;
  const anoMin = parseInt(document.getElementById("f-ano-min").value, 10);
  const anoMax = parseInt(document.getElementById("f-ano-max").value, 10);
  const notaMin = parseFloat(document.getElementById("f-nota-min").value);
  const ordem = document.getElementById("f-ordem").value;

  const res = [];
  for (let i = 0; i < state.filmes.length; i++) {
    const f = state.filmes[i];
    // [0:id, 1:titulo, 2:ano, 3:duracao, 4:nota, 5:votos, 6:mpa, 7:g_idx, 8:estudios, 9:diretores, 10:atores, 11:local]
    if (genIdx !== -1 && !f[7].includes(genIdx)) continue;
    if (!Number.isNaN(anoMin) && (f[2] == null || f[2] < anoMin)) continue;
    if (!Number.isNaN(anoMax) && (f[2] == null || f[2] > anoMax)) continue;
    if (!Number.isNaN(notaMin) && (f[4] == null || f[4] < notaMin)) continue;
    if (q) {
      const hay = `${f[0]} ${f[1]} ${f[8]} ${f[9]} ${f[10]} ${f[11]}`.toLowerCase();
      if (!hay.includes(q)) continue;
    }
    res.push(f);
  }

  if (ordem === "nota_desc") res.sort((a, b) => (b[4] ?? -1) - (a[4] ?? -1) || b[5] - a[5]);
  else if (ordem === "votos_desc") res.sort((a, b) => b[5] - a[5]);
  else if (ordem === "ano_desc") res.sort((a, b) => (b[2] ?? 0) - (a[2] ?? 0) || (b[4] ?? -1) - (a[4] ?? -1));
  else if (ordem === "ano_asc") res.sort((a, b) => (a[2] ?? 9999) - (b[2] ?? 9999));
  else if (ordem === "titulo_asc") res.sort((a, b) => a[1].localeCompare(b[1]));

  state.filtrados = res;
  state.pagina = 1;
  renderPaginaCatalogo();
}

function renderPaginaCatalogo() {
  const total = state.filtrados.length;
  const totalPags = Math.max(1, Math.ceil(total / state.porPagina));
  state.pagina = Math.min(Math.max(1, state.pagina), totalPags);
  const ini = (state.pagina - 1) * state.porPagina;
  const slice = state.filtrados.slice(ini, ini + state.porPagina);

  document.getElementById("cat-resumo").textContent = `${fmtInt(total)} filmes encontrados (de ${fmtInt(state.filmes.length)})`;

  const tbody = document.querySelector("#tbl-filmes tbody");
  tbody.innerHTML = slice
    .map((f, idx) => {
      const gens = f[7].slice(0, 3).map((gi) => `<span class="tag-gen">${esc(state.generosLista[gi])}</span>`).join("");
      return `<tr data-fidx="${ini + idx}">
        <td><strong>${esc(f[1])}</strong><br><span style="font-size:11.5px;color:var(--tinta-3);font-family:var(--fonte-sql)">${esc(f[0])}</span></td>
        <td class="num">${f[2] ?? "—"}</td>
        <td>${esc(f[3] || "—")}</td>
        <td class="num">${pillNota(f[4])}</td>
        <td class="num">${f[5] ? fmtInt(f[5]) : "—"}</td>
        <td>${gens || "—"}</td>
        <td>${esc(f[9] || "—")}</td>
      </tr>`;
    })
    .join("");

  tbody.querySelectorAll("tr").forEach((tr) =>
    tr.addEventListener("click", () => abrirModalFilme(state.filtrados[Number(tr.dataset.fidx)]))
  );

  const pag = document.getElementById("cat-paginacao");
  pag.innerHTML = `
    <span>Página <strong>${fmtInt(state.pagina)}</strong> de <strong>${fmtInt(totalPags)}</strong></span>
    <div class="paginacao-btns">
      <button class="btn-secundario" id="pag-ini" ${state.pagina <= 1 ? "disabled" : ""}>« Início</button>
      <button class="btn-secundario" id="pag-ant" ${state.pagina <= 1 ? "disabled" : ""}>‹ Anterior</button>
      <button class="btn-secundario" id="pag-prox" ${state.pagina >= totalPags ? "disabled" : ""}>Próxima ›</button>
      <button class="btn-secundario" id="pag-fim" ${state.pagina >= totalPags ? "disabled" : ""}>Fim »</button>
    </div>`;

  document.getElementById("pag-ini").onclick = () => { state.pagina = 1; renderPaginaCatalogo(); };
  document.getElementById("pag-ant").onclick = () => { state.pagina--; renderPaginaCatalogo(); };
  document.getElementById("pag-prox").onclick = () => { state.pagina++; renderPaginaCatalogo(); };
  document.getElementById("pag-fim").onclick = () => { state.pagina = totalPags; renderPaginaCatalogo(); };
}

function abrirModalFilme(f) {
  if (!f) return;
  document.getElementById("modal-id").textContent = f[0];
  document.getElementById("modal-titulo").textContent = `${f[1]} (${f[2] ?? "s/d"})`;
  const gens = f[7].map((gi) => `<span class="tag-gen">${esc(state.generosLista[gi])}</span>`).join("");
  document.getElementById("modal-corpo").innerHTML = `
    <div class="detalhe-linha"><span class="detalhe-chave">Avaliação IMDb</span><span>${pillNota(f[4])} · ${fmtInt(f[5])} votos</span></div>
    <div class="detalhe-linha"><span class="detalhe-chave">Duração / MPA</span><span>${esc(f[3] || "—")} · ${esc(f[6] || "N/A")}</span></div>
    <div class="detalhe-linha"><span class="detalhe-chave">Gêneros</span><span>${gens || "—"}</span></div>
    <div class="detalhe-linha"><span class="detalhe-chave">Direção</span><span>${esc(f[9] || "—")}</span></div>
    <div class="detalhe-linha"><span class="detalhe-chave">Elenco principal</span><span>${esc(f[10] || "—")}</span></div>
    <div class="detalhe-linha"><span class="detalhe-chave">Estúdios</span><span>${esc(f[8] || "—")}</span></div>
    <div class="detalhe-linha"><span class="detalhe-chave">Local de filmagem</span><span>${esc(f[11] || "—")}</span></div>
  `;
  document.getElementById("modal-filme").hidden = false;
}

/* ==================== INICIALIZAÇÃO ==================== */
document.addEventListener("DOMContentLoaded", async () => {
  document.querySelectorAll(".menu-item").forEach((b) =>
    b.addEventListener("click", () => ativarAba(b.dataset.aba))
  );

  document.getElementById("btn-menu").addEventListener("click", () =>
    document.getElementById("sidebar").classList.toggle("aberta")
  );

  // Modal close
  const modal = document.getElementById("modal-filme");
  document.getElementById("modal-fechar").addEventListener("click", () => (modal.hidden = true));
  modal.addEventListener("click", (e) => { if (e.target === modal) modal.hidden = true; });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") modal.hidden = true; });

  // Filtros do catálogo com debounce na digitação
  let timer = null;
  document.getElementById("f-busca").addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(aplicarFiltrosCatalogo, 180);
  });
  ["f-genero", "f-ano-min", "f-ano-max", "f-nota-min", "f-ordem"].forEach((id) =>
    document.getElementById(id).addEventListener("change", aplicarFiltrosCatalogo)
  );
  document.getElementById("btn-limpar-filtros").addEventListener("click", () => {
    ["f-busca", "f-genero", "f-ano-min", "f-ano-max", "f-nota-min"].forEach((id) => {
      document.getElementById(id).value = "";
    });
    document.getElementById("f-ordem").value = "nota_desc";
    aplicarFiltrosCatalogo();
  });

  try {
    const resp = await fetch("data/resumo.json");
    if (!resp.ok) throw new Error("Falha ao carregar data/resumo.json");
    state.resumo = await resp.json();
    renderPainel(state.resumo);
    renderGeneros(state.resumo);
    renderEstudios(state.resumo);
    renderPessoas(state.resumo);
    renderEficiencia(state.resumo);
    renderConsultas(state.resumo);
    document.getElementById("loading-banner").hidden = true;
  } catch (err) {
    document.getElementById("loading-banner").textContent =
      "Erro ao carregar os dados estáticos: " + err.message;
  }
});
