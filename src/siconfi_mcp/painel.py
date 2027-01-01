"""Painel visual interativo (MCP App) da cidade fiscal.

Padrão da extensão MCP Apps (``io.modelcontextprotocol/ui``,
especificação 2026-01-26), replicando o painel do projeto irmão
Preço na Bomba: as ferramentas ``cartao_do_cidadao``,
``o_que_mudou_no_bimestre`` e ``custo_da_camara_cidade`` declaram
``_meta.ui.resourceUri`` apontando para o recurso ``ui://`` deste
módulo, servido como ``text/html;profile=mcp-app``. Cliente que
suporta a extensão mostra o painel na conversa; cliente sem suporte
ignora o metadado e a resposta textual continua completa — o painel
lê exatamente os mesmos campos da resposta da ferramenta
(``structuredContent``), sem cálculo paralelo e sem número novo.

O HTML é um documento único e autossuficiente: nenhum recurso
externo, nenhuma chamada de rede própria, nenhum rastreamento. A
conversa com o cliente é JSON-RPC 2.0 sobre ``postMessage``
(``ui/initialize``, ``ui/notifications/initialized``,
``ui/notifications/tool-input``, ``ui/notifications/tool-result``)
e os seletores chamam as próprias ferramentas do servidor via
``tools/call`` pelo cliente. Copiar usa o campo
``cartao_compartilhavel`` como veio, com fonte, período e limites.

Honestidade da fonte também no visual: fonte Tesouro/SICONFI,
período, população/denominadores, parcialidade, mínimos só do
Anexo 14, dado autodeclarado e bimestre intermediário que não é
fechamento ficam visíveis; período não entregue e número ausente
têm estado próprio, sem zero inventado; nenhuma linguagem é
acusatória nem recomenda gestão ou voto, e variação nunca é
transmitida só por cor (sempre com palavra e sinal). Ainda não
provado em cliente MCP Apps real: a renderização é coberta por
testes offline do documento e do contrato de campos.
"""

from __future__ import annotations

URI_PAINEL = "ui://siconfi/cidade-fiscal.html"
MIME_PAINEL = "text/html;profile=mcp-app"

# Metadado da ferramenta: o cliente lê o recurso e o mostra junto do
# resultado. Sem suporte à extensão, o metadado é ignorado.
META_FERRAMENTA_PAINEL = {"ui": {"resourceUri": URI_PAINEL}}

# Metadado do recurso: sem domínios externos (o documento é
# autossuficiente e não busca nada fora), com borda preferida do
# cliente.
META_RECURSO_PAINEL = {
    "ui": {
        "csp": {"connectDomains": [], "resourceDomains": []},
        "prefersBorder": True,
    }
}

