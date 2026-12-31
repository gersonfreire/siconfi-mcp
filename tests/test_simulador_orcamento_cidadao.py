"""Testes offline do simulador cidadão do orçamento (issue #15).

Cidade média desenhada com envelope redondo (total liquidado de
R$ 500 milhões, população de 100 mil) e mínimos do Anexo 14
exatamente no limite, para provar recusa, base não comparável e
arredondamento sem nenhuma chamada sair para a internet.
"""

from __future__ import annotations

import datetime as dt

from siconfi_mcp import consultas, exportacao
from siconfi_mcp.cliente import ClienteSiconfi

HOJE = dt.date(2026, 12, 30)

CIDADES = {
    3200000: ("Cidade Média", 100000),
    3200099: ("Sem Entrega", 100000),
}

ENTES = [
    {
        "cod_ibge": codigo, "ente": dados[0], "capital": "0  ",
        "regiao": "SE", "uf": "ES", "esfera": "M", "exercicio": 2027,
        "populacao": dados[1], "cnpj": "00000000000100",
    }
    for codigo, dados in CIDADES.items()
]

# Função -> liquidada (soma = total de R$ 500 milhões).
FUNCOES = (
    ("Saúde", 100_000_000.0),
    ("Educação", 150_000_000.0),
    ("Urbanismo", 50_000_000.0),
    ("Administração", 100_000_000.0),
    ("Transporte", 50_000_000.0),
    ("Encargos Especiais", 50_000_000.0),
)


def _data_entrega(ano, periodicidade, periodo):
    meses = {"B": 2, "Q": 4}[periodicidade] * periodo
    if meses >= 12:
        return f"{ano + 1}-01-20T12:00:00Z"
    return f"{ano}-{meses + 1:02d}-10T12:00:00Z"


def _extrato(codigo, ano):
    nome, pop = CIDADES[codigo]
    linhas = []
    periodos_rreo = range(1, 6) if codigo == 3200099 else range(1, 7)
    for periodo in periodos_rreo:
        linhas.append({
            "exercicio": ano, "cod_ibge": codigo, "populacao": pop,
            "instituicao": f"Prefeitura Municipal de {nome} - ES",
            "entregavel": "Relatório Resumido de Execução Orçamentária",
            "periodo": periodo, "periodicidade": "B",
            "status_relatorio": "HO",
            "data_status": _data_entrega(ano, "B", periodo),
            "tipo_relatorio": "P",
        })
    for periodo in range(1, 4):
        linhas.append({
            "exercicio": ano, "cod_ibge": codigo, "populacao": pop,
            "instituicao": f"Prefeitura Municipal de {nome} - ES",
            "entregavel": "Relatório de Gestão Fiscal",
            "periodo": periodo, "periodicidade": "Q",
            "status_relatorio": "HO",
            "data_status": _data_entrega(ano, "Q", periodo),
            "tipo_relatorio": "P",
        })
    return linhas


def _linha(codigo, cod_conta, coluna, valor, conta="", rotulo="Padrão",
           populacao=None):
    return {
        "exercicio": 2025, "periodo": 6, "periodicidade": "B",
        "instituicao": "Prefeitura Municipal de Cidade Média - ES",
        "cod_ibge": codigo, "uf": "ES",
        "populacao": CIDADES[codigo][1] if populacao is None else populacao,
        "esfera": "M", "rotulo": rotulo,
        "cod_conta": cod_conta, "conta": conta, "coluna": coluna,
        "valor": valor,
    }


def _anexo02(codigo, total=500_000_000.0, populacao=None):
    rotulo = "Total das Despesas Exceto Intra-Orçamentárias"
    linhas = [
        _linha(codigo, "RREO2TotalDespesas",
               "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)", total,
               conta="DESPESAS (EXCETO INTRA-ORÇAMENTÁRIAS) (I)",
               rotulo=rotulo, populacao=populacao),
    ]
    linhas += [
        _linha(codigo, "RREO2TotalDespesas",
               "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)", valor,
               conta=conta, rotulo=rotulo, populacao=populacao)
        for conta, valor in FUNCOES
    ]
    return linhas


