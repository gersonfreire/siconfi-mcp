"""Testes offline de "o que mudou no bimestre" (issue #14).

Cidade média com pares do mesmo porte e valores que mudam por
exercício e bimestre (acumulado de janeiro até o bimestre),
retificação e atraso no extrato, ausência do bimestre atual e da
base, base não comparável no 1º bimestre, base zero/negativa e
município pequeno simplificado com Anexo 14 vazio e RGF semestral.
Nenhuma chamada sai para a internet.
"""

from __future__ import annotations

import datetime as dt

from siconfi_mcp import consultas, exportacao
from siconfi_mcp.cliente import ClienteSiconfi

HOJE = dt.date(2026, 12, 30)

# codigo -> (nome, pop, receita/hab ano, saude/hab ano, educacao/hab ano)
CIDADES = {
    3200000: ("Cidade Média", 100000, 9000, 700, 1500),
    3200001: ("Par Um", 100000, 8000, 900, 1400),
    3200002: ("Par Dois", 105000, 9000, 1000, 1500),
    3200003: ("Par Três", 95000, 10000, 1100, 1600),
    3200004: ("Par Quatro", 110000, 11000, 1200, 1700),
    3200005: ("Par Cinco", 90000, 12000, 1300, 1800),
    3200010: ("Cidade Pequena", 5000, 9000, 1000, 1500),
}

ENTES = [
    {
        "cod_ibge": codigo, "ente": dados[0], "capital": "0  ",
        "regiao": "SE", "uf": "ES", "esfera": "M", "exercicio": 2027,
        "populacao": dados[1], "cnpj": "00000000000100",
    }
    for codigo, dados in CIDADES.items()
]

FATOR_ANO = {2023: 0.9, 2024: 1.0, 2025: 1.2, 2026: 1.32}


def _escala(codigo, ano, bimestre):
    """Acumulado até o bimestre; pares ficam fixos para a mediana."""
    if codigo not in (3200000, 3200010):
        return 1.0
    return FATOR_ANO.get(ano, 1.0) * bimestre / 6


def _data_entrega(ano, periodicidade, periodo, atraso=False):
    if periodicidade == "A":
        return f"{ano + 1}-04-20T12:00:00Z"
    meses = {"B": 2, "Q": 4, "S": 6}[periodicidade] * periodo
    if meses >= 12:
        return f"{ano + 1}-02-15T12:00:00Z" if atraso else f"{ano + 1}-01-20T12:00:00Z"
    mes = meses + (2 if atraso else 1)
    return f"{ano}-{mes:02d}-{'15' if atraso else '10'}T12:00:00Z"


def _extrato(codigo, ano, simplificado=False, faltantes=(), retificados=(),
             atrasados=()):
    nome = CIDADES[codigo][0]
    instituicao = f"Prefeitura Municipal de {nome} - ES"
    pop = CIDADES[codigo][1]
    linhas = []

    def adicionar(relatorio, entregavel, periodo, periodicidade):
        if (codigo, ano, relatorio, periodo) in faltantes:
            return
        retificado = (codigo, ano, relatorio, periodo) in retificados
        linhas.append({
            "exercicio": ano, "cod_ibge": codigo, "populacao": pop,
            "instituicao": instituicao, "entregavel": entregavel,
            "periodo": periodo, "periodicidade": periodicidade,
            "status_relatorio": "RE" if retificado else "HO",
            "data_status": _data_entrega(
                ano, periodicidade, periodo,
                atraso=(codigo, ano, relatorio, periodo) in atrasados,
            ),
            "tipo_relatorio": "S" if simplificado else "P",
        })

    for periodo in range(1, 7):
        adicionar(
            "RREO",
            "Relatório Resumido de Execução Orçamentária Simplificado"
            if simplificado
            else "Relatório Resumido de Execução Orçamentária",
            periodo, "B",
        )
    periodicidade_rgf = "S" if simplificado else "Q"
    for periodo in range(1, 3 if simplificado else 4):
        adicionar(
            "RGF",
            "Relatório de Gestão Fiscal Simplificado"
            if simplificado else "Relatório de Gestão Fiscal",
            periodo, periodicidade_rgf,
        )
    adicionar("DCA", "Balanço Anual (DCA)", 1, "A")
    return linhas


