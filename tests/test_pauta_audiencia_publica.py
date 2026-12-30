"""Testes offline da pauta de audiência pública (issue #13).

Cidade média com pares do mesmo porte e sinais desenhados (mínimo de
educação abaixo no fechamento, pessoal na faixa de alerta, dependência
alta, saúde abaixo da mediana), município pequeno simplificado com
Anexo 14 vazio, entrega ausente e cidade sem sinal relevante. Nenhuma
chamada sai para a internet.
"""

from __future__ import annotations

import datetime as dt

from siconfi_mcp import consultas, exportacao
from siconfi_mcp.cliente import ClienteSiconfi

HOJE = dt.date(2026, 12, 30)

# codigo -> (nome, pop, receita/hab, saude/hab, educacao/hab)
CIDADES = {
    3200000: ("Cidade Média", 100000, 9000, 700, 1500),
    3200001: ("Par Um", 100000, 8000, 900, 1400),
    3200002: ("Par Dois", 105000, 9000, 1000, 1500),
    3200003: ("Par Três", 95000, 10000, 1100, 1600),
    3200004: ("Par Quatro", 110000, 11000, 1200, 1700),
    3200005: ("Par Cinco", 90000, 12000, 1300, 1800),
    3200010: ("Cidade Pequena", 5000, 9000, 1000, 1500),
    3200099: ("Sem Entrega", 100000, 9000, 1000, 1500),
}

ENTES = [
    {
        "cod_ibge": codigo, "ente": dados[0], "capital": "0  ",
        "regiao": "SE", "uf": "ES", "esfera": "M", "exercicio": 2027,
        "populacao": dados[1], "cnpj": "00000000000100",
    }
    for codigo, dados in CIDADES.items()
]


def _data_entrega(ano, periodicidade, periodo):
    meses = {"B": 2, "Q": 4, "S": 6}[periodicidade] * periodo
    if meses >= 12:
        return f"{ano + 1}-01-20T12:00:00Z"
    return f"{ano}-{meses + 1:02d}-10T12:00:00Z"


def _extrato(codigo, ano, simplificado=False):
    nome = CIDADES[codigo][0]
    instituicao = f"Prefeitura Municipal de {nome} - ES"
    pop = CIDADES[codigo][1]
    linhas = []
    periodos_rreo = range(1, 6) if codigo == 3200099 else range(1, 7)
    for periodo in periodos_rreo:
        linhas.append({
            "exercicio": ano, "cod_ibge": codigo, "populacao": pop,
            "instituicao": instituicao,
            "entregavel": (
                "Relatório Resumido de Execução Orçamentária Simplificado"
                if simplificado
                else "Relatório Resumido de Execução Orçamentária"
            ),
            "periodo": periodo, "periodicidade": "B",
            "status_relatorio": "HO",
            "data_status": _data_entrega(ano, "B", periodo),
            "tipo_relatorio": "S" if simplificado else "P",
        })
    periodicidade_rgf = "S" if simplificado else "Q"
    for periodo in range(1, 3 if simplificado else 4):
        linhas.append({
            "exercicio": ano, "cod_ibge": codigo, "populacao": pop,
            "instituicao": instituicao,
            "entregavel": (
                "Relatório de Gestão Fiscal Simplificado"
                if simplificado else "Relatório de Gestão Fiscal"
            ),
            "periodo": periodo, "periodicidade": periodicidade_rgf,
            "status_relatorio": "HO",
            "data_status": _data_entrega(ano, periodicidade_rgf, periodo),
            "tipo_relatorio": "S" if simplificado else "P",
        })
    linhas.append({
        "exercicio": ano, "cod_ibge": codigo, "populacao": pop,
        "instituicao": instituicao,
        "entregavel": "Balanço Anual (DCA)",
        "periodo": 1, "periodicidade": "A",
        "status_relatorio": "HO",
        "data_status": f"{ano + 1}-04-20T12:00:00Z",
        "tipo_relatorio": "S" if simplificado else "P",
    })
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


