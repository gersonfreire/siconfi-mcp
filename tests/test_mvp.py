"""Testes offline do MVP: transporte falso com linhas no formato real da API.

Os valores de Vitória/ES e Serra da Saudade/MG são os medidos nas consultas
reais do spike e da implementação; nenhuma chamada sai para a internet.
"""

from __future__ import annotations

import datetime as dt

from siconfi_mcp import consultas
from siconfi_mcp.cliente import ClienteSiconfi, ErroFonte

HOJE = dt.date(2026, 12, 26)

ENTES = [
    {"cod_ibge": 3205309, "ente": "Vitória", "capital": "1  ", "regiao": "SE",
     "uf": "ES", "esfera": "M", "exercicio": 2027, "populacao": 343378,
     "cnpj": "27142058000126"},
    {"cod_ibge": 3166600, "ente": "Serra da Saudade", "capital": "0  ",
     "regiao": "SE", "uf": "MG", "esfera": "M", "exercicio": 2027,
     "populacao": 856, "cnpj": "18301069000110"},
    {"cod_ibge": 2513703, "ente": "Santa Rita", "capital": "0  ", "regiao": "NE",
     "uf": "PB", "esfera": "M", "exercicio": 2027, "populacao": 149910,
     "cnpj": "00000000000100"},
    {"cod_ibge": 2110203, "ente": "Santa Rita", "capital": "0  ", "regiao": "NE",
     "uf": "MA", "esfera": "M", "exercicio": 2027, "populacao": 38124,
     "cnpj": "00000000000200"},
    {"cod_ibge": 32, "ente": "Espírito Santo", "capital": "0  ", "regiao": "SE",
     "uf": "BR", "esfera": "E", "exercicio": 2027, "populacao": 3975100,
     "cnpj": "27080530000143"},
    {"cod_ibge": 1, "ente": "União", "capital": "0  ", "regiao": "BR",
     "uf": None, "esfera": "U", "exercicio": 2027, "populacao": 8569324,
     "cnpj": "00394411000109"},
]


def _linha(cod_conta, conta, coluna, valor, **extra):
    base = {
        "exercicio": 2025, "periodo": 6, "periodicidade": "B",
        "instituicao": "Prefeitura Municipal de Vitória - ES",
        "cod_ibge": 3205309, "uf": "ES", "populacao": 331785,
        "esfera": "M", "rotulo": "Padrão",
        "cod_conta": cod_conta, "conta": conta, "coluna": coluna,
        "valor": valor,
    }
    base.update(extra)
    return base


def _extrato_vitoria(ano):
    linhas = []
    for periodo in range(1, 7):
        linhas.append({
            "exercicio": ano, "cod_ibge": 3205309, "populacao": 331785,
            "instituicao": "Prefeitura Municipal de Vitória - ES",
            "entregavel": "Relatório Resumido de Execução Orçamentária",
            "periodo": periodo, "periodicidade": "B",
            "status_relatorio": "RE" if periodo == 6 else "HO",
            "data_status": "2026-02-05T07:58:55Z" if periodo == 6 else f"{ano}-03-28T11:05:22Z",
            "forma_envio": "M", "tipo_relatorio": "P",
        })
    for periodo in range(1, 4):
        linhas.append({
            "exercicio": ano, "cod_ibge": 3205309, "populacao": 331785,
            "instituicao": "Prefeitura Municipal de Vitória - ES",
            "entregavel": "Relatório de Gestão Fiscal",
            "periodo": periodo, "periodicidade": "Q",
            "status_relatorio": "HO", "data_status": f"{ano}-05-30T16:10:09Z",
            "forma_envio": "M", "tipo_relatorio": "P",
        })
    # Câmara e MSC: devem ficar fora das respostas do Executivo/MVP.
    linhas.append({
        "exercicio": ano, "cod_ibge": 3205309, "populacao": 331785,
        "instituicao": "Câmara de Vereadores de Vitória - ES",
        "entregavel": "Relatório de Gestão Fiscal", "periodo": 3,
        "periodicidade": "Q", "status_relatorio": "HO",
        "data_status": f"{ano}-05-30T13:41:07Z", "forma_envio": "M",
        "tipo_relatorio": "P",
    })
    linhas.append({
        "exercicio": ano, "cod_ibge": 3205309, "populacao": 331785,
        "instituicao": "Prefeitura Municipal de Vitória - ES",
        "entregavel": "MSC Agregada", "periodo": 1, "periodicidade": "M",
        "status_relatorio": None, "data_status": f"{ano}-02-27T15:03:26Z",
        "forma_envio": "XML", "tipo_relatorio": None,
    })
    linhas.append({
        "exercicio": ano, "cod_ibge": 3205309, "populacao": 331785,
        "instituicao": "Prefeitura Municipal de Vitória - ES",
        "entregavel": "Balanço Anual (DCA)", "periodo": 1,
        "periodicidade": "A", "status_relatorio": "HO",
        "data_status": f"{ano + 1}-04-30T14:20:56Z", "forma_envio": "M",
        "tipo_relatorio": "P",
    })
    return linhas


