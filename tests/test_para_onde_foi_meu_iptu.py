"""Testes offline da calculadora do IPTU (issue #12).

Cidade de 100 mil habitantes, despesa liquidada de R$ 500 milhões
nos dois anexos: saúde 20%, educação 30%, encargos 5% e outras
áreas 45% por área; pessoal 50%, dívida 5% (juros + amortização) e
outras despesas 45% por tipo. IPTU líquido de 12 meses de
R$ 20 milhões: média declarada de R$ 200 por habitante. Cobrem
valor informado, média per capita, as recusas (estado, valor
inválido, não entregue, anexo vazio/indisponível, função ausente,
IPTU ausente) e a exportação. Nenhuma chamada sai para a internet.
"""

from __future__ import annotations

import datetime as dt

from siconfi_mcp import consultas, exportacao
from siconfi_mcp.cliente import ClienteSiconfi, ErroFonte

HOJE = dt.date(2026, 12, 29)
POP = 100000
TOTAL = 500_000_000

ENTES = [
    {"cod_ibge": 3200000, "ente": "Cidade Média", "capital": "0  ",
     "regiao": "SE", "uf": "ES", "esfera": "M", "exercicio": 2027,
     "populacao": POP, "cnpj": "00000000000100"},
    {"cod_ibge": 3200099, "ente": "Sem Entrega", "capital": "0  ",
     "regiao": "SE", "uf": "ES", "esfera": "M", "exercicio": 2027,
     "populacao": POP, "cnpj": "00000000000100"},
    {"cod_ibge": 32, "ente": "Espírito Santo", "capital": "0  ",
     "regiao": "SE", "uf": "BR", "esfera": "E", "exercicio": 2027,
     "populacao": 3975100, "cnpj": "27080530000143"},
]


def _extrato(codigo, ano):
    nome = "Sem Entrega" if codigo == 3200099 else "Cidade Média"
    periodos = range(1, 6) if codigo == 3200099 else range(1, 7)
    return [
        {
            "exercicio": ano, "cod_ibge": codigo, "populacao": POP,
            "instituicao": f"Prefeitura Municipal de {nome} - ES",
            "entregavel": "Relatório Resumido de Execução Orçamentária",
            "periodo": periodo, "periodicidade": "B",
            "status_relatorio": "HO",
            "data_status": f"{ano + 1}-01-28T12:41:42Z",
            "tipo_relatorio": "P",
        }
        for periodo in periodos
    ]


def _linha(codigo, cod_conta, coluna, valor, conta="", rotulo="Padrão"):
    return {
        "exercicio": 2025, "periodo": 6, "periodicidade": "B",
        "instituicao": "Prefeitura Municipal de Cidade Média - ES",
        "cod_ibge": codigo, "uf": "ES", "populacao": POP,
        "esfera": "M", "rotulo": rotulo,
        "cod_conta": cod_conta, "conta": conta, "coluna": coluna,
        "valor": valor,
    }


def _anexo01(codigo, total=TOTAL):
    col = "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (h)"
    return [
        _linha(codigo, "DespesasExcetoIntraOrcamentarias", col, total),
        _linha(codigo, "PessoalEEncargosSociais", col, 250_000_000),
        _linha(codigo, "JurosEEncargosDaDivida", col, 10_000_000),
        _linha(codigo, "AmortizacaoDaDivida", col, 15_000_000),
        _linha(codigo, "OutrasDespesasCorrentes", col, 200_000_000),
        _linha(codigo, "Investimentos", col, 25_000_000),
    ]


def _anexo02(codigo, com_educacao=True):
    rotulo = "Total das Despesas Exceto Intra-Orçamentárias"
    linhas = [
        ("DESPESAS (EXCETO INTRA-ORÇAMENTÁRIAS) (I)", TOTAL),
        ("Saúde", 100_000_000),
        ("Encargos Especiais", 25_000_000),
    ]
    if com_educacao:
        linhas.insert(2, ("Educação", 150_000_000))
    return [
        _linha(codigo, "RREO2TotalDespesas",
               "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)", valor,
               conta=conta, rotulo=rotulo)
        for conta, valor in linhas
    ]


def _anexo03(codigo, com_iptu=True):
    linhas = [
        _linha(codigo, "RREO3ReceitaCorrenteLiquida",
               "TOTAL (ÚLTIMOS 12 MESES)", 600_000_000)
    ]
    if com_iptu:
        linhas.append(
            _linha(codigo, "IPTULiquidoExcetoTransferenciasEFUNDEB",
                   "TOTAL (ÚLTIMOS 12 MESES)", 20_000_000, conta="IPTU")
        )
    return linhas


