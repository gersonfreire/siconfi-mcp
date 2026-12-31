"""Cliente da API pública de dados abertos do SICONFI.

Sem chave nem cadastro (provado no spike, docs/validacao-fonte-siconfi.md).
Cuidados herdados do spike: filtro ``no_anexo`` sempre que a pergunta mora
num anexo, paginação seguida até o fim, cache longo (o dado é bimestral),
erro e resposta vazia nunca cacheados como dado, e nenhuma varredura de
todos os entes por pergunta. Só biblioteca padrão: o servidor não ganha
dependência nova para falar com uma API JSON simples.
"""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from . import __version__
from .config import Config

BASE_PADRAO = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt"
USER_AGENT = f"siconfi-mcp/{__version__}"

# TTL por endpoint, em segundos. O dado muda no ritmo do relatório
# (bimestral/quadrimestral/anual); o extrato muda quando o ente entrega ou
# retifica, então é o mais curto. SICONFI_CACHE_SEGUNDOS sobrescreve todos
# (0 desliga).
TTL_POR_ENDPOINT = {
    "/entes": 24 * 60 * 60,
    "/extrato_entregas": 60 * 60,
    "/rreo": 6 * 60 * 60,
    "/rgf": 6 * 60 * 60,
    "/dca": 6 * 60 * 60,
}
TTL_PADRAO = 60 * 60
# Página grande de propósito: a lista de entes tem 5.598 registros e a API
# não garante ordem estável entre páginas — paginar /entes em páginas
# menores devolve duplicados e perde entes (conferido contra a API real em
# 27/12/2026: páginas de 5.000 perderam os municípios do ES). Com 10.000,
# /entes vem numa página só e os demais endpoints, filtrados por anexo,
# também cabem numa página nos casos provados; a paginação segue como
# rede de segurança para respostas maiores.
LIMITE_PAGINA = 10000
MAX_PAGINAS = 20


class ErroFonte(Exception):
    """Falha de comunicação ou resposta inesperada da fonte oficial."""


class OrcamentoFonteExcedido(ErroFonte):
    """Teto de chamadas à fonte deste processo atingido (demonstração)."""


# Orçamento de chamadas à API do Tesouro do processo, usado pelo modo
# demonstração hospedado (ver servidor_http.Demonstracao). Conta cada
# página buscada na rede; acerto de cache não conta, porque não chama a
# fonte. Janelas de dia e mês em UTC, contadores só em memória: reiniciar
# o processo zera, e várias instâncias somam os tetos — a demonstração
# deve rodar numa instância só (docs/demonstracao-hospedada.md).
_trava_orcamento = threading.Lock()
_orcamento_fonte: dict[str, Any] | None = None


def definir_orcamento_fonte(
    limite_diario: int,
    limite_mensal: int,
    *,
    relogio: Callable[[], float] = time.time,
) -> None:
    """Liga o teto diário/mensal de páginas buscadas na API do Tesouro."""
    global _orcamento_fonte
    if limite_diario < 1 or limite_mensal < limite_diario:
        raise ValueError("tetos da fonte precisam ser positivos, mês >= dia")
    with _trava_orcamento:
        _orcamento_fonte = {
            "limite_diario": limite_diario,
            "limite_mensal": limite_mensal,
            "relogio": relogio,
            "dia": "",
            "mes": "",
            "usadas_dia": 0,
            "usadas_mes": 0,
        }


def limpar_orcamento_fonte() -> None:
    """Desliga o teto de chamadas à fonte (modo local/protegido)."""
    global _orcamento_fonte
    with _trava_orcamento:
        _orcamento_fonte = None


def estado_orcamento_fonte() -> dict[str, Any] | None:
    """Cópia dos contadores do teto da fonte, ou None se desligado."""
    with _trava_orcamento:
        if _orcamento_fonte is None:
            return None
        return {
            chave: valor
            for chave, valor in _orcamento_fonte.items()
            if chave != "relogio"
        }