def _linha(codigo, cod_conta, coluna, valor, conta="", rotulo="Padrão"):
    return {
        "exercicio": 2025, "periodo": 6, "periodicidade": "B",
        "instituicao": "Prefeitura Municipal de Cidade - ES",
        "cod_ibge": codigo, "uf": "ES", "populacao": CIDADES[codigo][1],
        "esfera": "M", "rotulo": rotulo,
        "cod_conta": cod_conta, "conta": conta, "coluna": coluna,
        "valor": valor,
    }


def _anexo01(codigo, ano, bimestre):
    pop, receita_hab = CIDADES[codigo][1], CIDADES[codigo][2]
    receita = receita_hab * pop * _escala(codigo, ano, bimestre)
    col = "Até o Bimestre (c)"
    return [
        _linha(codigo, "TotalReceitas", col, receita),
        _linha(codigo, "ReceitasExcetoIntraOrcamentarias", col, receita * 0.99),
        _linha(codigo, "TotalDespesas",
               "DESPESAS EMPENHADAS ATÉ O BIMESTRE (f)", receita * 0.96),
        _linha(codigo, "TotalDespesas",
               "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (h)", receita * 0.94),
        _linha(codigo, "TotalDespesas",
               "DESPESAS PAGAS ATÉ O BIMESTRE (j)", receita * 0.92),
    ]


def _anexo02(codigo, ano, bimestre):
    pop = CIDADES[codigo][1]
    escala = _escala(codigo, ano, bimestre)
    saude = CIDADES[codigo][3] * pop * escala
    educacao = CIDADES[codigo][4] * pop * escala
    urbanismo = 500 * pop * escala
    if codigo == 3200000 and ano == 2025 and bimestre == 6:
        urbanismo *= 2
    cultura = 0.0 if ano <= 2024 else 100 * pop * escala
    rotulo = "Total das Despesas Exceto Intra-Orçamentárias"
    return [
        _linha(codigo, "RREO2TotalDespesas",
               "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)", valor,
               conta=conta, rotulo=rotulo)
        for conta, valor in (
            ("DESPESAS (EXCETO INTRA-ORÇAMENTÁRIAS) (I)",
             saude + educacao + urbanismo + cultura),
            ("Saúde", saude),
            ("Educação", educacao),
            ("Urbanismo", urbanismo),
            ("Cultura", cultura),
        )
    ]


def _anexo14(codigo, ano, bimestre):
    aplicado_educacao = {
        (2025, 6): 24.0, (2025, 5): 22.0, (2024, 6): 26.0,
    }.get((ano, bimestre), 25.0)
    linhas = []
    for conta, valor, minimo, aplicado in (
        ("MinimoAnualDasReceitasDeImpostosNaManutencaoEDesenvolvimentoDoEnsinoDemonstrativoSimplificado",
         100_000_000.0, 25, aplicado_educacao),
        ("MinimoAnualDoFUNDEBNaRemuneracaoDoMagisterioComEducacaoInfantilEnsinoFundamentalEMedioDemonstrativoSimplificado",
         80_000_000.0, 70, 75.5),
        ("AplicacaoTotalDasDespesasComAcoesEServicosPublicosDeSaude",
         90_000_000.0, 15, 17.68),
    ):
        linhas.append(_linha(codigo, conta, "Valor Apurado Até o Bimestre", valor))
        linhas.append(_linha(codigo, conta, "% Mínimo a Aplicar no Exercício", minimo))
        linhas.append(_linha(codigo, conta, "% Aplicado Até o Bimestre", aplicado))
    return linhas


