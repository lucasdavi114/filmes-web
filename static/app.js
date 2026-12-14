/* =============================================================
   Banco Filmes: comportamento das páginas (JavaScript puro)
   ============================================================= */
(function () {
  "use strict";

  /* -----------------------------------------------------------
     Campo de busca com sugestões (autocomplete)
     <div class="ac" data-autocomplete="/api/pessoas"> com um input de texto
     e um input hidden que recebe o ID escolhido.
     ----------------------------------------------------------- */
  function iniciarAutocomplete(caixa) {
    var url = caixa.getAttribute("data-autocomplete");
    var urlCriar = caixa.getAttribute("data-criar");
    var texto = caixa.querySelector('input[type="text"]');
    var escondido = caixa.querySelector('input[type="hidden"]');
    var lista = document.createElement("ul");
    var idLista = texto.id + "-lista";
    var itens = [];
    var ativo = -1;
    var espera = null;
    var pedido = 0;

    lista.className = "ac-lista";
    lista.id = idLista;
    lista.setAttribute("role", "listbox");
    lista.hidden = true;
    caixa.appendChild(lista);

    texto.setAttribute("role", "combobox");
    texto.setAttribute("aria-autocomplete", "list");
    texto.setAttribute("aria-controls", idLista);
    texto.setAttribute("aria-expanded", "false");
    if (escondido.value) caixa.classList.add("escolhido");

    function fechar() {
      lista.hidden = true;
      texto.setAttribute("aria-expanded", "false");
      texto.removeAttribute("aria-activedescendant");
      ativo = -1;
    }

    function marcar(i) {
      var lis = lista.querySelectorAll("li[data-indice]");
      lis.forEach(function (li) { li.setAttribute("aria-selected", "false"); });
      ativo = i;
      if (i >= 0 && lis[i]) {
        lis[i].setAttribute("aria-selected", "true");
        texto.setAttribute("aria-activedescendant", lis[i].id);
        lis[i].scrollIntoView({ block: "nearest" });
      }
    }

    function escolher(i) {
      var item = itens[i];
      if (!item) return;
      escondido.value = item.id;
      texto.value = item.texto;
      caixa.classList.add("escolhido");
      fechar();
    }

    function desenhar(termo) {
      lista.innerHTML = "";
      if (!itens.length) {
        var vazio = document.createElement("li");
        vazio.className = "ac-vazio";
        vazio.textContent = "Nada encontrado para “" + termo + "”.";
        lista.appendChild(vazio);
        if (urlCriar) {
          var criar = document.createElement("li");
          criar.className = "ac-vazio ac-criar";
          var link = document.createElement("a");
          var destino = new URL(urlCriar, window.location.href);
          destino.searchParams.set("nome", termo);
          link.href = destino.pathname + destino.search;
          link.textContent = "Cadastrar “" + termo + "”";
          criar.appendChild(link);
          lista.appendChild(criar);
        }
      }
      itens.forEach(function (item, i) {
        var li = document.createElement("li");
        li.id = idLista + "-" + i;
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", "false");
        li.setAttribute("data-indice", i);
        var t = document.createElement("span");
        t.className = "ac-texto";
        t.textContent = item.texto;
        li.appendChild(t);
        if (item.extra) {
          var e = document.createElement("span");
          e.className = "ac-extra";
          e.textContent = item.extra;
          li.appendChild(e);
        }
        if (item.codigo) {
          var c = document.createElement("span");
          c.className = "ac-codigo";
          c.textContent = item.codigo;
          li.appendChild(c);
        }
        li.addEventListener("mousedown", function (ev) {
          ev.preventDefault(); // não deixa o campo perder o foco antes de escolher
          escolher(i);
        });
        lista.appendChild(li);
      });
      lista.hidden = false;
      texto.setAttribute("aria-expanded", "true");
      ativo = -1;
    }

    function buscar() {
      var termo = texto.value.trim();
      if (termo.length < 2 && !/^#?\d+$/.test(termo)) { fechar(); return; }
      var meu = ++pedido;
      fetch(url + "?q=" + encodeURIComponent(termo), { headers: { Accept: "application/json" } })
        .then(function (r) { return r.ok ? r.json() : []; })
        .then(function (dados) {
          if (meu !== pedido) return; // chegou depois de uma busca mais nova
          itens = dados;
          desenhar(termo);
        })
        .catch(function () { fechar(); });
    }

    texto.addEventListener("input", function () {
      escondido.value = "";
      caixa.classList.remove("escolhido");
      clearTimeout(espera);
      espera = setTimeout(buscar, 180);
    });

    texto.addEventListener("keydown", function (ev) {
      if (lista.hidden) {
        if (ev.key === "ArrowDown" && texto.value.trim()) { buscar(); ev.preventDefault(); }
        return;
      }
      if (ev.key === "ArrowDown") { marcar(Math.min(ativo + 1, itens.length - 1)); ev.preventDefault(); }
      else if (ev.key === "ArrowUp") { marcar(Math.max(ativo - 1, 0)); ev.preventDefault(); }
      else if (ev.key === "Enter") {
        if (ativo >= 0) { escolher(ativo); ev.preventDefault(); }
        else if (itens.length === 1) { escolher(0); ev.preventDefault(); }
      }
      else if (ev.key === "Escape") { fechar(); }
    });

    texto.addEventListener("blur", function () { setTimeout(fechar, 120); });

    // Não deixa enviar o formulário com texto digitado mas sem escolher da lista
    var form = caixa.closest("form");
    if (form) {
      form.addEventListener("submit", function (ev) {
        if (texto.value.trim() && !escondido.value) {
          ev.preventDefault();
          texto.focus();
          if (lista.hidden) buscar();
          caixa.classList.add("pendente");
          texto.setAttribute("aria-invalid", "true");
          var aviso = caixa.querySelector(".erro-campo") || document.createElement("p");
          aviso.className = "erro-campo";
          aviso.textContent = "Escolha uma das sugestões da lista.";
          caixa.appendChild(aviso);
        }
      });
      texto.addEventListener("input", function () {
        texto.removeAttribute("aria-invalid");
        var aviso = caixa.querySelector(".erro-campo");
        if (aviso) aviso.remove();
      });
    }
  }

  document.querySelectorAll("[data-autocomplete]").forEach(iniciarAutocomplete);

  /* -----------------------------------------------------------
     Confirmação antes de ações que apagam dados em cascata
     ----------------------------------------------------------- */
  document.querySelectorAll("form[data-confirmar]").forEach(function (form) {
    form.addEventListener("submit", function (ev) {
      if (!window.confirm(form.getAttribute("data-confirmar"))) ev.preventDefault();
    });
  });

  /* -----------------------------------------------------------
     Legenda com o SQL executado: botão fechar e tecla Esc
     ----------------------------------------------------------- */
  var legenda = document.getElementById("legenda");
  if (legenda) {
    var fecharLegenda = function () {
      legenda.hidden = true;
      document.getElementById("conteudo").classList.remove("com-legenda");
    };
    legenda.querySelector("[data-fechar]").addEventListener("click", fecharLegenda);
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && !legenda.hidden && !document.querySelector(".ac-lista:not([hidden])")) fecharLegenda();
    });
  }

  /* -----------------------------------------------------------
     Copiar SQL
     ----------------------------------------------------------- */
  document.querySelectorAll("[data-copiar]").forEach(function (botao) {
    botao.addEventListener("click", function () {
      var alvo = document.getElementById(botao.getAttribute("data-copiar"));
      if (!alvo || !navigator.clipboard) return;
      navigator.clipboard.writeText(alvo.textContent).then(function () {
        var original = botao.textContent;
        botao.textContent = "SQL copiado";
        setTimeout(function () { botao.textContent = original; }, 1600);
      });
    });
  });

  /* -----------------------------------------------------------
     Cargo: mostra o campo "Outro cargo" só quando escolhido
     ----------------------------------------------------------- */
  document.querySelectorAll("select[data-outro]").forEach(function (sel) {
    var campo = document.getElementById(sel.getAttribute("data-outro"));
    if (!campo) return;
    function atualizar() { campo.hidden = sel.value !== "outro"; }
    sel.addEventListener("change", atualizar);
    atualizar();
  });

  /* Checkbox que mostra/esconde um campo (ex.: biografia do ator) */
  document.querySelectorAll("input[data-mostra]").forEach(function (chk) {
    var campo = document.getElementById(chk.getAttribute("data-mostra"));
    if (!campo) return;
    function atualizar() { campo.hidden = !chk.checked; }
    chk.addEventListener("change", atualizar);
    atualizar();
  });

  /* -----------------------------------------------------------
     Console SQL: exemplos e Ctrl+Enter
     ----------------------------------------------------------- */
  var areaSql = document.getElementById("sql");
  document.querySelectorAll("[data-preencher]").forEach(function (botao) {
    botao.addEventListener("click", function () {
      if (!areaSql) return;
      areaSql.value = botao.getAttribute("data-preencher");
      areaSql.focus();
    });
  });
  if (areaSql) {
    areaSql.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) {
        ev.preventDefault();
        areaSql.form.requestSubmit();
      }
    });
  }

  /* -----------------------------------------------------------
     Painel: linhas das chaves estrangeiras entre as tabelas
     ----------------------------------------------------------- */
  var mapa = document.getElementById("mapa");
  var dadosLigacoes = document.getElementById("ligacoes");
  if (mapa && dadosLigacoes) {
    var svg = mapa.querySelector(".mapa-linhas");
    var ligacoes = JSON.parse(dadosLigacoes.textContent);
    var NS = "http://www.w3.org/2000/svg";

    function caixaDe(nome) {
      var el = document.getElementById("no-" + nome);
      var m = mapa.getBoundingClientRect();
      var r = el.getBoundingClientRect();
      return { x: r.left - m.left, y: r.top - m.top, w: r.width, h: r.height };
    }

    function caminho(a, b) {
      // a = tabela com a chave estrangeira, b = tabela referenciada
      var ax = a.x + a.w / 2, ay = a.y + a.h / 2, bx = b.x + b.w / 2, by = b.y + b.h / 2;
      var mesmaLinha = Math.abs(ay - by) < 4;
      var mesmaColuna = Math.abs(ax - bx) < 4;
      var x1, y1, x2, y2;
      if (mesmaLinha) {
        x1 = ax < bx ? a.x + a.w : a.x; y1 = ay;
        x2 = ax < bx ? b.x - 2 : b.x + b.w + 2; y2 = by;
        return "M" + x1 + " " + y1 + "L" + x2 + " " + y2;
      }
      if (mesmaColuna) {
        x1 = ax; y1 = ay < by ? a.y + a.h : a.y;
        x2 = bx; y2 = ay < by ? b.y - 2 : b.y + b.h + 2;
        return "M" + x1 + " " + y1 + "L" + x2 + " " + y2;
      }
      // diagonal: sai pela borda de cima/baixo e chega pela lateral ou pela borda
      x1 = ax + (bx > ax ? a.w / 4 : -a.w / 4);
      y1 = ay > by ? a.y : a.y + a.h;
      x2 = bx + (ax > bx ? b.w / 4 : -b.w / 4);
      y2 = ay > by ? b.y + b.h + 2 : b.y - 2;
      var meio = (y1 + y2) / 2;
      return "M" + x1 + " " + y1 + "C" + x1 + " " + meio + " " + x2 + " " + meio + " " + x2 + " " + y2;
    }

    function desenharLinhas() {
      svg.querySelectorAll("path.ligacao").forEach(function (p) { p.remove(); });
      if (getComputedStyle(svg).display === "none") return;
      ligacoes.forEach(function (par) {
        var p = document.createElementNS(NS, "path");
        p.setAttribute("d", caminho(caixaDe(par[0]), caixaDe(par[1])));
        p.setAttribute("class", "ligacao");
        p.setAttribute("marker-end", "url(#seta)");
        p.setAttribute("data-par", par[0] + ">" + par[1]);
        svg.appendChild(p);
      });
    }

    function destacar(no, ligar) {
      var pares = (no.getAttribute("data-ligacoes") || "").trim().split(/\s+/);
      pares.forEach(function (par) {
        var p = svg.querySelector('path[data-par="' + par + '"]');
        if (p) p.classList.toggle("ativa", ligar);
      });
    }

    mapa.querySelectorAll(".no").forEach(function (no) {
      no.addEventListener("mouseenter", function () { destacar(no, true); });
      no.addEventListener("mouseleave", function () { destacar(no, false); });
      no.addEventListener("focus", function () { destacar(no, true); });
      no.addEventListener("blur", function () { destacar(no, false); });
    });

    desenharLinhas();
    window.addEventListener("resize", desenharLinhas);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(desenharLinhas);
  }
})();
