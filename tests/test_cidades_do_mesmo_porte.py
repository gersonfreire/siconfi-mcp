"""Testes offline de cidades_do_mesmo_porte, com uma UF fictícia.

Cidade média de 100 mil habitantes e pares desenhados para cobrir:
seleção por faixa, ordenação por proximidade populacional, reposição
de excluídos dentro do teto de tentativas, mediana/quartis, empate,
exclusões nomeadas com motivo (não entregue, anexo vazio, sem
população de pareamento, sem população do relatório no per capita),
demonstrativo simplificado com RGF semestral de mesmo fim de período,
denominador declarado e exportação. Nenhuma chamada sai para a
internet.
"""

from __future__ import annotations

import datetime as dt

from siconfi_mcp import consultas, exportacao
from siconfi_mcp.cliente import ClienteSiconfi, ErroFonte

HOJE = dt.date(2026, 12, 27)

# codigo -> (nome, uf, regiao, pop_pareamento, pop_relatorio,
#            receita_hab, saude_hab, dependencia_%, pessoal_%, tipo)
CIDADES = {
    3200000: ("Cidade Média", "ES", "SE", 100000, 100000, 9000, 1000, 50, 45, "P"),
    3200001: ("Par Empate", "ES", "SE", 100000, 100000, 9000, 1000, 50, 45, "P"),
    3200002: ("Sem Entrega", "ES", "SE", 105000, 105000, 9000, 1000, 50, 45, "P"),
    3200003: ("Anexo Vazio", "ES", "SE", 95000, 95000, 9000, 1000, 50, 45, "P"),
    3200004: ("Par Perto", "ES", "SE", 110000, 110000, 10000, 1100, 60, 50, "P"),
    3200005: ("Par Abaixo", "ES", "SE", 90000, 90000, 8000, 900, 40, 40, "P"),
    3200006: ("Sem População Relatório", "ES", "SE", 120000, 0, 9500, 1000, 55, 48, "P"),
    3200007: ("Pequena Simplificada", "ES", "SE", 60000, 60000, 12000, 1500, 80, 52, "S"),
    3200008: ("Par Longe", "ES", "SE", 180000, 180000, 11000, 1200, 70, 55, "P"),
    3200009: ("Fora da Faixa", "ES", "SE", 300000, 300000, 9000, 1000, 50, 45, "P"),
    3200010: ("Sem População Pareamento", "ES", "SE", 0, 100000, 9000, 1000, 50, 45, "P"),
    3100001: ("Par Outra UF", "MG", "SE", 100000, 100000, 9500, 1000, 50, 45, "P"),
    2900001: ("Par Outra Região", "BA", "NE", 100000, 100000, 8500, 1000, 50, 45, "P"),
}

ENTES = [
    {
        "cod_ibge": codigo,
        "ente": dados[0],
        "capital": "0  ",
        "regiao": dados[2],
        "uf": dados[1],
        "esfera": "M",
        "exercicio": 2027,
        "populacao": dados[3] or None,
        "cnpj": "00000000000100",
    }
    for codigo, dados in CIDADES.items()
] + [
    {"cod_ibge": 32, "ente": "Espírito Santo", "capital": "0  ",
     "regiao": "SE", "uf": "BR", "esfera": "E", "exercicio": 2027,
     "populacao": 3975100, "cnpj": "27080530000143"},
]