def _anexo01(codigo, dependencia):
    pop, receita_hab = CIDADES[codigo][1], CIDADES[codigo][2]
    receita = receita_hab * pop
    col = "Até o Bimestre (c)"
    transf = receita * dependencia
    propria = receita * 0.99 - transf
    linhas = [
        _linha(codigo, "TotalReceitas", col, receita),
        _linha(codigo, "ReceitasExcetoIntraOrcamentarias", col, receita * 0.99),
        _linha(codigo, "TransferenciasCorrentes", col, transf * 0.98),
        _linha(codigo, "TransferenciasDeCapital", col, transf * 0.02),
        _linha(codigo, "TotalDespesas",
               "DESPESAS EMPENHADAS ATÉ O BIMESTRE (f)", receita * 0.96),
        _linha(codigo, "TotalDespesas",
               "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (h)", receita * 0.94),
        _linha(codigo, "TotalDespesas",
               "DESPESAS PAGAS ATÉ O BIMESTRE (j)", receita * 0.92),
    ]
    for conta in (
        "ReceitaTributaria", "ReceitaDeContribuicoes", "ReceitaPatrimonial",
        "ReceitaDeServicos", "OutrasReceitasCorrentes",
        "ReceitasDeOperacoesDeCredito", "AlienacaoDeBens",
        "AmortizacoesDeEmprestimos", "OutrasReceitasDeCapital",
    ):
        linhas.append(_linha(codigo, conta, col, propria / 9))
    return linhas


def _anexo02(codigo):
    pop, saude_hab, educacao_hab = (
        CIDADES[codigo][1], CIDADES[codigo][3], CIDADES[codigo][4]
    )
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


def _anexo14(codigo, aplicado_educacao):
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


def _rgf(codigo, pessoal_pct):
    linhas = []
    for cod_conta, valor, percentual in (
        ("DespesaTotalComPessoalDemonstrativoSimplificado", 1000, pessoal_pct),
        ("LimiteMaximoDespesaComPessoalDemonstrativoSimplificado", 2000, 54.0),
        ("LimitePrudencialDespesaComPessoalDemonstrativoSimplificado", 1900, 51.3),
        ("LimiteDeAlertaDespesaComPessoalDemonstrativoSimplificado", 1800, 48.6),
        ("DividaConsolidadaLiquidaDemonstrativoSimplificado", -500, -10.0),
    ):
        linhas.append(_linha(codigo, cod_conta, "VALOR", valor))
        linhas.append(_linha(codigo, cod_conta, "% SOBRE A RCL AJUSTADA", percentual))
    return linhas


def _cliente(*, dependencia=0.75, aplicado_educacao=22.0, pessoal_pct=50.0,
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
                ),
                "hasMore": False,
            }
        if "/rreo" in url:
            anexo = params.get("no_anexo")
            if anexo == "RREO-Anexo 02":
                return {"items": _anexo02(codigo), "hasMore": False}
            if anexo == "RREO-Anexo 14":
                if anexo14_vazio:
                    return {"items": [], "hasMore": False}
                return {"items": _anexo14(codigo, aplicado_educacao),
                        "hasMore": False}
            if anexo == "RREO-Anexo 01":
                return {"items": _anexo01(codigo, dependencia),
                        "hasMore": False}
            return {"items": [], "hasMore": False}
        if "/rgf" in url:
            return {"items": _rgf(codigo, pessoal_pct), "hasMore": False}
        return {"items": [], "hasMore": False}

    return ClienteSiconfi(transporte=transporte, cache_segundos=0)


def _pauta(cliente=None, **kwargs):
    kwargs.setdefault("codigo_ibge", "3200000")
    kwargs.setdefault("ano", 2025)
    kwargs.setdefault("bimestre", 6)
    return consultas.pauta_audiencia_publica(
        cliente=cliente or _cliente(), hoje=HOJE, **kwargs
    )


def test_pauta_completa_ate_cinco_perguntas_com_evidencia() -> None:
    resposta = _pauta()
    assert resposta["entregue"] is True
    assert 1 <= resposta["total_perguntas"] <= 5
    assert resposta["sem_sinal_relevante"] is False
    temas = [p["tema"] for p in resposta["perguntas"]]
    assert "minimos_educacao_saude" in temas
    assert "limites_lrf" in temas
    assert "dependencia_transferencias" in temas
    for pergunta in resposta["perguntas"]:
        assert pergunta["pergunta_para_ler"].endswith("?")
        assert pergunta["evidencia"]["resumo"]
        assert pergunta["fonte"].startswith("SICONFI")
        assert pergunta["exercicio"] == 2025
        assert pergunta["periodo"]
        assert pergunta["limite_do_dado"]
        assert pergunta["documento_a_pedir"]
        assert pergunta["ponto_a_esclarecer"] is True
        comparacao = pergunta["comparacao_justa"]
        if not comparacao["comparavel"]:
            assert "diferenca_percentual_vs_mediana" not in comparacao
            assert comparacao["motivos_recusa"]
    texto = resposta["pauta_markdown"] + resposta["cartao_compartilhavel"]
    for proibido in ("irregularidade apurada", "descumpriu a lei",
                     "denúncia", "fraude"):
        assert proibido not in texto
    assert "sem acusação" in texto
    assert "SICONFI" in resposta["cartao_compartilhavel"]
    assert "2025" in resposta["cartao_compartilhavel"]
    assert resposta["pauta_markdown"].startswith("## Pauta de audiência")
    assert "Documento a pedir" in resposta["pauta_markdown"]
    csv_linhas = resposta["evidencias_csv"].strip().splitlines()
    assert csv_linhas[0].startswith("ordem,tema,pergunta_para_ler")
    assert len(csv_linhas) == resposta["total_perguntas"] + 1
    assert resposta["cruzamento_sugerido"]["identificador"]["valor"] == "3200000"
    assert resposta["fonte"]["exercicio"] == 2025


