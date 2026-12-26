"""Testes offline de dependencia_transferencias, sobre as fixtures do MVP.

Vitória/ES 2025, bimestre 6: receita exceto intra de R$ 3.638.758.479,68,
transferências correntes de R$ 1.467.803.500,39 e de capital de
R$ 4.716.927,01. Nenhuma chamada sai para a internet.
"""

from __future__ import annotations

import copy
import datetime as dt

from siconfi_mcp import consultas, exportacao
from siconfi_mcp.cliente import ClienteSiconfi, ErroFonte

from test_mvp import transporte_falso

HOJE = dt.date(2026, 12, 26)
TOTAL_EXCETO_INTRA = 3638758479.68
TRANSF_CORRENTES = 1467803500.39
TRANSF_CAPITAL = 4716927.01
PROPRIA = 1451483083.94 + 118701707.31 + 431340157.41 + 3998359.9 + 67918981.29


def _cliente(transporte=transporte_falso):
    return ClienteSiconfi(transporte=transporte, cache_segundos=0)


def _sem_contas(*contas: str):
    def transporte(url, params):
        resposta = copy.deepcopy(transporte_falso(url, params))
        if "/rreo" in url:
            resposta["items"] = [
                linha
                for linha in resposta["items"]
                if linha.get("cod_conta") not in contas
            ]
        return resposta

    return transporte


def test_dependencia_vitoria_com_receita_propria_ao_lado() -> None:
    resposta = consultas.dependencia_transferencias(
        codigo_ibge="3205309", ano=2025, cliente=_cliente(), hoje=HOJE
    )
    assert resposta["entregue"] is True and resposta["bimestre"] == 6
    resumo = resposta["resumo"]
    assert resumo["receita_exceto_intra_orcamentarias"] == TOTAL_EXCETO_INTRA
    assert resumo["transferencias_total"] == round(
        TRANSF_CORRENTES + TRANSF_CAPITAL, 2
    )
    assert resumo["percentual_dependencia_transferencias"] == round(
        100 * (TRANSF_CORRENTES + TRANSF_CAPITAL) / TOTAL_EXCETO_INTRA, 2
    )
    assert resumo["receita_propria_soma_grupos_presentes"] == round(PROPRIA, 2)
    assert resumo["percentual_receita_propria"] == round(
        100 * PROPRIA / TOTAL_EXCETO_INTRA, 2
    )
    assert resumo["transferencias_por_habitante"] == round(
        (TRANSF_CORRENTES + TRANSF_CAPITAL) / 331785, 2
    )
    assert resposta["comparabilidade"]["comparavel"] is True
    assert resposta["comparabilidade"]["motivos_recusa_percentual"] == []
    assert "repartição constitucional" in resumo["leitura"]
    assert resposta["cruzamento_sugerido"]["identificador"]["valor"] == "3205309"
    assert resposta["fonte"]["consultas"]
    assert "mesmo recorte" in resposta["fonte"]["metodo"]


def test_origem_com_residuo_declarado() -> None:
    resposta = consultas.dependencia_transferencias(
        codigo_ibge="3205309", ano=2025, cliente=_cliente(), hoje=HOJE
    )
    origens = {o["origem"]: o for o in resposta["transferencias_correntes_por_origem"]}
    assert origens["Da União e de suas entidades"]["valor"] == 543352160.51
    residuo = origens["Origens não detalhadas nas linhas retornadas"]
    assert residuo["valor"] == round(
        TRANSF_CORRENTES - 543352160.51 - 594269894.68, 2
    )
    soma_percentuais = sum(
        o["percentual_das_transferencias_correntes"] for o in origens.values()
    )
    assert abs(soma_percentuais - 100.0) < 0.05


def test_detalhe_12_meses_base_separada() -> None:
    resposta = consultas.dependencia_transferencias(
        codigo_ibge="3205309", ano=2025, cliente=_cliente(), hoje=HOJE
    )
    detalhe = {d["item"]: d for d in resposta["detalhe_ultimos_12_meses"]}
    assert detalhe["Cota-parte do FPM (União)"]["valor_12_meses"] == 416130528.82
    assert detalhe["Cota-parte do ICMS (estado)"]["natureza"] == "transferencia"
    assert detalhe["Transferências do FUNDEB"]["valor_12_meses"] == 346518937.54
    assert detalhe["IPTU"]["natureza"] == "imposto_proprio"
    # Participação só entre as linhas detalhadas da mesma natureza.
    soma_transf = 416130528.82 + 612877455.15 + 346518937.54
    assert detalhe["Cota-parte do FPM (União)"][
        "participacao_entre_as_linhas_detalhadas_da_natureza"
    ] == round(100 * 416130528.82 / soma_transf, 2)
    resumo12 = resposta["resumo_ultimos_12_meses"]
    assert resumo12["soma_transferencias_detalhadas"] == round(soma_transf, 2)
    assert resumo12["soma_impostos_proprios_detalhados"] == round(
        124645887.07 + 975566574.76, 2
    )
    assert resumo12[
        "transferencias_detalhadas_por_real_de_imposto_proprio_detalhado"
    ] == round(soma_transf / (124645887.07 + 975566574.76), 2)
    assert "nem se mistura" in resumo12["base"]
    # Itens que a fixture não traz ficam declarados, fora das somas.
    assert "Cota-parte do IPVA (estado)" in resposta["itens_sem_registro_12_meses"]
    assert "ITBI" in resposta["itens_sem_registro_12_meses"]


