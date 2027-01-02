"""Testes offline de para_onde_foi_cada_real (issue #20).

Vitória/ES 2025, 6º bimestre, sobre as fixtures do MVP acrescidas das
linhas de natureza da despesa conferidas na API real em 02/01/2027:
despesa liquidada exceto intra de R$ 3.303.986.871,85, sem linha de
inversões financeiras (como na fonte). Nenhuma chamada sai para a
internet.
"""

from __future__ import annotations

import copy
import datetime as dt

from siconfi_mcp import consultas, exportacao
from siconfi_mcp.cliente import ClienteSiconfi

from test_cidades_do_mesmo_porte import transporte as transporte_porte
from test_mvp import transporte_falso

HOJE = dt.date(2026, 12, 26)
TOTAL = 3303986871.85
FOLHA = 1518275435.86
CUSTEIO = 1125614723.66
INVESTIMENTO = 570344512.75
DIVIDA = 33658771.64 + 56093427.94
COLUNA = "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (h)"

NATUREZA_VITORIA = [
    ("DespesasCorrentes", 2677548931.16),
    ("PessoalEEncargosSociais", FOLHA),
    ("JurosEEncargosDaDivida", 33658771.64),
    ("OutrasDespesasCorrentes", CUSTEIO),
    ("DespesasDeCapital", 626437940.69),
    ("Investimentos", INVESTIMENTO),
    ("AmortizacaoDaDivida", 56093427.94),
]


def _linha_natureza(cod_conta, valor, populacao=331785):
    return {
        "exercicio": 2025, "periodo": 6, "periodicidade": "B",
        "instituicao": "Prefeitura Municipal de Vitória - ES",
        "cod_ibge": 3205309, "uf": "ES", "populacao": populacao,
        "esfera": "M", "rotulo": "Padrão", "cod_conta": cod_conta,
        "conta": cod_conta, "coluna": COLUNA, "valor": valor,
    }


def transporte_com_natureza(url, params):
    resposta = copy.deepcopy(transporte_falso(url, params))
    if "/rreo" in url and params.get("no_anexo") == "RREO-Anexo 01":
        populacao = next(
            (linha.get("populacao") for linha in resposta["items"]),
            331785,
        )
        resposta["items"] += [
            _linha_natureza(conta, valor, populacao)
            for conta, valor in NATUREZA_VITORIA
        ]
    return resposta


def _cliente(transporte=transporte_com_natureza):
    return ClienteSiconfi(transporte=transporte, cache_segundos=0)


def _consultar(**kwargs):
    kwargs.setdefault("codigo_ibge", "3205309")
    kwargs.setdefault("ano", 2025)
    kwargs.setdefault("incluir_pares", False)
    return consultas.para_onde_foi_cada_real(
        cliente=_cliente(), hoje=HOJE, **kwargs
    )


def test_fatias_de_cada_100_sem_dupla_contagem() -> None:
    resposta = _consultar()
    assert resposta["entregue"] is True and resposta["bimestre"] == 6
    fatias = {f["fatia"]: f for f in resposta["fatias_de_cada_100_reais"]}
    assert fatias["folha_de_pagamento"]["valor"] == FOLHA
    assert fatias["folha_de_pagamento"]["de_cada_100_reais"] == round(
        100 * FOLHA / TOTAL, 2
    )
    assert fatias["custeio"]["de_cada_100_reais"] == round(
        100 * CUSTEIO / TOTAL, 2
    )
    assert fatias["investimento"]["valor"] == INVESTIMENTO
    assert fatias["investimento"]["por_habitante"] == round(
        INVESTIMENTO / 331785, 2
    )
    assert fatias["divida"]["valor"] == round(DIVIDA, 2)
    # Inversões sem registro: declaradas, fatia sai com investimentos.
    assert fatias["investimento"]["componentes_sem_registro"] == [
        "InversoesFinanceiras"
    ]
    assert fatias["investimento"]["disponivel"] is True
    assert resposta["residuo_para_100"] == 0.0
    assert resposta["denominador"][
        "despesa_liquidada_exceto_intra_orcamentarias"
    ] == TOTAL
    assert "100 ×" in resposta["denominador"]["formula"]
    assert all(c["confere"] for c in resposta["conferencias"])
    assert resposta["resumo"]["correntes_de_cada_100_reais"] == round(
        100 * 2677548931.16 / TOTAL, 2
    )
    # Folha do Anexo 01 não é a despesa com pessoal da LRF.
    assert any("não a despesa com pessoal da LRF" in r for r in resposta["ressalvas"])
    assert any("Inversões financeiras sem registro" in a for a in resposta["alertas"])


