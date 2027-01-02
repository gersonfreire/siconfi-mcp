"""Testes offline do pacote genérico: exportação, estrela, cruzamento, roteiros."""

from __future__ import annotations

import asyncio

import pytest

from siconfi_mcp import exportacao, server
from siconfi_mcp.fonte import cruzamento_sugerido, montar_fonte


def _resposta(**extra):
    base = {
        "ente": {"nome": "Vitória", "codigo_ibge": "3205309"},
        "funcoes": [
            {"funcao": "Saúde", "valor": 100.5},
            {"funcao": "Educação", "valor": 200.25},
        ],
        "alertas": [],
        "fonte": montar_fonte(exercicio=2025, periodo="6º bimestre"),
    }
    base.update(extra)
    return base


def test_exportacao_markdown_com_fonte_dentro() -> None:
    saida = exportacao.exportar("panorama_fiscal", {"ano": 2025}, _resposta(), "markdown")
    assert saida["formato"] == "markdown"
    assert saida["parcial"] is False
    assert "# SICONFI — panorama fiscal" in saida["conteudo"]
    assert "Fonte oficial: Secretaria do Tesouro Nacional" in saida["conteudo"]
    assert "Exercício: 2025" in saida["conteudo"]
    assert "| Saúde | 100.5 |" in saida["conteudo"] or "Saúde" in saida["conteudo"]


def test_exportacao_csv_com_secao_e_fonte() -> None:
    saida = exportacao.exportar("despesas_por_funcao", {}, _resposta(), "csv")
    linhas = saida["conteudo"].splitlines()
    assert linhas[0].startswith("# Fonte oficial:")
    assert any(linha.startswith("secao,") for linha in linhas)
    assert "100.5" in saida["conteudo"]  # número cru, ponto decimal


def test_exportacao_parcial_sinalizada_dentro_e_fora() -> None:
    resposta = _resposta(falhas_parciais=["RGF não entregue"], alertas=["período parcial"])
    saida = exportacao.exportar("limites_lrf", {}, resposta, "markdown")
    assert saida["parcial"] is True
    assert "Aviso:" in saida["conteudo"]
    assert "RGF não entregue" in saida["conteudo"]
    assert "RGF não entregue" in saida["aviso"]


def test_exportacao_nunca_carrega_pedido_de_estrela() -> None:
    resposta = _resposta(apoio_ao_projeto="dê uma estrela")
    for formato in ("markdown", "csv"):
        saida = exportacao.exportar("panorama_fiscal", {}, resposta, formato)
        assert "estrela" not in saida["conteudo"]
        assert "apoio_ao_projeto" not in saida


def test_formato_desconhecido_erro_claro() -> None:
    with pytest.raises(ValueError):
        exportacao.normalizar_formato("pdf")
    saida = server.cobertura_e_metodologia(formato="pdf")
    assert "erro" in saida and saida["fonte"]["fonte_oficial"]


def test_cobertura_exportavel_pela_ferramenta() -> None:
    saida = server.cobertura_e_metodologia(formato="markdown")
    assert saida["formato"] == "markdown"
    assert "cobertura e metodologia" in saida["conteudo"]
    assert "Fonte oficial" in saida["conteudo"]


def test_pedido_de_estrela_quinta_resposta_uma_vez(monkeypatch) -> None:
    monkeypatch.delenv("SICONFI_PEDIDO_ESTRELA", raising=False)
    server._respostas_por_sessao.clear()
    respostas = [server.cobertura_e_metodologia() for _ in range(7)]
    com_pedido = [i for i, r in enumerate(respostas) if "apoio_ao_projeto" in r]
    assert com_pedido == [4]  # só a quinta
    assert "siconfi-mcp" in respostas[4]["apoio_ao_projeto"]
    assert "apoio_ao_projeto" not in respostas[4]["fonte"]


def test_pedido_de_estrela_desligado_e_exportacao_nao_conta(monkeypatch) -> None:
    monkeypatch.setenv("SICONFI_PEDIDO_ESTRELA", "0")
    server._respostas_por_sessao.clear()
    for _ in range(6):
        assert "apoio_ao_projeto" not in server.cobertura_e_metodologia()

    monkeypatch.delenv("SICONFI_PEDIDO_ESTRELA")
    server._respostas_por_sessao.clear()
    for _ in range(6):
        server.cobertura_e_metodologia(formato="csv")
    # Exportação não contou: a próxima resposta JSON é a primeira da sessão.
    assert "apoio_ao_projeto" not in server.cobertura_e_metodologia()


def test_cruzamento_sugerido_estruturado() -> None:
    cruzamento = cruzamento_sugerido("3205309")
    assert cruzamento["identificador"] == {
        "tipo": "codigo_ibge_municipio",
        "valor": "3205309",
    }
    assert cruzamento["projetos_irmaos"] == [
        "mcp-portal-transparencia",
        "preco-na-bomba-mcp",
        "escola-da-minha-cidade-mcp",
    ]
    assert cruzamento_sugerido("32.053-09")["identificador"]["valor"] == "3205309"


def test_roteiros_registrados() -> None:
    prompts = asyncio.run(server.mcp.list_prompts())
    nomes = {prompt.name for prompt in prompts}
    assert nomes == {
        "panorama_fiscal_da_minha_cidade",
        "saude_e_educacao_por_habitante",
        "limites_da_lrf_e_entregas",
        "dinheiro_federal_na_minha_cidade",
        "orcamento_em_linguagem_simples",
        "para_onde_foi_meu_iptu",
        "pauta_de_audiencia_publica",
        "o_que_mudou_no_bimestre_da_minha_cidade",
        "simulador_do_orcamento_da_minha_cidade",
        "de_onde_vem_cada_real_da_minha_cidade",
        "quanto_custa_a_camara_da_minha_cidade",
        "para_onde_foi_cada_real_da_minha_cidade",
    }
    texto = server.roteiro_panorama("Vitória", "ES")
    assert "panorama_fiscal" in texto
    assert "nunca vira zero" in texto