_HTML = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SICONFI — minha cidade fiscal</title>
<style>
  :root {
    color-scheme: light dark;
    --fundo: #ffffff; --texto: #14202b; --suave: #42566b;
    --cartao: #f2f6fa; --borda: #b9c9d8; --destaque: #0b4f8a;
    --alerta-fundo: #fdf3d7; --alerta-texto: #5c4300; --foco: #0b4f8a;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --fundo: #10181f; --texto: #eef4f9; --suave: #b8c9d8;
      --cartao: #1a2631; --borda: #3d5468; --destaque: #7db9e8;
      --alerta-fundo: #3a2f10; --alerta-texto: #ffe9a8; --foco: #7db9e8;
    }
  }
  html[data-tema="dark"] {
    --fundo: #10181f; --texto: #eef4f9; --suave: #b8c9d8;
    --cartao: #1a2631; --borda: #3d5468; --destaque: #7db9e8;
    --alerta-fundo: #3a2f10; --alerta-texto: #ffe9a8; --foco: #7db9e8;
  }
  html[data-tema="light"] {
    --fundo: #ffffff; --texto: #14202b; --suave: #42566b;
    --cartao: #f2f6fa; --borda: #b9c9d8; --destaque: #0b4f8a;
    --alerta-fundo: #fdf3d7; --alerta-texto: #5c4300; --foco: #0b4f8a;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 16px; background: var(--fundo); color: var(--texto);
    font: 15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif;
  }
  h1 { font-size: 19px; margin: 0 0 2px; }
  h2 { font-size: 16px; margin: 18px 0 6px; }
  .sub { color: var(--suave); margin: 0 0 14px; }
  form {
    display: flex; flex-wrap: wrap; gap: 10px; align-items: end;
    padding: 12px; border: 1px solid var(--borda); border-radius: 12px;
    background: var(--cartao);
  }
  label { display: flex; flex-direction: column; gap: 4px; font-weight: 600; }
  select, input, button {
    font: inherit; color: var(--texto); background: var(--fundo);
    border: 1px solid var(--borda); border-radius: 8px; padding: 8px 10px;
  }
  input#cidade { min-width: 170px; }
  input#uf { width: 72px; text-transform: uppercase; }
  input#ano { width: 96px; }
  select#bimestre { min-width: 130px; }
  button { cursor: pointer; font-weight: 700; }
  button.primario { background: var(--destaque); color: var(--fundo); border-color: var(--destaque); }
  button[disabled] { opacity: .55; cursor: wait; }
  :focus-visible { outline: 3px solid var(--foco); outline-offset: 2px; }
  .grade {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: 10px; margin-top: 14px;
  }
  .metrica {
    border: 1px solid var(--borda); border-radius: 12px;
    background: var(--cartao); padding: 12px;
  }
  .metrica .rotulo { color: var(--suave); font-size: 13px; font-weight: 700;
    text-transform: uppercase; letter-spacing: .04em; }
  .metrica .valor { font-size: 22px; font-weight: 800; margin: 2px 0; }
  .metrica .detalhe { color: var(--suave); font-size: 13px; }
  .alerta {
    margin-top: 12px; padding: 10px 12px; border-radius: 10px;
    background: var(--alerta-fundo); color: var(--alerta-texto);
    border: 1px solid var(--borda); font-weight: 600;
  }
  .vazio {
    margin-top: 14px; padding: 14px; border: 1px dashed var(--borda);
    border-radius: 12px; background: var(--cartao);
  }
  ul.lista { list-style: none; margin: 0; padding: 0; }
  ul.lista li {
    display: flex; justify-content: space-between; gap: 12px;
    padding: 8px 10px; border-bottom: 1px solid var(--borda);
  }
  .acoes { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 14px; }
  pre {
    white-space: pre-wrap; word-break: break-word; background: var(--cartao);
    border: 1px solid var(--borda); border-radius: 12px; padding: 12px;
  }
  footer { margin-top: 16px; color: var(--suave); font-size: 13px; }
  footer a { color: var(--destaque); }
  .sr-only {
    position: absolute; width: 1px; height: 1px; overflow: hidden;
    clip: rect(0 0 0 0); white-space: nowrap;
  }
</style>
</head>
<body>
<main>
  <h1>SICONFI — minha cidade fiscal</h1>
  <p class="sub">Cartão do cidadão, o que mudou no bimestre e quanto
  custa a Câmara, com fonte, período e denominadores. Dado
  autodeclarado pelo ente ao Tesouro/SICONFI; não é auditoria nem
  tempo real.</p>

  <form id="seletores" aria-label="Escolher cidade e período">
    <label for="cidade">Cidade
      <input id="cidade" name="cidade" type="text" autocomplete="off"
             placeholder="Ex.: Vitória">
    </label>
    <label for="uf">UF
      <input id="uf" name="uf" type="text" maxlength="2" autocomplete="off"
             placeholder="ES">
    </label>
    <label for="ano">Ano
      <input id="ano" name="ano" type="number" min="2000" max="2100"
             placeholder="último">
    </label>
    <label for="bimestre">Bimestre
      <select id="bimestre" name="bimestre">
        <option value="0">Último entregue</option>
        <option value="1">1º bimestre</option>
        <option value="2">2º bimestre</option>
        <option value="3">3º bimestre</option>
        <option value="4">4º bimestre</option>
        <option value="5">5º bimestre</option>
        <option value="6">6º bimestre</option>
      </select>
    </label>
    <button type="submit" class="primario" id="ver-cartao">Cartão do cidadão</button>
    <button type="button" id="ver-mudou">O que mudou no bimestre</button>
    <button type="button" id="ver-camara">Quanto custa a Câmara</button>
  </form>

  <p id="status" class="sr-only" role="status" aria-live="polite"></p>
  <section id="resultado" aria-label="Resultado da consulta">
    <div class="vazio"><strong>Aguardando a consulta…</strong>
    <p>Escolha cidade e período acima, ou peça o cartão na conversa.
    Sem suporte ao painel, a resposta textual continua completa.</p></div>
  </section>

  <div class="acoes">
    <button type="button" id="copiar" disabled>Copiar cartão textual</button>
  </div>

  <footer>
    <p>Fonte: SICONFI (Secretaria do Tesouro Nacional), relatórios
    declarados pelo próprio ente; mínimos de educação e saúde só do
    RREO Anexo 14, e bimestre intermediário não é fechamento do ano.
    Ausência nunca vira zero; mediana de cidades parecidas não é
    ranking de gestão.</p>
    <p><a href="https://gersonfreire.github.io/" target="_blank" rel="noopener">Vitrine do projeto</a>
    · <a href="https://github.com/gersonfreire/siconfi-mcp" target="_blank" rel="noopener">Código e documentação</a></p>
  </footer>