def test_cartao_ate_700_caracteres_com_fonte() -> None:
    resposta = _consultar()
    cartao = resposta["cartao_compartilhavel"]
    assert len(cartao) <= 700
    assert "De cada R$ 100" in cartao
    assert "folha de pagamento" in cartao
    assert "SICONFI" in cartao
    assert "não é auditoria" in cartao
    assert "github.com/gersonfreire/siconfi-mcp" in cartao
    assert resposta["fatias_csv"].startswith("fatia,nome,valor")
    assert "folha_de_pagamento" in resposta["fatias_csv"]
    assert len(resposta["roteiro_audiencia_publica"]) == 3
    assert all(
        item["ponto_a_esclarecer"]
        for item in resposta["roteiro_audiencia_publica"]
    )


def test_evolucao_mesmo_bimestre_e_quebra_populacional() -> None:
    resposta = _consultar(anos_evolucao=3)
    evolucao = resposta["evolucao"]
    assert [p["exercicio"] for p in evolucao] == [2023, 2024, 2025]
    assert all(p["entregue"] for p in evolucao)
    assert evolucao[-1]["de_cada_100_reais"]["folha_de_pagamento"] == round(
        100 * FOLHA / TOTAL, 2
    )
    assert evolucao[-1][
        "variacao_pontos_percentuais_vs_anterior"
    ]["investimento"] == 0.0
    # População da fixture cai de 369.534 (2023) para 331.785 (2024).
    assert evolucao[1].get("quebra_populacional_suspeita") is True


def test_conta_ausente_recusa_fatia_e_residuo_declarado() -> None:
    def transporte(url, params):
        resposta = transporte_com_natureza(url, params)
        if "/rreo" in url:
            resposta["items"] = [
                linha
                for linha in resposta["items"]
                if linha.get("cod_conta") != "OutrasDespesasCorrentes"
            ]
        return resposta

    resposta = consultas.para_onde_foi_cada_real(
        codigo_ibge="3205309", ano=2025, incluir_pares=False,
        cliente=_cliente(transporte), hoje=HOJE,
    )
    fatias = {f["fatia"]: f for f in resposta["fatias_de_cada_100_reais"]}
    assert fatias["custeio"]["valor"] is None
    assert fatias["custeio"]["de_cada_100_reais"] is None
    assert fatias["custeio"]["disponivel"] is False
    assert resposta["residuo_para_100"] == round(
        100 * CUSTEIO / TOTAL, 2
    )
    assert resposta["parcial"] is True
    assert len(resposta["cartao_compartilhavel"]) <= 700
    assert "indisponível" in resposta["cartao_compartilhavel"]


def test_sem_denominador_sem_fatia() -> None:
    def transporte(url, params):
        resposta = transporte_com_natureza(url, params)
        if "/rreo" in url:
            resposta["items"] = [
                linha
                for linha in resposta["items"]
                if linha.get("cod_conta")
                != "DespesasExcetoIntraOrcamentarias"
            ]
        return resposta

    resposta = consultas.para_onde_foi_cada_real(
        codigo_ibge="3205309", ano=2025, incluir_pares=False,
        cliente=_cliente(transporte), hoje=HOJE,
    )
    assert all(
        f["de_cada_100_reais"] is None
        for f in resposta["fatias_de_cada_100_reais"]
    )
    # Valor absoluto continua mostrado; fatia é que é recusada.
    fatias = {f["fatia"]: f for f in resposta["fatias_de_cada_100_reais"]}
    assert fatias["folha_de_pagamento"]["valor"] == FOLHA
    assert resposta["residuo_para_100"] is None


def test_periodo_nao_entregue_sem_fatia() -> None:
    def transporte(url, params):
        resposta = copy.deepcopy(transporte_com_natureza(url, params))
        if "/extrato_entregas" in url:
            resposta["items"] = [
                linha
                for linha in resposta["items"]
                if not (
                    linha.get("entregavel", "").startswith(
                        "Relatório Resumido"
                    )
                    and linha.get("periodo") == 6
                )
            ]
        return resposta

    resposta = consultas.para_onde_foi_cada_real(
        codigo_ibge="3205309", ano=2025, bimestre=6,
        incluir_pares=False, cliente=_cliente(transporte), hoje=HOJE,
    )
    assert resposta["entregue"] is False
    assert resposta["fatias_de_cada_100_reais"] == []
    assert "Ausência não é zero" in resposta["alertas"][0]
    assert len(resposta["cartao_compartilhavel"]) <= 700


