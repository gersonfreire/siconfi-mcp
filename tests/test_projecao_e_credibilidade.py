"""Testes offline de projecao_fechamento_exercicio e credibilidade_do_orcamento.

Projeção: trajetória saudável, trajetória de risco (resultado, pessoal
e mínimo), base insuficiente recusada com absolutos preservados,
distância a limite recusada sem campo de diferença e exportação com
premissas e fonte. Credibilidade: erro da LOA com sinal nas bases
inicial e atualizada separadas, créditos adicionais líquidos, funções
cronicamente sub/superestimadas, ano sem fechamento sem valor, base
recusada sem diferença e pares do mesmo porte com denominador.
Nenhuma chamada sai para a internet.
"""

from __future__ import annotations

import datetime as dt

from siconfi_mcp import consultas, exportacao
from siconfi_mcp.cliente import ClienteSiconfi

HOJE = dt.date(2026, 10, 15)

# codigo -> (nome, uf, populacao)
ENTES_DADOS = {
    3200000: ("Cidade Saudável", "ES", 500000),
    3200001: ("Cidade Risco", "ES", 500000),
    3200002: ("Cidade Sem Base", "ES", 500000),
    3200003: ("Cidade Sem Limite", "ES", 500000),
    3200004: ("Cidade Sem Anexo 14", "ES", 500000),
    3200100: ("Cidade Orçamento", "ES", 100000),
    3200110: ("Par Um", "ES", 90000),
    3200111: ("Par Dois", "ES", 110000),
    3200112: ("Par Três", "ES", 80000),
    3200113: ("Par Quatro", "ES", 120000),
    3200114: ("Par Sem Entrega", "ES", 105000),
}

ENTES = [
    {
        "cod_ibge": codigo, "ente": dados[0], "capital": "0  ",
        "regiao": "SE", "uf": dados[1], "esfera": "M",
        "exercicio": 2027, "populacao": dados[2],
        "cnpj": "00000000000100",
    }
    for codigo, dados in ENTES_DADOS.items()
]

# (ano, bimestre) -> receita, empenhada, liquidada, paga acumuladas
FLUXO_SAUDAVEL = {
    (2026, 3): (750, 700, 650, 600),
    (2026, 4): (1000, 900, 850, 800),
    (2025, 4): (900, 850, 800, 750),
    (2025, 6): (1400, 1300, 1250, 1200),
}
FLUXO_RISCO = {
    (2026, 3): (900, 800, 780, 700),
    (2026, 4): (1000, 1100, 1050, 900),
    (2025, 4): (1000, 1000, 950, 850),
    (2025, 6): (1200, 1400, 1350, 1200),
}

# conta do mínimo -> (ano, bimestre) -> (% aplicado, % mínimo, valor)
MINIMO_EDUCACAO = (
    "MinimoAnualDasReceitasDeImpostosNaManutencaoEDesenvolvimentoDoEnsino"
    "DemonstrativoSimplificado"
)
MINIMO_SAUDE = "AplicacaoTotalDasDespesasComAcoesEServicosPublicosDeSaude"
MINIMOS_SAUDAVEL = {
    MINIMO_EDUCACAO: {
        (2026, 3): (26, 25, 260), (2026, 4): (28, 25, 280),
        (2025, 4): (27, 25, 270), (2025, 6): (30, 25, 300),
    },
    MINIMO_SAUDE: {
        (2026, 3): (17, 15, 170), (2026, 4): (18, 15, 180),
        (2025, 4): (17, 15, 170), (2025, 6): (20, 15, 200),
    },
}
MINIMOS_RISCO = {
    MINIMO_EDUCACAO: {
        (2026, 3): (19, 25, 190), (2026, 4): (20, 25, 200),
        (2025, 4): (24, 25, 240), (2025, 6): (26, 25, 260),
    },
    MINIMO_SAUDE: MINIMOS_SAUDAVEL[MINIMO_SAUDE],
}