def _rgf(codigo, ano, periodo):
    pessoal_pct = {
        (2025, 3): 50.0, (2025, 2): 49.0, (2024, 3): 47.0,
        (2025, 1): 48.0, (2024, 2): 46.0,
    }.get((ano, periodo), 45.0)
    divida_pct = {
        (2025, 3): -10.0, (2025, 2): -9.0, (2024, 3): -12.0,
    }.get((ano, periodo), -5.0)
    linhas = []
    for cod_conta, valor, percentual in (
        ("DespesaTotalComPessoalDemonstrativoSimplificado", 1000, pessoal_pct),
        ("LimiteMaximoDespesaComPessoalDemonstrativoSimplificado", 2000, 54.0),
        ("LimitePrudencialDespesaComPessoalDemonstrativoSimplificado", 1900, 51.3),
        ("LimiteDeAlertaDespesaComPessoalDemonstrativoSimplificado", 1800, 48.6),
        ("DividaConsolidadaLiquidaDemonstrativoSimplificado", -500, divida_pct),
        ("LimiteDefinidoPorResolucaoDoSenadoFederalDividaConsolidadaDemonstrativoSimplificado",
         3000, 120.0),
    ):
        linhas.append(_linha(codigo, cod_conta, "VALOR", valor))
        linhas.append(_linha(codigo, cod_conta, "% SOBRE A RCL AJUSTADA", percentual))
    return linhas


def _cliente(*, faltantes=(), retificados=(), atrasados=(),
             anexo14_vazio=False):
    def transporte(url, params):
        if "/entes" in url:
            return {"items": ENTES, "hasMore": False}
        codigo = int(params.get("id_ente") or 0)
        if "/extrato_entregas" in url:
            return {
                "items": _extrato(
                    codigo, int(params["an_referencia"]),
                    simplificado=codigo == 3200010,
                    faltantes=faltantes, retificados=retificados,
                    atrasados=atrasados,
                ),
                "hasMore": False,
            }
        if "/rreo" in url:
            ano = int(params["an_exercicio"])
            bimestre = int(params["nr_periodo"])
            anexo = params.get("no_anexo")
            if anexo == "RREO-Anexo 02":
                return {"items": _anexo02(codigo, ano, bimestre),
                        "hasMore": False}
            if anexo == "RREO-Anexo 14":
                if anexo14_vazio:
                    return {"items": [], "hasMore": False}
                return {"items": _anexo14(codigo, ano, bimestre),
                        "hasMore": False}
            if anexo == "RREO-Anexo 01":
                return {"items": _anexo01(codigo, ano, bimestre),
                        "hasMore": False}
            return {"items": [], "hasMore": False}
        if "/rgf" in url:
            return {
                "items": _rgf(
                    codigo, int(params["an_exercicio"]),
                    int(params["nr_periodo"]),
                ),
                "hasMore": False,
            }
        return {"items": [], "hasMore": False}

    return ClienteSiconfi(transporte=transporte, cache_segundos=0)


def _mudou(cliente=None, **kwargs):
    kwargs.setdefault("codigo_ibge", "3200000")
    kwargs.setdefault("ano", 2025)
    kwargs.setdefault("bimestre", 6)
    return consultas.o_que_mudou_no_bimestre(
        cliente=cliente or _cliente(), hoje=HOJE, **kwargs
    )