def _cliente(*, anexo02_vazio=False, anexo02_falha=False, com_iptu=True,
             com_educacao=True, total_anexo01=TOTAL):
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
                if anexo02_falha:
                    raise ErroFonte("HTTP 500 simulado")
                if anexo02_vazio:
                    return {"items": [], "hasMore": False}
                return {"items": _anexo02(codigo, com_educacao),
                        "hasMore": False}
            if anexo == "RREO-Anexo 03":
                return {"items": _anexo03(codigo, com_iptu),
                        "hasMore": False}
            return {"items": _anexo01(codigo, total_anexo01),
                    "hasMore": False}
        return {"items": [], "hasMore": False}

    return ClienteSiconfi(transporte=transporte, cache_segundos=0)


def _iptu(cliente=None, **kwargs):
    kwargs.setdefault("codigo_ibge", "3200000")
    kwargs.setdefault("ano", 2025)
    kwargs.setdefault("bimestre", 6)
    return consultas.para_onde_foi_meu_iptu(
        cliente=cliente or _cliente(), hoje=HOJE, **kwargs
    )


def _fatias(leitura):
    return {f["chave"]: f for f in leitura["categorias"]}


def test_valor_informado_repartido_nas_duas_leituras() -> None:
    resposta = _iptu(valor_iptu=1000)
    assert resposta["entregue"] is True
    assert resposta["estimativa_declarada"] is True
    assert resposta["exercicio"] == 2025
    assert resposta["bimestre"] == 6
    assert resposta["valor_iptu"]["valor"] == 1000
    assert resposta["valor_iptu"]["origem"] == "informado_por_quem_consulta"
    assert resposta["fonte"]["exercicio"] == 2025
    assert "6º bimestre de 2025" in resposta["fonte"]["periodo"]

    area = _fatias(resposta["reparticao_estimada"]["por_area"])
    assert area["saude"]["percentual_da_despesa_liquidada"] == 20.0
    assert area["saude"]["valor_estimado_do_iptu"] == 200.0
    assert area["educacao"]["valor_estimado_do_iptu"] == 300.0
    assert area["encargos_especiais"]["valor_estimado_do_iptu"] == 50.0
    assert area["outras_areas"]["valor_estimado_do_iptu"] == 450.0
    leitura_area = resposta["reparticao_estimada"]["por_area"]
    assert leitura_area["soma_dos_percentuais_disponiveis"] == 100.0
    assert leitura_area["completa"] is True
    assert "Anexo 02" in leitura_area["fonte_anexo"]

    tipo = _fatias(resposta["reparticao_estimada"]["por_tipo"])
    assert tipo["pessoal"]["valor_estimado_do_iptu"] == 500.0
    assert tipo["divida"]["despesa_liquidada_da_categoria"] == 25_000_000
    assert tipo["divida"]["valor_estimado_do_iptu"] == 50.0
    assert tipo["outras_despesas"]["valor_estimado_do_iptu"] == 450.0
    detalhe = resposta["reparticao_estimada"]["por_tipo"]["detalhe_divida"]
    assert detalhe["juros_e_encargos"] == 10_000_000
    assert detalhe["amortizacao"] == 15_000_000

    # Sobreposição declarada: nunca somar as duas leituras.
    assert "duas vezes" in (
        resposta["reparticao_estimada"]["nao_somar_as_duas_leituras"]
    )
    assert any("não rastreio" in r for r in resposta["ressalvas"])
    assert resposta["conferencias"][0]["confere"] is True
    assert "parcial" not in resposta

    contexto = resposta["contexto_iptu_da_cidade"]
    assert contexto["iptu_liquido_12_meses"] == 20_000_000
    assert contexto["media_por_habitante"] == 200.0
    assert "Não é média por imóvel" in contexto["leitura"]


def test_sem_valor_usa_media_per_capita_declarada() -> None:
    resposta = _iptu()
    assert resposta["valor_iptu"]["valor"] == 200.0
    assert resposta["valor_iptu"]["origem"] == "media_per_capita_declarada"
    area = _fatias(resposta["reparticao_estimada"]["por_area"])
    assert area["saude"]["valor_estimado_do_iptu"] == 40.0
    assert area["educacao"]["valor_estimado_do_iptu"] == 60.0
    texto = resposta["texto_compartilhavel"]
    assert "estimativa" in texto
    assert "média por habitante" in texto
    assert "Não some as duas leituras" in texto
    assert "SICONFI" in texto
    assert "https://github.com/gersonfreire/siconfi-mcp" in texto