</main>
<script>
"use strict";
var cartaoTexto = "";
var proximoId = 1;
var pendentes = {};
var inicializado = false;

function escapar(texto) {
  return String(texto == null ? "" : texto)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}
function moeda(valor) {
  if (typeof valor !== "number" || !isFinite(valor)) return "indisponível";
  return valor.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}
function pct(valor) {
  if (typeof valor !== "number" || !isFinite(valor)) return "indisponível";
  return valor.toFixed(2).replace(".", ",") + "%";
}
function pctSinal(valor) {
  if (typeof valor !== "number" || !isFinite(valor)) return "indisponível";
  var sinal = valor > 0 ? "+" : "";
  return sinal + valor.toFixed(2).replace(".", ",") + "%";
}
function palavraVariacao(valor) {
  if (typeof valor !== "number" || !isFinite(valor)) return "variação indisponível";
  if (valor < 0) return "queda de " + pctSinal(valor);
  if (valor > 0) return "alta de " + pctSinal(valor);
  return "sem variação (0,00%)";
}
function inteiro(valor) {
  if (typeof valor !== "number" || !isFinite(valor)) return "indisponível";
  return Math.round(valor).toLocaleString("pt-BR");
}
function onde(dados) {
  var ente = dados.ente || {};
  return (ente.nome || "Cidade") + (ente.uf ? "/" + ente.uf : "");
}
function periodo(dados) {
  return dados.periodo || ((dados.bimestre || "?") + "º bimestre de " + (dados.exercicio || "?"));
}

function enviar(mensagem) { window.parent.postMessage(mensagem, "*"); }
function requisitar(metodo, params) {
  return new Promise(function (resolver, rejeitar) {
    var id = proximoId++;
    pendentes[id] = { resolver: resolver, rejeitar: rejeitar };
    enviar({ jsonrpc: "2.0", id: id, method: metodo, params: params || {} });
  });
}
function notificar(metodo, params) {
  enviar({ jsonrpc: "2.0", method: metodo, params: params || {} });
}
function avisarTamanho() {
  if (!inicializado) return;
  notificar("ui/notifications/size-changed", {
    width: document.documentElement.scrollWidth,
    height: document.documentElement.scrollHeight
  });
}
function status(texto) {
  document.getElementById("status").textContent = texto;
}

function extrairDados(resultado) {
  if (!resultado) return null;
  if (resultado.structuredContent) {
    var estruturado = resultado.structuredContent;
    /* O servidor envolve o retorno em { result: { ... } }. */
    if (estruturado.result && typeof estruturado.result === "object") {
      return estruturado.result;
    }
    return estruturado;
  }
  var conteudo = resultado.content || [];
  for (var i = 0; i < conteudo.length; i++) {
    if (conteudo[i] && conteudo[i].type === "text") {
      try { return JSON.parse(conteudo[i].text); } catch (e) { /* segue */ }
    }
  }
  return resultado;
}

function definirCartao(dados) {
  cartaoTexto = (dados && dados.cartao_compartilhavel) || "";
  document.getElementById("copiar").disabled = !cartaoTexto;
}