# Credibilidade: ano -> (previsão inicial, previsão atualizada, realizada,
# dotação inicial, dotação atualizada, liquidada)
ORCAMENTO_CIDADE = {
    2023: (1000, 1100, 900, 1000, 1200, 1100),
    2024: (1000, 1050, 950, 1000, 1150, 1080),
    2025: (1000, 1020, 920, 1000, 1180, 1120),
}
# função -> ano -> (dotação inicial, dotação atualizada, liquidada)
FUNCOES_CIDADE = {
    "Saúde": {2023: (100, 130, 125), 2024: (100, 130, 128), 2025: (100, 130, 122)},
    "Educação": {2023: (200, 210, 160), 2024: (200, 210, 155), 2025: (200, 210, 165)},
    "Administração": {2023: (100, 105, 102), 2024: (100, 105, 98), 2025: (100, 105, 101)},
    "Cultura": {2023: (None, 60, 50), 2024: (None, 60, 50), 2025: (None, 60, 50)},
}
# par -> (erro receita %, erro despesa %, créditos %) em 2025, bases 1000
ORCAMENTO_PARES = {
    3200110: (800, 1200, 1300),
    3200111: (900, 1100, 1200),
    3200112: (1000, 1000, 1100),
    3200113: (850, 1150, 1250),
}


def _extrato(codigo, ano):
    nome, uf, _pop = ENTES_DADOS[codigo]
    linhas = []
    if codigo == 3200002 and ano == 2025:
        periodos_rreo = range(1, 5)  # sem fechamento do ano anterior
    elif codigo == 3200100 and ano == 2022:
        periodos_rreo = range(1, 6)  # sem 6º bimestre
    elif codigo == 3200114:
        periodos_rreo = range(1, 6)
    elif ano == 2026:
        periodos_rreo = range(1, 5)
    else:
        periodos_rreo = range(1, 7)
    for periodo in periodos_rreo:
        linhas.append({
            "exercicio": ano, "cod_ibge": codigo, "populacao": 100000,
            "instituicao": f"Prefeitura Municipal de {nome} - {uf}",
            "entregavel": "Relatório Resumido de Execução Orçamentária",
            "periodo": periodo, "periodicidade": "B",
            "status_relatorio": "HO",
            "data_status": f"{ano}-09-01T12:00:00Z",
            "tipo_relatorio": "P",
        })
    for periodo in (range(1, 3) if ano == 2026 else range(1, 4)):
        linhas.append({
            "exercicio": ano, "cod_ibge": codigo, "populacao": 100000,
            "instituicao": f"Prefeitura Municipal de {nome} - {uf}",
            "entregavel": "Relatório de Gestão Fiscal",
            "periodo": periodo, "periodicidade": "Q",
            "status_relatorio": "HO",
            "data_status": f"{ano}-09-01T12:00:00Z",
            "tipo_relatorio": "P",
        })
    return linhas


def _linha(codigo, cod_conta, coluna, valor, conta="", rotulo="Padrão"):
    return {
        "exercicio": 2026, "periodo": 4, "periodicidade": "B",
        "instituicao": "Prefeitura", "cod_ibge": codigo, "uf": "ES",
        "populacao": 100000, "esfera": "M", "rotulo": rotulo,
        "cod_conta": cod_conta, "conta": conta, "coluna": coluna,
        "valor": valor,
    }


def _balanco_fluxo(codigo, valores):
    receita, empenhada, liquidada, paga = valores
    return [
        _linha(codigo, "TotalReceitas", "Até o Bimestre (c)", receita),
        _linha(codigo, "TotalDespesas",
               "DESPESAS EMPENHADAS ATÉ O BIMESTRE (f)", empenhada),
        _linha(codigo, "TotalDespesas",
               "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (h)", liquidada),
        _linha(codigo, "TotalDespesas",
               "DESPESAS PAGAS ATÉ O BIMESTRE (j)", paga),
    ]


