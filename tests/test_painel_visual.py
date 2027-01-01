"""Painel visual interativo (MCP App) da cidade fiscal, issue #18.

O painel lê exatamente os campos das respostas textuais de
``cartao_do_cidadao``, ``o_que_mudou_no_bimestre`` e
``custo_da_camara_cidade`` (receita, saúde/educação por habitante,
mínimos só do Anexo 14, mediana de pares, função Legislativa,
fonte, período, denominadores, parcialidade e cartão copiável) —
os testes cobrem o registro MCP Apps (``_meta.ui.resourceUri`` +
recurso ``ui://``), o documento autossuficiente, o fallback textual
completo e a renderização quando há Node disponível. Nenhuma
chamada sai para a internet e nenhum cliente MCP Apps real é
provado aqui: essa limitação fica declarada.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from siconfi_mcp import consultas, painel, server
from siconfi_mcp.cliente import ClienteSiconfi

from test_custo_da_camara_cidade import transporte_camara
from test_mvp import transporte_falso

HOJE = dt.date(2026, 12, 26)


def _cliente(transporte=transporte_falso):
    return ClienteSiconfi(transporte=transporte, cache_segundos=0)


def _cartao():
    return consultas.cartao_do_cidadao(
        codigo_ibge="3205309", ano=2025, incluir_pares=False,
        cliente=_cliente(), hoje=HOJE,
    )


def _mudou():
    return consultas.o_que_mudou_no_bimestre(
        codigo_ibge="3205309", ano=2025, bimestre=6,
        incluir_pares=False, cliente=_cliente(), hoje=HOJE,
    )


def _camara():
    return consultas.custo_da_camara_cidade(
        codigo_ibge="3205309", ano=2025, incluir_pares=False,
        cliente=_cliente(transporte_camara), hoje=HOJE,
    )


def _nao_entregue():
    def transporte(url, params):
        if "/entes" in url:
            return transporte_falso(url, params)
        return {"items": [], "hasMore": False}

    return consultas.cartao_do_cidadao(
        codigo_ibge="3205309", ano=2025, bimestre=6,
        cliente=_cliente(transporte), hoje=HOJE,
    )


def test_registro_mcp_apps_nas_tres_ferramentas_e_no_recurso() -> None:
    ferramentas = {
        f.name: f for f in asyncio.run(server.mcp.list_tools())
    }
    for nome in (
        "cartao_do_cidadao",
        "o_que_mudou_no_bimestre",
        "custo_da_camara_cidade",
    ):
        assert ferramentas[nome].meta == {
            "ui": {"resourceUri": "ui://siconfi/cidade-fiscal.html"}
        }
    # Só as três ferramentas do painel declaram interface.
    com_painel = {nome for nome, f in ferramentas.items() if f.meta}
    assert com_painel == {
        "cartao_do_cidadao",
        "o_que_mudou_no_bimestre",
        "custo_da_camara_cidade",
    }

    recursos = asyncio.run(server.mcp.list_resources())
    assert len(recursos) == 1
    recurso = recursos[0]
    assert str(recurso.uri) == painel.URI_PAINEL
    assert recurso.mime_type == "text/html;profile=mcp-app"
    assert recurso.meta == painel.META_RECURSO_PAINEL

    conteudos = asyncio.run(server.mcp.read_resource(painel.URI_PAINEL))
    assert len(conteudos) == 1
    assert conteudos[0].mime_type == "text/html;profile=mcp-app"
    assert conteudos[0].content.startswith("<!DOCTYPE html>")


def test_documento_do_painel_protocolo_seletores_e_acessibilidade() -> None:
    html = painel.html_painel("0.0.0-teste")
    # Protocolo MCP Apps: handshake, entrada, resultado e chamadas.
    for trecho in (
        '"ui/initialize"',
        '"ui/notifications/initialized"',
        '"ui/notifications/tool-input"',
        '"ui/notifications/tool-result"',
        '"tools/call"',
        '"cartao_do_cidadao"',
        '"o_que_mudou_no_bimestre"',
        '"custo_da_camara_cidade"',
        "structuredContent",
        "cartao_compartilhavel",
        "minimos_educacao_saude",
        "comparacao_cidades_mesmo_porte",
        "custo_legislativa",
        "parcial_motivos",
    ):
        assert trecho in html
    # Seletores rotulados e operáveis por teclado, copiar e vazio.
    for trecho in (
        '<label for="cidade">',
        '<label for="uf">',
        '<label for="ano">',
        '<label for="bimestre">',
        'id="copiar"',
        "Copiar cartão textual",
        "Período não",
        "ausência não é zero",
        'aria-live="polite"',
        ":focus-visible",
        "prefers-color-scheme: dark",
        # Variação com palavra e sinal, nunca só por cor.
        '"queda de "',
        '"alta de "',
        "só do Anexo 14",
        "não é fechamento do ano",
        "dado autodeclarado pelo ente",
        "não é ranking de gestão",
        "resposta textual continua completa",
    ):
        assert trecho in html
    # Documento autossuficiente: nenhum script/estilo/fonte externos.
    assert "<script src" not in html
    assert "<link" not in html
    assert "@import" not in html
    assert "url(" not in html
    texto = html.lower()
    for proibido in (
        "recomendamos", "recomendo", "vote em", "melhor gestão",
        "pior gestão", "gasto excessivo", "irregularidade comprovada",
        "vale a pena", "imperdível", "aproveite",
    ):
        assert proibido not in texto


def test_fallback_textual_completo_sem_painel() -> None:
    # Sem cliente MCP Apps, as ferramentas devolvem tudo em texto.
    cartao = _cartao()
    for campo in (
        "arrecadacao", "saude_e_educacao", "minimos_educacao_saude",
        "comparacao_cidades_mesmo_porte", "cartao_compartilhavel",
        "fonte", "periodo", "populacao",
    ):
        assert campo in cartao
    mudou = _mudou()
    for campo in (
        "indicadores", "minimos_educacao_saude",
        "comparacao_cidades_mesmo_porte", "cartao_compartilhavel",
        "linha_do_tempo_markdown", "fonte",
    ):
        assert campo in mudou
    camara = _camara()
    for campo in (
        "custo_legislativa", "evolucao",
        "evolucao_bimestres_do_exercicio",
        "comparacao_cidades_mesmo_porte", "cartao_compartilhavel",
        "fonte", "denominador",
    ):
        assert campo in camara
    nao_entregue = _nao_entregue()
    assert nao_entregue["entregue"] is False
    assert nao_entregue["cartao_compartilhavel"]


@pytest.mark.skipif(shutil.which("node") is None, reason="sem Node no ambiente")
def test_renderizacao_do_painel_com_node(tmp_path: Path) -> None:
    """Executa o script do painel com DOM mínimo nos quatro estados."""
    html = painel.html_painel("0.0.0-teste")
    script = re.search(r"<script>(.*?)</script>", html, re.S).group(1)
    cartao = _cartao()
    mudou = _mudou()
    camara = _camara()
    nao_entregue = _nao_entregue()
    erro = consultas.custo_da_camara_cidade(
        nome="Santa Rita", cliente=_cliente(), hoje=HOJE
    )
    dados = {
        "cartao": cartao, "mudou": mudou, "camara": camara,
        "nao_entregue": nao_entregue, "erro": erro,
    }
    driver = r"""
