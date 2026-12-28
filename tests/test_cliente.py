"""Testes offline do cliente da API: paginação e cache.

A lista de entes tem 5.598 registros e a API não garante ordem estável
entre páginas: com páginas de 5.000, a conferência contra a API real
em 27/12/2026 devolveu 597 duplicados e perdeu os 78 municípios do
ES. A página do cliente precisa caber a lista inteira numa leitura só.
"""

from __future__ import annotations

from siconfi_mcp.cliente import LIMITE_PAGINA, ClienteSiconfi


def test_pagina_cabe_a_lista_de_entes_numa_leitura() -> None:
    assert LIMITE_PAGINA >= 6000
    chamadas = []

    def transporte(url, params):
        chamadas.append(params)
        return {"items": [{"cod_ibge": 3205309}], "hasMore": False}

    cliente = ClienteSiconfi(transporte=transporte, cache_segundos=0)
    linhas = cliente.entes()
    assert linhas == [{"cod_ibge": 3205309}]
    assert len(chamadas) == 1
    assert chamadas[0]["limit"] == LIMITE_PAGINA
    assert chamadas[0]["offset"] == 0
