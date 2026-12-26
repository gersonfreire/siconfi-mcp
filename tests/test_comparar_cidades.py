"""Testes offline de comparar_cidades, sobre as fixtures do MVP.

Vitória/ES (demonstrativo padrão, RGF quadrimestral) contra Serra da
Saudade/MG (simplificado, RGF semestral): mesmo exercício e bimestre,
valores da Serra escalados e percentuais da LRF os medidos no spike
(pessoal 38,14%, dívida −28,54%). Nenhuma chamada sai para a internet.
"""

from __future__ import annotations

import copy
import datetime as dt

from siconfi_mcp import consultas, exportacao
from siconfi_mcp.cliente import ClienteSiconfi

from test_mvp import ENTES, _extrato_vitoria, transporte_falso

HOJE = dt.date(2026, 12, 26)


def _transporte(url, params):
    resposta = copy.deepcopy(transporte_falso(url, params))
    if int(params.get("id_ente") or 0) == 3166600 and ("/rreo" in url or "/rgf" in url):
        for linha in resposta["items"]:
            linha["populacao"] = 836
            if isinstance(linha.get("valor"), (int, float)):
                linha["valor"] = linha["valor"] / 1000
            if linha.get("cod_conta") == "DespesaTotalComPessoalDemonstrativoSimplificado" and linha.get("coluna") == "% SOBRE A RCL AJUSTADA":
                linha["valor"] = 38.14
            if linha.get("cod_conta") == "DividaConsolidadaLiquidaDemonstrativoSimplificado" and linha.get("coluna") == "% SOBRE A RCL AJUSTADA":
                linha["valor"] = -28.54
    return resposta


def _cliente(transporte=_transporte):
    return ClienteSiconfi(transporte=transporte, cache_segundos=0)


def test_comparar_mesmo_recorte_com_percentual_e_limites() -> None:
    resposta = consultas.comparar_cidades(
        ["Vitória/ES", "Serra da Saudade/MG"], ano=2025, bimestre=6,
        cliente=_cliente(), hoje=HOJE,
    )
    assert resposta["exercicio"] == 2025 and resposta["bimestre"] == 6
    comparabilidade = resposta["comparabilidade"]
    assert comparabilidade["comparavel"] is True
    assert comparabilidade["comparavel_per_capita"] is True
    # Q3 e S2 terminam os dois em 31/12: limites comparáveis, tipo declarado.
    assert comparabilidade["comparavel_limites_lrf"] is True
    assert any("simplificado" in d for d in comparabilidade["diferencas_declaradas"])
    assert any("portes muito diferentes" in d for d in comparabilidade["diferencas_declaradas"])

    vitoria, serra = resposta["cidades"]
    assert vitoria["entregue"] is True and serra["entregue"] is True
    assert serra["simplificado"] is True
    assert serra["populacao"] == 836
    saude = next(f for f in serra["funcoes"] if f["funcao"] == "Saúde")
    assert saude["liquidada_por_habitante"] == round(471857624.14 / 1000 / 836, 2)
    assert serra["limites_lrf"]["periodicidade"] == "S"
    assert serra["limites_lrf"]["fim_do_periodo"] == "2025-12-31"
    assert vitoria["limites_lrf"]["fim_do_periodo"] == "2025-12-31"
    entregas_serra = {e["relatorio"]: e for e in serra["entregas"]}
    assert entregas_serra["RGF"]["ultimo_periodo_entregue"] == 2
    assert entregas_serra["RGF"]["situacao_ultimo_periodo"] == "retificado"
    assert len(resposta["cruzamentos_sugeridos"]) == 2

    diferenca = resposta["diferencas_vs_base"][0]
    assert diferenca["cidade"] == "Serra da Saudade"
    assert diferenca["receita_diferenca_percentual_vs_base"] == -99.9
    esperado_per_capita = round(
        100 * ((3786072168.87 / 1000 / 836) - (3786072168.87 / 331785))
        / (3786072168.87 / 331785),
        2,
    )
    # Per capita usa a população declarada de cada cidade, já arredondada.
    assert abs(
        diferenca["receita_por_habitante_diferenca_percentual_vs_base"]
        - esperado_per_capita
    ) < 0.1
    assert diferenca["pessoal_diferenca_pontos_percentuais_vs_base"] == round(
        38.14 - 41.17, 2
    )
    assert diferenca["divida_diferenca_pontos_percentuais_vs_base"] == round(
        -28.54 - (-40.26), 2
    )
    assert resposta["fonte"]["consultas"]
    assert "sem ranking" in resposta["fonte"]["metodo"]