function alertasHtml(dados) {
  var html = "";
  if (dados.parcial) {
    html += '<p class="alerta" role="note">⚠ Resposta parcial: ' +
      escapar((dados.parcial_motivos || []).join("; ") ||
        "parte dos números está indisponível neste recorte") + "</p>";
  }
  (dados.alertas || []).forEach(function (alerta) {
    html += '<p class="alerta" role="note">⚠ ' + escapar(alerta) + "</p>";
  });
  return html;
}

function fonteHtml(dados) {
  var fonte = dados.fonte || {};
  var html = '<p class="sub">Fonte: ' +
    escapar(fonte.fonte_oficial || "SICONFI (Secretaria do Tesouro Nacional)") +
    " · " + escapar(periodo(dados)) +
    " · dado autodeclarado pelo ente, não é auditoria";
  if (dados.populacao) {
    html += " · população de " + escapar(inteiro(dados.populacao)) +
      " declarada no relatório";
  }
  if (dados.tipo_demonstrativo) {
    html += " · " + escapar(dados.tipo_demonstrativo);
  }
  return html + "</p>";
}

function medianaHtml(comparacao, rotulos) {
  if (!comparacao) return "";
  var html = "<h2>Cidades parecidas (mediana, sem ranking)</h2>";
  var itens = (comparacao.indicadores || []).filter(function (item) {
    return rotulos[item.indicador];
  });
  if (!comparacao.comparavel || !itens.length) {
    var motivo = (comparacao.motivos_recusa || [])[0] ||
      "comparação indisponível neste recorte";
    return html + '<div class="vazio"><strong>Mediana indisponível.</strong><p>' +
      escapar(motivo) + ". Nenhum número é estimado.</p></div>";
  }
  var denominador = comparacao.denominador || {};
  html += '<p class="sub">' + escapar(denominador.pares_incluidos) +
    " pares incluídos de " + escapar(denominador.pares_tentados) +
    " tentados e " + escapar(denominador.candidatos_na_faixa) +
    " candidatos na faixa de população, no mesmo período; " +
    "mediana não é ranking de gestão.</p>";
  html += '<ul class="lista">';
  itens.forEach(function (item) {
    var valor = item.mediana_recusada
      ? "mediana recusada: " + ((item.motivos_recusa || [])[0] || "")
      : (item.unidade && item.unidade.indexOf("%") === 0
          ? pct(item.mediana_pares)
          : moeda(item.mediana_pares) + " por habitante");
    html += "<li><span>" + escapar(rotulos[item.indicador]) +
      " — cidade: " +
      escapar(item.unidade && item.unidade.indexOf("%") === 0
        ? pct(item.valor_cidade)
        : moeda(item.valor_cidade)) +
      "</span><strong>mediana " + escapar(valor) + "</strong></li>";
  });
  return html + "</ul>";
}

function minimosHtml(minimos) {
  if (!minimos || !minimos.length) return "";
  var html = "<h2>Mínimos de educação e saúde (só do Anexo 14)</h2>" +
    '<ul class="lista">';
  minimos.forEach(function (minimo) {
    var atual = minimo.atual || minimo;
    var valor = atual.disponivel
      ? pct(atual.percentual_aplicado_ate_bimestre) +
        " aplicado (mínimo do ano: " +
        pct(atual.percentual_minimo_exercicio) + ")"
      : "indisponível neste recorte; ausência não é zero";
    html += "<li><span>" + escapar(atual.minimo) + "</span><strong>" +
      escapar(valor) + "</strong></li>";
    if (atual.leitura) {
      html += "<li><span>" + escapar(atual.leitura) + "</span></li>";
    }
  });
  html += "</ul>";
  html += '<p class="sub">Mínimo é do exercício inteiro: percentual ' +
    "de bimestre intermediário é acompanhamento, não fechamento " +
    "do ano.</p>";
  return html;
}

