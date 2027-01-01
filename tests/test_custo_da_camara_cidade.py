"""Testes offline de custo_da_camara_cidade (issue #16).

Vitória/ES 2025, 6º bimestre, sobre as fixtures do MVP com a
função Legislativa acrescentada ao Anexo 02: liquidada de
R$ 66 milhões no acumulado do ano (R$ 11 milhões por bimestre),
subfunções Ação Legislativa e Controle Externo somando a função
sem dupla contagem. Nenhuma chamada sai para a internet; a
conferência contra a API real está registrada no CHANGELOG.
"""

from __future__ import annotations

import copy
import datetime as dt

from siconfi_mcp import consultas, exportacao
from siconfi_mcp.cliente import ClienteSiconfi, ErroFonte

from test_cidades_do_mesmo_porte import CIDADES
from test_cidades_do_mesmo_porte import transporte as transporte_porte
from test_mvp import POP_POR_ANO, transporte_falso

HOJE = dt.date(2026, 12, 26)
TOTAL = 3303986871.85
POPULACAO = 331785


def _linhas_legislativa(base, liquidada, populacao):
    rotulo = "Total das Despesas Exceto Intra-Orçamentárias"
    linhas = []
    for conta, valor in (
        ("Legislativa", liquidada),
        ("Ação Legislativa", liquidada * 50 / 66),
        ("Controle Externo", liquidada * 16 / 66),
    ):
        for coluna, montante in (
            ("DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)", valor),
            ("DESPESAS EMPENHADAS ATÉ O BIMESTRE (b)", valor * 1.05),
            ("DOTAÇÃO ATUALIZADA (a)", valor * 1.2),
        ):
            linha = dict(base)
            linha.update(
                conta=conta, coluna=coluna, valor=montante,
                rotulo=rotulo, populacao=populacao,
            )
            linhas.append(linha)
    return linhas


def transporte_camara(url, params):
    resposta = copy.deepcopy(transporte_falso(url, params))
    if "/rreo" in url and params.get("no_anexo") == "RREO-Anexo 02":
        ano = int(params["an_exercicio"])
        bimestre = int(params["nr_periodo"])
        for linha in resposta["items"]:
            linha["populacao"] = POP_POR_ANO.get(ano, POPULACAO)
        resposta["items"] += _linhas_legislativa(
            resposta["items"][0],
            11_000_000.0 * bimestre,
            POP_POR_ANO.get(ano, POPULACAO),
        )
    return resposta


def _cliente(transporte=transporte_camara):
    return ClienteSiconfi(transporte=transporte, cache_segundos=0)


def _consultar(**kwargs):
    kwargs.setdefault("codigo_ibge", "3205309")
    kwargs.setdefault("ano", 2025)
    kwargs.setdefault("incluir_pares", False)
    return consultas.custo_da_camara_cidade(
        cliente=_cliente(), hoje=HOJE, **kwargs
    )


def test_custo_por_habitante_e_participacao() -> None:
    resposta = _consultar()
    assert resposta["entregue"] is True and resposta["bimestre"] == 6
    assert resposta["poder_legislativo"] == "Câmara Municipal"
    custo = resposta["custo_legislativa"]
    assert custo["disponivel"] is True
    assert custo["liquidada"] == 66_000_000.0
    assert custo["por_habitante"] == round(66_000_000 / POPULACAO, 2)
    assert custo["percentual_do_total_liquidada_exceto_intra"] == round(
        100 * 66_000_000 / TOTAL, 2
    )
    assert resposta["denominador"]["populacao"] == POPULACAO
    assert "÷" in resposta["denominador"]["formula"]
    # Subfunções detalham a função e somam ela, sem dupla contagem.
    subfuncoes = {s["subfuncao"]: s for s in custo["subfuncoes"]}
    assert subfuncoes["Ação Legislativa"]["liquidada"] == 50_000_000.0
    assert subfuncoes["Controle Externo"]["liquidada"] == 16_000_000.0
    assert sum(s["liquidada"] for s in subfuncoes.values()) == 66_000_000.0
    assert "duas vezes" in custo["leitura_subfuncoes"]
    assert "salário" in custo["o_que_e"]
    assert any("teto constitucional" in r for r in resposta["ressalvas"])


def test_cartao_ate_700_caracteres_com_fonte() -> None:
    resposta = _consultar()
    cartao = resposta["cartao_compartilhavel"]
    assert len(cartao) <= 700
    assert "Quanto custa a Câmara Municipal de Vitória/ES" in cartao
    assert "por habitante" in cartao
    assert "SICONFI" in cartao and "não é auditoria" in cartao
    assert "github.com/gersonfreire/siconfi-mcp" in cartao
    assert resposta["evolucao_csv"].startswith("exercicio,bimestre")
    assert len(resposta["roteiro_audiencia_publica"]) == 3
    assert all(
        item["ponto_a_esclarecer"]
        for item in resposta["roteiro_audiencia_publica"]
    )