def _extrato(codigo, ano):
    nome, uf, _regiao, _pop_par, pop_rel, _r, _s, _d, _p, tipo = CIDADES[codigo]
    linhas = []
    periodos_rreo = range(1, 5) if codigo == 3200002 else range(1, 7)
    for periodo in periodos_rreo:
        linhas.append({
            "exercicio": ano, "cod_ibge": codigo, "populacao": pop_rel,
            "instituicao": f"Prefeitura Municipal de {nome} - {uf}",
            "entregavel": (
                "Relatório Resumido de Execução Orçamentária Simplificado"
                if tipo == "S"
                else "Relatório Resumido de Execução Orçamentária"
            ),
            "periodo": periodo, "periodicidade": "B",
            "status_relatorio": "HO",
            "data_status": f"{ano + 1}-01-28T12:41:42Z",
            "tipo_relatorio": tipo,
        })
    periodos_rgf = range(1, 3) if tipo == "S" else range(1, 4)
    for periodo in periodos_rgf:
        linhas.append({
            "exercicio": ano, "cod_ibge": codigo, "populacao": pop_rel,
            "instituicao": f"Prefeitura Municipal de {nome} - {uf}",
            "entregavel": (
                "Relatório de Gestão Fiscal Simplificado"
                if tipo == "S" else "Relatório de Gestão Fiscal"
            ),
            "periodo": periodo,
            "periodicidade": "S" if tipo == "S" else "Q",
            "status_relatorio": "HO",
            "data_status": f"{ano + 1}-01-28T12:41:42Z",
            "tipo_relatorio": tipo,
        })
    return linhas


def _linha(codigo, cod_conta, coluna, valor, conta="", rotulo="Padrão"):
    dados = CIDADES[codigo]
    return {
        "exercicio": 2025, "periodo": 6, "periodicidade": "B",
        "instituicao": f"Prefeitura Municipal de {dados[0]} - {dados[1]}",
        "cod_ibge": codigo, "uf": dados[1], "populacao": dados[4],
        "esfera": "M", "rotulo": rotulo, "cod_conta": cod_conta,
        "conta": conta, "coluna": coluna, "valor": valor,
    }


def _anexo01(codigo):
    dados = CIDADES[codigo]
    pop = dados[4] or 120000
    receita = dados[5] * pop
    exceto_intra = receita * 0.99
    transferencias = exceto_intra * dados[7] / 100
    liquidada = receita * 0.94
    col = "Até o Bimestre (c)"
    return [
        _linha(codigo, "TotalReceitas", col, receita),
        _linha(codigo, "ReceitasExcetoIntraOrcamentarias", col, exceto_intra),
        _linha(codigo, "TransferenciasCorrentes", col, transferencias - 1000),
        _linha(codigo, "TransferenciasDeCapital", col, 1000),
        _linha(codigo, "TotalDespesas",
               "DESPESAS EMPENHADAS ATÉ O BIMESTRE (f)", liquidada * 1.02),
        _linha(codigo, "TotalDespesas",
               "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (h)", liquidada),
        _linha(codigo, "TotalDespesas",
               "DESPESAS PAGAS ATÉ O BIMESTRE (j)", liquidada * 0.98),
    ]


def _anexo02(codigo):
    dados = CIDADES[codigo]
    pop = dados[4] or 120000
    saude = dados[6] * pop
    rotulo = "Total das Despesas Exceto Intra-Orçamentárias"
    return [
        _linha(codigo, "RREO2TotalDespesas",
               "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)", valor,
               conta=conta, rotulo=rotulo)
        for conta, valor in (
            ("DESPESAS (EXCETO INTRA-ORÇAMENTÁRIAS) (I)", saude * 8),
            ("Saúde", saude),
            ("Educação", saude * 1.5),
        )
    ]


def _rgf(codigo):
    pessoal = CIDADES[codigo][8]
    linhas = []
    for cod_conta, valor, percentual in (
        ("DespesaTotalComPessoalDemonstrativoSimplificado", 1000, pessoal),
        ("LimiteMaximoDespesaComPessoalDemonstrativoSimplificado", 2000, 54.0),
        ("LimitePrudencialDespesaComPessoalDemonstrativoSimplificado", 1900, 51.3),
        ("LimiteDeAlertaDespesaComPessoalDemonstrativoSimplificado", 1800, 48.6),
        ("DividaConsolidadaLiquidaDemonstrativoSimplificado", -500, -10.0),
    ):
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
    if "/rreo" in url:
        if codigo == 3200003:
            return {"items": [], "hasMore": False}
        if params.get("no_anexo") == "RREO-Anexo 02":
            return {"items": _anexo02(codigo), "hasMore": False}
        return {"items": _anexo01(codigo), "hasMore": False}
    if "/rgf" in url:
        return {"items": _rgf(codigo), "hasMore": False}
    return {"items": [], "hasMore": False}


