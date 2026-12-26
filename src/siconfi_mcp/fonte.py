"""Proveniência: bloco `fonte` de toda resposta.

Mesmas convenções dos projetos irmãos: dá para citar e repetir a consulta fora
do servidor, com período, população e limitações declarados.
"""

from __future__ import annotations

from typing import Any

FONTE_OFICIAL = "Secretaria do Tesouro Nacional — SICONFI, API de dados abertos"
URL_FONTE_OFICIAL = "https://apidatalake.tesouro.gov.br/docs/siconfi/"

LIMITACOES = [
    "Dado autodeclarado pelo ente ao SICONFI; não é auditoria.",
    "Frescor bimestral (RREO), quadrimestral ou semestral (RGF) e anual (DCA); não é tempo real.",
    "Ente que não entregou o período aparece como não entregue, nunca como zero.",
    "Empenhado, liquidado e pago são etapas distintas; empenhado não é pago.",
]


def montar_fonte(
    *,
    exercicio: int | None = None,
    periodo: str | None = None,
    metodo: str | None = None,
) -> dict[str, Any]:
    """Bloco de proveniência que acompanha toda resposta de consulta."""
    fonte: dict[str, Any] = {
        "fonte_oficial": FONTE_OFICIAL,
        "url_fonte": URL_FONTE_OFICIAL,
        "limitacoes": list(LIMITACOES),
    }
    if exercicio is not None:
        fonte["exercicio"] = exercicio
    if periodo:
        fonte["periodo"] = periodo
    if metodo:
        fonte["metodo"] = metodo
    return fonte