def _extrato_serra(ano):
    linhas = []
    for periodo in range(1, 7):
        linhas.append({
            "exercicio": ano, "cod_ibge": 3166600, "populacao": 836,
            "instituicao": "Prefeitura Municipal de Serra da Saudade - MG",
            "entregavel": "Relatório Resumido de Execução Orçamentária Simplificado",
            "periodo": periodo, "periodicidade": "B",
            "status_relatorio": "HO",
            "data_status": "2025-04-09T22:31:27Z" if periodo == 1 else f"{ano}-05-28T12:41:42Z",
            "forma_envio": "M", "tipo_relatorio": "S",
        })
    for periodo in (1, 2):
        linhas.append({
            "exercicio": ano, "cod_ibge": 3166600, "populacao": 836,
            "instituicao": "Prefeitura Municipal de Serra da Saudade - MG",
            "entregavel": "Relatório de Gestão Fiscal Simplificado",
            "periodo": periodo, "periodicidade": "S",
            "status_relatorio": "RE" if periodo == 2 else "HO",
            "data_status": "2026-01-30T14:07:32Z",
            "forma_envio": "M", "tipo_relatorio": "S",
        })
    return linhas


RECEITA_POR_ANO = {2023: 3_000_000_000.0, 2024: 3_400_000_000.0, 2025: 3786072168.87}
POP_POR_ANO = {2023: 369534, 2024: 331785, 2025: 331785}


def _anexo01(ano=2025):
    receita = RECEITA_POR_ANO.get(ano, 3786072168.87)
    pop = POP_POR_ANO.get(ano, 331785)
    linhas = [
        _linha("TotalReceitas", "TOTAL DAS RECEITAS (V)", "Até o Bimestre (c)", receita),
        _linha("ReceitasExcetoIntraOrcamentarias", "RECEITAS (EXCETO INTRA)", "Até o Bimestre (c)", 3638758479.68),
        _linha("ReceitasIntraOrcamentariasTotal", "RECEITAS (INTRA)", "Até o Bimestre (c)", 147313689.19),
        _linha("ReceitaTributaria", "IMPOSTOS, TAXAS", "Até o Bimestre (c)", 1451483083.94),
        _linha("ReceitaDeContribuicoes", "CONTRIBUIÇÕES", "Até o Bimestre (c)", 118701707.31),
        _linha("ReceitaPatrimonial", "RECEITA PATRIMONIAL", "Até o Bimestre (c)", 431340157.41),
        _linha("ReceitaDeServicos", "RECEITA DE SERVIÇOS", "Até o Bimestre (c)", 3998359.9),
        _linha("TransferenciasCorrentes", "TRANSFERÊNCIAS CORRENTES", "Até o Bimestre (c)", 1467803500.39),
        _linha("TransferenciasCorrentesDaUniaoEDeSuasEntidades", "Da União", "Até o Bimestre (c)", 543352160.51),
        _linha("TransferenciasCorrentesDosEstadosEDoDistritoFederalEDeSuasEntidades", "Dos Estados", "Até o Bimestre (c)", 594269894.68),
        _linha("OutrasReceitasCorrentes", "OUTRAS RECEITAS CORRENTES", "Até o Bimestre (c)", 67918981.29),
        _linha("ReceitasDeOperacoesDeCredito", "OPERAÇÕES DE CRÉDITO", "Até o Bimestre (c)", 91101001.22),
        _linha("TransferenciasDeCapital", "TRANSFERÊNCIAS DE CAPITAL", "Até o Bimestre (c)", 4716927.01),
        _linha("TotalDespesas", "TOTAL DAS DESPESAS (XII)", "DESPESAS EMPENHADAS ATÉ O BIMESTRE (f)", 3759930769.69),
        _linha("TotalDespesas", "TOTAL DAS DESPESAS (XII)", "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (h)", 3451111246.27),
        _linha("TotalDespesas", "TOTAL DAS DESPESAS (XII)", "DESPESAS PAGAS ATÉ O BIMESTRE (j)", 3359782161.21),
        _linha("DespesasExcetoIntraOrcamentarias", "DESPESAS (EXCETO INTRA) (VIII)", "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (h)", 3303986871.85),
    ]
    for linha in linhas:
        linha["populacao"] = pop
        linha["exercicio"] = ano
    return linhas


