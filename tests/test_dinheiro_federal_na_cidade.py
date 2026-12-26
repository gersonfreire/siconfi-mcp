"""Testes offline de dinheiro_federal_na_cidade, sobre as fixtures do MVP.

Vitória/ES 2025, bimestre 6: transferências correntes da União declaradas
de R$ 543.352.160,51, receita exceto intra de R$ 3.638.758.479,68, FPM de
12 meses de R$ 416.130.528,82 e FUNDEB de R$ 346.518.937,54. Nenhuma
chamada sai para a internet e nenhum servidor irmão é chamado: o valor
do portal é informado por quem consulta, como no uso real.
"""

from __future__ import annotations

import copy
import datetime as dt

from siconfi_mcp import consultas, exportacao
from siconfi_mcp.cliente import ClienteSiconfi, ErroFonte

from test_mvp import transporte_falso

HOJE = dt.date(2026, 12, 26)
UNIAO = 543352160.51
TOTAL_EXCETO_INTRA = 3638758479.68
TRANSF_CORRENTES = 1467803500.39

PORTAL_COMPARAVEL = {
    "valor_portal": 550000000.0,
    "recorte_portal": "transferencias_correntes_ao_ente",
    "ano_portal": 2025,
    "bimestre_portal": 6,
    "etapa_portal": "pago",
    "destino_portal": "ente",
    "fonte_portal": "mcp-portal-transparencia, consulta de transferências ao ente",
}


def _cliente(transporte=transporte_falso):
    return ClienteSiconfi(transporte=transporte, cache_segundos=0)


def _sem_contas(*contas: str):
    def transporte(url, params):
        resposta = copy.deepcopy(transporte_falso(url, params))
        if "/rreo" in url:
            resposta["items"] = [
                linha
                for linha in resposta["items"]
                if linha.get("cod_conta") not in contas
            ]
        return resposta

    return transporte


def _chaves(resposta) -> set[str]:
    chaves: set[str] = set()
    if isinstance(resposta, dict):
        for chave, valor in resposta.items():
            chaves.add(chave)
            chaves |= _chaves(valor)
    elif isinstance(resposta, list):
        for item in resposta:
            chaves |= _chaves(item)
    return chaves


def test_declarado_da_uniao_com_contexto_e_bases_separadas() -> None:
    resposta = consultas.dinheiro_federal_na_cidade(
        codigo_ibge="3205309", ano=2025, cliente=_cliente(), hoje=HOJE
    )
    assert resposta["entregue"] is True and resposta["bimestre"] == 6
    resumo = resposta["resumo"]
    assert resumo["transferencias_correntes_da_uniao_declaradas"] == UNIAO
    assert resumo["percentual_uniao_na_receita_exceto_intra"] == round(
        100 * UNIAO / TOTAL_EXCETO_INTRA, 2
    )
    assert resumo["percentual_uniao_nas_transferencias_correntes"] == round(
        100 * UNIAO / TRANSF_CORRENTES, 2
    )
    assert resumo["uniao_por_habitante"] == round(UNIAO / 331785, 2)
    assert resumo["fpm_ultimos_12_meses"] == 416130528.82
    assert resumo["fundeb_ultimos_12_meses_origem_mista"] == 346518937.54
    assert "não passa pelo orçamento do ente" in resumo["leitura"]
    composicao = {c["componente"]: c for c in resposta["composicao"]}
    capital = composicao[
        "Transferências de capital (total, origem não detalhada)"
    ]
    assert capital["classificacao"] == "capital_origem_nao_detalhada"
    fundeb = composicao["Transferências do FUNDEB (origem mista)"]
    assert fundeb["classificacao"] == "origem_mista_nao_contado_como_federal"
    assert fundeb["percentual_do_total_exceto_intra"] is None
    assert "12 meses" in fundeb["base"]
    assert resposta["cruzamento_sugerido"]["identificador"]["valor"] == "3205309"
    assert resposta["cruzamento_com_portal"]["projeto_irmao"] == (
        "mcp-portal-transparencia"
    )
    assert resposta["fonte"]["consultas"]
    assert "não chama o conector irmão" in resposta["fonte"]["metodo"]