def _balanco_orcamento(codigo, dados):
    prev_ini, prev_atu, realizada, dot_ini, dot_atu, liquidada = dados
    return [
        _linha(codigo, "TotalReceitas", "PREVISÃO INICIAL", prev_ini),
        _linha(codigo, "TotalReceitas", "PREVISÃO ATUALIZADA (a)", prev_atu),
        _linha(codigo, "TotalReceitas", "Até o Bimestre (c)", realizada),
        _linha(codigo, "TotalDespesas", "DOTAÇÃO INICIAL (d)", dot_ini),
        _linha(codigo, "TotalDespesas", "DOTAÇÃO ATUALIZADA (e)", dot_atu),
        _linha(codigo, "TotalDespesas",
               "DESPESAS EMPENHADAS ATÉ O BIMESTRE (f)", liquidada + 10),
        _linha(codigo, "TotalDespesas",
               "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (h)", liquidada),
        _linha(codigo, "TotalDespesas",
               "DESPESAS PAGAS ATÉ O BIMESTRE (j)", liquidada - 10),
    ]


def _anexo14(codigo, ano, bimestre):
    if codigo == 3200004:
        return []
    minimos = MINIMOS_RISCO if codigo == 3200001 else MINIMOS_SAUDAVEL
    linhas = [
        _linha(codigo, "TotalRestosAPagarDemonstrativoSimplificado",
               "Saldo a Pagar", 50)
    ]
    for conta, por_periodo in minimos.items():
        pct, minimo, valor = por_periodo[(ano, bimestre)]
        linhas.append(_linha(codigo, conta, "% Aplicado Até o Bimestre", pct))
        linhas.append(_linha(codigo, conta, "% Mínimo a Aplicar no Exercício", minimo))
        linhas.append(_linha(codigo, conta, "Valor Apurado Até o Bimestre", valor))
    return linhas


def _anexo02_orcamento(codigo, ano):
    rotulo = "Total das Despesas Exceto Intra-Orçamentárias"
    linhas = []
    for funcao, por_ano in FUNCOES_CIDADE.items():
        dot_ini, dot_atu, liquidada = por_ano[ano]
        if dot_ini is not None:
            linhas.append(_linha(codigo, "RREO2TotalDespesas", "DOTAÇÃO INICIAL",
                                 dot_ini, conta=funcao, rotulo=rotulo))
        linhas.append(_linha(codigo, "RREO2TotalDespesas",
                             "DOTAÇÃO ATUALIZADA (a)", dot_atu,
                             conta=funcao, rotulo=rotulo))
        linhas.append(_linha(codigo, "RREO2TotalDespesas",
                             "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)",
                             liquidada, conta=funcao, rotulo=rotulo))
    return linhas


COLUNAS_MR = ["<MR-11>"] + [f"<MR-{i}>" for i in range(10, 0, -1)] + ["<MR>"]


def _rgf(codigo, anexo):
    pessoal_mensal = 55 if codigo == 3200001 else 40
    if anexo == "RGF-Anexo 01":
        return [
            _linha(codigo, "DespesaComPessoalLiquida", coluna, pessoal_mensal)
            for coluna in COLUNAS_MR
        ] + [
            _linha(codigo, "DespesaComPessoalTotal", "Valor",
                   pessoal_mensal * 12)
        ]
    linhas = []
    contas = [
        ("DespesaTotalComPessoalDemonstrativoSimplificado",
         pessoal_mensal * 12, pessoal_mensal),
        ("LimitePrudencialDespesaComPessoalDemonstrativoSimplificado",
         615.6, 51.3),
        ("LimiteDeAlertaDespesaComPessoalDemonstrativoSimplificado",
         583.2, 48.6),
    ]
    if codigo != 3200003:  # sem limite máximo: distância recusada
        contas.append(
            ("LimiteMaximoDespesaComPessoalDemonstrativoSimplificado",
             648, 54.0)
        )
    for cod_conta, valor, percentual in contas:
        linhas.append(_linha(codigo, cod_conta, "VALOR", valor))
        linhas.append(_linha(codigo, cod_conta, "% SOBRE A RCL AJUSTADA", percentual))
    return linhas