def test_mudanca_completa_com_bases_explicitas() -> None:
    resposta = _mudou(
        cliente=_cliente(
            retificados={(3200000, 2025, "RREO", 6)},
            atrasados={(3200000, 2025, "RREO", 5)},
        )
    )
    assert resposta["entregue"] is True
    periodos = resposta["periodos_comparados"]
    assert periodos["atual"]["rotulo"] == "6º bimestre de 2025"
    assert periodos["bimestre_anterior"]["rotulo"] == "5º bimestre de 2025"
    assert periodos["mesmo_bimestre_ano_anterior"]["rotulo"] == (
        "6º bimestre de 2024"
    )
    receita = next(
        i for i in resposta["indicadores"]
        if i["chave"] == "receita_arrecadada"
    )
    assert receita["valor_atual"] == 1_080_000_000.0
    vs_ano = receita["vs_mesmo_bimestre_ano_anterior"]
    assert vs_ano["valor_base"] == 900_000_000.0
    assert vs_ano["diferenca_percentual"] == 20.0
    assert "6º bimestre de 2024" in vs_ano["denominador"]
    assert receita["incremento_no_bimestre"]["valor"] == 180_000_000.0
    saude = next(
        i for i in resposta["indicadores"]
        if i["chave"] == "saude_por_habitante"
    )
    assert saude["valor_atual"] == 840.0
    assert saude["populacao_atual"] == 100000
    urbanismo = next(
        f for f in resposta["despesa_por_funcao"]
        if f["funcao"] == "Urbanismo"
    )
    assert urbanismo["vs_mesmo_bimestre_ano_anterior"][
        "diferenca_percentual"
    ] == 140.0
    assert resposta["maiores_variacoes"]
    assert all(
        "diferenca_percentual" in item and item["base"]["rotulo"]
        for item in resposta["maiores_variacoes"]
    )
    # Maiores variações preferem acumulados do mesmo tamanho.
    assert all(
        item["comparacao"] == "mesmo_bimestre_ano_anterior"
        for item in resposta["maiores_variacoes"]
    )
    assert "mesmo bimestre do ano anterior" in resposta[
        "criterio_maiores_variacoes"
    ]
    # Mínimos só do Anexo 14, em pontos percentuais.
    educacao = next(
        m for m in resposta["minimos_educacao_saude"]
        if m["chave"] == "educacao"
    )
    assert educacao["atual"]["fonte_anexo"].startswith("RREO Anexo 14")
    assert educacao["vs_mesmo_bimestre_ano_anterior"][
        "diferenca_pontos_percentuais"
    ] == -2.0
    assert "diferenca_percentual" not in educacao[
        "vs_mesmo_bimestre_ano_anterior"
    ]
    # Limites da LRF em pontos percentuais.
    pessoal = resposta["limites_lrf"]["pessoal"]
    assert pessoal["vs_periodo_anterior"][
        "diferenca_pontos_percentuais"
    ] == 1.0
    assert pessoal["vs_mesmo_periodo_ano_anterior"][
        "diferenca_pontos_percentuais"
    ] == 3.0
    assert resposta["limites_lrf"]["atual"]["rotulo"] == (
        "3º quadrimestre de 2025"
    )
    # Eventos: retificação sem atraso calculável e atraso declarado.
    eventos = {
        (e["relatorio"], e["exercicio"], e["periodo"]): e
        for e in resposta["eventos_do_periodo"]
    }
    retificado = eventos[("RREO", 2025, 6)]
    assert retificado["tipo_evento"] == "retificacao"
    assert retificado["atraso_dias"] is None
    atrasado = eventos[("RREO", 2025, 5)]
    assert atrasado["atraso_dias"] > 0
    assert "prazo de referência" in atrasado["leitura"]
    # Mediana de pares sem ranking, com denominador e custo declarado.
    comparacao = resposta["comparacao_cidades_mesmo_porte"]
    assert comparacao["comparavel"] is True
    saude_mediana = next(
        i for i in comparacao["indicadores"]
        if i["indicador"] == "saude_por_habitante"
    )
    assert saude_mediana["mediana_pares"] == 1100
    assert "incluir_pares=false" in resposta["custo_de_chamadas"]["com_pares"]
    # Textos citáveis e roteiro ligado à pauta.
    markdown = resposta["linha_do_tempo_markdown"]
    assert markdown.startswith("## O que mudou no bimestre")
    assert "autodeclarados pelo ente" in markdown
    assert "https://gersonfreire.github.io/" in markdown
    assert "https://github.com/gersonfreire/siconfi-mcp" in markdown
    cartao = resposta["cartao_compartilhavel"]
    assert "Cidade Média/ES" in cartao
    assert "6º bimestre de 2025" in cartao
    assert "autodeclarado" in cartao
    assert "https://gersonfreire.github.io/" in cartao
    roteiro = resposta["roteiro_controle_social_bimestral"]
    assert roteiro["passos"]
    assert any(
        "pauta_audiencia_publica" in passo for passo in roteiro["passos"]
    )
    assert roteiro["perguntas_sugeridas"]
    assert all(
        p["documento_a_pedir"] and p["ponto_a_esclarecer"]
        for p in roteiro["perguntas_sugeridas"]
    )
    csv_linhas = resposta["variacoes_csv"].strip().splitlines()
    assert csv_linhas[0].startswith("indicador,comparacao,valor_atual")
    assert len(csv_linhas) > 10
    assert resposta["cruzamento_sugerido"]["identificador"]["valor"] == (
        "3200000"
    )
    assert resposta["fonte"]["exercicio"] == 2025
    texto = markdown + cartao
    for proibido in ("irregularidade apurada", "descumpriu a lei", "fraude"):
        assert proibido not in texto