def test_sem_valor_do_portal_recusa_sem_campo_de_diferenca() -> None:
    resposta = consultas.dinheiro_federal_na_cidade(
        codigo_ibge="3205309", ano=2025, cliente=_cliente(), hoje=HOJE
    )
    assert resposta["comparavel"] is False
    assert resposta["comparabilidade"]["comparavel"] is False
    assert any(
        "não informado" in m
        for m in resposta["comparabilidade"]["motivos_recusa"]
    )
    assert "confronto" not in resposta
    assert not any("diferenca" in chave for chave in _chaves(resposta))
    # O lado do SICONFI segue apresentado por inteiro.
    assert resposta["resumo"]["transferencias_correntes_da_uniao_declaradas"] == UNIAO


def test_confronto_comparavel_calcula_diferenca() -> None:
    resposta = consultas.dinheiro_federal_na_cidade(
        codigo_ibge="3205309", ano=2025, cliente=_cliente(), hoje=HOJE,
        **PORTAL_COMPARAVEL,
    )
    assert resposta["comparavel"] is True
    assert resposta["comparabilidade"]["motivos_recusa"] == []
    confronto = resposta["confronto"]
    assert confronto["valor_declarado_uniao_correntes"] == UNIAO
    assert confronto["valor_portal_informado"] == 550000000.0
    assert confronto["diferenca_portal_menos_declarado"] == round(
        550000000.0 - UNIAO, 2
    )
    assert confronto["diferenca_percentual_sobre_declarado"] == round(
        100 * (550000000.0 - UNIAO) / UNIAO, 2
    )
    assert "não prova de irregularidade" in confronto["leitura"]
    assert resposta["recorte_portal_informado"]["nota"].startswith(
        "Valor informado por quem consulta"
    )


def test_recortes_diferentes_recusam_sem_diferenca() -> None:
    casos = [
        ({"recorte_portal": "emendas"}, "subconjunto"),
        ({"recorte_portal": "convenios"}, "subconjunto"),
        ({"recorte_portal": "gasto_federal_no_municipio"}, "não entra no orçamento"),
        (
            {"recorte_portal": "transferencias_correntes_e_capital_ao_ente"},
            "origem das transferências de capital",
        ),
        ({"etapa_portal": "empenhado"}, "reserva orçamentária"),
        ({"etapa_portal": "liquidado"}, "ainda não é o repasse recebido"),
        ({"destino_portal": "beneficiarios"}, "não o orçamento do ente"),
        ({"bimestre_portal": 5}, "períodos diferentes"),
        ({"ano_portal": 2024}, "períodos diferentes"),
        ({"fonte_portal": ""}, "fonte do valor do portal não declarada"),
        ({"recorte_portal": ""}, "natureza do recorte do portal não declarada"),
        ({"etapa_portal": ""}, "etapa do valor do portal não declarada"),
        ({"destino_portal": ""}, "destino do valor do portal não declarado"),
        ({"ano_portal": 0, "bimestre_portal": 0}, "período do recorte"),
    ]
    for mudanca, trecho in casos:
        resposta = consultas.dinheiro_federal_na_cidade(
            codigo_ibge="3205309", ano=2025, cliente=_cliente(), hoje=HOJE,
            **{**PORTAL_COMPARAVEL, **mudanca},
        )
        assert resposta["comparavel"] is False, mudanca
        assert "confronto" not in resposta, mudanca
        assert not any(
            "diferenca" in chave for chave in _chaves(resposta)
        ), mudanca
        assert any(
            trecho in m for m in resposta["comparabilidade"]["motivos_recusa"]
        ), mudanca
        # Absolutos dos dois lados seguem apresentados, cada um no seu recorte.
        assert (
            resposta["resumo"]["transferencias_correntes_da_uniao_declaradas"]
            == UNIAO
        )
        assert resposta["recorte_portal_informado"]["valor"] == 550000000.0
        assert resposta["parcial"] is True


def test_conta_da_uniao_ausente_sem_confronto() -> None:
    resposta = consultas.dinheiro_federal_na_cidade(
        codigo_ibge="3205309", ano=2025,
        cliente=_cliente(
            _sem_contas("TransferenciasCorrentesDaUniaoEDeSuasEntidades")
        ),
        hoje=HOJE,
        **PORTAL_COMPARAVEL,
    )
    assert resposta["resumo"]["transferencias_correntes_da_uniao_declaradas"] is None
    assert resposta["comparavel"] is False
    assert "confronto" not in resposta
    assert any(
        "lado do SICONFI está indisponível" in m
        for m in resposta["comparabilidade"]["motivos_recusa"]
    )
    assert resposta["parcial"] is True