def transporte(url, params):
    if "/entes" in url:
        return {"items": ENTES, "hasMore": False}
    codigo = int(params.get("id_ente") or 0)
    if "/extrato_entregas" in url:
        return {"items": _extrato(codigo, int(params["an_referencia"])),
                "hasMore": False}
    if "/rgf" in url:
        return {"items": _rgf(codigo, params.get("no_anexo")), "hasMore": False}
    if "/rreo" in url:
        ano = int(params["an_exercicio"])
        bimestre = int(params["nr_periodo"])
        anexo = params.get("no_anexo")
        if anexo == "RREO-Anexo 14":
            return {"items": _anexo14(codigo, ano, bimestre), "hasMore": False}
        if anexo == "RREO-Anexo 03":
            conta = ("RREO3ReceitaCorrenteLiquidaAjustadaParaCalculo"
                     "DosLimitesDaDespesaComPessoal")
            return {"items": [_linha(codigo, conta, coluna, 100)
                              for coluna in COLUNAS_MR], "hasMore": False}
        if anexo == "RREO-Anexo 02":
            if codigo == 3200100 and ano in ORCAMENTO_CIDADE:
                return {"items": _anexo02_orcamento(codigo, ano),
                        "hasMore": False}
            return {"items": [], "hasMore": False}
        # Anexo 01
        if codigo == 3200100 and ano in ORCAMENTO_CIDADE:
            return {"items": _balanco_orcamento(codigo, ORCAMENTO_CIDADE[ano]),
                    "hasMore": False}
        if codigo in ORCAMENTO_PARES and ano == 2025:
            realizada, liquidada, dot_atu = ORCAMENTO_PARES[codigo]
            dados = (1000, 1000, realizada, 1000, dot_atu, liquidada)
            return {"items": _balanco_orcamento(codigo, dados),
                    "hasMore": False}
        fluxo = FLUXO_RISCO if codigo == 3200001 else FLUXO_SAUDAVEL
        valores = fluxo.get((ano, bimestre))
        if valores is None:
            return {"items": [], "hasMore": False}
        return {"items": _balanco_fluxo(codigo, valores), "hasMore": False}
    return {"items": [], "hasMore": False}


def _cliente():
    return ClienteSiconfi(transporte=transporte, cache_segundos=0)


def _projecao(codigo="3200000", **kwargs):
    return consultas.projecao_fechamento_exercicio(
        codigo_ibge=codigo, cliente=_cliente(), hoje=HOJE, **kwargs
    )


def _credibilidade(**kwargs):
    kwargs.setdefault("codigo_ibge", "3200100")
    kwargs.setdefault("anos", 3)
    kwargs.setdefault("ano_final", 2025)
    return consultas.credibilidade_do_orcamento(
        cliente=_cliente(), hoje=HOJE, **kwargs
    )


# ------------------------------------------------------------- projeção


def test_projecao_saudavel_tres_cenarios_e_premissas() -> None:
    resposta = _projecao()
    assert resposta["projecao_oficial"] is False
    assert resposta["bimestre"] == 4
    assert [c["cenario"] for c in resposta["cenarios"]] == [
        "conservador", "central", "otimista",
    ]
    conservador, central, otimista = resposta["cenarios"]
    assert central["receita_projetada"] == 1500
    assert central["despesa_empenhada_projetada"] == 1350
    assert central["resultado_orcamentario_projetado"] == 150
    assert conservador["resultado_orcamentario_projetado"] == 123.53
    assert otimista["resultado_orcamentario_projetado"] > central[
        "resultado_orcamentario_projetado"
    ]
    # Restos: inscrição potencial + saldo anterior, premissa declarada.
    assert central["restos_a_pagar"]["saldo_restos_anteriores_atual"] == 50
    assert central["restos_a_pagar"]["total_estimado"] == (
        50 + central["restos_a_pagar"]["inscricao_potencial_do_exercicio"]
    )
    # Pessoal estável em 40% da RCL, distância ao máximo de 14 pp.
    pessoal = resposta["pessoal_sobre_rcl"]
    assert pessoal["cenarios"]["central"][
        "percentual_sobre_rcl_ajustada_projetado"
    ] == 40
    assert pessoal["cenarios"]["central"]["distancia_ao_limite"][
        "limite_maximo_pp"
    ] == 14
    # Mínimo de educação: central acima do mínimo, distância em pp.
    educacao = resposta["minimos_educacao_saude"][0]
    assert educacao["cenarios_percentual"]["central"] == 31.11
    assert educacao["distancia_ao_minimo_pp"]["central"] == 6.11
    assert resposta["premissas"]
    assert resposta["fonte"]["consultas"]
    assert resposta["cruzamento_sugerido"]["identificador"]["valor"] == "3200000"
    assert not any("Alerta preventivo" in a for a in resposta["alertas"])