def _anexo02():
    rotulo = "Total das Despesas Exceto Intra-Orçamentárias"
    def f(conta, liquidada, empenhada=None):
        return [
            _linha("RREO2TotalDespesas", conta, "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)", liquidada, rotulo=rotulo),
            _linha("RREO2TotalDespesas", conta, "DESPESAS EMPENHADAS ATÉ O BIMESTRE (b)", empenhada or liquidada, rotulo=rotulo),
            _linha("RREO2TotalDespesas", conta, "DOTAÇÃO ATUALIZADA (a)", liquidada * 1.1, rotulo=rotulo),
        ]
    linhas = []
    linhas += f("DESPESAS (EXCETO INTRA-ORÇAMENTÁRIAS) (I)", 3303986871.85)
    linhas += f("Saúde", 471857624.14)
    linhas += f("Atenção Básica", 166413034.43)
    linhas += f("FU10 - Administração Geral", 114878878.79)
    linhas += f("Educação", 810892059.61)
    linhas += f("Ensino Fundamental", 404261049.45)
    linhas += f("Administração", 183667642.95)
    # Linha intra-orçamentária: não pode entrar nas funções nem no total.
    linhas.append(_linha("RREO2TotalDespesas", "Saúde",
                         "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)", 999.0,
                         rotulo="Total das Despesas Intra-Orçamentárias"))
    return linhas


def _anexo03():
    col = "TOTAL (ÚLTIMOS 12 MESES)"
    return [
        _linha("IPTULiquidoExcetoTransferenciasEFUNDEB", "IPTU", col, 124645887.07),
        _linha("ISSLiquidoExcetoTransferenciasEFUNDEB", "ISS", col, 975566574.76),
        _linha("RREO3CotaParteDoFPM", "Cota-Parte do FPM", col, 416130528.82),
        _linha("RREO3CotaParteDoICMS", "Cota-Parte do ICMS", col, 612877455.15),
        _linha("RREO3TransferenciasDoFUNDEB", "Transferências do FUNDEB", col, 346518937.54),
        _linha("RREO3ReceitaCorrenteLiquida", "RCL", col, 3254143515.86),
        _linha("RREO3ReceitaCorrenteLiquidaAjustadaParaCalculoDosLimitesDeEndividamento", "RCL ajustada endividamento", col, 3250633515.86),
        _linha("RREO3ReceitaCorrenteLiquidaAjustadaParaCalculoDosLimitesDaDespesaComPessoal", "RCL ajustada pessoal", col, 3232371975.86),
    ]