def _cliente(transporte_fn=transporte):
    return ClienteSiconfi(transporte=transporte_fn, cache_segundos=0)


def _consultar(**kwargs):
    kwargs.setdefault("codigo_ibge", "3200000")
    kwargs.setdefault("ano", 2025)
    kwargs.setdefault("bimestre", 6)
    kwargs.setdefault("limite_pares", 5)
    return consultas.cidades_do_mesmo_porte(
        cliente=_cliente(), hoje=HOJE, **kwargs
    )


def test_selecao_denominador_e_excluidos_nomeados() -> None:
    resposta = _consultar()
    denominador = resposta["denominador"]
    assert denominador["universo_municipios_abrangencia"] == 10
    assert denominador["excluidos_sem_populacao_pareamento"] == 1
    assert denominador["fora_da_faixa_populacao"] == 1
    assert denominador["candidatos_na_faixa"] == 8
    # Dois excluídos na primeira leva são repostos dentro do teto.
    assert denominador["pares_tentados"] == 7
    assert denominador["pares_incluidos"] == 5
    assert denominador["pares_excluidos_na_coleta"] == 2
    assert denominador["motivos_exclusao_coleta"] == {
        "nao_entregue": 1,
        "anexo_vazio_ou_indisponivel": 1,
    }
    excluidos = {e["cidade"]: e["motivo_exclusao"] for e in resposta["excluidos"]}
    assert excluidos == {
        "Sem Entrega": "nao_entregue",
        "Anexo Vazio": "anexo_vazio_ou_indisponivel",
    }
    assert resposta["excluidos_sem_populacao_pareamento"][0]["cidade"] == (
        "Sem População Pareamento"
    )
    # Ordem por proximidade populacional, não por valor.
    assert [p["cidade"] for p in resposta["pares"]] == [
        "Par Empate",
        "Par Perto",
        "Par Abaixo",
        "Sem População Relatório",
        "Pequena Simplificada",
    ]
    selecao = resposta["selecao"]
    assert selecao["abrangencia"] == "uf"
    assert selecao["faixa_populacao"]["piso_habitantes"] == 50000
    assert selecao["faixa_populacao"]["teto_habitantes"] == 200000
    assert selecao["populacao_pareamento"]["exercicio_declarado_na_fonte"] == 2027
    assert "único critério" in selecao["criterio"]
    assert resposta["cruzamento_sugerido"]["identificador"]["valor"] == "3200000"
    assert resposta["fonte"]["consultas"]
    assert resposta["custo_consultas"]["chamadas_realizadas"] > 0
    assert "cache" in resposta["custo_consultas"]["estimativa_declarada"]