function renderizarErro(dados) {
  definirCartao(null);
  var html = '<div class="vazio" role="note"><strong>Sem número neste recorte.</strong><p>' +
    escapar(dados.erro) + "</p>";
  var candidatos = dados.candidatos || [];
  if (candidatos.length) {
    html += "<p>Candidatos com esse nome: " + escapar(candidatos.map(
      function (c) { return c.nome + "/" + (c.uf || "") + " (" + c.codigo_ibge + ")"; }
    ).join(", ")) + ". Escolha pelo código IBGE na conversa.</p>";
  }
  html += "<p>Nenhum valor é estimado; ausência nunca vira zero.</p></div>";
  document.getElementById("resultado").innerHTML = html;
  status("Sem número neste recorte. " + dados.erro);
}

function renderizarNaoEntregue(dados) {
  definirCartao(dados);
  var html = "<h2>" + escapar(dados.titulo || onde(dados)) + "</h2>";
  html += fonteHtml(dados);
  html += '<div class="vazio" role="note"><strong>Período não ' +
    "entregue.</strong><p>Sem entrega registrada no extrato, " +
    "nenhum número fiscal é apresentado para este período — " +
    "ausência não é zero.</p>";
  var entregues = dados.periodos_entregues || [];
  if (entregues.length) {
    html += "<p>Bimestres entregues neste exercício: " +
      escapar(entregues.map(function (p) { return p + "º"; }).join(", ")) +
      ".</p>";
  }
  html += "</div>" + alertasHtml(dados);
  document.getElementById("resultado").innerHTML = html;
  status("Período não entregue em " + onde(dados) + ".");
}

function metrica(rotulo, valor, detalhe) {
  return '<div class="metrica"><div class="rotulo">' + escapar(rotulo) +
    '</div><div class="valor">' + escapar(valor) + "</div>" +
    '<div class="detalhe">' + escapar(detalhe || "") + "</div></div>";
}

function renderizarCartao(dados) {
  definirCartao(dados);
  var arrecadacao = dados.arrecadacao || {};
  var areas = dados.saude_e_educacao || {};
  var html = "<h2>O orçamento de " + escapar(onde(dados)) +
    " em linguagem simples</h2>";
  html += fonteHtml(dados);
  html += '<div class="grade">';
  html += metrica("Arrecadou",
    arrecadacao.disponivel ? moeda(arrecadacao.valor) : "indisponível",
    arrecadacao.disponivel
      ? moeda(arrecadacao.por_habitante) + " por habitante"
      : (arrecadacao.motivo_curto || "ausência não é zero"));
  ["saude", "educacao"].forEach(function (chave) {
    var area = areas[chave] || {};
    html += metrica(area.area || chave,
      area.disponivel ? moeda(area.por_habitante) : "indisponível",
      area.disponivel
        ? "por habitante · " + moeda(area.liquidada) +
          " liquidados no total"
        : (area.motivo_curto || "ausência não é zero"));
  });
  html += "</div>";
  html += minimosHtml(dados.minimos_educacao_saude);
  html += medianaHtml(dados.comparacao_cidades_mesmo_porte, {
    receita_por_habitante: "Arrecadação por habitante",
    saude_por_habitante: "Saúde por habitante",
    educacao_por_habitante: "Educação por habitante"
  });
  html += alertasHtml(dados);
  document.getElementById("resultado").innerHTML = html;
  status("Cartão do cidadão de " + onde(dados) + " atualizado.");
}

function renderizarMudou(dados) {
  definirCartao(dados);
  var html = "<h2>O que mudou no bimestre — " + escapar(onde(dados)) + "</h2>";
  html += fonteHtml(dados);
  html += '<p class="sub">Valores acumulados de janeiro até o ' +
    "bimestre, comparados com o mesmo bimestre do ano anterior " +
    "(valores nominais, sem correção monetária). Variação é fato " +
    "a perguntar, sem acusação.</p>";
  html += '<ul class="lista">';
  (dados.indicadores || []).forEach(function (indicador) {
    var variacao = indicador.vs_mesmo_bimestre_ano_anterior || {};
    var detalhe;
    if (typeof variacao.diferenca_percentual === "number") {
      detalhe = palavraVariacao(variacao.diferenca_percentual) +
        " contra " + ((variacao.base || {}).rotulo || "o ano anterior");
    } else {
      detalhe = "comparação recusada: " +
        ((variacao.motivos_recusa || [])[0] ||
          variacao.percentual_omitido_motivo ||
          "sem base comparável");
    }
    html += "<li><span>" + escapar(indicador.indicador_nome) +
      "<br>" + escapar(detalhe) + "</span><strong>" +
      escapar(moeda(indicador.valor_atual)) + "</strong></li>";
  });
  html += "</ul>";
  html += minimosHtml(dados.minimos_educacao_saude);
  html += medianaHtml(dados.comparacao_cidades_mesmo_porte, {
    receita_por_habitante: "Arrecadação por habitante",
    saude_por_habitante: "Saúde por habitante",
    educacao_por_habitante: "Educação por habitante"
  });
  html += alertasHtml(dados);
  document.getElementById("resultado").innerHTML = html;
  status("O que mudou no bimestre em " + onde(dados) + " atualizado.");
}