def test_evolucao_anos_e_bimestres_com_quebra_populacional() -> None:
    resposta = _consultar(anos_evolucao=3)
    evolucao = resposta["evolucao"]
    assert [p["exercicio"] for p in evolucao] == [2023, 2024, 2025]
    assert all(p["entregue"] and p["disponivel"] for p in evolucao)
    # População da fixture muda de patamar em 2024 (369.534 → 331.785).
    assert evolucao[1]["quebra_populacional_suspeita"] is True
    assert any("patamar" in alerta for alerta in resposta["alertas"])
    assert evolucao[2]["variacao_liquidada_percentual_nominal_vs_anterior"] == 0.0

    bimestres = resposta["evolucao_bimestres_do_exercicio"]
    assert [p["bimestre"] for p in bimestres] == [1, 2, 3, 4, 5, 6]
    assert bimestres[0]["liquidada_acumulada"] == 11_000_000.0
    assert bimestres[0]["incremento_liquidada_no_bimestre"] is None
    assert bimestres[5]["liquidada_acumulada"] == 66_000_000.0
    assert bimestres[5]["incremento_liquidada_no_bimestre"] == 11_000_000.0
    assert "acumulado" in bimestres[5]["acumulado"]


def test_evolucao_ano_sem_entrega_fica_fora_nomeado() -> None:
    def transporte(url, params):
        if "/extrato_entregas" in url and int(params["an_referencia"]) == 2024:
            return {"items": [], "hasMore": False}
        return transporte_camara(url, params)

    resposta = consultas.custo_da_camara_cidade(
        codigo_ibge="3205309", ano=2025, anos_evolucao=3,
        incluir_pares=False, cliente=_cliente(transporte), hoje=HOJE,
    )
    ponto_2024 = resposta["evolucao"][1]
    assert ponto_2024["entregue"] is False
    assert "liquidada" not in ponto_2024
    assert "ausência não é zero" in ponto_2024["motivo"]
    assert resposta["evolucao"][2]["exercicio_anterior_comparado"] == 2023
    assert resposta["parcial"] is True


def test_periodo_nao_entregue_sem_custo() -> None:
    def transporte(url, params):
        if "/entes" in url:
            return transporte_falso(url, params)
        return {"items": [], "hasMore": False}

    resposta = consultas.custo_da_camara_cidade(
        codigo_ibge="3205309", ano=2025, bimestre=6,
        cliente=_cliente(transporte), hoje=HOJE,
    )
    assert resposta["entregue"] is False
    assert "custo_legislativa" not in resposta
    assert any("Ausência não é zero" in a for a in resposta["alertas"])
    assert len(resposta["cartao_compartilhavel"]) <= 700


def test_funcao_ausente_nunca_vira_zero() -> None:
    # Fixture do MVP sem a função Legislativa no Anexo 02.
    resposta = consultas.custo_da_camara_cidade(
        codigo_ibge="3205309", ano=2025, incluir_pares=False,
        cliente=_cliente(transporte_falso), hoje=HOJE,
    )
    custo = resposta["custo_legislativa"]
    assert custo["disponivel"] is False
    assert custo["liquidada"] is None
    assert custo["por_habitante"] is None
    assert "ausência nunca vira zero" in custo["motivo_indisponivel"]
    assert resposta["parcial"] is True
    assert "indisponível" in resposta["cartao_compartilhavel"]


def test_sem_denominador_percentual_recusado() -> None:
    def transporte(url, params):
        resposta = copy.deepcopy(transporte_camara(url, params))
        if "/rreo" in url and params.get("no_anexo") == "RREO-Anexo 02":
            resposta["items"] = [
                linha for linha in resposta["items"]
                if not linha["conta"].startswith("DESPESAS (EXCETO")
            ]
        return resposta

    resposta = consultas.custo_da_camara_cidade(
        codigo_ibge="3205309", ano=2025, incluir_pares=False,
        cliente=_cliente(transporte), hoje=HOJE,
    )
    custo = resposta["custo_legislativa"]
    assert custo["liquidada"] == 66_000_000.0
    assert custo["por_habitante"] is not None
    assert custo["percentual_do_total_liquidada_exceto_intra"] is None
    assert "motivo_percentual_indisponivel" in custo
    assert resposta["parcial"] is True


def test_sem_populacao_por_habitante_recusado() -> None:
    def transporte(url, params):
        resposta = copy.deepcopy(transporte_camara(url, params))
        if "/rreo" in url:
            for linha in resposta["items"]:
                linha["populacao"] = 0
        return resposta

    resposta = consultas.custo_da_camara_cidade(
        codigo_ibge="3205309", ano=2025, incluir_pares=False,
        cliente=_cliente(transporte), hoje=HOJE,
    )
    custo = resposta["custo_legislativa"]
    assert custo["liquidada"] == 66_000_000.0
    assert custo["por_habitante"] is None
    assert "motivo_por_habitante_indisponivel" in custo
    assert resposta["parcial"] is True