def test_posicao_mediana_quartis_empate_e_pontos_percentuais() -> None:
    resposta = _consultar()
    posicoes = {p["indicador"]: p for p in resposta["posicao_por_indicador"]}

    receita = posicoes["receita_por_habitante"]
    # Sem População Relatório sai do per capita, nomeado no indicador.
    assert receita["pares_incluidos_no_indicador"] == 4
    assert receita["pares_excluidos_no_indicador"] == 1
    assert receita["valor_cidade"] == 9000.0
    assert receita["mediana_pares"] == 9500.0
    assert receita["primeiro_quartil_pares"] == 8750.0
    assert receita["terceiro_quartil_pares"] == 10500.0
    assert receita["posicao_cidade"] == 3 and receita["posicao_de"] == 5
    assert receita["empate_com_par"] is True
    assert receita["diferenca_percentual_vs_mediana"] == -5.26
    assert "Não é ranking de mérito" in receita["leitura_posicao"]

    dependencia = posicoes["dependencia_transferencias_percentual"]
    assert dependencia["pares_incluidos_no_indicador"] == 5
    assert dependencia["mediana_pares"] == 55.0
    assert dependencia["primeiro_quartil_pares"] == 50.0
    assert dependencia["terceiro_quartil_pares"] == 60.0
    assert dependencia["posicao_cidade"] == 4
    # Percentual contra mediana é ponto percentual, não variação.
    assert dependencia["diferenca_pontos_percentuais_vs_mediana"] == -5.0
    assert "diferenca_percentual_vs_mediana" not in dependencia

    # RGF semestral da simplificada fecha em 31/12 como o quadrimestral.
    pessoal = posicoes["pessoal_percentual_rcl"]
    assert pessoal["pares_incluidos_no_indicador"] == 5
    assert pessoal["mediana_pares"] == 48.0
    assert pessoal["posicao_cidade"] == 4
    assert resposta["comparabilidade"]["pares_com_demonstrativo_simplificado"] == 1
    assert any(
        "simplificado" in d
        for d in resposta["comparabilidade"]["diferencas_declaradas"]
    )
    excluidos_indicador = {
        (e["indicador"], e["cidade"]): e["motivo_exclusao"]
        for e in resposta["excluidos_por_indicador"]
    }
    assert excluidos_indicador[
        ("receita_por_habitante", "Sem População Relatório")
    ] == "sem_populacao_confiavel"


def test_abrangencia_regiao_e_brasil() -> None:
    regiao = _consultar(abrangencia="regiao", limite_pares=3)
    nomes = [p["cidade"] for p in regiao["pares"]]
    assert "Par Outra UF" in nomes
    assert "Par Outra Região" not in nomes
    assert regiao["selecao"]["abrangencia"] == "regiao"

    brasil = _consultar(abrangencia="brasil", limite_pares=4)
    nomes = [p["cidade"] for p in brasil["pares"]]
    assert "Par Outra UF" in nomes and "Par Outra Região" in nomes
    assert brasil["denominador"]["universo_municipios_abrangencia"] == 12


def test_faixa_estreita_recusa_posicao_com_denominador() -> None:
    resposta = _consultar(faixa_minima=0.95, faixa_maxima=1.05, limite_pares=5)
    assert resposta["denominador"]["candidatos_na_faixa"] == 3
    assert resposta["denominador"]["pares_incluidos"] == 1
    assert resposta["comparabilidade"]["comparavel"] is False
    assert all(
        p["posicao_recusada"] for p in resposta["posicao_por_indicador"]
    )
    assert all(
        "mediana_pares" not in p for p in resposta["posicao_por_indicador"]
    )
    assert resposta["parcial"] is True


def test_cidade_nao_entregue_nao_coleta_pares() -> None:
    chamadas = []

    def transporte_contando(url, params):
        chamadas.append((url, params.get("id_ente")))
        return transporte(url, params)

    resposta = consultas.cidades_do_mesmo_porte(
        codigo_ibge="3200002", ano=2025, bimestre=6,
        cliente=_cliente(transporte_contando), hoje=HOJE,
    )
    assert resposta["entregue"] is False
    assert resposta["comparabilidade"]["comparavel"] is False
    assert resposta["denominador"]["pares_tentados"] == 0
    assert resposta["excluidos"][0]["motivo_exclusao"] == "nao_entregue"
    # Nenhum par foi consultado: só a lista de entes e o extrato da cidade.
    assert {codigo for _url, codigo in chamadas if codigo} == {3200002}