def _anexo14():
    return [
        _linha("ReceitasRealizadasDemonstrativoSimplificadoBalancoOrcamentario", "Receitas Realizadas", "Até o Bimestre", 3786072168.87),
        _linha("SuperavitOrcamentarioDemonstrativoSimplificadoBalancoOrcamentario", "Superávit Orçamentário", "Até o Bimestre", 26141399.18),
        _linha("ReceitaCorrenteLiquidaDemonstrativoSimplificado", "RCL", "Até o Bimestre", 3254143515.86),
        _linha("TotalRestosAPagarDemonstrativoSimplificado", "TOTAL", "Inscrição", 388491804.76),
        _linha("TotalRestosAPagarDemonstrativoSimplificado", "TOTAL", "Saldo a Pagar", 14220085.97),
        _linha("RestosAPagarProcessadosDemonstrativoSimplificado", "PROCESSADOS", "Saldo a Pagar", 373789.81),
        _linha("RestosAPagarNaoProcessadosDemonstrativoSimplificado", "NÃO PROCESSADOS", "Saldo a Pagar", 13846296.16),
        _linha("MinimoAnualDasReceitasDeImpostosNaManutencaoEDesenvolvimentoDoEnsinoDemonstrativoSimplificado", "MDE", "Valor Apurado Até o Bimestre", 719860017.6),
        _linha("MinimoAnualDasReceitasDeImpostosNaManutencaoEDesenvolvimentoDoEnsinoDemonstrativoSimplificado", "MDE", "% Mínimo a Aplicar no Exercício", 25),
        _linha("MinimoAnualDasReceitasDeImpostosNaManutencaoEDesenvolvimentoDoEnsinoDemonstrativoSimplificado", "MDE", "% Aplicado Até o Bimestre", 28.88),
        _linha("AplicacaoTotalDasDespesasComAcoesEServicosPublicosDeSaude", "ASPS", "Valor Apurado Até o Bimestre", 432597552.77),
        _linha("AplicacaoTotalDasDespesasComAcoesEServicosPublicosDeSaude", "ASPS", "% Mínimo a Aplicar no Exercício", 15),
        _linha("AplicacaoTotalDasDespesasComAcoesEServicosPublicosDeSaude", "ASPS", "% Aplicado Até o Bimestre", 17.68),
    ]


def _rgf06():
    def r(conta, coluna, valor):
        return _linha(conta, conta, coluna, valor, anexo="RGF-Anexo 06")
    return [
        r("ReceitaCorrenteLiquida", "VALOR ATÉ O QUADRIMESTRE DE REFERÊNCIA", 3254143515.86),
        r("ReceitaCorrenteLiquidaAjustadaParaCalculoDosLimitesDeEndividamentoDemonstrativoSimplificado", "VALOR ATÉ O QUADRIMESTRE DE REFERÊNCIA", 3250633515.86),
        r("ReceitaCorrenteLiquidaAjustada", "VALOR ATÉ O QUADRIMESTRE DE REFERÊNCIA", 3232371975.86),
        r("DespesaTotalComPessoalDemonstrativoSimplificado", "VALOR", 1330838337.47),
        r("DespesaTotalComPessoalDemonstrativoSimplificado", "% SOBRE A RCL AJUSTADA", 41.17),
        r("LimiteMaximoDespesaComPessoalDemonstrativoSimplificado", "VALOR", 1745480866.96),
        r("LimiteMaximoDespesaComPessoalDemonstrativoSimplificado", "% SOBRE A RCL AJUSTADA", 54),
        r("LimitePrudencialDespesaComPessoalDemonstrativoSimplificado", "VALOR", 1658206823.61),
        r("LimitePrudencialDespesaComPessoalDemonstrativoSimplificado", "% SOBRE A RCL AJUSTADA", 51.3),
        r("LimiteDeAlertaDespesaComPessoalDemonstrativoSimplificado", "VALOR", 1570932780.26),
        r("LimiteDeAlertaDespesaComPessoalDemonstrativoSimplificado", "% SOBRE A RCL AJUSTADA", 48.6),
        r("DividaConsolidadaLiquidaDemonstrativoSimplificado", "VALOR ATÉ O QUADRIMESTRE DE REFERÊNCIA", -1308736763.71),
        r("DividaConsolidadaLiquidaDemonstrativoSimplificado", "% SOBRE A RCL AJUSTADA", -40.26),
        r("LimiteDefinidoPorResolucaoDoSenadoFederalDividaConsolidadaDemonstrativoSimplificado", "VALOR ATÉ O QUADRIMESTRE DE REFERÊNCIA", 3900760219.03),
        r("LimiteDefinidoPorResolucaoDoSenadoFederalDividaConsolidadaDemonstrativoSimplificado", "% SOBRE A RCL AJUSTADA", 120),
    ]