def test_conta_ausente_recusa_dependencia_total() -> None:
    resposta = consultas.dependencia_transferencias(
        codigo_ibge="3205309", ano=2025,
        cliente=_cliente(_sem_contas("TransferenciasDeCapital")), hoje=HOJE,
    )
    resumo = resposta["resumo"]
    assert resumo["transferencias_total"] is None
    assert resumo["percentual_dependencia_transferencias"] is None
    # O que é do mesmo recorte continua com percentual.
    assert resumo["percentual_transferencias_correntes"] == round(
        100 * TRANSF_CORRENTES / TOTAL_EXCETO_INTRA, 2
    )
    assert resposta["comparabilidade"]["comparavel"] is False
    assert any(
        "transferências de capital" in m
        for m in resposta["comparabilidade"]["motivos_recusa_percentual"]
    )
    assert resposta["parcial"] is True


def test_sem_denominador_nenhum_percentual() -> None:
    resposta = consultas.dependencia_transferencias(
        codigo_ibge="3205309", ano=2025,
        cliente=_cliente(_sem_contas("ReceitasExcetoIntraOrcamentarias")),
        hoje=HOJE,
    )
    resumo = resposta["resumo"]
    assert resumo["receita_exceto_intra_orcamentarias"] is None
    assert resumo["percentual_dependencia_transferencias"] is None
    assert resumo["percentual_receita_propria"] is None
    # Valores absolutos do recorte seguem apresentados.
    assert resumo["transferencias_total"] == round(
        TRANSF_CORRENTES + TRANSF_CAPITAL, 2
    )
    assert all(
        c["percentual_do_total_exceto_intra"] is None
        for c in resposta["composicao"]
    )
    assert resposta["comparabilidade"]["comparavel"] is False


def test_grupo_proprio_ausente_recusa_percentual_propria() -> None:
    resposta = consultas.dependencia_transferencias(
        codigo_ibge="3205309", ano=2025,
        cliente=_cliente(_sem_contas("ReceitaPatrimonial")), hoje=HOJE,
    )
    resumo = resposta["resumo"]
    assert resumo["percentual_receita_propria"] is None
    assert resumo["receita_propria_por_habitante"] is None
    assert "Receita patrimonial" in resposta["grupos_sem_registro"]
    # A dependência, com contas presentes, continua comparável.
    assert resumo["percentual_dependencia_transferencias"] is not None


def test_periodo_nao_entregue_sem_percentual() -> None:
    def transporte(url, params):
        if "/entes" in url:
            return transporte_falso(url, params)
        return {"items": [], "hasMore": False}

    resposta = consultas.dependencia_transferencias(
        codigo_ibge="3205309", ano=2025, bimestre=6,
        cliente=_cliente(transporte), hoje=HOJE,
    )
    assert resposta["entregue"] is False
    assert "resumo" not in resposta
    assert any("Ausência não é zero" in a for a in resposta["alertas"])


def test_anexo03_indisponivel_e_parcial_declarado() -> None:
    def transporte(url, params):
        if "/rreo" in url and params.get("no_anexo") == "RREO-Anexo 03":
            raise ErroFonte("falha simulada")
        return transporte_falso(url, params)

    resposta = consultas.dependencia_transferencias(
        codigo_ibge="3205309", ano=2025, cliente=_cliente(transporte), hoje=HOJE
    )
    assert resposta["parcial"] is True
    assert "detalhe_ultimos_12_meses" not in resposta
    assert resposta["resumo"]["percentual_dependencia_transferencias"] is not None
    assert any("Anexo 03" in f for f in resposta["falhas_parciais"])


def test_nome_ambiguo_e_validacao() -> None:
    cliente = _cliente()
    ambiguo = consultas.dependencia_transferencias(
        nome="Santa Rita", cliente=cliente, hoje=HOJE
    )
    assert "erro" in ambiguo and len(ambiguo["candidatos"]) == 2
    assert "erro" in consultas.dependencia_transferencias(
        codigo_ibge="3205309", bimestre=7, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.dependencia_transferencias(
        codigo_ibge="3205309", ano=2027, cliente=cliente, hoje=HOJE
    )


def test_exportacao_markdown_e_csv() -> None:
    resposta = consultas.dependencia_transferencias(
        codigo_ibge="3205309", ano=2025, cliente=_cliente(), hoje=HOJE
    )
    markdown = exportacao.exportar(
        "dependencia_transferencias",
        {"codigo_ibge": "3205309", "ano": 2025},
        resposta,
        "markdown",
    )
    assert markdown["parcial"] is False
    assert "dependência de transferências" in markdown["conteudo"]
    assert "Fonte oficial:" in markdown["conteudo"]
    csv = exportacao.exportar(
        "dependencia_transferencias",
        {"codigo_ibge": "3205309", "ano": 2025},
        resposta,
        "csv",
    )
    assert csv["conteudo"].startswith("# Fonte oficial:")
    for secao in ("Resumo", "Composicao", "Detalhe ultimos 12 meses"):
        assert secao in csv["conteudo"]