def _transporte_porte_com_natureza(url, params):
    resposta = copy.deepcopy(transporte_porte(url, params))
    if "/rreo" in url and params.get("no_anexo") == "RREO-Anexo 01":
        codigo = int(params.get("id_ente") or 0)
        liquidada = next(
            (
                linha["valor"]
                for linha in resposta["items"]
                if linha.get("cod_conta") == "TotalDespesas"
                and linha.get("coluna") == COLUNA
            ),
            None,
        )
        if liquidada:
            exceto = liquidada * 0.99
            folha_pct = 40 + (codigo % 5)
            investimento_pct = 20 - (codigo % 7)
            populacao = next(
                (linha.get("populacao") for linha in resposta["items"]),
                None,
            )
            for cod_conta, valor in (
                ("DespesasExcetoIntraOrcamentarias", exceto),
                ("PessoalEEncargosSociais", exceto * folha_pct / 100),
                ("OutrasDespesasCorrentes", exceto * 0.35),
                ("JurosEEncargosDaDivida", exceto * 0.01),
                ("Investimentos", exceto * investimento_pct / 100),
                ("AmortizacaoDaDivida", exceto * 0.02),
            ):
                linha = _linha_natureza(cod_conta, valor, populacao)
                linha["cod_ibge"] = codigo
                resposta["items"].append(linha)
    return resposta


def test_mediana_de_pares_sem_ranking() -> None:
    resposta = consultas.para_onde_foi_cada_real(
        codigo_ibge="3200000", ano=2025, bimestre=6, anos_evolucao=1,
        limite_pares=5,
        cliente=_cliente(_transporte_porte_com_natureza),
        hoje=dt.date(2026, 12, 27),
    )
    comparacao = resposta["comparacao_cidades_mesmo_porte"]
    assert comparacao["comparavel"] is True
    assert comparacao["denominador"]["pares_incluidos"] >= 3
    indicadores = {i["indicador"]: i for i in comparacao["indicadores"]}
    assert indicadores["folha_percentual_despesa"]["mediana_recusada"] is False
    assert indicadores["investimento_percentual_despesa"][
        "mediana_pares"
    ] is not None
    assert "diferenca_pontos_percentuais_vs_mediana" in indicadores[
        "investimento_percentual_despesa"
    ]
    assert indicadores["investimento_por_habitante"][
        "mediana_recusada"
    ] is False
    assert "não ranking" in comparacao["leitura"]
    assert comparacao["pares_excluidos_nomeados"]


def test_validacao_e_nome_ambiguo() -> None:
    cliente = _cliente()
    assert "erro" in consultas.para_onde_foi_cada_real(
        codigo_ibge="3205309", bimestre=7, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.para_onde_foi_cada_real(
        codigo_ibge="3205309", anos_evolucao=7, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.para_onde_foi_cada_real(
        codigo_ibge="3205309", limite_pares=21, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.para_onde_foi_cada_real(
        codigo_ibge="3205309", abrangencia="bairro",
        cliente=cliente, hoje=HOJE,
    )
    ambiguo = consultas.para_onde_foi_cada_real(
        nome="Santa Rita", cliente=cliente, hoje=HOJE
    )
    assert "erro" in ambiguo and len(ambiguo["candidatos"]) == 2


def test_exportacao_markdown_e_csv() -> None:
    resposta = _consultar()
    markdown = exportacao.exportar(
        "para_onde_foi_cada_real",
        {"codigo_ibge": "3205309", "ano": 2025},
        resposta,
        "markdown",
    )
    assert "para onde foi cada real" in markdown["conteudo"]
    assert "Fonte oficial:" in markdown["conteudo"]
    csv = exportacao.exportar(
        "para_onde_foi_cada_real",
        {"codigo_ibge": "3205309", "ano": 2025},
        resposta,
        "csv",
    )
    assert csv["conteudo"].startswith("# Fonte oficial:")
    assert "Fatias de cada 100 reais" in csv["conteudo"]
