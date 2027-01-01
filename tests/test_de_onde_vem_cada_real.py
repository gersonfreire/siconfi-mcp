"""Testes offline de de_onde_vem_cada_real (issue #19).

Vitória/ES 2025, 6º bimestre, sobre as fixtures do MVP: receita
exceto intra de R$ 3.638.758.479,68. A fixture não traz três grupos
de capital (alienação, amortizações e outras receitas de capital),
então a fatia das demais receitas de capital é recusada e o
resíduo para fechar R$ 100 é declarado sem dono. Nenhuma chamada
sai para a internet.
"""

from __future__ import annotations

import copy
import datetime as dt

from siconfi_mcp import consultas, exportacao
from siconfi_mcp.cliente import ClienteSiconfi, ErroFonte

from test_cidades_do_mesmo_porte import transporte as transporte_porte
from test_mvp import transporte_falso

HOJE = dt.date(2026, 12, 26)
TOTAL = 3638758479.68
PROPRIA = 1451483083.94 + 118701707.31 + 431340157.41 + 3998359.9 + 67918981.29
TRANSF_CORRENTES = 1467803500.39
TRANSF_CAPITAL = 4716927.01


def _cliente(transporte=transporte_falso):
    return ClienteSiconfi(transporte=transporte, cache_segundos=0)


def _consultar(**kwargs):
    kwargs.setdefault("codigo_ibge", "3205309")
    kwargs.setdefault("ano", 2025)
    kwargs.setdefault("incluir_pares", False)
    return consultas.de_onde_vem_cada_real(
        cliente=_cliente(), hoje=HOJE, **kwargs
    )


def test_fatias_de_cada_100_sem_dupla_contagem() -> None:
    resposta = _consultar()
    assert resposta["entregue"] is True and resposta["bimestre"] == 6
    fatias = {f["fatia"]: f for f in resposta["fatias_de_cada_100_reais"]}
    assert fatias["receita_propria"]["valor"] == round(PROPRIA, 2)
    assert fatias["receita_propria"]["de_cada_100_reais"] == round(
        100 * PROPRIA / TOTAL, 2
    )
    assert fatias["receita_propria"]["por_habitante"] == round(
        PROPRIA / 331785, 2
    )
    assert fatias["transferencias_correntes"]["de_cada_100_reais"] == round(
        100 * TRANSF_CORRENTES / TOTAL, 2
    )
    assert fatias["transferencias_de_capital"]["de_cada_100_reais"] == round(
        100 * TRANSF_CAPITAL / TOTAL, 2
    )
    # Grupos de capital ausentes na fixture: fatia recusada, não zero.
    demais = fatias["demais_receitas_de_capital"]
    assert demais["valor"] is None
    assert demais["de_cada_100_reais"] is None
    assert demais["disponivel"] is False
    assert "Alienação de bens" in demais["grupos_sem_registro"]
    # Resíduo declarado sem dono fecha a conta das fatias disponíveis.
    soma = sum(
        f["de_cada_100_reais"]
        for f in fatias.values()
        if f["de_cada_100_reais"] is not None
    )
    assert resposta["soma_das_fatias_disponiveis"] == round(soma, 2)
    assert resposta["residuo_para_100"] == round(100 - soma, 2)
    assert resposta["resumo"]["dependencia_transferencias_percentual"] == round(
        100 * (TRANSF_CORRENTES + TRANSF_CAPITAL) / TOTAL, 2
    )
    assert resposta["denominador"]["receita_exceto_intra_orcamentarias"] == TOTAL
    assert "100 ×" in resposta["denominador"]["formula"]
    assert resposta["parcial"] is True
    assert any("resíduo" in alerta for alerta in resposta["alertas"])


def test_cartao_ate_700_caracteres_com_fonte() -> None:
    resposta = _consultar()
    cartao = resposta["cartao_compartilhavel"]
    assert len(cartao) <= 700
    assert "De cada R$ 100" in cartao
    assert "SICONFI" in cartao
    assert "não é auditoria" in cartao
    assert "github.com/gersonfreire/siconfi-mcp" in cartao
    assert resposta["fatias_csv"].startswith("fatia,nome,valor")
    assert "receita_propria" in resposta["fatias_csv"]
    assert len(resposta["roteiro_audiencia_publica"]) == 3
    assert all(
        item["ponto_a_esclarecer"]
        for item in resposta["roteiro_audiencia_publica"]
    )


