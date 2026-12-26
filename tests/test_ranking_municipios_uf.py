"""Testes offline de ranking_municipios_uf, com uma UF fictícia completa.

Oito municípios do ES: cinco incluídos (um simplificado, dois empatados),
um que não entregou o bimestre, um com anexo vazio e um sem população
confiável. O denominador declarado e os motivos de exclusão são o centro
dos testes. Nenhuma chamada sai para a internet.
"""

from __future__ import annotations

import datetime as dt

from siconfi_mcp import consultas, exportacao
from siconfi_mcp.cliente import ClienteSiconfi, ErroFonte

HOJE = dt.date(2026, 12, 26)

# codigo -> (nome, populacao_relatorio, receita, despesa_liquidada,
#            transferencias, receita_exceto_intra, saude_liquidada, tipo)
MUNICIPIOS = {
    3205309: ("Vitória", 331785, 3786072168.87, 3451111246.27,
              1472520427.40, 3638758479.68, 471857624.14, "P"),
    3205200: ("Vila Velha", 450000, 450000 * 9000, 450000 * 8000,
              450000 * 4000, 450000 * 8800, 450000 * 1000, "P"),
    3205002: ("Serra", 520000, 520000 * 10000, 520000 * 9000,
              520000 * 5000, 520000 * 9800, 520000 * 1200, "P"),
    3201308: ("Cariacica", 380000, 380000 * 10000, 380000 * 9500,
              380000 * 7000, 380000 * 9900, 380000 * 1100, "P"),
    3200001: ("Cidade Pequena", 5000, 5000 * 20000, 5000 * 18000,
              5000 * 16000, 5000 * 19900, 5000 * 3000, "S"),
    3200002: ("Sem Entrega", 20000, 20000 * 8000, 20000 * 7000,
              20000 * 5000, 20000 * 7900, 20000 * 900, "P"),
    3200003: ("Anexo Vazio", 30000, 30000 * 8000, 30000 * 7000,
              30000 * 5000, 30000 * 7900, 30000 * 900, "P"),
    3200004: ("Sem População", 0, 40000 * 8000, 40000 * 7000,
              40000 * 5000, 40000 * 7900, 40000 * 900, "P"),
}

ENTES = [
    {
        "cod_ibge": codigo,
        "ente": dados[0],
        "capital": "1  " if codigo == 3205309 else "0  ",
        "regiao": "SE",
        "uf": "ES",
        "esfera": "M",
        "exercicio": 2027,
        "populacao": dados[1] or 41000,
        "cnpj": "00000000000100",
    }
    for codigo, dados in MUNICIPIOS.items()
] + [
    {"cod_ibge": 32, "ente": "Espírito Santo", "capital": "0  ",
     "regiao": "SE", "uf": "BR", "esfera": "E", "exercicio": 2027,
     "populacao": 3975100, "cnpj": "27080530000143"},
    {"cod_ibge": 3166600, "ente": "Serra da Saudade", "capital": "0  ",
     "regiao": "SE", "uf": "MG", "esfera": "M", "exercicio": 2027,
     "populacao": 856, "cnpj": "18301069000110"},
]


def _extrato(codigo, ano):
    nome, populacao, *_resto, tipo = MUNICIPIOS[codigo]
    periodos = range(1, 5) if codigo == 3200002 else range(1, 7)
    return [
        {
            "exercicio": ano,
            "cod_ibge": codigo,
            "populacao": populacao,
            "instituicao": f"Prefeitura Municipal de {nome} - ES",
            "entregavel": (
                "Relatório Resumido de Execução Orçamentária Simplificado"
                if tipo == "S"
                else "Relatório Resumido de Execução Orçamentária"
            ),
            "periodo": periodo,
            "periodicidade": "B",
            "status_relatorio": "RE" if codigo == 3205309 and periodo == 6 else "HO",
            "data_status": f"{ano + 1}-01-28T12:41:42Z",
            "forma_envio": "M",
            "tipo_relatorio": tipo,
        }
        for periodo in periodos
    ]


def _linha(codigo, cod_conta, coluna, valor, conta="", rotulo="Padrão"):
    nome, populacao = MUNICIPIOS[codigo][0], MUNICIPIOS[codigo][1]
    return {
        "exercicio": 2025, "periodo": 6, "periodicidade": "B",
        "instituicao": f"Prefeitura Municipal de {nome} - ES",
        "cod_ibge": codigo, "uf": "ES", "populacao": populacao,
        "esfera": "M", "rotulo": rotulo, "cod_conta": cod_conta,
        "conta": conta, "coluna": coluna, "valor": valor,
    }