def test_periodo_nao_entregue_sem_confronto() -> None:
    def transporte(url, params):
        if "/entes" in url:
            return transporte_falso(url, params)
        return {"items": [], "hasMore": False}

    resposta = consultas.dinheiro_federal_na_cidade(
        codigo_ibge="3205309", ano=2025, bimestre=6,
        cliente=_cliente(transporte), hoje=HOJE, **PORTAL_COMPARAVEL,
    )
    assert resposta["entregue"] is False
    assert resposta["comparavel"] is False
    assert "resumo" not in resposta and "confronto" not in resposta
    assert any("Ausência não é zero" in a for a in resposta["alertas"])


def test_anexo03_indisponivel_e_parcial_declarado() -> None:
    def transporte(url, params):
        if "/rreo" in url and params.get("no_anexo") == "RREO-Anexo 03":
            raise ErroFonte("falha simulada")
        return transporte_falso(url, params)

    resposta = consultas.dinheiro_federal_na_cidade(
        codigo_ibge="3205309", ano=2025, cliente=_cliente(transporte),
        hoje=HOJE, **PORTAL_COMPARAVEL,
    )
    assert resposta["parcial"] is True
    assert resposta["resumo"]["fpm_ultimos_12_meses"] is None
    # O confronto do Anexo 01 não depende do detalhe de 12 meses.
    assert resposta["comparavel"] is True
    assert any("Anexo 03" in f for f in resposta["falhas_parciais"])


def test_nome_ambiguo_e_validacao() -> None:
    cliente = _cliente()
    ambiguo = consultas.dinheiro_federal_na_cidade(
        nome="Santa Rita", cliente=cliente, hoje=HOJE
    )
    assert "erro" in ambiguo and len(ambiguo["candidatos"]) == 2
    assert "erro" in consultas.dinheiro_federal_na_cidade(
        codigo_ibge="3205309", bimestre=7, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.dinheiro_federal_na_cidade(
        codigo_ibge="3205309", ano=2027, cliente=cliente, hoje=HOJE
    )
    assert "erro" in consultas.dinheiro_federal_na_cidade(
        codigo_ibge="3205309", ano=2025, valor_portal=-1.0,
        cliente=cliente, hoje=HOJE,
    )
    assert "erro" in consultas.dinheiro_federal_na_cidade(
        codigo_ibge="3205309", ano=2025, bimestre_portal=7,
        cliente=cliente, hoje=HOJE,
    )


def test_exportacao_markdown_e_csv() -> None:
    resposta = consultas.dinheiro_federal_na_cidade(
        codigo_ibge="3205309", ano=2025, cliente=_cliente(), hoje=HOJE,
        **PORTAL_COMPARAVEL,
    )
    markdown = exportacao.exportar(
        "dinheiro_federal_na_cidade",
        {"codigo_ibge": "3205309", "ano": 2025},
        resposta,
        "markdown",
    )
    assert markdown["parcial"] is False
    assert "dinheiro federal na cidade" in markdown["conteudo"]
    assert "Fonte oficial:" in markdown["conteudo"]
    csv = exportacao.exportar(
        "dinheiro_federal_na_cidade",
        {"codigo_ibge": "3205309", "ano": 2025},
        resposta,
        "csv",
    )
    assert csv["conteudo"].startswith("# Fonte oficial:")
    for secao in ("Resumo", "Composicao", "Confronto", "Comparabilidade"):
        assert secao in csv["conteudo"]

    recusada = consultas.dinheiro_federal_na_cidade(
        codigo_ibge="3205309", ano=2025, cliente=_cliente(), hoje=HOJE,
        **{**PORTAL_COMPARAVEL, "recorte_portal": "emendas"},
    )
    markdown_recusada = exportacao.exportar(
        "dinheiro_federal_na_cidade",
        {"codigo_ibge": "3205309", "ano": 2025},
        recusada,
        "markdown",
    )
    assert markdown_recusada["parcial"] is True
    assert "subconjunto" in markdown_recusada["conteudo"]