def transporte_falso(url, params):
    if "/entes" in url:
        return {"items": ENTES, "hasMore": False}
    if "/extrato_entregas" in url:
        ano = int(params["an_referencia"])
        if int(params["id_ente"]) == 3166600:
            return {"items": _extrato_serra(ano), "hasMore": False}
        return {"items": _extrato_vitoria(ano), "hasMore": False}
    if "/rreo" in url:
        anexo = params.get("no_anexo")
        ano = int(params["an_exercicio"])
        if anexo == "RREO-Anexo 01":
            return {"items": _anexo01(ano), "hasMore": False}
        if anexo == "RREO-Anexo 02":
            return {"items": _anexo02(), "hasMore": False}
        if anexo == "RREO-Anexo 03":
            return {"items": _anexo03(), "hasMore": False}
        if anexo == "RREO-Anexo 14":
            return {"items": _anexo14(), "hasMore": False}
    if "/rgf" in url:
        return {"items": _rgf06(), "hasMore": False}
    return {"items": [], "hasMore": False}


def cliente_falso():
    return ClienteSiconfi(transporte=transporte_falso, cache_segundos=0)


# ------------------------------------------------------------------- testes


def test_buscar_ente_ambiguo_e_unico() -> None:
    cliente = cliente_falso()
    ambiguo = consultas.buscar_ente(nome="Santa Rita", cliente=cliente)
    assert ambiguo["ambiguo"] is True and ambiguo["encontrados"] == 2
    unico = consultas.buscar_ente(nome="vitoria", uf="ES", cliente=cliente)
    assert unico["encontrados"] == 1
    assert unico["entes"][0]["codigo_ibge"] == "3205309"
    assert unico["cruzamento_sugerido"]["identificador"]["valor"] == "3205309"
    assert unico["fonte"]["consultas"]


def test_panorama_vitoria_conferencias_e_retificacao() -> None:
    resposta = consultas.panorama_fiscal(
        codigo_ibge="3205309", ano=2025, cliente=cliente_falso(), hoje=HOJE
    )
    assert resposta["entregue"] is True and resposta["bimestre"] == 6
    assert resposta["receita_arrecadada"] == 3786072168.87
    assert resposta["resultado_execucao"] == 26141399.18
    assert resposta["restos_a_pagar"]["total"]["saldo_a_pagar"] == 14220085.97
    assert resposta["maiores_funcoes_liquidadas"][0]["funcao"] == "Educação"
    assert all(c["confere"] for c in resposta["conferencias_entre_anexos"])
    assert any("retificado" in a for a in resposta["alertas"])
    assert resposta["fonte"]["entrega"]["status"] == "RE"
    minimos = {m["percentual_aplicado"] for m in resposta["minimos_educacao_saude"]}
    assert minimos == {28.88, 17.68}


def test_periodo_nao_entregue_nunca_vira_zero() -> None:
    # 2026: o extrato falso só tem 2026 via _extrato_vitoria(2026) com tudo
    # entregue; usa ano futuro para o período ainda não vencido/não entregue.
    resposta = consultas.panorama_fiscal(
        codigo_ibge="3205309", ano=2027, bimestre=6,
        cliente=ClienteSiconfi(
            transporte=lambda url, params: (
                {"items": ENTES, "hasMore": False}
                if "/entes" in url
                else {"items": [], "hasMore": False}
            ),
            cache_segundos=0,
        ),
        hoje=HOJE,
    )
    assert resposta["entregue"] is False
    assert "receita_arrecadada" not in resposta
    assert any("Ausência não é zero" in a for a in resposta["alertas"])


def test_receitas_propria_transferencias_e_rcl() -> None:
    resposta = consultas.receitas_do_ente(
        codigo_ibge="3205309", ano=2025, cliente=cliente_falso(), hoje=HOJE
    )
    resumo = resposta["resumo_propria_transferencias"]
    assert resumo["percentual_transferencias"] is not None
    detalhe = {d["item"]: d["valor_12_meses"] for d in resposta["detalhe_ultimos_12_meses"]}
    assert detalhe["ISS"] == 975566574.76
    assert resposta["rcl_12_meses"] == 3254143515.86
    assert "12 meses" in resposta["fonte"]["metodo"]


def test_despesas_por_funcao_per_capita_e_subfuncoes() -> None:
    resposta = consultas.despesas_por_funcao(
        codigo_ibge="3205309", ano=2025, funcao="saude",
        cliente=cliente_falso(), hoje=HOJE,
    )
    assert resposta["populacao"] == 331785
    saude = resposta["funcoes"][0]
    assert saude["funcao"] == "Saúde"
    assert saude["liquidada"] == 471857624.14  # intra não entrou
    assert saude["liquidada_por_habitante"] == round(471857624.14 / 331785, 2)
    assert {s["subfuncao"] for s in saude["subfuncoes"]} == {
        "Atenção Básica", "FU10 - Administração Geral"
    }
    assert "Defesa Nacional" in resposta["funcoes_sem_registro"]