def _anexo01(codigo):
    _nome, _pop, receita, liquidada, transferencias, exceto_intra, _s, _t = (
        MUNICIPIOS[codigo]
    )
    col = "Até o Bimestre (c)"
    return [
        _linha(codigo, "TotalReceitas", col, receita),
        _linha(codigo, "ReceitasExcetoIntraOrcamentarias", col, exceto_intra),
        _linha(codigo, "TransferenciasCorrentes", col, transferencias - 1000),
        _linha(codigo, "TransferenciasDeCapital", col, 1000),
        _linha(
            codigo, "TotalDespesas",
            "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (h)", liquidada,
        ),
    ]


def _anexo02(codigo):
    saude = MUNICIPIOS[codigo][6]
    rotulo = "Total das Despesas Exceto Intra-Orçamentárias"
    linhas = []
    for conta, valor in (
        ("DESPESAS (EXCETO INTRA-ORÇAMENTÁRIAS) (I)", saude * 4),
        ("Saúde", saude),
        ("Educação", saude * 1.5),
    ):
        linhas.append(_linha(
            codigo, "RREO2TotalDespesas",
            "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)", valor,
            conta=conta, rotulo=rotulo,
        ))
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
    return {"items": [], "hasMore": False}


def _cliente(transporte_fn=transporte):
    return ClienteSiconfi(transporte=transporte_fn, cache_segundos=0)


def test_ranking_receita_denominador_empate_e_destaque() -> None:
    resposta = consultas.ranking_municipios_uf(
        uf="es", ano=2025, bimestre=6, limite=2, codigo_ibge="3205200",
        cliente=_cliente(), hoje=HOJE,
    )
    denominador = resposta["denominador"]
    assert denominador["universo_municipios_uf"] == 8
    assert denominador["incluidos_no_ranking"] == 5
    assert denominador["excluidos"] == 3
    assert denominador["cobertura_percentual"] == 62.5
    assert denominador["motivos_exclusao"] == {
        "nao_entregue": 1,
        "anexo_vazio": 1,
        "sem_populacao_confiavel": 1,
    }
    assert resposta["parcial"] is True
    assert resposta["pode_haver_mais"] is True
    assert resposta["posicoes_devolvidas"] == 2

    primeira, segunda = resposta["ranking"]
    assert primeira["cidade"] == "Cidade Pequena"
    assert primeira["posicao"] == 1 and primeira["posicao_de"] == 5
    assert primeira["valor_indicador"] == 20000.0
    assert primeira["simplificado"] is True
    assert segunda["cidade"] == "Vitória" and segunda["retificado"] is True
    assert segunda["valor_indicador"] == round(3786072168.87 / 331785, 2)

    # Destaque fora do limite devolvido, com a posição real e o cruzamento.
    destaque = resposta["destaque"]
    assert destaque["cidade"] == "Vila Velha"
    assert destaque["posicao"] == 5 and destaque["valor_indicador"] == 9000.0
    assert resposta["cruzamento_sugerido"]["identificador"]["valor"] == "3205200"
    assert resposta["estatisticas_incluidos"]["mediana"] == 10000.0
    assert resposta["comparabilidade"]["comparavel"] is True
    assert resposta["comparabilidade"]["incluidos_com_demonstrativo_simplificado"] == 1

    excluidos = {e["cidade"]: e["motivo_exclusao"] for e in resposta["excluidos"]}
    assert excluidos == {
        "Anexo Vazio": "anexo_vazio",
        "Sem Entrega": "nao_entregue",
        "Sem População": "sem_populacao_confiavel",
    }
    assert all("valor_indicador" not in e for e in resposta["excluidos"])
    consultas_fonte = {
        c["consulta"]: c["chamadas"] for c in resposta["fonte"]["consultas"]
    }
    assert consultas_fonte["/extrato_entregas"] == 8
    assert consultas_fonte["/rreo"] == 7  # quem não entregou não é consultado
    assert any("Per capita alto não é qualidade" in a for a in resposta["alertas"])


def test_empate_divide_posicao() -> None:
    resposta = consultas.ranking_municipios_uf(
        uf="ES", ano=2025, bimestre=6, limite=10,
        cliente=_cliente(), hoje=HOJE,
    )
    posicoes = {c["cidade"]: c["posicao"] for c in resposta["ranking"]}
    assert posicoes == {
        "Cidade Pequena": 1,
        "Vitória": 2,
        "Cariacica": 3,
        "Serra": 3,
        "Vila Velha": 5,
    }


