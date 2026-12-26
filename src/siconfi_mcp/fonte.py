"""Proveniência: bloco `fonte` de toda resposta.

Mesmas convenções dos projetos irmãos: dá para citar e repetir a consulta fora
do servidor, com período, população e limitações declarados.
"""

from __future__ import annotations

import re
from typing import Any

from .config import URL_FONTE_OFICIAL

FONTE_OFICIAL = "Secretaria do Tesouro Nacional — SICONFI, API de dados abertos"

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
    consultas: list[dict[str, Any]] | None = None,
    entrega: dict[str, Any] | None = None,
    falhas: list[str] | None = None,
) -> dict[str, Any]:
    """Bloco de proveniência que acompanha toda resposta de consulta.

    ``consultas`` é a trilha das chamadas à API (endpoint, parâmetros,
    registros e se veio do cache), para a consulta poder ser repetida fora
    do servidor. ``entrega`` declara a entrega/retificação do período usada.
    """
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
    if consultas:
        fonte["consultas"] = consultas
        if any(consulta.get("cache") for consulta in consultas):
            fonte["cache"] = True
    if entrega:
        fonte["entrega"] = entrega
    if falhas:
        fonte["falhas"] = falhas
    return fonte


PROJETOS_IRMAOS = [
    "mcp-portal-transparencia",
    "preco-na-bomba-mcp",
    "escola-da-minha-cidade-mcp",
]


def cruzamento_sugerido(codigo_ibge: str) -> dict[str, Any]:
    """Handoff estruturado para os projetos irmãos, pelo código IBGE.

    Vai nas respostas com município. Nenhum servidor chama o outro: quem
    cruza é o assistente, com os conectores instalados lado a lado.
    """
    digitos = re.sub(r"\D", "", codigo_ibge or "")
    return {
        "identificador": {"tipo": "codigo_ibge_municipio", "valor": digitos},
        "projetos_irmaos": list(PROJETOS_IRMAOS),
        "pergunta": (
            "Consultar este município nos conectores irmãos: dinheiro federal "
            "que chegou à cidade (Portal da Transparência), custo de "
            "abastecer e cozinhar (Preço na Bomba) e escolas e IDEB da rede "
            "(Escola da Minha Cidade)."
        ),
    }