def test_limites_lrf_pessoal_e_divida_negativa() -> None:
    resposta = consultas.limites_lrf(
        codigo_ibge="3205309", ano=2025, cliente=cliente_falso(), hoje=HOJE
    )
    pessoal = resposta["despesa_com_pessoal"]
    assert pessoal["percentual_sobre_rcl_ajustada"] == 41.17
    assert pessoal["limite_maximo"]["percentual"] == 54
    assert pessoal["situacao"] == "abaixo_da_faixa_de_alerta"
    divida = resposta["divida_consolidada_liquida"]
    assert divida["valor"] < 0 and "negativa" in divida["leitura"]


def test_municipio_pequeno_simplificado_semestral() -> None:
    resposta = consultas.limites_lrf(
        codigo_ibge="3166600", ano=2025, cliente=cliente_falso(), hoje=HOJE
    )
    assert resposta["tipo_demonstrativo"] == "RGF Simplificado"
    assert resposta["periodicidade"] == "S" and resposta["periodo"] == 2
    assert any("simplificado" in a for a in resposta["alertas"])


def test_entregas_e_prazos_atraso_e_retificacao() -> None:
    resposta = consultas.entregas_e_prazos(
        codigo_ibge="3166600", ano=2025, cliente=cliente_falso(), hoje=HOJE
    )
    rreo = next(r for r in resposta["relatorios"] if r["relatorio"] == "RREO")
    assert rreo["simplificado"] is True
    primeiro = rreo["periodos"][0]
    # Bimestre 1 termina 28/02/2025; prazo de referência 30/03; entrega 09/04.
    assert primeiro["atraso_dias"] == 10
    rgf = next(r for r in resposta["relatorios"] if r["relatorio"] == "RGF")
    assert rgf["periodos"][1]["situacao"] == "retificado"
    assert rgf["periodos"][1]["atraso_dias"] is None


def test_historico_nominal_quebra_populacional() -> None:
    resposta = consultas.historico_fiscal(
        codigo_ibge="3205309", indicador="receita_total", anos=3,
        ano_final=2025, cliente=cliente_falso(), hoje=HOJE,
    )
    assert [s["valor"] for s in resposta["serie"]] == [
        3_000_000_000.0, 3_400_000_000.0, 3786072168.87
    ]
    assert resposta["valores_nominais"] is True
    assert any("patamar" in a for a in resposta["alertas"])
    assert resposta["serie"][1]["variacao_nominal_percentual"] == round(
        100 * 400_000_000 / 3_000_000_000, 2
    )


def test_ente_inexistente_e_uniao() -> None:
    cliente = cliente_falso()
    inexistente = consultas.panorama_fiscal(
        codigo_ibge="9999999", cliente=cliente, hoje=HOJE
    )
    assert "erro" in inexistente
    uniao = consultas.panorama_fiscal(codigo_ibge="1", cliente=cliente, hoje=HOJE)
    assert "mcp-portal-transparencia" in uniao["erro"]


def test_cache_e_vazio_nao_cacheado() -> None:
    chamadas = {"n": 0}

    def transporte(url, params):
        chamadas["n"] += 1
        if "/entes" in url:
            return {"items": ENTES, "hasMore": False}
        return {"items": [], "hasMore": False}

    cliente = ClienteSiconfi(transporte=transporte, cache_segundos=3600)
    cliente.entes()
    cliente.entes()
    assert chamadas["n"] == 1
    assert cliente.trilha[-1]["cache"] is True
    cliente.extrato_entregas(3205309, 2025)
    cliente.extrato_entregas(3205309, 2025)
    assert chamadas["n"] == 3  # vazio não entra no cache


def test_erro_de_fonte_vira_erro_claro() -> None:
    def transporte(url, params):
        raise ErroFonte("falha simulada")

    cliente = ClienteSiconfi(transporte=transporte, cache_segundos=0)
    try:
        consultas.buscar_ente(nome="Vitória", cliente=cliente)
        raise AssertionError("deveria ter levantado ErroFonte")
    except ErroFonte:
        pass
