"""Testes offline do cartão do cidadão (issue #11).

Cidade de 100 mil habitantes e cinco pares do mesmo porte desenhados
para mediana conhecida; Anexo 14 com os três mínimos. Cobrem o
retrato único em linguagem simples, o cartão compartilhável, as
recusas por falta de dados (não entregue, anexo vazio/indisponível,
sem pares) e a exportação. Nenhuma chamada sai para a internet.
"""

from __future__ import annotations

import datetime as dt

from siconfi_mcp import consultas, exportacao
from siconfi_mcp.cliente import ClienteSiconfi, ErroFonte

HOJE = dt.date(2026, 12, 29)

# codigo -> (nome, pop, receita/hab, saude/hab, educacao/hab)
CIDADES = {
    3200000: ("Cidade Média", 100000, 9000, 1000, 1500),
    3200001: ("Par Um", 100000, 8000, 900, 1400),
    3200002: ("Par Dois", 105000, 9000, 1000, 1500),
    3200003: ("Par Três", 95000, 10000, 1100, 1600),
    3200004: ("Par Quatro", 110000, 11000, 1200, 1700),
    3200005: ("Par Cinco", 90000, 12000, 1300, 1800),
    3200099: ("Sem Entrega", 100000, 9000, 1000, 1500),
}

ENTES = [
    {
        "cod_ibge": codigo, "ente": dados[0], "capital": "0  ",
        "regiao": "SE", "uf": "ES", "esfera": "M", "exercicio": 2027,
        "populacao": dados[1], "cnpj": "00000000000100",
    }
    for codigo, dados in CIDADES.items()
] + [
    {"cod_ibge": 32, "ente": "Espírito Santo", "capital": "0  ",
     "regiao": "SE", "uf": "BR", "esfera": "E", "exercicio": 2027,
     "populacao": 3975100, "cnpj": "27080530000143"},
]


def _extrato(codigo, ano):
    if codigo == 32:
        nome, instituicao = "Espírito Santo", "Governo do Estado do Espírito Santo"
        pop = 3975100
    else:
        nome = CIDADES[codigo][0]
        instituicao = f"Prefeitura Municipal de {nome} - ES"
        pop = CIDADES[codigo][1]
    periodos = range(1, 6) if codigo == 3200099 else range(1, 7)
    linhas = [
        {
            "exercicio": ano, "cod_ibge": codigo, "populacao": pop,
            "instituicao": instituicao,
            "entregavel": "Relatório Resumido de Execução Orçamentária",
            "periodo": periodo, "periodicidade": "B",
            "status_relatorio": "HO",
            "data_status": f"{ano + 1}-01-28T12:41:42Z",
            "tipo_relatorio": "P",
        }
        for periodo in periodos
    ]
    linhas += [
        {
            "exercicio": ano, "cod_ibge": codigo, "populacao": pop,
            "instituicao": instituicao,
            "entregavel": "Relatório de Gestão Fiscal",
            "periodo": periodo, "periodicidade": "Q",
            "status_relatorio": "HO",
            "data_status": f"{ano + 1}-01-28T12:41:42Z",
            "tipo_relatorio": "P",
        }
        for periodo in range(1, 4)
    ]
    return linhas


def _linha(codigo, cod_conta, coluna, valor, conta="", rotulo="Padrão"):
    pop = 3975100 if codigo == 32 else CIDADES[codigo][1]
    return {
        "exercicio": 2025, "periodo": 6, "periodicidade": "B",
        "instituicao": "Prefeitura Municipal de Cidade - ES",
        "cod_ibge": codigo, "uf": "ES", "populacao": pop,
        "esfera": "E" if codigo == 32 else "M", "rotulo": rotulo,
        "cod_conta": cod_conta, "conta": conta, "coluna": coluna,
        "valor": valor,
    }


def _valores(codigo):
    if codigo == 32:
        return 3975100, 9000, 1000, 1500
    return CIDADES[codigo][1], CIDADES[codigo][2], CIDADES[codigo][3], CIDADES[codigo][4]