function renderizarCamara(dados) {
  definirCartao(dados);
  var custo = dados.custo_legislativa || {};
  var html = "<h2>Quanto custa a " +
    escapar(dados.poder_legislativo || "Câmara Municipal") + " de " +
    escapar(onde(dados)) + "</h2>";
  html += fonteHtml(dados);
  html += '<div class="grade">';
  html += metrica("Função Legislativa por habitante",
    custo.disponivel ? moeda(custo.por_habitante) : "indisponível",
    custo.disponivel
      ? moeda(custo.liquidada) + " liquidados no período"
      : (custo.motivo_curto || "ausência não é zero"));
  html += metrica("Fatia da despesa liquidada",
    custo.disponivel
      ? pct(custo.percentual_do_total_liquidada_exceto_intra)
      : "indisponível",
    "sobre a despesa liquidada exceto intra-orçamentárias do " +
    "mesmo Anexo 02");
  html += metrica("Despesa liquidada total por habitante",
    moeda(custo.total_liquidada_por_habitante),
    "todas as funções, mesmo período e população");
  html += "</div>";
  if ((custo.subfuncoes || []).length) {
    html += "<h2>Por subfunção (já dentro da função, sem somar)</h2>" +
      '<ul class="lista">';
    custo.subfuncoes.forEach(function (sub) {
      html += "<li><span>" + escapar(sub.subfuncao) + "</span><strong>" +
        escapar(moeda(sub.liquidada)) + " · " +
        escapar(pct(sub.percentual_da_funcao_legislativa)) +
        " da função</strong></li>";
    });
    html += "</ul>";
  }
  html += '<p class="sub">Função Legislativa não é salário ' +
    "individual de vereador nem o repasse (duodécimo) do período, " +
    "e não é comparada com teto constitucional aqui.</p>";
  html += medianaHtml(dados.comparacao_cidades_mesmo_porte, {
    legislativa_por_habitante: "Legislativa por habitante",
    legislativa_percentual_despesa: "Legislativa na despesa liquidada"
  });
  html += alertasHtml(dados);
  document.getElementById("resultado").innerHTML = html;
  status("Custo da Câmara de " + onde(dados) + " atualizado.");
}

function renderizar(dados) {
  if (!dados) return;
  if (dados.erro) { renderizarErro(dados); }
  else if (dados.conteudo && dados.formato) {
    definirCartao(null);
    document.getElementById("resultado").innerHTML =
      "<pre>" + escapar(dados.conteudo) + "</pre>";
    status("Exportação recebida.");
  }
  else if (dados.entregue === false) { renderizarNaoEntregue(dados); }
  else if (dados.custo_legislativa) { renderizarCamara(dados); }
  else if (dados.indicadores && dados.periodos_comparados) {
    renderizarMudou(dados);
  } else { renderizarCartao(dados); }
  avisarTamanho();
}

function preencherSeletores(argumentos) {
  if (!argumentos) return;
  if (argumentos.nome) document.getElementById("cidade").value = argumentos.nome;
  if (argumentos.uf) document.getElementById("uf").value = argumentos.uf;
  if (argumentos.ano) document.getElementById("ano").value = argumentos.ano;
  if (argumentos.bimestre) {
    document.getElementById("bimestre").value = String(argumentos.bimestre);
  }
}