def _reservar_chamada_fonte() -> None:
    """Reserva uma página na rede ou recusa se o teto estourou."""
    with _trava_orcamento:
        orcamento = _orcamento_fonte
        if orcamento is None:
            return
        agora = datetime.fromtimestamp(orcamento["relogio"](), timezone.utc)
        dia, mes = agora.strftime("%Y-%m-%d"), agora.strftime("%Y-%m")
        if orcamento["dia"] != dia:
            orcamento["dia"], orcamento["usadas_dia"] = dia, 0
        if orcamento["mes"] != mes:
            orcamento["mes"], orcamento["usadas_mes"] = mes, 0
        if orcamento["usadas_mes"] >= orcamento["limite_mensal"]:
            raise OrcamentoFonteExcedido(
                "Teto mensal de chamadas à API do Tesouro deste servidor "
                "atingido. A demonstração volta no mês seguinte (UTC); "
                "para uso sem esse teto, instale localmente "
                "(uvx siconfi-mcp)."
            )
        if orcamento["usadas_dia"] >= orcamento["limite_diario"]:
            raise OrcamentoFonteExcedido(
                "Teto diário de chamadas à API do Tesouro deste servidor "
                "atingido. A demonstração volta amanhã (UTC); para uso "
                "sem esse teto, instale localmente (uvx siconfi-mcp)."
            )
        orcamento["usadas_dia"] += 1
        orcamento["usadas_mes"] += 1


Transporte = Callable[[str, dict[str, Any]], dict[str, Any]]