def test_detalhe_12_meses_base_separada() -> None:
    resposta = _consultar()
    detalhe = {d["item"]: d for d in resposta["detalhe_ultimos_12_meses"]}
    assert detalhe["IPTU"]["valor_12_meses"] == 124645887.07
    assert detalhe["Cota-parte do FPM (União)"]["natureza"] == "transferencia"
    assert detalhe["Transferências do FUNDEB"]["por_habitante"] == round(
        346518937.54 / 331785, 2
    )
    assert "Cota-parte do IPVA (estado)" in resposta[
        "itens_sem_registro_12_meses"
    ]
    assert "nem se mistura" in resposta["base_detalhe_12_meses"]
    assert "saúde não é detalhada" in resposta["base_detalhe_12_meses"]
    origens = {
        o["origem"]: o
        for o in resposta["transferencias_correntes_por_origem"]
    }
    assert origens["Da União e de suas entidades"]["de_cada_100_reais"] == round(
        100 * 543352160.51 / TOTAL, 2
    )
    assert "Origens não detalhadas nas linhas retornadas" in origens


def test_evolucao_mesmo_bimestre_e_quebra_populacional() -> None:
    resposta = _consultar(anos_evolucao=3)
    evolucao = resposta["evolucao"]
    assert [p["exercicio"] for p in evolucao] == [2023, 2024, 2025]
    assert all(p["entregue"] for p in evolucao)
    assert all(p["bimestre"] == 6 for p in evolucao)
    # População da fixture muda de patamar em 2024 (369.534 → 331.785).
    assert evolucao[1]["quebra_populacional_suspeita"] is True
    assert any("patamar" in alerta for alerta in resposta["alertas"])
    variacao = evolucao[2]["variacao_pontos_percentuais_vs_anterior"]
    assert variacao["receita_propria"] == 0.0
    assert evolucao[2]["dependencia_transferencias_percentual"] == round(
        100 * (TRANSF_CORRENTES + TRANSF_CAPITAL) / TOTAL, 2
    )


def test_evolucao_ano_sem_entrega_fica_fora_nomeado() -> None:
    def transporte(url, params):
        if "/extrato_entregas" in url and int(params["an_referencia"]) == 2024:
            return {"items": [], "hasMore": False}
        return transporte_falso(url, params)

    resposta = consultas.de_onde_vem_cada_real(
        codigo_ibge="3205309", ano=2025, anos_evolucao=3,
        incluir_pares=False, cliente=_cliente(transporte), hoje=HOJE,
    )
    ponto_2024 = resposta["evolucao"][1]
    assert ponto_2024["entregue"] is False
    assert "de_cada_100_reais" not in ponto_2024
    assert "ausência não é zero" in ponto_2024["motivo"]
    # Variação de 2025 compara com 2023, o ponto entregue anterior.
    assert resposta["evolucao"][2]["exercicio_anterior_comparado"] == 2023
    assert resposta["parcial"] is True


def test_periodo_nao_entregue_sem_fatia() -> None:
    def transporte(url, params):
        if "/entes" in url:
            return transporte_falso(url, params)
        return {"items": [], "hasMore": False}

    resposta = consultas.de_onde_vem_cada_real(
        codigo_ibge="3205309", ano=2025, bimestre=6,
        cliente=_cliente(transporte), hoje=HOJE,
    )
    assert resposta["entregue"] is False
    assert resposta["fatias_de_cada_100_reais"] == []
    assert any("Ausência não é zero" in a for a in resposta["alertas"])
    assert len(resposta["cartao_compartilhavel"]) <= 700


def test_receita_parcial_grupo_proprio_ausente() -> None:
    def transporte(url, params):
        resposta = copy.deepcopy(transporte_falso(url, params))
        if "/rreo" in url:
            resposta["items"] = [
                linha
                for linha in resposta["items"]
                if linha.get("cod_conta") != "ReceitaPatrimonial"
            ]
        return resposta

    resposta = consultas.de_onde_vem_cada_real(
        codigo_ibge="3205309", ano=2025, incluir_pares=False,
        cliente=_cliente(transporte), hoje=HOJE,
    )
    fatias = {f["fatia"]: f for f in resposta["fatias_de_cada_100_reais"]}
    assert fatias["receita_propria"]["de_cada_100_reais"] is None
    assert "Receita patrimonial" in fatias["receita_propria"][
        "grupos_sem_registro"
    ]
    # Transferências, do mesmo recorte, continuam com fatia.
    assert fatias["transferencias_correntes"]["de_cada_100_reais"] is not None
    assert resposta["comparabilidade"]["comparavel"] is True
    assert resposta["parcial"] is True


