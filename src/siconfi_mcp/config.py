"""Configuração lida de variáveis de ambiente. Nenhuma chave é necessária."""

from __future__ import annotations

import os
from dataclasses import dataclass

ENV_TRANSPORTE = "MCP_TRANSPORT"
ENV_PORTA = "PORT"

URL_FONTE_OFICIAL = "https://apidatalake.tesouro.gov.br/docs/siconfi/"


def _int(nome: str, padrao: int) -> int:
    try:
        return int(os.environ.get(nome, padrao))
    except ValueError:
        return padrao


def _ligado(nome: str, padrao: bool = True) -> bool:
    bruto = os.environ.get(nome)
    if bruto is None:
        return padrao
    return bruto.strip().lower() not in ("0", "false", "nao", "não", "no", "off")


@dataclass(frozen=True)
class Config:
    transporte: str = "stdio"
    porta: int = 8000
    # Teto de caracteres por resposta, no padrão dos projetos irmãos.
    max_caracteres: int = 60_000
    # Pedido de estrela no GitHub, uma vez por sessão, fora do dado e do
    # bloco fonte. SICONFI_PEDIDO_ESTRELA=0 desliga.
    pedido_estrela: bool = True
    # Base da API (só para teste/espelho; o padrão é a oficial).
    api_base: str | None = None
    # TTL do cache em segundos; None usa o TTL por endpoint do cliente.
    # SICONFI_CACHE_SEGUNDOS=0 desliga o cache.
    cache_segundos: int | None = None

    @classmethod
    def do_ambiente(cls) -> "Config":
        cache_bruto = os.environ.get("SICONFI_CACHE_SEGUNDOS")
        cache: int | None = None
        if cache_bruto is not None:
            try:
                cache = max(0, int(cache_bruto))
            except ValueError:
                cache = None
        return cls(
            transporte=os.environ.get(ENV_TRANSPORTE, "stdio").strip().lower() or "stdio",
            porta=_int(ENV_PORTA, 8000),
            pedido_estrela=_ligado("SICONFI_PEDIDO_ESTRELA"),
            api_base=os.environ.get("SICONFI_API_BASE") or None,
            cache_segundos=cache,
        )