def _anexo01(codigo):
    pop, receita_hab, _s, _e = _valores(codigo)
    receita = receita_hab * pop
    col = "Até o Bimestre (c)"
    return [
        _linha(codigo, "TotalReceitas", col, receita),
        _linha(codigo, "ReceitasExcetoIntraOrcamentarias", col, receita * 0.99),
        _linha(codigo, "TransferenciasCorrentes", col, receita * 0.49),
        _linha(codigo, "TransferenciasDeCapital", col, receita * 0.01),
        _linha(codigo, "TotalDespesas",
               "DESPESAS EMPENHADAS ATÉ O BIMESTRE (f)", receita * 0.96),
        _linha(codigo, "TotalDespesas",
               "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (h)", receita * 0.94),
        _linha(codigo, "TotalDespesas",
               "DESPESAS PAGAS ATÉ O BIMESTRE (j)", receita * 0.92),
    ]


def _anexo02(codigo):
    pop, _r, saude_hab, educacao_hab = _valores(codigo)
    rotulo = "Total das Despesas Exceto Intra-Orçamentárias"
    return [
        _linha(codigo, "RREO2TotalDespesas",
               "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)", valor,
               conta=conta, rotulo=rotulo)
        for conta, valor in (
            ("DESPESAS (EXCETO INTRA-ORÇAMENTÁRIAS) (I)",
             (saude_hab + educacao_hab) * pop * 2),
            ("Saúde", saude_hab * pop),
            ("Educação", educacao_hab * pop),
        )
    ]


def _anexo14(codigo, aplicado_educacao=28.88):
    linhas = []
    for conta, valor, minimo, aplicado in (
        ("MinimoAnualDasReceitasDeImpostosNaManutencaoEDesenvolvimentoDoEnsinoDemonstrativoSimplificado",
         719_860_017.6, 25, aplicado_educacao),
        ("MinimoAnualDoFUNDEBNaRemuneracaoDoMagisterioComEducacaoInfantilEnsinoFundamentalEMedioDemonstrativoSimplificado",
         300_000_000.0, 70, 75.5),
        ("AplicacaoTotalDasDespesasComAcoesEServicosPublicosDeSaude",
         432_597_552.77, 15, 17.68),
    ):
        linhas.append(_linha(codigo, conta, "Valor Apurado Até o Bimestre", valor))
        linhas.append(_linha(codigo, conta, "% Mínimo a Aplicar no Exercício", minimo))
        linhas.append(_linha(codigo, conta, "% Aplicado Até o Bimestre", aplicado))
    return linhas


def _rgf(codigo):
    linhas = []
    for cod_conta, valor, percentual in (
        ("DespesaTotalComPessoalDemonstrativoSimplificado", 1000, 45.0),
        ("LimiteMaximoDespesaComPessoalDemonstrativoSimplificado", 2000, 54.0),
        ("LimitePrudencialDespesaComPessoalDemonstrativoSimplificado", 1900, 51.3),
        ("LimiteDeAlertaDespesaComPessoalDemonstrativoSimplificado", 1800, 48.6),
        ("DividaConsolidadaLiquidaDemonstrativoSimplificado", -500, -10.0),
    ):
        linhas.append(_linha(codigo, cod_conta, "VALOR", valor))
        linhas.append(_linha(codigo, cod_conta, "% SOBRE A RCL AJUSTADA", percentual))
    return linhas


def _cliente(*, anexo14_vazio=False, anexo02_falha=False, aplicado_educacao=28.88):
    def transporte(url, params):
        if "/entes" in url:
            return {"items": ENTES, "hasMore": False}
        codigo = int(params.get("id_ente") or 0)
        if "/extrato_entregas" in url:
            return {"items": _extrato(codigo, int(params["an_referencia"])),
                    "hasMore": False}
        if "/rreo" in url:
            anexo = params.get("no_anexo")
            if anexo == "RREO-Anexo 02":
                if anexo02_falha and codigo == 3200000:
                    raise ErroFonte("HTTP 500 simulado")
                return {"items": _anexo02(codigo), "hasMore": False}
            if anexo == "RREO-Anexo 14":
                if anexo14_vazio:
                    return {"items": [], "hasMore": False}
                return {"items": _anexo14(codigo, aplicado_educacao),
                        "hasMore": False}
            return {"items": _anexo01(codigo), "hasMore": False}
        if "/rgf" in url:
            return {"items": _rgf(codigo), "hasMore": False}
        return {"items": [], "hasMore": False}

    return ClienteSiconfi(transporte=transporte, cache_segundos=0)