def _transporte_urllib(url: str, _params: dict[str, Any]) -> dict[str, Any]:
    requisicao = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(requisicao, timeout=60) as resposta:
            corpo = resposta.read()
    except urllib.error.HTTPError as erro:
        raise ErroFonte(
            f"A API do SICONFI respondeu HTTP {erro.code}. "
            "Tente de novo em alguns minutos; o período pode ainda não "
            "estar disponível na fonte."
        ) from erro
    except (urllib.error.URLError, TimeoutError, OSError) as erro:
        raise ErroFonte(
            "Não foi possível falar com a API do SICONFI agora "
            f"({erro.__class__.__name__}). Verifique a conexão e tente de novo."
        ) from erro
    try:
        dados = json.loads(corpo.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as erro:
        raise ErroFonte(
            "A API do SICONFI devolveu uma resposta que não é JSON válido."
        ) from erro
    if not isinstance(dados, dict) or "items" not in dados:
        raise ErroFonte("A API do SICONFI devolveu um formato inesperado.")
    return dados


class ClienteSiconfi:
    """Consultas à API com paginação, cache e trilha para o bloco fonte."""

    def __init__(
        self,
        transporte: Transporte | None = None,
        *,
        base: str | None = None,
        cache_segundos: int | None = None,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        config = Config.do_ambiente()
        self._transporte = transporte or _transporte_urllib
        self._base = (base or config.api_base or BASE_PADRAO).rstrip("/")
        self._cache_segundos = (
            config.cache_segundos if cache_segundos is None else cache_segundos
        )
        self._relogio = relogio
        self._cache: dict[tuple[str, tuple[tuple[str, str], ...]], tuple[float, list[dict[str, Any]]]] = {}
        # Trilha da consulta em andamento: cada chamada vira uma entrada do
        # bloco fonte (endpoint, parâmetros, registros, cache).
        self.trilha: list[dict[str, Any]] = []
        # O ranking da UF consulta municípios em paralelo (concorrência
        # limitada): cache e trilha são protegidos por trava.
        self._trava = threading.Lock()

    def limpar_trilha(self) -> None:
        self.trilha = []

    def _ttl(self, caminho: str) -> int:
        if self._cache_segundos is not None:
            return self._cache_segundos
        return TTL_POR_ENDPOINT.get(caminho, TTL_PADRAO)

    def consultar(self, caminho: str, **params: Any) -> list[dict[str, Any]]:
        """GET paginado; devolve todas as linhas (lista vazia é resposta válida).

        Vazio com HTTP 200 é ambíguo nesta API (período não entregue, ainda
        não vencido, parâmetro errado e ente inexistente devolvem o mesmo
        vazio): quem chama confirma no extrato de entregas antes de
        interpretar. Aqui, vazio só não entra no cache.
        """
        limpos = {k: v for k, v in params.items() if v is not None}
        chave = (caminho, tuple(sorted((k, str(v)) for k, v in limpos.items())))
        ttl = self._ttl(caminho)
        agora = self._relogio()
        if ttl > 0:
            with self._trava:
                guardado = self._cache.get(chave)
            if guardado is not None:
                guardado_em, linhas = guardado
                if agora - guardado_em < ttl:
                    with self._trava:
                        self.trilha.append(
                            {
                                "consulta": caminho,
                                "parametros": dict(limpos),
                                "registros": len(linhas),
                                "cache": True,
                            }
                        )
                    return [dict(linha) for linha in linhas]

        linhas: list[dict[str, Any]] = []
        offset = 0
        paginas = 0
        while paginas < MAX_PAGINAS:
            pagina_params = {**limpos, "limit": LIMITE_PAGINA, "offset": offset}
            url = f"{self._base}{caminho}?{urllib.parse.urlencode(pagina_params)}"
            # Cada página buscada conta no teto da demonstração, mesmo
            # se a fonte falhar: a chamada foi feita.
            _reservar_chamada_fonte()
            dados = self._transporte(url, pagina_params)
            itens = dados.get("items") or []
            if not isinstance(itens, list):
                raise ErroFonte("A API do SICONFI devolveu um formato inesperado.")
            linhas.extend(item for item in itens if isinstance(item, dict))
            paginas += 1
            if not dados.get("hasMore") or not itens:
                break
            offset += len(itens)

        with self._trava:
            self.trilha.append(
                {
                    "consulta": caminho,
                    "parametros": dict(limpos),
                    "registros": len(linhas),
                    "paginas_lidas": paginas,
                    "cache": False,
                }
            )
            if ttl > 0 and linhas:
                self._cache[chave] = (agora, [dict(linha) for linha in linhas])
        return linhas

    # Atalhos por endpoint, com os parâmetros obrigatórios sempre completos
    # (omitir parâmetro no /rgf devolve vazio indistinguível de ausência).

    def entes(self) -> list[dict[str, Any]]:
        return self.consultar("/entes")

    def extrato_entregas(self, codigo_ibge: int, ano: int) -> list[dict[str, Any]]:
        return self.consultar(
            "/extrato_entregas", id_ente=codigo_ibge, an_referencia=ano
        )

    def rreo(
        self,
        codigo_ibge: int,
        ano: int,
        bimestre: int,
        tipo_demonstrativo: str,
        anexo: str,
    ) -> list[dict[str, Any]]:
        return self.consultar(
            "/rreo",
            an_exercicio=ano,
            nr_periodo=bimestre,
            co_tipo_demonstrativo=tipo_demonstrativo,
            id_ente=codigo_ibge,
            no_anexo=anexo,
        )

    def rgf(
        self,
        codigo_ibge: int,
        ano: int,
        periodo: int,
        periodicidade: str,
        tipo_demonstrativo: str,
        esfera: str,
        poder: str,
        anexo: str = "RGF-Anexo 06",
    ) -> list[dict[str, Any]]:
        return self.consultar(
            "/rgf",
            an_exercicio=ano,
            nr_periodo=periodo,
            in_periodicidade=periodicidade,
            co_tipo_demonstrativo=tipo_demonstrativo,
            co_esfera=esfera,
            co_poder=poder,
            id_ente=codigo_ibge,
            no_anexo=anexo,
        )


_cliente_padrao: ClienteSiconfi | None = None


def cliente_padrao() -> ClienteSiconfi:
    """Cliente único do processo: o cache vive entre chamadas da sessão."""
    global _cliente_padrao
    if _cliente_padrao is None:
        _cliente_padrao = ClienteSiconfi()
    return _cliente_padrao