def _anexo14(codigo, valor_educacao=125_000_000.0, aplicado_educacao=25.0,
             populacao=None):
    linhas = []
    for conta, valor, minimo, aplicado in (
        ("MinimoAnualDasReceitasDeImpostosNaManutencaoEDesenvolvimentoDoEnsinoDemonstrativoSimplificado",
         valor_educacao, 25, aplicado_educacao),
        ("MinimoAnualDoFUNDEBNaRemuneracaoDoMagisterioComEducacaoInfantilEnsinoFundamentalEMedioDemonstrativoSimplificado",
         56_000_000.0, 70, 70.0),
        ("AplicacaoTotalDasDespesasComAcoesEServicosPublicosDeSaude",
         75_000_000.0, 15, 15.0),
    ):
        linhas.append(_linha(codigo, conta, "Valor Apurado Até o Bimestre",
                             valor, populacao=populacao))
        linhas.append(_linha(codigo, conta, "% Mínimo a Aplicar no Exercício",
                             minimo, populacao=populacao))
        linhas.append(_linha(codigo, conta, "% Aplicado Até o Bimestre",
                             aplicado, populacao=populacao))
    return linhas


def _rgf(codigo, pessoal_pct=50.0):
    linhas = []
    for cod_conta, valor, percentual in (
        ("DespesaTotalComPessoalDemonstrativoSimplificado", 1000, pessoal_pct),
        ("LimiteMaximoDespesaComPessoalDemonstrativoSimplificado", 2000, 54.0),
        ("LimitePrudencialDespesaComPessoalDemonstrativoSimplificado", 1900, 51.3),
        ("LimiteDeAlertaDespesaComPessoalDemonstrativoSimplificado", 1800, 48.6),
        ("DividaConsolidadaLiquidaDemonstrativoSimplificado", -500, -10.0),
        ("LimiteDefinidoPorResolucaoDoSenadoFederalDividaConsolidadaDemonstrativoSimplificado",
         6000, 120.0),
    ):
        linhas.append(_linha(codigo, cod_conta, "VALOR", valor))
        linhas.append(_linha(codigo, cod_conta, "% SOBRE A RCL AJUSTADA",
                             percentual))
    return linhas


def _cliente(*, anexo02_vazio=False, anexo14_vazio=False,
             total_divergente=False, valor_educacao=125_000_000.0,
             aplicado_educacao=25.0, pessoal_pct=50.0, sem_populacao=False):
    populacao = 0 if sem_populacao else None

    def transporte(url, params):
        if "/entes" in url:
            return {"items": ENTES, "hasMore": False}
        codigo = int(params.get("id_ente") or 0)
        if "/extrato_entregas" in url:
            return {
                "items": _extrato(codigo, int(params["an_referencia"])),
                "hasMore": False,
            }
        if "/rreo" in url:
            anexo = params.get("no_anexo")
            if anexo == "RREO-Anexo 02":
                if anexo02_vazio:
                    return {"items": [], "hasMore": False}
                total = 600_000_000.0 if total_divergente else 500_000_000.0
                return {
                    "items": _anexo02(codigo, total=total,
                                      populacao=populacao),
                    "hasMore": False,
                }
            if anexo == "RREO-Anexo 14":
                if anexo14_vazio:
                    return {"items": [], "hasMore": False}
                return {
                    "items": _anexo14(
                        codigo, valor_educacao=valor_educacao,
                        aplicado_educacao=aplicado_educacao,
                        populacao=populacao,
                    ),
                    "hasMore": False,
                }
            return {"items": [], "hasMore": False}
        if "/rgf" in url:
            return {"items": _rgf(codigo, pessoal_pct), "hasMore": False}
        return {"items": [], "hasMore": False}

    return ClienteSiconfi(transporte=transporte, cache_segundos=0)