def test_indicadores_saude_e_dependencia() -> None:
    saude = consultas.ranking_municipios_uf(
        uf="ES", indicador="saude", ano=2025, bimestre=6,
        cliente=_cliente(), hoje=HOJE,
    )
    assert saude["ranking"][0]["cidade"] == "Cidade Pequena"
    assert saude["ranking"][0]["valor_indicador"] == 3000.0
    vitoria = next(c for c in saude["ranking"] if c["cidade"] == "Vitória")
    assert vitoria["valor_indicador"] == round(471857624.14 / 331785, 2)

    dependencia = consultas.ranking_municipios_uf(
        uf="ES", indicador="dependencia_transferencias", ano=2025, bimestre=6,
        cliente=_cliente(), hoje=HOJE,
    )
    # Sem população confiável entra aqui: o denominador é a receita.
    assert dependencia["denominador"]["incluidos_no_ranking"] == 6
    primeira = dependencia["ranking"][0]
    assert primeira["cidade"] == "Cidade Pequena"
    assert primeira["valor_indicador"] == round(100 * 16000 / 19900, 2)
    assert primeira["denominador_nome"].startswith("receita exceto")
    assert any("não é acusação" in a for a in dependencia["alertas"])


def test_sem_ano_vale_exercicio_anterior_fechado() -> None:
    resposta = consultas.ranking_municipios_uf(
        uf="ES", cliente=_cliente(), hoje=HOJE
    )
    assert resposta["exercicio"] == 2025 and resposta["bimestre"] == 6
    assert any("exercício anterior fechado" in a for a in resposta["alertas"])


def test_falha_num_municipio_nao_derruba_o_ranking() -> None:
    def transporte_com_falha(url, params):
        if "/extrato_entregas" in url and int(params["id_ente"]) == 3201308:
            raise ErroFonte("falha simulada")
        return transporte(url, params)

    resposta = consultas.ranking_municipios_uf(
        uf="ES", ano=2025, bimestre=6,
        cliente=_cliente(transporte_com_falha), hoje=HOJE,
    )
    assert resposta["denominador"]["incluidos_no_ranking"] == 4
    assert resposta["denominador"]["motivos_exclusao"]["falha_na_fonte"] == 1
    assert any("Cariacica" in f for f in resposta["falhas_parciais"])
    assert resposta["ranking"]


def test_grupo_pequeno_recusa_ranking() -> None:
    def transporte_quase_vazio(url, params):
        if "/extrato_entregas" in url and int(params["id_ente"]) != 3205309:
            return {"items": [], "hasMore": False}
        return transporte(url, params)

    resposta = consultas.ranking_municipios_uf(
        uf="ES", ano=2025, bimestre=6,
        cliente=_cliente(transporte_quase_vazio), hoje=HOJE,
    )
    assert resposta["ranking"] == []
    assert resposta["comparabilidade"]["comparavel"] is False
    assert resposta["denominador"]["incluidos_no_ranking"] == 1
    assert any("Ranking recusado" in a for a in resposta["alertas"])


def test_validacao_de_entrada() -> None:
    cliente = _cliente()
    assert "erro" in consultas.ranking_municipios_uf(uf="E", cliente=cliente, hoje=HOJE)
    df = consultas.ranking_municipios_uf(uf="DF", cliente=cliente, hoje=HOJE)
    assert "não tem municípios" in df["erro"]
    assert "erro" in consultas.ranking_municipios_uf(
        uf="ES", indicador="qualidade", cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.ranking_municipios_uf(
        uf="ES", limite=0, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.ranking_municipios_uf(
        uf="ES", codigo_ibge="3166600", cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.ranking_municipios_uf(
        uf="ES", ordem="aleatoria", cliente=cliente, hoje=HOJE
    )


def test_exportacao_com_denominador_e_excluidos() -> None:
    resposta = consultas.ranking_municipios_uf(
        uf="ES", ano=2025, bimestre=6, cliente=_cliente(), hoje=HOJE
    )
    csv_exportado = exportacao.exportar(
        "ranking_municipios_uf", {"uf": "ES", "ano": 2025}, resposta, "csv"
    )
    assert csv_exportado["parcial"] is True
    for secao in ("Ranking", "Excluidos", "Denominador"):
        assert secao in csv_exportado["conteudo"]
    assert "Sem Entrega" in csv_exportado["conteudo"]

    md_exportado = exportacao.exportar(
        "ranking_municipios_uf", {"uf": "ES", "ano": 2025}, resposta, "markdown"
    )
    assert md_exportado["conteudo"].startswith(
        "# SICONFI — ranking de municípios da UF"
    )
    assert "cobertura" in md_exportado["conteudo"].lower()