def test_base_zero_omite_percentual_mas_mantem_diferenca() -> None:
    resposta = _mudou(incluir_pares=False)
    cultura = next(
        f for f in resposta["despesa_por_funcao"]
        if f["funcao"] == "Cultura"
    )
    vs_ano = cultura["vs_mesmo_bimestre_ano_anterior"]
    assert vs_ano["valor_base"] == 0.0
    assert "diferenca_percentual" not in vs_ano
    assert vs_ano["diferenca_absoluta"] > 0
    assert "base zero ou negativa" in vs_ano["percentual_omitido_motivo"]


def test_base_negativa_omite_percentual() -> None:
    foto_atual = {
        "entregue": True, "bimestre": 6, "rotulo": "6º bimestre de 2025",
    }
    foto_base = {
        "entregue": True, "bimestre": 6, "rotulo": "6º bimestre de 2024",
        "exercicio": 2024, "situacao": "entregue",
    }
    variacao = consultas._variacao_bimestre(
        100.0, foto_atual, -50.0, foto_base,
        comparacao="mesmo_bimestre_ano_anterior",
    )
    assert "diferenca_percentual" not in variacao
    assert variacao["diferenca_absoluta"] == 150.0
    assert "base zero ou negativa" in variacao["percentual_omitido_motivo"]


def test_primeiro_bimestre_base_nao_comparavel() -> None:
    resposta = _mudou(ano=2025, bimestre=1, incluir_pares=False)
    receita = next(
        i for i in resposta["indicadores"]
        if i["chave"] == "receita_arrecadada"
    )
    vs_anterior = receita["vs_bimestre_anterior"]
    assert vs_anterior["comparavel"] is False
    assert "diferenca_percentual" not in vs_anterior
    assert "diferenca_absoluta" not in vs_anterior
    assert any(
        "não é recorte comparável" in motivo
        for motivo in vs_anterior["motivos_recusa"]
    )
    assert receita["incremento_no_bimestre"]["valor"] is None
    # Mesmo bimestre do ano anterior segue comparável.
    assert receita["vs_mesmo_bimestre_ano_anterior"][
        "diferenca_percentual"
    ] == 20.0
    # Mínimo intermediário nunca é fechamento do ano.
    assert "nunca" in resposta["minimos_educacao_saude"][0][
        "leitura_fechamento"
    ]
    assert "fechamento do ano" in resposta["linha_do_tempo_markdown"]