def _simular(cliente=None, movimentos=("Saúde:+2", "Urbanismo:-2"), **kwargs):
    kwargs.setdefault("codigo_ibge", "3200000")
    kwargs.setdefault("ano", 2025)
    kwargs.setdefault("bimestre", 6)
    return consultas.simulador_orcamento_cidadao(
        movimentos=list(movimentos),
        cliente=cliente or _cliente(), hoje=HOJE, **kwargs,
    )


def test_simulacao_completa_envelope_minimos_e_lrf() -> None:
    resposta = _simular()
    assert resposta["entregue"] is True
    assert resposta["hipotese"] is True
    assert resposta["simulacao_recusada"] is False
    assert resposta["motivos_recusa"] == []
    base = resposta["base_simulacao"]
    assert base["total_liquidada_exceto_intra"] == 500_000_000.0
    assert base["total_por_habitante"] == 5000.0
    assert base["populacao"] == 100000
    assert base["comparavel"] is True
    assert resposta["envelope"]["total_depois_hipotetico"] == 500_000_000.0
    areas = {a["funcao"]: a for a in resposta["areas"]}
    saude = areas["Saúde"]
    assert saude["variacao_pontos_percentuais"] == 2.0
    assert saude["variacao_reais"] == 10_000_000.0
    assert saude["variacao_por_habitante"] == 100.0
    assert saude["liquidada_depois_hipotetica"] == 110_000_000.0
    assert saude["participacao_antes_percentual"] == 20.0
    assert saude["participacao_depois_percentual"] == 22.0
    assert areas["Urbanismo"]["liquidada_depois_hipotetica"] == 40_000_000.0
    minimos = {m["chave"]: m for m in resposta["minimos_educacao_saude"]}
    # Base implícita do Anexo 14: 75 mi / 15% = 500 mi; +10 mi => 17%.
    assert minimos["saude"]["base_implicita_anexo14"] == 500_000_000.0
    assert minimos["saude"]["percentual_aplicado_hipotetico"] == 17.0
    assert minimos["saude"]["situacao_hipotetica"] == (
        "acima_ou_no_minimo_na_hipotese"
    )
    assert minimos["educacao"]["percentual_aplicado_hipotetico"] == 25.0
    assert minimos["fundeb"]["verificavel"] is False
    assert minimos["fundeb"]["percentual_aplicado_hipotetico"] is None
    limites = resposta["limites_lrf"]
    assert limites["verificado"] is True
    assert limites["rgf"]["rotulo"] == "3º quadrimestre de 2025"
    assert limites["rgf"]["pessoal_percentual_rcl"] == 50.0
    assert limites["efeito_da_simulacao"] == "indeterminado_declarado"
    cartao = resposta["cartao_compartilhavel"]
    assert "SIMULAÇÃO HIPOTÉTICA" in cartao
    assert "não é proposta oficial" in cartao
    assert "SICONFI" in cartao
    assert "2025" in cartao
    assert resposta["simulacao_markdown"].startswith(
        "## Simulação hipotética"
    )
    csv_linhas = resposta["movimentos_csv"].strip().splitlines()
    assert csv_linhas[0].startswith("funcao,codigo,")
    assert len(csv_linhas) == 3
    assert resposta["roteiro_audiencia_publica"]
    assert all(
        p["pergunta"].endswith("?")
        for p in resposta["roteiro_audiencia_publica"]
    )
    assert resposta["cruzamento_sugerido"]["identificador"]["valor"] == "3200000"
    texto = cartao + resposta["simulacao_markdown"]
    for proibido in ("irregularidade apurada", "descumpriu a lei", "fraude"):
        assert proibido not in texto