def test_projecao_risco_alerta_resultado_pessoal_e_minimo() -> None:
    resposta = _projecao("3200001")
    central = resposta["cenarios"][1]
    assert central["resultado_orcamentario_projetado"] < 0
    pessoal = resposta["pessoal_sobre_rcl"]["cenarios"]["central"]
    assert pessoal["percentual_sobre_rcl_ajustada_projetado"] == 55
    assert pessoal["situacao_projetada"] == "acima_do_limite_maximo"
    assert pessoal["distancia_ao_limite"]["limite_maximo_pp"] == -1
    alertas = " ".join(resposta["alertas"])
    assert "Alerta preventivo de resultado" in alertas
    assert "Alerta preventivo de pessoal" in alertas
    assert "Alerta preventivo de mínimo" in alertas


def test_projecao_base_insuficiente_recusa_e_preserva_absolutos() -> None:
    resposta = _projecao("3200002")
    assert resposta["cenarios"] == []
    assert resposta["parcial"] is True
    motivos = " ".join(resposta["projecao_recusada"]["motivos"])
    assert "ano anterior comparável" in motivos
    assert resposta["valores_ja_entregues"]["receita"] == 1000
    exportado = exportacao.exportar(
        "projecao_fechamento_exercicio", {}, resposta, "markdown"
    )
    assert exportado["parcial"] is True
    assert "Fonte oficial" in exportado["conteudo"]


def test_projecao_exercicio_fechado_recusa() -> None:
    resposta = _projecao(ano=2025, bimestre=6)
    assert resposta["cenarios"] == []
    assert "fechamento" in " ".join(resposta["projecao_recusada"]["motivos"])
    assert resposta["valores_ja_entregues"]["receita"] == 1400


def test_projecao_distancia_recusada_sem_campo_de_diferenca() -> None:
    resposta = _projecao("3200003")
    pessoal = resposta["pessoal_sobre_rcl"]
    assert "distancia_recusada" in pessoal
    for cenario in pessoal["cenarios"].values():
        assert "distancia_ao_limite" not in cenario


def test_projecao_sem_anexo14_minimos_e_restos_declarados() -> None:
    resposta = _projecao("3200004")
    assert resposta["minimos_educacao_saude"] == []
    assert resposta["parcial"] is True
    restos = resposta["cenarios"][1]["restos_a_pagar"]
    assert "total_estimado" not in restos
    assert "total_recusado_motivo" in restos
    assert restos["inscricao_potencial_do_exercicio"] > 0


def test_projecao_exportacao_markdown_e_csv() -> None:
    resposta = _projecao()
    md = exportacao.exportar(
        "projecao_fechamento_exercicio", {"codigo_ibge": "3200000"},
        resposta, "markdown",
    )
    assert md["parcial"] is False
    assert "projeção do fechamento" in md["conteudo"]
    assert "conservador" in md["conteudo"]
    assert "sazonalidade" in md["conteudo"]
    csv = exportacao.exportar(
        "projecao_fechamento_exercicio", {}, resposta, "csv"
    )
    assert csv["conteudo"].startswith("# Fonte oficial")
    assert "secao" in csv["conteudo"]


# --------------------------------------------------------- credibilidade