function chamarFerramenta(nome) {
  var cidade = document.getElementById("cidade").value.trim();
  var uf = document.getElementById("uf").value.trim().toUpperCase();
  if (!cidade) {
    renderizarErro({ erro: "Informe a cidade para ver o painel." });
    document.getElementById("cidade").focus();
    return;
  }
  var argumentos = { nome: cidade, incluir_pares: true };
  if (uf) argumentos.uf = uf;
  var ano = parseInt(document.getElementById("ano").value, 10);
  if (ano) argumentos.ano = ano;
  var bimestre = parseInt(document.getElementById("bimestre").value, 10);
  if (bimestre) argumentos.bimestre = bimestre;
  var botoes = [document.getElementById("ver-cartao"),
                document.getElementById("ver-mudou"),
                document.getElementById("ver-camara")];
  botoes.forEach(function (b) { b.disabled = true; });
  status("Consultando o SICONFI…");
  return requisitar("tools/call", { name: nome, arguments: argumentos })
    .then(function (resultado) { renderizar(extrairDados(resultado)); })
    .catch(function (erro) {
      renderizarErro({ erro: "A consulta pelo painel falhou (" +
        ((erro && erro.message) || erro) +
        "). A resposta textual da ferramenta continua valendo." });
    })
    .then(function () { botoes.forEach(function (b) { b.disabled = false; }); });
}

document.getElementById("seletores").addEventListener("submit", function (evento) {
  evento.preventDefault();
  chamarFerramenta("cartao_do_cidadao");
});
document.getElementById("ver-mudou").addEventListener("click", function () {
  chamarFerramenta("o_que_mudou_no_bimestre");
});
document.getElementById("ver-camara").addEventListener("click", function () {
  chamarFerramenta("custo_da_camara_cidade");
});
document.getElementById("copiar").addEventListener("click", function () {
  if (!cartaoTexto) return;
  function feito() { status("Cartão textual copiado, com fonte, período e limites."); }
  function manual() {
    var area = document.createElement("textarea");
    area.value = cartaoTexto;
    area.setAttribute("readonly", "");
    area.style.position = "absolute"; area.style.left = "-9999px";
    document.body.appendChild(area);
    area.select();
    try { document.execCommand("copy"); feito(); }
    catch (e) { status("Não deu para copiar automaticamente; o cartão textual está na resposta da ferramenta."); }
    document.body.removeChild(area);
  }
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(cartaoTexto).then(feito, manual);
  } else { manual(); }
});

window.addEventListener("message", function (evento) {
  var mensagem = evento.data;
  if (!mensagem || mensagem.jsonrpc !== "2.0") return;
  if (mensagem.id != null && pendentes[mensagem.id]) {
    var pendente = pendentes[mensagem.id];
    delete pendentes[mensagem.id];
    if (mensagem.error) pendente.rejeitar(mensagem.error);
    else pendente.resolver(mensagem.result);
    return;
  }
  if (mensagem.method === "ui/notifications/tool-input") {
    preencherSeletores(mensagem.params && mensagem.params.arguments);
  } else if (mensagem.method === "ui/notifications/tool-result") {
    var params = mensagem.params || {};
    renderizar(extrairDados(params.result || params));
  } else if (mensagem.method === "ui/notifications/host-context-changed") {
    aplicarTema(mensagem.params && mensagem.params.hostContext);
  }
});

function aplicarTema(contexto) {
  if (contexto && (contexto.theme === "dark" || contexto.theme === "light")) {
    document.documentElement.setAttribute("data-tema", contexto.theme);
  }
}

requisitar("ui/initialize", {
  protocolVersion: "2026-01-26",
  appInfo: { name: "siconfi-cidade-fiscal", version: "__VERSAO__" },
  appCapabilities: {}
}).then(function (resultado) {
  aplicarTema(resultado && resultado.hostContext);
  inicializado = true;
  notificar("ui/notifications/initialized", {});
  avisarTamanho();
}).catch(function () {
  /* Sem cliente MCP Apps, o documento aberto sozinho só mostra os
     seletores; a resposta textual da ferramenta é o caminho completo. */
  status("Painel sem cliente compatível: use a resposta textual da ferramenta.");
});
</script>
</body>
</html>
"""


def html_painel(versao: str) -> str:
    """Documento do painel com a versão do servidor no ``ui/initialize``."""
    return _HTML.replace("__VERSAO__", versao)