def test_comparacao_justa_com_mediana_e_denominador() -> None:
    resposta = _pauta()
    saude = next(
        p for p in resposta["perguntas"] if p["tema"] == "saude_por_habitante"
    )
    comparacao = saude["comparacao_justa"]
    assert comparacao["comparavel"] is True
    assert comparacao["mediana_pares"] == 1100
    assert comparacao["valor_cidade"] == 700
    assert comparacao["diferenca_percentual_vs_mediana"] < -20
    assert comparacao["denominador"]["pares_incluidos_no_indicador"] == 5
    assert comparacao["exercicio"] == 2025
    assert comparacao["bimestre"] == 6
    assert "não é ranking" in comparacao["leitura"]


def test_municipio_pequeno_simplificado_anexo14_vazio() -> None:
    resposta = _pauta(
        cliente=_cliente(anexo14_vazio=True, dependencia=0.4,
                         pessoal_pct=45.0),
        codigo_ibge="3200010", incluir_pares=False,
        incluir_projecao_e_credibilidade=False,
    )
    assert resposta["demonstrativo"]["simplificado"] is True
    assert resposta["demonstrativo"]["rgf_periodicidade"] == "S"
    assert "semestral" in resposta["demonstrativo"]["leitura"]
    minimos = [
        p for p in resposta["perguntas"]
        if p["tema"] == "minimos_educacao_saude"
    ]
    assert minimos
    assert all(p["evidencia"]["valor"] is None for p in minimos)
    assert "R$ 0" not in resposta["pauta_markdown"]
    assert "0,00%" not in resposta["pauta_markdown"]
    assert any("Anexo 14" in s for s in resposta["sinais_indisponiveis"])


def test_entrega_ausente_vira_pergunta_de_transparencia_sem_zero() -> None:
    resposta = _pauta(codigo_ibge="3200099")
    assert resposta["entregue"] is False
    assert resposta["situacao"] == "nao_entregue"
    assert resposta["perguntas"]
    assert all(
        p["tema"] == "entregas_e_transparencia"
        for p in resposta["perguntas"]
    )
    assert all(p["evidencia"]["valor"] is None for p in resposta["perguntas"])
    assert "R$ 0" not in resposta["pauta_markdown"]
    assert "ausência não é zero" in resposta["pauta_markdown"].lower() or \
        "Ausência" in resposta["pauta_markdown"]


def test_cidade_sem_sinal_relevante_pauta_vazia_declarada() -> None:
    # Saúde da cidade média desenhada abaixo da mediana: sem pares e com
    # os demais sinais abaixo dos limiares, nenhum sinal cruza.
    resposta = _pauta(
        cliente=_cliente(dependencia=0.4, aplicado_educacao=28.88,
                         pessoal_pct=45.0),
        incluir_pares=False, incluir_projecao_e_credibilidade=False,
    )
    assert resposta["perguntas"] == []
    assert resposta["sem_sinal_relevante"] is True
    assert "Nenhum sinal relevante" in resposta["pauta_markdown"]
    assert "não prova que está tudo" in resposta["pauta_markdown"]
    assert "SICONFI" in resposta["cartao_compartilhavel"]
    assert len(resposta["evidencias_csv"].strip().splitlines()) == 1


def test_exportacao_markdown_e_csv_da_pauta() -> None:
    resposta = _pauta(incluir_projecao_e_credibilidade=False)
    md = exportacao.exportar(
        "pauta_audiencia_publica", {"codigo_ibge": "3200000"},
        resposta, "markdown",
    )
    assert "pauta de audiência pública" in md["conteudo"].lower()
    assert "SICONFI" in md["conteudo"]
    csv_saida = exportacao.exportar(
        "pauta_audiencia_publica", {"codigo_ibge": "3200000"},
        resposta, "csv",
    )
    assert "secao" in csv_saida["conteudo"]
    assert "perguntas" in csv_saida["conteudo"]