var elementos = {};
function elemento(id) {
  if (!elementos[id]) {
    elementos[id] = {
      id: id, innerHTML: "", textContent: "", value: "", disabled: false,
      style: {}, options: [{value:"0"},{value:"6"}],
      addEventListener: function () {}, focus: function () {},
      select: function () {}, setAttribute: function () {}
    };
  }
  return elementos[id];
}
var document = {
  getElementById: elemento,
  createElement: function () { return elemento("criado" + Math.random()); },
  documentElement: { scrollWidth: 600, scrollHeight: 800,
                     setAttribute: function () {} },
  body: { appendChild: function () {}, removeChild: function () {} },
  execCommand: function () { return true; }
};
var mensagens = [];
var window = {
  parent: { postMessage: function (m) { mensagens.push(m); } },
  addEventListener: function () {}
};
var navigator = {};
"""
    driver += script
    driver += r"""
var DADOS = __DADOS__;
var saida = {};
["cartao", "mudou", "camara", "nao_entregue", "erro"].forEach(function (chave) {
  renderizar(DADOS[chave]);
  saida[chave] = {
    html: elemento("resultado").innerHTML,
    copiarHabilitado: !elemento("copiar").disabled,
    cartao: cartaoTexto
  };
});
renderizar(extrairDados({ structuredContent: { result: DADOS.camara } }));
saida.estruturado = elemento("resultado").innerHTML;
saida.handshake = mensagens.length && mensagens[0].method;
console.log(JSON.stringify(saida));
"""
    driver = driver.replace("__DADOS__", json.dumps(dados, ensure_ascii=False))
    arquivo = tmp_path / "painel.js"
    arquivo.write_text(driver, encoding="utf-8")
    resultado = subprocess.run(
        ["node", str(arquivo)], capture_output=True, text=True, timeout=30
    )
    assert resultado.returncode == 0, resultado.stderr
    saida = json.loads(resultado.stdout)

    def normalizar(texto: str) -> str:
        return texto.replace("\xa0", " ").replace(" ", " ")

    assert saida["handshake"] == "ui/initialize"
    # structuredContent vem envolvido em {result: {...}} pelo servidor.
    assert "198,92" in normalizar(saida["estruturado"])
    # Cartão: mesmos números da resposta textual, mínimos e fonte.
    html_cartao = normalizar(saida["cartao"]["html"])
    assert "Vitória/ES" in html_cartao
    assert "Arrecadou" in html_cartao
    assert "Mínimos de educação e saúde (só do Anexo 14)" in html_cartao
    assert "dado autodeclarado pelo ente" in html_cartao
    assert saida["cartao"]["copiarHabilitado"] is True
    assert saida["cartao"]["cartao"] == cartao["cartao_compartilhavel"]
    # O que mudou: indicadores acumulados e variação com palavra.
    html_mudou = normalizar(saida["mudou"]["html"])
    assert "O que mudou no bimestre" in html_mudou
    assert "Receita arrecadada acumulada" in html_mudou
    assert "valores nominais" in html_mudou
    assert saida["mudou"]["cartao"] == mudou["cartao_compartilhavel"]
    # Câmara: por habitante, fatia, subfunções e ressalva do salário.
    html_camara = normalizar(saida["camara"]["html"])
    assert "Quanto custa a Câmara Municipal de Vitória/ES" in html_camara
    assert "198,92" in html_camara
    assert "Ação Legislativa" in html_camara
    assert "não é salário" in html_camara
    assert saida["camara"]["cartao"] == camara["cartao_compartilhavel"]
    # Não entregue: estado vazio honesto, sem número inventado.
    html_vazio = normalizar(saida["nao_entregue"]["html"])
    assert "Período não" in html_vazio
    assert "ausência não é zero" in html_vazio
    assert "Arrecadou" not in html_vazio
    # Erro ambíguo: candidatos nomeados, sem copiar.
    html_erro = normalizar(saida["erro"]["html"])
    assert "Sem número neste recorte" in html_erro
    assert "Santa Rita" in html_erro
    assert saida["erro"]["copiarHabilitado"] is False
    assert saida["erro"]["cartao"] == ""