def _cartao(cliente=None, **kwargs):
    kwargs.setdefault("codigo_ibge", "3200000")
    kwargs.setdefault("ano", 2025)
    kwargs.setdefault("bimestre", 6)
    return consultas.cartao_do_cidadao(
        cliente=cliente or _cliente(), hoje=HOJE, **kwargs
    )


def test_cartao_completo_numa_resposta_so() -> None:
    resposta = _cartao()
    assert resposta["entregue"] is True
    assert resposta["exercicio"] == 2025
    assert resposta["bimestre"] == 6
    assert resposta["populacao"] == 100000
    assert resposta["denominadores"]["populacao"]["valor"] == 100000

    arrecadacao = resposta["arrecadacao"]
    assert arrecadacao["disponivel"] is True
    assert arrecadacao["valor"] == 900_000_000
    assert arrecadacao["por_habitante"] == 9000

    saude = resposta["saude_e_educacao"]["saude"]
    educacao = resposta["saude_e_educacao"]["educacao"]
    assert saude["por_habitante"] == 1000
    assert educacao["por_habitante"] == 1500
    assert saude["percentual_do_total_liquidada_exceto_intra"] == 20.0

    minimos = {m["chave"]: m for m in resposta["minimos_educacao_saude"]}
    assert minimos["educacao"]["percentual_aplicado_ate_bimestre"] == 28.88
    assert minimos["educacao"]["situacao"] == "cumpriu_o_minimo_no_exercicio"
    assert minimos["fundeb"]["percentual_minimo_exercicio"] == 70
    assert minimos["saude"]["situacao"] == "cumpriu_o_minimo_no_exercicio"
    assert all("Anexo 14" in m["fonte_anexo"] for m in minimos.values())

    comparacao = resposta["comparacao_cidades_mesmo_porte"]
    assert comparacao["comparavel"] is True
    assert comparacao["denominador"]["pares_incluidos"] == 5
    # "Sem Entrega" também está na faixa: tentada, excluída com motivo.
    assert comparacao["denominador"]["pares_tentados"] == 6
    assert comparacao["denominador"]["pares_excluidos_na_coleta"] == 1
    assert comparacao["denominador"]["candidatos_na_faixa"] == 6
    medianas = {i["indicador"]: i for i in comparacao["indicadores"]}
    assert medianas["receita_por_habitante"]["mediana_pares"] == 10000
    assert medianas["saude_por_habitante"]["mediana_pares"] == 1100
    assert medianas["educacao_por_habitante"]["mediana_pares"] == 1600
    # Sem posição nem ranking no cartão.
    assert all("posicao" not in i for i in comparacao["indicadores"])
    assert resposta["fonte"]["exercicio"] == 2025
    assert "6º bimestre de 2025" in resposta["fonte"]["periodo"]


def test_cartao_compartilhavel_curto_com_fonte_e_link() -> None:
    resposta = _cartao()
    cartao = resposta["cartao_compartilhavel"]
    assert "O orçamento de Cidade Média/ES em linguagem simples" in cartao
    assert "Arrecadou: R$ 900.000.000,00 (R$ 9.000,00 por habitante)" in cartao
    assert "Saúde: R$ 1.000,00 por habitante" in cartao
    assert "Educação: R$ 1.500,00 por habitante" in cartao
    assert "28,88%" in cartao and "Anexo 14" in cartao
    assert "mediana" in cartao and "não é ranking" in cartao
    assert "SICONFI" in cartao and "não é auditoria" in cartao
    assert "https://github.com/gersonfreire/siconfi-mcp" in cartao
    assert len(cartao.splitlines()) <= 12
    for proibido in ("melhor gestão", "pior gestão", "irregularidade",
                     "descumpriu", "ranking de gestão: 1"):
        assert proibido not in cartao
    assert resposta["cartao_markdown"].startswith("## O orçamento de")
    assert any("arrecadou" in frase for frase in resposta["resumo_em_portugues_comum"])