def test_anexo02_indisponivel_e_parcial_declarado() -> None:
    def transporte(url, params):
        if "/rreo" in url and params.get("no_anexo") == "RREO-Anexo 02":
            raise ErroFonte("falha simulada")
        return transporte_camara(url, params)

    resposta = consultas.custo_da_camara_cidade(
        codigo_ibge="3205309", ano=2025, anos_evolucao=1,
        incluir_pares=False, cliente=_cliente(transporte), hoje=HOJE,
    )
    assert resposta["custo_legislativa"]["disponivel"] is False
    assert resposta["parcial"] is True
    assert any("Anexo 02" in f for f in resposta["falhas_parciais"])


LEGISLATIVA_POR_HABITANTE = {
    3200000: 120, 3200001: 100, 3200004: 140, 3200005: 80,
    3200006: 110, 3200007: 200, 3200008: 90,
}


def transporte_camara_pares(url, params):
    resposta = copy.deepcopy(transporte_porte(url, params))
    if "/rreo" in url and params.get("no_anexo") == "RREO-Anexo 02":
        codigo = int(params["id_ente"])
        if codigo in LEGISLATIVA_POR_HABITANTE and resposta["items"]:
            pop_relatorio = CIDADES[codigo][4]
            liquidada = LEGISLATIVA_POR_HABITANTE[codigo] * (
                pop_relatorio or 120000
            )
            resposta["items"] += _linhas_legislativa(
                resposta["items"][0], liquidada, pop_relatorio
            )
    return resposta


def test_mediana_de_pares_sem_ranking() -> None:
    resposta = consultas.custo_da_camara_cidade(
        codigo_ibge="3200000", ano=2025, bimestre=6, anos_evolucao=1,
        limite_pares=5, cliente=_cliente(transporte_camara_pares),
        hoje=dt.date(2026, 12, 27),
    )
    assert resposta["custo_legislativa"]["por_habitante"] == 120.0
    comparacao = resposta["comparacao_cidades_mesmo_porte"]
    assert comparacao["comparavel"] is True
    assert comparacao["denominador"]["pares_incluidos"] == 5
    indicadores = {
        item["indicador"]: item for item in comparacao["indicadores"]
    }
    por_habitante = indicadores["legislativa_por_habitante"]
    # Sem população do relatório sai do per capita: 4 pares, mediana
    # de 80, 100, 140 e 200.
    assert por_habitante["pares_incluidos_no_indicador"] == 4
    assert por_habitante["mediana_pares"] == 120.0
    assert por_habitante["diferenca_percentual_vs_mediana"] == 0.0
    percentual = indicadores["legislativa_percentual_despesa"]
    assert percentual["valor_cidade"] == 1.5
    assert percentual["mediana_pares"] == 1.38
    assert "diferenca_pontos_percentuais_vs_mediana" in percentual
    assert "não ranking" in comparacao["leitura"]
    assert comparacao["pares_excluidos_nomeados"]
    assert len(resposta["cartao_compartilhavel"]) <= 700
    assert "mediana" in resposta["cartao_compartilhavel"]


def test_estado_e_assembleia_sem_pares() -> None:
    def transporte(url, params):
        resposta = transporte_camara(url, params)
        if "/extrato_entregas" in url:
            for linha in resposta["items"]:
                linha["instituicao"] = (
                    "Governo do Estado do Espírito Santo"
                )
        return resposta

    resposta = consultas.custo_da_camara_cidade(
        codigo_ibge="32", ano=2025, anos_evolucao=1,
        cliente=_cliente(transporte), hoje=HOJE,
    )
    assert resposta["poder_legislativo"] == "Assembleia Legislativa"
    assert resposta["comparacao_cidades_mesmo_porte"]["comparavel"] is False
    assert "município" in (
        resposta["comparacao_cidades_mesmo_porte"]["motivos_recusa"][0]
    )


def test_validacao_e_nome_ambiguo() -> None:
    cliente = _cliente()
    assert "erro" in consultas.custo_da_camara_cidade(
        codigo_ibge="3205309", bimestre=7, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.custo_da_camara_cidade(
        codigo_ibge="3205309", anos_evolucao=7, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.custo_da_camara_cidade(
        codigo_ibge="3205309", limite_pares=21, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.custo_da_camara_cidade(
        codigo_ibge="3205309", abrangencia="bairro",
        cliente=cliente, hoje=HOJE,
    )
    ambiguo = consultas.custo_da_camara_cidade(
        nome="Santa Rita", cliente=cliente, hoje=HOJE
    )
    assert "erro" in ambiguo and len(ambiguo["candidatos"]) == 2


def test_exportacao_markdown_e_csv() -> None:
    resposta = _consultar()
    markdown = exportacao.exportar(
        "custo_da_camara_cidade",
        {"codigo_ibge": "3205309", "ano": 2025},
        resposta,
        "markdown",
    )
    assert "quanto custa a Câmara" in markdown["conteudo"]
    assert "Fonte oficial:" in markdown["conteudo"]
    csv = exportacao.exportar(
        "custo_da_camara_cidade",
        {"codigo_ibge": "3205309", "ano": 2025},
        resposta,
        "csv",
    )
    assert csv["conteudo"].startswith("# Fonte oficial:")
    assert "Custo legislativa" in csv["conteudo"]