def test_recusa_quando_fecha_abaixo_do_minimo() -> None:
    resposta = _simular(movimentos=("Educação:-1", "Transporte:+1"))
    assert resposta["simulacao_recusada"] is True
    assert any(
        "abaixo do mínimo" in motivo and "Educação" in motivo
        for motivo in resposta["motivos_recusa"]
    )
    minimos = {m["chave"]: m for m in resposta["minimos_educacao_saude"]}
    # 125 mi - 5 mi sobre base implícita de 500 mi = 24% < 25%.
    assert minimos["educacao"]["percentual_aplicado_hipotetico"] == 24.0
    assert minimos["educacao"]["situacao_hipotetica"] == (
        "abaixo_do_minimo_no_exercicio_na_hipotese"
    )
    verificacao = next(
        v for v in resposta["verificacoes"]
        if v["verificacao"] == "minimo_educacao"
    )
    assert verificacao["resultado"] == "recusada"
    assert "RECUSADA" in resposta["cartao_compartilhavel"]
    assert "sem número maquiado" in " ".join(resposta["motivos_recusa"])


def test_exatamente_no_minimo_passa_e_arredondamento() -> None:
    # Aplicado de 26% (130 mi sobre 500 mi): -1 ponto da função
    # (-5 mi) fecha exatamente nos 25% do mínimo, sem recusa.
    resposta = _simular(
        cliente=_cliente(valor_educacao=130_000_000.0,
                         aplicado_educacao=26.0),
        movimentos=("Educação:-1", "Transporte:+1"),
    )
    assert resposta["simulacao_recusada"] is False
    minimos = {m["chave"]: m for m in resposta["minimos_educacao_saude"]}
    assert minimos["educacao"]["percentual_aplicado_hipotetico"] == 25.0
    # Resíduo de arredondamento de 0,001 ponto é declarado, não some.
    residuo = _simular(movimentos=("Saúde:+2,001", "Urbanismo:-2"))
    assert residuo["simulacao_recusada"] is False
    assert residuo["envelope"][
        "residuo_arredondamento_pontos_percentuais"
    ] == 0.001
    assert residuo["envelope"]["total_depois_hipotetico"] == 500_005_000.0
    areas = {a["funcao"]: a for a in residuo["areas"]}
    assert areas["Saúde"]["variacao_reais"] == 10_005_000.0
    # Envelope que não fecha é erro claro, sem consultar número.
    erro = _simular(movimentos=("Saúde:+2", "Urbanismo:-1"))
    assert "envelope não fecha" in erro["erro"]
    assert "fonte" in erro


def test_bimestre_intermediario_abaixo_do_minimo_e_acompanhamento() -> None:
    resposta = _simular(
        movimentos=("Educação:-1", "Transporte:+1"), bimestre=3,
    )
    assert resposta["simulacao_recusada"] is False
    minimos = {m["chave"]: m for m in resposta["minimos_educacao_saude"]}
    educacao = minimos["educacao"]
    assert educacao["situacao_hipotetica"] == (
        "abaixo_do_minimo_ate_o_bimestre_na_hipotese"
    )
    assert educacao["compensacao_estimada_reais_sobre_base_atual"] == 5_000_000.0
    assert any("acompanhamento" in alerta for alerta in resposta["alertas"])
    # RGF encerrado até o fim do 3º bimestre (junho): 1º quadrimestre.
    assert resposta["limites_lrf"]["rgf"]["rotulo"] == (
        "1º quadrimestre de 2025"
    )


def test_base_nao_comparavel_recusa_sem_zero() -> None:
    # Função sem registro no Anexo 02: ausência nunca vira zero.
    sem_registro = _simular(movimentos=("Cultura:+1", "Urbanismo:-1"))
    assert sem_registro["simulacao_recusada"] is True
    assert any(
        "Cultura" in motivo and "ausência nunca vira zero" in motivo
        for motivo in sem_registro["motivos_recusa"]
    )
    assert sem_registro["areas"] == []
    # Soma das funções divergindo do total declarado.
    divergente = _simular(cliente=_cliente(total_divergente=True))
    assert divergente["simulacao_recusada"] is True
    assert any(
        "base não comparável" in motivo
        for motivo in divergente["motivos_recusa"]
    )
    assert divergente["base_simulacao"]["comparavel"] is False
    # Anexo 02 vazio no período entregue.
    vazio = _simular(cliente=_cliente(anexo02_vazio=True))
    assert vazio["simulacao_recusada"] is True
    assert "R$ 0" not in vazio["cartao_compartilhavel"]