def test_sem_ano_vale_recorte_comum_mais_recente() -> None:
    resposta = consultas.comparar_cidades(
        ["3205309", "3166600"], cliente=_cliente(), hoje=HOJE
    )
    # O extrato falso entrega tudo também em 2026.
    assert resposta["exercicio"] == 2026 and resposta["bimestre"] == 6
    assert resposta["comparabilidade"]["comparavel"] is True


def test_recorte_nao_entregue_recusa_percentual() -> None:
    def transporte(url, params):
        resposta = _transporte(url, params)
        if "/extrato_entregas" in url and int(params["id_ente"]) == 3166600:
            resposta["items"] = [
                linha for linha in resposta["items"]
                if not (
                    linha["entregavel"].startswith("Relatório Resumido")
                    and linha["periodo"] > 4
                )
                and not (
                    linha["entregavel"].startswith("Relatório de Gestão")
                    and linha["periodo"] > 1
                )
            ]
        return resposta

    resposta = consultas.comparar_cidades(
        ["3205309", "3166600"], ano=2025, bimestre=6,
        cliente=_cliente(transporte), hoje=HOJE,
    )
    comparabilidade = resposta["comparabilidade"]
    assert comparabilidade["comparavel"] is False
    assert comparabilidade["comparavel_limites_lrf"] is False
    assert any("Serra da Saudade" in m for m in comparabilidade["motivos_recusa"])
    assert resposta["diferencas_vs_base"] == []
    serra = resposta["cidades"][1]
    assert serra["entregue"] is False
    assert "receita_arrecadada" not in serra
    assert resposta["parcial"] is True
    assert any("recusada" in a for a in resposta["alertas"])

    exportado = exportacao.exportar(
        "comparar_cidades", {"ano": 2025, "bimestre": 6}, resposta, "markdown"
    )
    assert exportado["parcial"] is True
    assert "Serra da Saudade" in exportado["conteudo"]


def test_esferas_diferentes_recusam_percentual() -> None:
    def transporte(url, params):
        if "/extrato_entregas" in url and int(params["id_ente"]) == 32:
            linhas = _extrato_vitoria(int(params["an_referencia"]))
            for linha in linhas:
                linha["instituicao"] = "Governo do Estado do Espírito Santo"
                linha["cod_ibge"] = 32
            return {"items": linhas, "hasMore": False}
        return _transporte(url, params)

    resposta = consultas.comparar_cidades(
        ["3205309", "32"], ano=2025, bimestre=6,
        cliente=_cliente(transporte), hoje=HOJE,
    )
    assert resposta["comparabilidade"]["comparavel"] is False
    assert any(
        "esferas diferentes" in m
        for m in resposta["comparabilidade"]["motivos_recusa"]
    )
    assert resposta["diferencas_vs_base"] == []
    # Os valores de cada ente continuam, com o recorte declarado.
    assert all(c["entregue"] for c in resposta["cidades"])


def test_validacao_de_entrada() -> None:
    cliente = _cliente()
    assert "erro" in consultas.comparar_cidades(["3205309"], cliente=cliente, hoje=HOJE)
    assert "erro" in consultas.comparar_cidades(
        ["3205309", "Vitória/ES"], cliente=cliente, hoje=HOJE
    )
    ambiguo = consultas.comparar_cidades(
        ["Santa Rita", "3205309"], cliente=cliente, hoje=HOJE
    )
    assert "erro" in ambiguo and len(ambiguo["candidatos"]) == 2
    assert "erro" in consultas.comparar_cidades(
        ["3205309", "3166600"], bimestre=7, cliente=cliente, hoje=HOJE
    )


def test_exportacao_csv_com_secoes() -> None:
    resposta = consultas.comparar_cidades(
        ["3205309", "3166600"], ano=2025, bimestre=6,
        cliente=_cliente(), hoje=HOJE,
    )
    exportado = exportacao.exportar(
        "comparar_cidades",
        {"cidades": ["3205309", "3166600"], "ano": 2025, "bimestre": 6},
        resposta,
        "csv",
    )
    assert exportado["parcial"] is False
    conteudo = exportado["conteudo"]
    assert conteudo.startswith("# Fonte oficial:")
    assert "secao" in conteudo.splitlines()[5] or "secao," in conteudo
    for secao in ("Resumo por cidade", "Funcoes por cidade", "Diferencas vs base"):
        assert secao in conteudo
    assert "Serra da Saudade" in conteudo


def test_entes_fixture_intactos() -> None:
    # A fixture compartilhada não pode ser mutada pela escala da Serra.
    assert ENTES[0]["populacao"] == 343378