def test_estado_nao_cobra_iptu_e_valor_invalido() -> None:
    resposta = _iptu(codigo_ibge="32", valor_iptu=1000)
    assert "não cobra IPTU" in resposta["erro"]
    assert resposta["fonte"]
    for invalido in (0, -10, float("nan"), float("inf"), True):
        resposta = _iptu(valor_iptu=invalido)
        assert "Valor do IPTU inválido" in resposta["erro"]


def test_nao_entregue_nunca_vira_zero() -> None:
    resposta = _iptu(codigo_ibge="3200099", valor_iptu=1000)
    assert resposta["entregue"] is False
    assert resposta["situacao"] == "nao_entregue"
    assert "reparticao_estimada" not in resposta
    assert resposta["valor_iptu"]["valor"] == 1000
    assert "ausência não é zero" in resposta["valor_iptu"]["leitura"]
    assert resposta["fonte"]["exercicio"] == 2025


def test_anexo02_indisponivel_area_recusada_tipo_continua() -> None:
    for cliente in (_cliente(anexo02_vazio=True), _cliente(anexo02_falha=True)):
        resposta = _iptu(cliente=cliente, valor_iptu=1000)
        area = _fatias(resposta["reparticao_estimada"]["por_area"])
        assert all(not f["disponivel"] for f in area.values())
        assert all(f["valor_estimado_do_iptu"] is None for f in area.values())
        assert all(f["motivo_indisponivel"] for f in area.values())
        tipo = _fatias(resposta["reparticao_estimada"]["por_tipo"])
        assert tipo["pessoal"]["valor_estimado_do_iptu"] == 500.0
        assert resposta["parcial"] is True
        assert "R$ 0,00" not in resposta["texto_compartilhavel"]


def test_funcao_ausente_residuo_recusado() -> None:
    resposta = _iptu(cliente=_cliente(com_educacao=False), valor_iptu=1000)
    area = _fatias(resposta["reparticao_estimada"]["por_area"])
    assert area["saude"]["disponivel"] is True
    assert area["educacao"]["disponivel"] is False
    assert area["educacao"]["valor_estimado_do_iptu"] is None
    # Sem uma área, o resíduo "outras áreas" não é calculável.
    assert area["outras_areas"]["disponivel"] is False
    assert area["outras_areas"]["valor_estimado_do_iptu"] is None
    assert resposta["parcial"] is True


def test_iptu_ausente_sem_valor_so_percentuais() -> None:
    resposta = _iptu(cliente=_cliente(com_iptu=False))
    assert resposta["valor_iptu"]["valor"] is None
    assert resposta["valor_iptu"]["origem"] == "indisponivel"
    area = _fatias(resposta["reparticao_estimada"]["por_area"])
    assert area["saude"]["percentual_da_despesa_liquidada"] == 20.0
    assert area["saude"]["valor_estimado_do_iptu"] is None
    assert resposta["contexto_iptu_da_cidade"]["iptu_liquido_12_meses"] is None
    assert resposta["parcial"] is True
    assert "ausência não é zero" in resposta["texto_compartilhavel"]


def test_divergencia_entre_anexos_alertada() -> None:
    resposta = _iptu(
        cliente=_cliente(total_anexo01=510_000_000), valor_iptu=1000
    )
    assert resposta["conferencias"][0]["confere"] is False
    assert any("Divergência entre anexos" in a for a in resposta["alertas"])


def test_exportacao_markdown_e_csv() -> None:
    resposta = _iptu(valor_iptu=1000)
    md = exportacao.exportar(
        "para_onde_foi_meu_iptu", {"codigo_ibge": "3200000"}, resposta,
        "markdown",
    )
    assert "para onde foi meu IPTU" in md["conteudo"]
    assert "estimativa" in md["conteudo"]
    assert "SICONFI" in md["conteudo"]
    csv_saida = exportacao.exportar(
        "para_onde_foi_meu_iptu", {"codigo_ibge": "3200000"}, resposta, "csv"
    )
    assert "secao" in csv_saida["conteudo"]
    assert "saude" in csv_saida["conteudo"]