def test_credibilidade_erro_com_sinal_bases_separadas() -> None:
    resposta = _credibilidade()
    serie = {item["exercicio"]: item for item in resposta["serie"]}
    ano2025 = serie[2025]
    # Receita: -8% contra a LOA, outra base contra a atualizada.
    assert ano2025["receita"]["erro_vs_inicial"] == {
        "diferenca": -80, "percentual": -8,
    }
    assert ano2025["receita"]["erro_vs_atualizada"]["percentual"] == -9.8
    # Créditos adicionais líquidos: +18% sobre a dotação inicial.
    assert ano2025["despesa"]["creditos_adicionais_liquidos"][
        "percentual"
    ] == 18
    assert ano2025["despesa"]["erro_liquidada_vs_inicial"][
        "percentual"
    ] == 12
    assert ano2025["despesa"]["erro_liquidada_vs_atualizada"][
        "percentual"
    ] == -5.08
    resumo = resposta["resumo"]
    assert resumo["exercicios_com_fechamento_entregue"] == 3
    assert resumo["receita_erro_medio_vs_inicial_percentual"] == -7.67
    assert resumo["creditos_adicionais_liquidos_percentual_medio_sobre_inicial"] == 17.67
    assert resposta["cruzamento_sugerido"]["identificador"]["valor"] == "3200100"
    assert resposta["fonte"]["consultas"]


def test_credibilidade_funcoes_cronicas_e_base_recusada() -> None:
    resposta = _credibilidade()
    cronicas = {f["funcao"]: f for f in resposta["funcoes_cronicas"]}
    assert cronicas["Saúde"]["classificacao"] == "cronicamente_subestimada"
    assert cronicas["Educação"]["classificacao"] == (
        "cronicamente_superestimada"
    )
    assert "Administração" not in cronicas
    # Cultura sem dotação inicial: erro recusado, sem campo de diferença.
    funcoes2025 = {
        f["funcao"]: f
        for item in resposta["serie"] if item["exercicio"] == 2025
        for f in item["funcoes"]
    }
    erro_cultura = funcoes2025["Cultura"]["erro_liquidada_vs_inicial"]
    assert erro_cultura["recusado"] is True
    assert "diferenca" not in erro_cultura
    assert "percentual" not in erro_cultura


def test_credibilidade_ano_sem_fechamento_sem_valor() -> None:
    resposta = _credibilidade(anos=4)
    ano2022 = next(i for i in resposta["serie"] if i["exercicio"] == 2022)
    assert ano2022["entregue"] is False
    assert "receita" not in ano2022
    assert resposta["parcial"] is True
    exportado = exportacao.exportar(
        "credibilidade_do_orcamento", {}, resposta, "csv"
    )
    assert exportado["parcial"] is True
    assert exportado["conteudo"].startswith("# Fonte oficial")


def test_credibilidade_pares_denominador_e_mediana_sem_ranking() -> None:
    resposta = _credibilidade()
    comparacao = resposta["comparacao_pares_mesmo_porte"]
    assert comparacao["comparavel"] is True
    assert comparacao["exercicio"] == 2025
    denominador = comparacao["denominador"]
    assert denominador["candidatos_na_faixa"] == 5
    assert denominador["pares_incluidos"] == 4
    assert denominador["pares_excluidos"] == 1
    assert comparacao["excluidos"][0]["motivo_exclusao"] == "nao_entregue"
    indicadores = {i["indicador"]: i for i in comparacao["indicadores"]}
    receita = indicadores["receita_erro_vs_inicial_percentual"]
    assert receita["valor_cidade_percentual"] == -8
    assert receita["mediana_pares_percentual"] == -12.5
    assert receita["diferenca_cidade_menos_mediana_pp"] == 4.5
    assert "posicao" not in str(comparacao).lower()


def test_credibilidade_sem_pares_e_exportacao() -> None:
    resposta = _credibilidade(limite_pares=0)
    comparacao = resposta["comparacao_pares_mesmo_porte"]
    assert comparacao["comparavel"] is False
    assert "diferenca" not in str(comparacao)
    md = exportacao.exportar(
        "credibilidade_do_orcamento", {"codigo_ibge": "3200100"},
        _credibilidade(), "markdown",
    )
    assert "credibilidade do orçamento" in md["conteudo"]
    assert "Fonte oficial" in md["conteudo"]