def test_anexo14_vazio_bloqueia_reducao_de_area_de_minimo() -> None:
    reducao = _simular(
        cliente=_cliente(anexo14_vazio=True),
        movimentos=("Educação:-1", "Transporte:+1"),
    )
    assert reducao["simulacao_recusada"] is True
    assert any(
        "não verificável" in motivo
        for motivo in reducao["motivos_recusa"]
    )
    # Reforço sem reduzir área de mínimo sai parcial, declarado.
    reforco = _simular(cliente=_cliente(anexo14_vazio=True))
    assert reforco["simulacao_recusada"] is False
    assert reforco["parcial"] is True
    minimos = {m["chave"]: m for m in reforco["minimos_educacao_saude"]}
    assert minimos["saude"]["verificavel"] is False
    assert minimos["saude"]["percentual_aplicado_hipotetico"] is None


def test_corte_maior_que_o_envelope_da_area_recusa() -> None:
    resposta = _simular(movimentos=("Urbanismo:-11", "Saúde:+11"))
    assert resposta["simulacao_recusada"] is True
    assert any(
        "ficaria negativa" in motivo
        for motivo in resposta["motivos_recusa"]
    )


def test_periodo_nao_entregue_nao_simula() -> None:
    resposta = _simular(codigo_ibge="3200099")
    assert resposta["entregue"] is False
    assert resposta["simulacao_recusada"] is True
    assert resposta["areas"] == []
    assert "nenhuma simulação é calculada" in resposta["cartao_compartilhavel"]
    assert "R$ 0" not in resposta["cartao_compartilhavel"]
    assert resposta["roteiro_audiencia_publica"]


def test_sem_populacao_por_habitante_recusado_e_lrf_prudencial() -> None:
    resposta = _simular(
        cliente=_cliente(sem_populacao=True, pessoal_pct=52.0),
    )
    assert resposta["simulacao_recusada"] is False
    assert resposta["populacao"] is None
    areas = {a["funcao"]: a for a in resposta["areas"]}
    assert areas["Saúde"]["variacao_por_habitante"] is None
    assert areas["Saúde"]["variacao_reais"] == 10_000_000.0
    assert resposta["parcial"] is True
    assert any(
        "limite prudencial" in alerta for alerta in resposta["alertas"]
    )


def test_movimentos_invalidos_e_exportacao() -> None:
    assert "Informe os movimentos" in _simular(movimentos=())["erro"]
    desconhecida = _simular(movimentos=("Planeta:+1", "Saúde:-1"))
    assert "Função desconhecida" in desconhecida["erro"]
    # Texto único com ponto e vírgula e função sem acento também vale.
    texto = consultas.simulador_orcamento_cidadao(
        codigo_ibge="3200000", ano=2025, bimestre=6,
        movimentos="saude:+2; urbanismo:-2",
        cliente=_cliente(), hoje=HOJE,
    )
    assert texto["simulacao_recusada"] is False
    resposta = _simular()
    md = exportacao.exportar(
        "simulador_orcamento_cidadao",
        {"codigo_ibge": "3200000",
         "movimentos": ["Saúde:+2", "Urbanismo:-2"]},
        resposta, "markdown",
    )
    assert "simulador cidadão do orçamento" in md["conteudo"].lower()
    assert "SICONFI" in md["conteudo"]
    csv_saida = exportacao.exportar(
        "simulador_orcamento_cidadao", {"codigo_ibge": "3200000"},
        resposta, "csv",
    )
    assert "secao" in csv_saida["conteudo"]
    assert "Areas" in csv_saida["conteudo"]