def test_sem_denominador_nenhuma_fatia() -> None:
    def transporte(url, params):
        resposta = copy.deepcopy(transporte_falso(url, params))
        if "/rreo" in url:
            resposta["items"] = [
                linha
                for linha in resposta["items"]
                if linha.get("cod_conta")
                != "ReceitasExcetoIntraOrcamentarias"
            ]
        return resposta

    resposta = consultas.de_onde_vem_cada_real(
        codigo_ibge="3205309", ano=2025, incluir_pares=False,
        cliente=_cliente(transporte), hoje=HOJE,
    )
    assert all(
        f["de_cada_100_reais"] is None
        for f in resposta["fatias_de_cada_100_reais"]
    )
    assert resposta["resumo"]["dependencia_transferencias_percentual"] is None
    assert resposta["comparabilidade"]["comparavel"] is False


def test_anexo03_indisponivel_e_parcial_declarado() -> None:
    def transporte(url, params):
        if "/rreo" in url and params.get("no_anexo") == "RREO-Anexo 03":
            raise ErroFonte("falha simulada")
        return transporte_falso(url, params)

    resposta = consultas.de_onde_vem_cada_real(
        codigo_ibge="3205309", ano=2025, incluir_pares=False,
        cliente=_cliente(transporte), hoje=HOJE,
    )
    assert resposta["parcial"] is True
    assert "detalhe_ultimos_12_meses" not in resposta
    assert any("Anexo 03" in f for f in resposta["falhas_parciais"])
    assert resposta["resumo"]["dependencia_transferencias_percentual"] is not None


def test_mediana_de_pares_sem_ranking() -> None:
    resposta = consultas.de_onde_vem_cada_real(
        codigo_ibge="3200000", ano=2025, bimestre=6, anos_evolucao=1,
        limite_pares=5, cliente=_cliente(transporte_porte),
        hoje=dt.date(2026, 12, 27),
    )
    comparacao = resposta["comparacao_cidades_mesmo_porte"]
    assert comparacao["comparavel"] is True
    assert comparacao["denominador"]["pares_incluidos"] >= 3
    dependencia = next(
        item
        for item in comparacao["indicadores"]
        if item["indicador"] == "dependencia_transferencias_percentual"
    )
    assert dependencia["mediana_recusada"] is False
    assert dependencia["mediana_pares"] is not None
    assert "diferenca_pontos_percentuais_vs_mediana" in dependencia
    assert "não ranking" in comparacao["leitura"]
    assert comparacao["pares_excluidos_nomeados"]


def test_validacao_e_nome_ambiguo() -> None:
    cliente = _cliente()
    assert "erro" in consultas.de_onde_vem_cada_real(
        codigo_ibge="3205309", bimestre=7, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.de_onde_vem_cada_real(
        codigo_ibge="3205309", anos_evolucao=7, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.de_onde_vem_cada_real(
        codigo_ibge="3205309", limite_pares=21, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.de_onde_vem_cada_real(
        codigo_ibge="3205309", abrangencia="bairro",
        cliente=cliente, hoje=HOJE,
    )
    ambiguo = consultas.de_onde_vem_cada_real(
        nome="Santa Rita", cliente=cliente, hoje=HOJE
    )
    assert "erro" in ambiguo and len(ambiguo["candidatos"]) == 2


def test_exportacao_markdown_e_csv() -> None:
    resposta = _consultar()
    markdown = exportacao.exportar(
        "de_onde_vem_cada_real",
        {"codigo_ibge": "3205309", "ano": 2025},
        resposta,
        "markdown",
    )
    assert "de onde vem cada real" in markdown["conteudo"]
    assert "Fonte oficial:" in markdown["conteudo"]
    csv = exportacao.exportar(
        "de_onde_vem_cada_real",
        {"codigo_ibge": "3205309", "ano": 2025},
        resposta,
        "csv",
    )
    assert csv["conteudo"].startswith("# Fonte oficial:")
    assert "Fatias de cada 100 reais" in csv["conteudo"]


def test_cartao_700_com_fatias_indisponiveis() -> None:
    # Demonstrativo simplificado omite grupos zerados: duas fatias
    # indisponíveis e resíduo não podem estourar o cartão.
    def transporte(url, params):
        resposta = copy.deepcopy(transporte_falso(url, params))
        if "/rreo" in url:
            resposta["items"] = [
                linha
                for linha in resposta["items"]
                if linha.get("cod_conta")
                not in ("ReceitaDeServicos", "OutrasReceitasCorrentes")
            ]
        return resposta

    resposta = consultas.de_onde_vem_cada_real(
        codigo_ibge="3205309", ano=2025, incluir_pares=False,
        cliente=_cliente(transporte), hoje=HOJE,
    )
    assert len(resposta["cartao_compartilhavel"]) <= 700
    assert "indisponível" in resposta["cartao_compartilhavel"]
    assert "SICONFI" in resposta["cartao_compartilhavel"]