def test_rgf_sem_periodo_encerrado_exclui_so_dos_limites() -> None:
    # No 2º bimestre, o RGF quadrimestral fechou o 1º quadrimestre
    # (fim em 30/04), mas o semestral da simplificada ainda não fechou
    # período: ela sai só dos limites, nomeada; o RREO segue comparável.
    resposta = _consultar(bimestre=2, limite_pares=8)
    posicoes = {p["indicador"]: p for p in resposta["posicao_por_indicador"]}
    assert posicoes["receita_por_habitante"]["posicao_recusada"] is False
    pessoal = posicoes["pessoal_percentual_rcl"]
    assert pessoal["posicao_recusada"] is False
    assert pessoal["pares_excluidos_no_indicador"] == 1
    excluidos = {
        (e["indicador"], e["cidade"]): e["motivo_exclusao"]
        for e in resposta["excluidos_por_indicador"]
    }
    assert excluidos[
        ("pessoal_percentual_rcl", "Pequena Simplificada")
    ] == "rgf_nao_entregue"


def test_falha_num_par_nao_derruba_a_consulta() -> None:
    def transporte_com_falha(url, params):
        if "/extrato_entregas" in url and int(params["id_ente"]) == 3200004:
            raise ErroFonte("falha simulada")
        return transporte(url, params)

    resposta = consultas.cidades_do_mesmo_porte(
        codigo_ibge="3200000", ano=2025, bimestre=6, limite_pares=5,
        cliente=_cliente(transporte_com_falha), hoje=HOJE,
    )
    assert resposta["denominador"]["pares_incluidos"] == 5
    assert any("Par Perto" in f for f in resposta["falhas_parciais"])
    motivos = {e["cidade"]: e["motivo_exclusao"] for e in resposta["excluidos"]}
    assert motivos["Par Perto"] == "falha_na_fonte"


def test_sem_ano_vale_exercicio_anterior_fechado() -> None:
    resposta = consultas.cidades_do_mesmo_porte(
        codigo_ibge="3200000", cliente=_cliente(), hoje=HOJE
    )
    assert resposta["exercicio"] == 2025 and resposta["bimestre"] == 6
    assert any("exercício anterior fechado" in a for a in resposta["alertas"])


def test_validacao_de_entrada() -> None:
    cliente = _cliente()
    assert "erro" in consultas.cidades_do_mesmo_porte(
        codigo_ibge="3200000", abrangencia="vizinhanca",
        cliente=cliente, hoje=HOJE,
    )
    assert "erro" in consultas.cidades_do_mesmo_porte(
        codigo_ibge="3200000", limite_pares=0, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.cidades_do_mesmo_porte(
        codigo_ibge="3200000", limite_pares=21, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.cidades_do_mesmo_porte(
        codigo_ibge="3200000", faixa_minima=1.5, faixa_maxima=2.0,
        cliente=cliente, hoje=HOJE,
    )
    assert "erro" in consultas.cidades_do_mesmo_porte(
        codigo_ibge="3200000", faixa_minima=0.5, faixa_maxima=0.9,
        cliente=cliente, hoje=HOJE,
    )
    estado = consultas.cidades_do_mesmo_porte(
        codigo_ibge="32", cliente=cliente, hoje=HOJE
    )
    assert "município" in estado["erro"]
    sem_pop = consultas.cidades_do_mesmo_porte(
        codigo_ibge="3200010", cliente=cliente, hoje=HOJE
    )
    assert "população" in sem_pop["erro"]


def test_exportacao_com_denominador_posicao_e_excluidos() -> None:
    resposta = _consultar()
    csv_exportado = exportacao.exportar(
        "cidades_do_mesmo_porte", {"codigo_ibge": "3200000"}, resposta, "csv"
    )
    assert csv_exportado["parcial"] is True
    for secao in ("Pares", "Posicao por indicador", "Excluidos", "Denominador"):
        assert secao in csv_exportado["conteudo"]
    assert "Sem Entrega" in csv_exportado["conteudo"]

    md_exportado = exportacao.exportar(
        "cidades_do_mesmo_porte", {"codigo_ibge": "3200000"}, resposta, "markdown"
    )
    assert md_exportado["conteudo"].startswith(
        "# SICONFI — cidades do mesmo porte"
    )
    assert "mediana_pares" in md_exportado["conteudo"]