def test_bimestre_atual_nao_entregue_sem_numero_nem_sem_mudanca() -> None:
    resposta = _mudou(
        cliente=_cliente(faltantes={(3200000, 2025, "RREO", 6)}),
    )
    assert resposta["entregue"] is False
    assert resposta["situacao"] == "nao_entregue"
    for indicador in resposta["indicadores"]:
        assert indicador["valor_atual"] is None
        for chave in (
            "vs_bimestre_anterior",
            "vs_mesmo_bimestre_ano_anterior",
        ):
            assert indicador[chave]["comparavel"] is False
            assert "diferenca_percentual" not in indicador[chave]
            assert "diferenca_absoluta" not in indicador[chave]
    assert resposta["maiores_variacoes"] == []
    assert "R$ 0" not in resposta["linha_do_tempo_markdown"]
    assert "sem mudança" in resposta["cartao_compartilhavel"]
    assert any(
        e["tipo_evento"] == "ausencia_apos_prazo_referencia"
        for e in resposta["eventos_do_periodo"]
    )
    assert resposta["roteiro_controle_social_bimestral"][
        "perguntas_sugeridas"
    ]
    assert resposta["fonte"]["fonte_oficial"].startswith(
        "Secretaria do Tesouro Nacional"
    )


def test_base_anterior_ausente_recusa_so_essa_comparacao() -> None:
    resposta = _mudou(
        cliente=_cliente(faltantes={(3200000, 2025, "RREO", 5)}),
        incluir_pares=False,
    )
    assert resposta["entregue"] is True
    receita = next(
        i for i in resposta["indicadores"]
        if i["chave"] == "receita_arrecadada"
    )
    assert receita["vs_bimestre_anterior"]["comparavel"] is False
    assert "diferenca_percentual" not in receita["vs_bimestre_anterior"]
    assert receita["vs_mesmo_bimestre_ano_anterior"][
        "diferenca_percentual"
    ] == 20.0
    assert resposta["parcial"] is True
    assert any(
        "bimestre anterior" in motivo
        for motivo in resposta["parcial_motivos"]
    )


def test_municipio_pequeno_simplificado_semestral_anexo14_vazio() -> None:
    resposta = _mudou(
        cliente=_cliente(anexo14_vazio=True),
        codigo_ibge="3200010", incluir_pares=False,
    )
    assert resposta["demonstrativo"]["simplificado"] is True
    assert resposta["demonstrativo"]["rgf_periodicidade"] == "S"
    assert "semestral" in resposta["demonstrativo"]["leitura"]
    assert resposta["limites_lrf"]["atual"]["rotulo"] == (
        "2º semestre de 2025"
    )
    for minimo in resposta["minimos_educacao_saude"]:
        assert minimo["atual"]["disponivel"] is False
        assert minimo["atual"]["percentual_aplicado_ate_bimestre"] is None
        assert "diferenca_pontos_percentuais" not in minimo[
            "vs_mesmo_bimestre_ano_anterior"
        ]
    assert "R$ 0" not in resposta["linha_do_tempo_markdown"]
    assert resposta["parcial"] is True


def test_exportacao_markdown_e_csv_com_fonte_e_parcialidade() -> None:
    resposta = _mudou(
        cliente=_cliente(faltantes={(3200000, 2025, "RREO", 5)}),
        incluir_pares=False,
    )
    md = exportacao.exportar(
        "o_que_mudou_no_bimestre", {"codigo_ibge": "3200000"},
        resposta, "markdown",
    )
    assert "o que mudou no bimestre" in md["conteudo"].lower()
    assert "SICONFI" in md["conteudo"]
    assert md["parcial"] is True
    assert "Aviso:" in md["conteudo"]
    csv_saida = exportacao.exportar(
        "o_que_mudou_no_bimestre", {"codigo_ibge": "3200000"},
        resposta, "csv",
    )
    assert "secao" in csv_saida["conteudo"]
    assert "eventos_do_periodo" in csv_saida["conteudo"]
    assert csv_saida["parcial"] is True


def test_bimestre_invalido_erro_com_fonte() -> None:
    resposta = _mudou(bimestre=7)
    assert "erro" in resposta
    assert resposta["fonte"]["fonte_oficial"].startswith(
        "Secretaria do Tesouro Nacional"
    )