def test_minimo_em_bimestre_intermediario_nao_e_fechamento() -> None:
    resposta = _cartao(
        cliente=_cliente(aplicado_educacao=20.0), bimestre=3, incluir_pares=False
    )
    minimos = {m["chave"]: m for m in resposta["minimos_educacao_saude"]}
    assert minimos["educacao"]["situacao"] == "abaixo_do_minimo_ate_o_bimestre"
    assert "exercício inteiro" in minimos["educacao"]["leitura"]
    assert "descumpriu" not in resposta["cartao_compartilhavel"]
    assert resposta["comparacao_cidades_mesmo_porte"]["comparavel"] is False
    assert "não pedida" in resposta["comparacao_cidades_mesmo_porte"]["motivos_recusa"][0]


def test_nao_entregue_nunca_vira_zero() -> None:
    resposta = _cartao(codigo_ibge="3200099")
    assert resposta["entregue"] is False
    assert resposta["situacao"] == "nao_entregue"
    assert "arrecadacao" not in resposta
    assert "ausência não é zero" in resposta["cartao_compartilhavel"]
    assert "R$ 0" not in resposta["cartao_compartilhavel"]
    assert resposta["comparacao_cidades_mesmo_porte"]["comparavel"] is False
    assert resposta["fonte"]["exercicio"] == 2025


def test_anexo14_vazio_minimos_indisponiveis_declarados() -> None:
    resposta = _cartao(cliente=_cliente(anexo14_vazio=True), incluir_pares=False)
    assert resposta["arrecadacao"]["disponivel"] is True
    assert all(not m["disponivel"] for m in resposta["minimos_educacao_saude"])
    assert all(m["percentual_aplicado_ate_bimestre"] is None
               for m in resposta["minimos_educacao_saude"])
    assert resposta["parcial"] is True
    assert "indisponível" in resposta["cartao_compartilhavel"]
    assert "0,00%" not in resposta["cartao_compartilhavel"]


def test_falha_anexo02_saude_educacao_recusados_com_motivo() -> None:
    resposta = _cartao(cliente=_cliente(anexo02_falha=True), incluir_pares=False)
    for area in resposta["saude_e_educacao"].values():
        assert area["disponivel"] is False
        assert area["por_habitante"] is None
        assert "indisponível" in area["motivo_indisponivel"]
    assert resposta["parcial"] is True
    assert resposta["falhas_parciais"]
    # O resto do cartão continua entregue.
    assert resposta["arrecadacao"]["valor"] == 900_000_000


def test_estado_sem_pares_mas_com_cartao() -> None:
    resposta = _cartao(codigo_ibge="32")
    assert resposta["entregue"] is True
    assert resposta["arrecadacao"]["disponivel"] is True
    comparacao = resposta["comparacao_cidades_mesmo_porte"]
    assert comparacao["comparavel"] is False
    assert "município" in comparacao["motivos_recusa"][0]


def test_exportacao_markdown_e_csv_do_cartao() -> None:
    resposta = _cartao(incluir_pares=False)
    md = exportacao.exportar(
        "cartao_do_cidadao", {"codigo_ibge": "3200000"}, resposta, "markdown"
    )
    assert "cartão do cidadão" in md["conteudo"]
    assert "SICONFI" in md["conteudo"]
    csv_saida = exportacao.exportar(
        "cartao_do_cidadao", {"codigo_ibge": "3200000"}, resposta, "csv"
    )
    assert "secao" in csv_saida["conteudo"]
    assert "900000000" in csv_saida["conteudo"]
