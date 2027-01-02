"""Modo HTTP protegido: app streamable-http com token e/ou caminho secreto.

O transporte padrão continua stdio. Este módulo só entra quando quem opera
pede HTTP (`MCP_TRANSPORT=http` ou `--transporte http`), no mesmo padrão do
projeto irmão mcp-portal-transparencia:

- `MCP_TOKEN`: um token compartilhado, exigido como
  `Authorization: Bearer <token>` no endpoint MCP.
- `MCP_TOKENS_POR_USUARIO`: um token por pessoa, no formato
  `nome=token,outra=token`. Cada nome identifica quem chamou dentro do
  processo — a contagem do pedido de estrela é separada por nome — e
  revogar uma pessoa é tirar a entrada dela e reiniciar, sem trocar o
  token das outras.
- `MCP_SEGREDO_URL`: caminho secreto; o endpoint vira `/mcp/<segredo>`,
  para clientes que não enviam cabeçalho de autenticação próprio.
- OAuth 2.1 (`MCP_OAUTH_ISSUER` e companhia, ver `oauth.py`): este
  servidor como resource server, validando access tokens JWT de um
  provedor externo contra o JWKS dele, com descoberta RFC 9728. Sem
  contas nem cobrança: nenhuma ferramenta é paga ou exclusiva, e o
  stdio local segue gratuito e completo.

Token e caminho secreto podem ser usados juntos; nesse caso, os dois são
exigidos. Fora da máquina local, o servidor se recusa a iniciar sem alguma
proteção, salvo dispensa explícita de quem opera
(`MCP_PERMITIR_SEM_AUTENTICACAO=1`, por já ter outra proteção na frente).

Limites declarados do modo HTTP: no máximo `MAX_SESSOES_HTTP` sessões,
`TIMEOUT_SESSAO_HTTP` segundos de ociosidade por sessão, corpo de
requisição MCP de até `MAX_CORPO_HTTP` bytes e no máximo
`MAX_TOKENS_POR_USUARIO` tokens nomeados. Fora do modo demonstração, não
há limite de taxa nem cota por pessoa: quem expõe o servidor
publicamente aplica isso no proxy.

Modo demonstração (issue #17, `MCP_MODO_DEMONSTRACAO=1` ou
`--demonstracao`): endpoint público somente leitura, sem chave nem conta
para quem experimenta, para a primeira experiência ser colar uma URL.
Não substitui o modo local/stdio gratuito e completo. Traz limite de
taxa por origem e global, tetos diário/mensal de requisições e de
chamadas à API do Tesouro, teto de simultâneas, corpo menor, lista de
métodos e ferramentas de leitura permitidas (a varredura
`ranking_municipios_uf` fica fora, pelo custo na fonte), página de
limites em `/` e `/demonstracao` e desligamento simples
(`MCP_DEMONSTRACAO_DESLIGADA=1`). Fora da máquina local, só sobe com
`MCP_ALLOWED_HOSTS` e teto mensal de custo declarado
(`MCP_DEMONSTRACAO_TETO_MENSAL_REAIS`); o teto em dinheiro quem impõe é
o painel do provedor de hospedagem — este código não controla fatura.
Decisão, custos e checklist em `docs/demonstracao-hospedada.md`. Nada
aqui contrata hospedagem: sem quem opera ligar o modo num provedor,
nenhum endpoint existe.
"""

from __future__ import annotations

import asyncio
import contextvars
import hashlib
import html
import json
import hmac
import ipaddress
import logging
import math
import os
import re
import sys
import time
import traceback
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

ENV_TOKEN = "MCP_TOKEN"
ENV_TOKENS_POR_USUARIO = "MCP_TOKENS_POR_USUARIO"
ENV_SEGREDO = "MCP_SEGREDO_URL"
ENV_SEM_AUTENTICACAO = "MCP_PERMITIR_SEM_AUTENTICACAO"
ENV_HOSTS_PERMITIDOS = "MCP_ALLOWED_HOSTS"
ENV_MODO_DEMONSTRACAO = "MCP_MODO_DEMONSTRACAO"
ENV_DEMONSTRACAO_DESLIGADA = "MCP_DEMONSTRACAO_DESLIGADA"
ENV_DEMONSTRACAO_TETO_MENSAL_REAIS = "MCP_DEMONSTRACAO_TETO_MENSAL_REAIS"
ENV_PROXIES_CONFIAVEIS = "MCP_PROXIES_CONFIAVEIS"

TAMANHO_MINIMO = 16
TAMANHO_RECOMENDADO = 32
MAX_SESSOES_HTTP = 1000
TIMEOUT_SESSAO_HTTP = 30 * 60.0
MAX_CORPO_HTTP = 4 * 1024 * 1024
MAX_TOKENS_POR_USUARIO = 100

# Nome do usuário do token nomeado que fez a requisição HTTP em curso.
# None fora do modo HTTP, com token compartilhado, só com caminho secreto
# ou sem autenticação: nesses casos não há identidade por pessoa e a
# contagem do pedido de estrela é compartilhada.
_usuario_http: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "siconfi_usuario_http", default=None
)

from .oauth import OAuth, OAuthInvalido, TokenRecusado

_NOME_USUARIO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def usuario_http_atual() -> str | None:
    """Nome do usuário do token nomeado da requisição em curso, se houver."""
    return _usuario_http.get()


class ConfiguracaoInvalida(Exception):
    pass


def _validar_valor(nome: str, valor: str) -> None:
    if len(valor) < TAMANHO_MINIMO:
        raise ConfiguracaoInvalida(
            f"{nome} precisa ter pelo menos {TAMANHO_MINIMO} caracteres. "
            "Gere um valor com: python -c \"import secrets; "
            "print(secrets.token_urlsafe(32))\""
        )


@dataclass(frozen=True)
class Protecao:
    # Token compartilhado (MCP_TOKEN): quem o conhece entra, sem identidade.
    token: str | None = None
    # Tokens nomeados: pares (nome, token), um por pessoa.
    tokens_por_usuario: tuple[tuple[str, str], ...] = ()
    segredo: str | None = None
    # OAuth 2.1 (resource server): validador de JWT do provedor externo.
    oauth: OAuth | None = field(default=None, compare=False)

    @property
    def exige_token(self) -> bool:
        return bool(self.token or self.tokens_por_usuario or self.oauth)

    @property
    def ativa(self) -> bool:
        return bool(self.exige_token or self.segredo)

    def avisos_de_forca(self) -> list[str]:
        """Avisa valores aceitos, mas mais curtos que o recomendado."""
        avisos = []
        valores = [(ENV_TOKEN, self.token), (ENV_SEGREDO, self.segredo)]
        valores += [
            (f"{ENV_TOKENS_POR_USUARIO} ({nome})", token)
            for nome, token in self.tokens_por_usuario
        ]
        for nome, valor in valores:
            if valor is not None and len(valor) < TAMANHO_RECOMENDADO:
                avisos.append(
                    f"{nome} tem menos de {TAMANHO_RECOMENDADO} caracteres; "
                    "para uso público, gere um valor aleatório mais longo."
                )
        return avisos

    def identificar(self, credencial: bytes) -> tuple[bool, str | None]:
        """Confere a credencial Bearer; devolve (aceita, nome do usuário).

        Compara contra todos os tokens configurados, sem parar no primeiro
        acerto, para o tempo de resposta não revelar qual entrada casou.
        Nome None = token compartilhado (sem identidade por pessoa).
        """
        aceita = False
        usuario: str | None = None
        if self.token is not None and hmac.compare_digest(
            credencial, self.token.encode()
        ):
            aceita = True
        for nome, token in self.tokens_por_usuario:
            if hmac.compare_digest(credencial, token.encode()):
                aceita = True
                usuario = nome
        return aceita, usuario

    @classmethod
    def do_ambiente(cls) -> "Protecao":
        token = (os.environ.get(ENV_TOKEN) or "").strip() or None
        if token is not None:
            _validar_valor(ENV_TOKEN, token)
        segredo = (os.environ.get(ENV_SEGREDO) or "").strip().strip("/") or None
        if segredo is not None:
            _validar_valor(ENV_SEGREDO, segredo)
            if not all(c.isalnum() or c in "-_" for c in segredo):
                raise ConfiguracaoInvalida(
                    f"{ENV_SEGREDO} só pode ter letras, números, '-' e '_'."
                )
        try:
            oauth = OAuth.do_ambiente()
            if oauth is not None:
                oauth.conferir_dependencia()
        except OAuthInvalido as exc:
            raise ConfiguracaoInvalida(str(exc)) from exc
        return cls(
            token=token,
            tokens_por_usuario=_tokens_por_usuario_do_ambiente(),
            segredo=segredo,
            oauth=oauth,
        )


def _tokens_por_usuario_do_ambiente() -> tuple[tuple[str, str], ...]:
    bruto = (os.environ.get(ENV_TOKENS_POR_USUARIO) or "").strip()
    if not bruto:
        return ()
    entradas: list[tuple[str, str]] = []
    nomes: set[str] = set()
    tokens: set[str] = set()
    for parte in bruto.split(","):
        parte = parte.strip()
        if not parte:
            continue
        nome, separador, token = parte.partition("=")
        nome, token = nome.strip(), token.strip()
        if not separador or not nome or not token:
            raise ConfiguracaoInvalida(
                f"{ENV_TOKENS_POR_USUARIO} usa o formato "
                "'nome=token,outra=token', um token por pessoa."
            )
        if not _NOME_USUARIO.match(nome):
            raise ConfiguracaoInvalida(
                f"Nome de usuário inválido em {ENV_TOKENS_POR_USUARIO}: "
                f"{nome!r}. Use letras, números, '.', '-' e '_', "
                "começando por letra ou número, até 64 caracteres."
            )
        _validar_valor(f"{ENV_TOKENS_POR_USUARIO} ({nome})", token)
        if nome in nomes:
            raise ConfiguracaoInvalida(
                f"Nome repetido em {ENV_TOKENS_POR_USUARIO}: {nome!r}."
            )
        if token in tokens:
            raise ConfiguracaoInvalida(
                f"Token repetido em {ENV_TOKENS_POR_USUARIO}: cada pessoa "
                "precisa do seu, senão não há revogação individual."
            )
        nomes.add(nome)
        tokens.add(token)
        entradas.append((nome, token))
    if len(entradas) > MAX_TOKENS_POR_USUARIO:
        raise ConfiguracaoInvalida(
            f"{ENV_TOKENS_POR_USUARIO} aceita no máximo "
            f"{MAX_TOKENS_POR_USUARIO} tokens nomeados."
        )
    return tuple(entradas)


_PADROES_SEGREDO_LOG = (
    re.compile(r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s\"']+"),
    re.compile(r"(?i)(mcp-session-id\s*[:=]\s*)[^\s\"']+"),
    re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
               r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"),
)


def _mascarar_log(texto: str) -> str:
    for padrao in _PADROES_SEGREDO_LOG:
        if padrao.groups:
            texto = padrao.sub(r"\1***", texto)
        else:
            texto = padrao.sub("***", texto)
    return texto


class FiltroSegredosLog(logging.Filter):
    """Mascara credenciais e identificadores de sessão antes do log."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = _mascarar_log(record.getMessage())
        record.args = ()
        if record.exc_info:
            record.exc_text = _mascarar_log(
                "".join(traceback.format_exception(*record.exc_info)).rstrip()
            )
            record.exc_info = None
        elif record.exc_text:
            record.exc_text = _mascarar_log(record.exc_text)
        if record.stack_info:
            record.stack_info = _mascarar_log(record.stack_info)
        return True


def instalar_filtro_segredos_log() -> None:
    """Instala a máscara nos loggers do SDK e do servidor HTTP."""
    filtro = FiltroSegredosLog()
    nomes = [
        nome
        for nome in logging.Logger.manager.loggerDict
        if nome == "mcp" or nome.startswith("mcp.") or nome.startswith("uvicorn")
    ]
    for nome in nomes:
        logger = logging.getLogger(nome)
        if not any(isinstance(item, FiltroSegredosLog) for item in logger.filters):
            logger.addFilter(filtro)


def host_local(host: str) -> bool:
    if host in ("localhost", ""):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def caminho_mcp(base: str, protecao: Protecao) -> str:
    base = "/" + base.strip("/")
    return f"{base.rstrip('/')}/{protecao.segredo}" if protecao.segredo else base


class ExigirToken:
    """Middleware ASGI: exige 'Authorization: Bearer <token>' no endpoint MCP.

    Aceita token compartilhado, token por usuário e, com OAuth ligado,
    access token JWT do provedor configurado (validado contra o JWKS
    dele). Com token nomeado ou OAuth, a identidade fica disponível
    durante a requisição (contagem do pedido de estrela por pessoa). A
    resposta 401 não mostra credencial nenhuma, não guarda cache e não
    detalha se o problema foi ausência, esquema ou valor do cabeçalho;
    com OAuth, ela aponta o documento de descoberta (RFC 9728), que este
    middleware também serve em `/.well-known/oauth-protected-resource`
    (e na variante com o caminho base do endpoint).
    """

    def __init__(
        self, app: Any, protecao: Protecao, caminho: str, caminho_base: str = "/mcp"
    ):
        self.app = app
        self._protecao = protecao
        self._caminho = caminho.rstrip("/")
        base = "/" + caminho_base.strip("/")
        self._caminhos_descoberta = {
            "/.well-known/oauth-protected-resource",
            f"/.well-known/oauth-protected-resource{base}",
        }

    def _url_descoberta(self, scope) -> str:
        oauth = self._protecao.oauth
        if oauth is not None and oauth.resource_url:
            from urllib.parse import urlparse

            partes = urlparse(oauth.resource_url)
            origem = f"{partes.scheme}://{partes.netloc}"
        else:
            host = ""
            for nome, valor in scope.get("headers", []):
                if nome.lower() == b"host":
                    host = valor.decode("latin-1")
                    break
            origem = f"{scope.get('scheme', 'http')}://{host}" if host else ""
        return f"{origem}/.well-known/oauth-protected-resource"

    async def _responder_json(self, send, status, dados, cabecalhos=()):
        corpo = json.dumps(dados, ensure_ascii=False).encode()
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"cache-control", b"no-store"),
                    (b"x-content-type-options", b"nosniff"),
                    (b"content-length", str(len(corpo)).encode()),
                    *cabecalhos,
                ],
            }
        )
        await send({"type": "http.response.body", "body": corpo})

    async def _recusar(self, scope, send, *, escopo_insuficiente=False):
        oauth = self._protecao.oauth
        if oauth is not None:
            desafio = f'Bearer resource_metadata="{self._url_descoberta(scope)}"'
            if oauth.escopos:
                desafio += f', scope="{" ".join(oauth.escopos)}"'
            if escopo_insuficiente:
                desafio += ', error="insufficient_scope"'
        else:
            desafio = 'Bearer realm="siconfi-mcp"'
        await self._responder_json(
            send,
            403 if escopo_insuficiente else 401,
            {"erro": "nao autorizado: envie Authorization: Bearer <token>"},
            [(b"www-authenticate", desafio.encode())],
        )

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        caminho = scope.get("path", "").rstrip("/") or "/"
        oauth = self._protecao.oauth
        if oauth is not None and caminho in self._caminhos_descoberta:
            if scope.get("method") not in ("GET", "HEAD"):
                await self._responder_json(send, 405, {"erro": "metodo nao permitido"})
                return
            await self._responder_json(send, 200, oauth.metadados_recurso())
            return
        if caminho != self._caminho:
            await self.app(scope, receive, send)
            return
        recebido = b""
        for nome, valor in scope.get("headers", []):
            if nome.lower() == b"authorization":
                recebido = valor
                break
        esquema, _, credencial = recebido.partition(b" ")
        credencial = credencial.strip()
        aceita, usuario = (False, None)
        escopo_insuficiente = False
        if esquema.lower() == b"bearer" and credencial:
            aceita, usuario = self._protecao.identificar(credencial)
            if not aceita and oauth is not None and credencial.count(b".") == 2:
                try:
                    # A busca do JWKS é rede síncrona (com cache); fora do
                    # laço de eventos para não travar as outras chamadas.
                    usuario = await asyncio.to_thread(
                        oauth.validar, credencial.decode("ascii")
                    )
                    aceita = True
                except TokenRecusado as exc:
                    escopo_insuficiente = exc.escopo_insuficiente
                except (UnicodeDecodeError, ValueError):
                    pass
        if aceita:
            marca = _usuario_http.set(usuario)
            try:
                await self.app(scope, receive, send)
            finally:
                _usuario_http.reset(marca)
            return
        await self._recusar(scope, send, escopo_insuficiente=escopo_insuficiente)


# ------------------------------------------------------------ demonstração
# Endpoint público somente leitura (issue #17). Os padrões são para
# experimentar, não para uso contínuo: quem usa todo dia instala local.

MAX_CORPO_DEMONSTRACAO = 64 * 1024
MAX_ORIGENS_RASTREADAS = 10_000
MAX_PARES_DEMONSTRACAO = 5
MAX_ANOS_DEMONSTRACAO = 5

# Métodos JSON-RPC de leitura aceitos na demonstração. Qualquer outro
# método é recusado antes de chegar ao servidor MCP.
METODOS_DEMONSTRACAO = frozenset(
    {
        "initialize",
        "ping",
        "notifications/initialized",
        "notifications/cancelled",
        "tools/list",
        "tools/call",
        "prompts/list",
        "prompts/get",
        "resources/list",
        "resources/templates/list",
        "resources/read",
    }
)

# Ferramentas de leitura liberadas na demonstração: todas as do servidor,
# menos a varredura da UF. `ranking_municipios_uf` consulta extrato e
# anexo por município (centenas de chamadas à API do Tesouro numa UF
# grande); na demonstração ela é recusada com o caminho da instalação
# local, onde segue disponível sem teto. Ferramenta nova não entra
# sozinha: precisa ser acrescentada aqui de propósito.
FERRAMENTAS_DEMONSTRACAO = frozenset(
    {
        "buscar_ente",
        "panorama_fiscal",
        "receitas_do_ente",
        "despesas_por_funcao",
        "limites_lrf",
        "entregas_e_prazos",
        "historico_fiscal",
        "comparar_cidades",
        "dependencia_transferencias",
        "dinheiro_federal_na_cidade",
        "cidades_do_mesmo_porte",
        "projecao_fechamento_exercicio",
        "credibilidade_do_orcamento",
        "cartao_do_cidadao",
        "para_onde_foi_meu_iptu",
        "pauta_audiencia_publica",
        "o_que_mudou_no_bimestre",
        "simulador_orcamento_cidadao",
        "de_onde_vem_cada_real",
        "custo_da_camara_cidade",
        "para_onde_foi_cada_real",
        "cobertura_e_metodologia",
    }
)
FERRAMENTAS_FORA_DA_DEMONSTRACAO = {
    "ranking_municipios_uf": (
        "a varredura de uma UF inteira faz centenas de chamadas à API "
        "do Tesouro e fica para a instalação local"
    ),
}


def _ligado(nome: str) -> bool:
    return os.environ.get(nome, "").strip().lower() in ("1", "true", "sim", "yes")


def _inteiro_do_ambiente(nome: str, padrao: int, minimo: int, maximo: int) -> int:
    bruto = os.environ.get(nome, "").strip()
    if not bruto:
        return padrao
    try:
        valor = int(bruto)
    except ValueError:
        raise ConfiguracaoInvalida(f"{nome} precisa ser um número inteiro.") from None
    if not minimo <= valor <= maximo:
        raise ConfiguracaoInvalida(
            f"{nome} precisa ficar entre {minimo} e {maximo} na "
            "demonstração; teto não se desliga nem vira ilimitado."
        )
    return valor


@dataclass(frozen=True)
class Demonstracao:
    """Limites do endpoint público de demonstração, todos com teto.

    Nenhum limite aceita zero nem valor ilimitado: a demonstração existe
    para experimentar com custo e volume na fonte sob controle de quem
    opera. Contadores só em memória (dia/mês em UTC): reiniciar zera e
    várias instâncias somam os tetos, por isso a demonstração deve rodar
    numa instância só, atrás de HTTPS.
    """

    limite_origem_minuto: int = 20
    limite_global_minuto: int = 120
    teto_requisicoes_dia: int = 2_000
    teto_requisicoes_mes: int = 30_000
    teto_fonte_dia: int = 5_000
    teto_fonte_mes: int = 60_000
    max_simultaneas: int = 4
    # Teto mensal de custo declarado por quem opera, em reais. É
    # declaração e trava de subida pública, não medição: quem impõe o
    # teto em dinheiro é o painel do provedor (limite duro/alerta e
    # desligamento), ver docs/demonstracao-hospedada.md.
    teto_mensal_reais: float | None = None
    # Desligamento simples: com a demonstração desligada, o endpoint MCP
    # responde 503 e a página avisa; /health segue respondendo.
    desligada: bool = False

    def __post_init__(self) -> None:
        faixas = (
            ("limite_origem_minuto", self.limite_origem_minuto, 1, 600),
            ("limite_global_minuto", self.limite_global_minuto, 1, 6_000),
            ("teto_requisicoes_dia", self.teto_requisicoes_dia, 1, 100_000),
            ("teto_requisicoes_mes", self.teto_requisicoes_mes, 1, 1_000_000),
            ("teto_fonte_dia", self.teto_fonte_dia, 1, 200_000),
            ("teto_fonte_mes", self.teto_fonte_mes, 1, 2_000_000),
            ("max_simultaneas", self.max_simultaneas, 1, 64),
        )
        for nome, valor, minimo, maximo in faixas:
            if isinstance(valor, bool) or not isinstance(valor, int) or not minimo <= valor <= maximo:
                raise ConfiguracaoInvalida(
                    f"Demonstração: {nome} precisa ficar entre {minimo} e "
                    f"{maximo}; teto não se desliga nem vira ilimitado."
                )
        if self.limite_global_minuto < self.limite_origem_minuto:
            raise ConfiguracaoInvalida(
                "Demonstração: o limite global por minuto não pode ser "
                "menor que o limite por origem."
            )
        if self.teto_requisicoes_mes < self.teto_requisicoes_dia:
            raise ConfiguracaoInvalida(
                "Demonstração: o teto mensal de requisições não pode ser "
                "menor que o diário."
            )
        if self.teto_fonte_mes < self.teto_fonte_dia:
            raise ConfiguracaoInvalida(
                "Demonstração: o teto mensal de chamadas à fonte não "
                "pode ser menor que o diário."
            )
        if self.teto_mensal_reais is not None and (
            not math.isfinite(self.teto_mensal_reais)
            or not 0 < self.teto_mensal_reais <= 10_000
        ):
            raise ConfiguracaoInvalida(
                f"{ENV_DEMONSTRACAO_TETO_MENSAL_REAIS} precisa ser um "
                "valor em reais maior que zero e de até 10000, declarado "
                "por quem opera antes de hospedar."
            )

    @classmethod
    def do_ambiente(cls, *, ativar: bool = False) -> "Demonstracao | None":
        """Lê o modo demonstração do ambiente; None se não foi pedido."""
        if not ativar and not _ligado(ENV_MODO_DEMONSTRACAO):
            return None
        teto_bruto = os.environ.get(ENV_DEMONSTRACAO_TETO_MENSAL_REAIS, "").strip()
        teto: float | None = None
        if teto_bruto:
            try:
                teto = float(teto_bruto.replace(",", "."))
            except ValueError:
                raise ConfiguracaoInvalida(
                    f"{ENV_DEMONSTRACAO_TETO_MENSAL_REAIS} precisa ser um "
                    "número em reais, por exemplo 50 ou 49.90."
                ) from None
        return cls(
            limite_origem_minuto=_inteiro_do_ambiente(
                "MCP_DEMONSTRACAO_LIMITE_ORIGEM_MINUTO", 20, 1, 600
            ),
            limite_global_minuto=_inteiro_do_ambiente(
                "MCP_DEMONSTRACAO_LIMITE_GLOBAL_MINUTO", 120, 1, 6_000
            ),
            teto_requisicoes_dia=_inteiro_do_ambiente(
                "MCP_DEMONSTRACAO_TETO_REQUISICOES_DIA", 2_000, 1, 100_000
            ),
            teto_requisicoes_mes=_inteiro_do_ambiente(
                "MCP_DEMONSTRACAO_TETO_REQUISICOES_MES", 30_000, 1, 1_000_000
            ),
            teto_fonte_dia=_inteiro_do_ambiente(
                "MCP_DEMONSTRACAO_TETO_FONTE_DIA", 5_000, 1, 200_000
            ),
            teto_fonte_mes=_inteiro_do_ambiente(
                "MCP_DEMONSTRACAO_TETO_FONTE_MES", 60_000, 1, 2_000_000
            ),
            max_simultaneas=_inteiro_do_ambiente(
                "MCP_DEMONSTRACAO_MAX_SIMULTANEAS", 4, 1, 64
            ),
            teto_mensal_reais=teto,
            desligada=_ligado(ENV_DEMONSTRACAO_DESLIGADA),
        )


def _motivo_recusa_chamada(nome: Any, argumentos: Any) -> str | None:
    """Valida uma tools/call da demonstração; devolve o motivo ou None."""
    if not isinstance(nome, str) or not nome:
        return "chamada de ferramenta sem nome"
    if nome in FERRAMENTAS_FORA_DA_DEMONSTRACAO:
        return (
            f"{nome} não roda na demonstração: "
            f"{FERRAMENTAS_FORA_DA_DEMONSTRACAO[nome]} "
            "(uvx siconfi-mcp, gratuito e completo)"
        )
    if nome not in FERRAMENTAS_DEMONSTRACAO:
        return (
            f"ferramenta {nome!r} não está na lista de leitura da "
            "demonstração"
        )
    if argumentos is None:
        argumentos = {}
    if not isinstance(argumentos, dict):
        return "argumentos da ferramenta precisam ser um objeto"
    for campo, teto in (
        ("limite_pares", MAX_PARES_DEMONSTRACAO),
        ("anos", MAX_ANOS_DEMONSTRACAO),
        ("anos_evolucao", MAX_ANOS_DEMONSTRACAO),
    ):
        valor = argumentos.get(campo)
        if valor is not None and (
            isinstance(valor, bool) or not isinstance(valor, int) or valor > teto
        ):
            return (
                f"na demonstração, {campo} vai até {teto}; acima disso, "
                "use a instalação local (uvx siconfi-mcp)"
            )
    cidades = argumentos.get("cidades")
    if cidades is not None and (not isinstance(cidades, list) or len(cidades) > 5):
        return "na demonstração, comparar_cidades aceita até 5 cidades"
    movimentos = argumentos.get("movimentos")
    if movimentos is not None and (
        not isinstance(movimentos, list) or len(movimentos) > 10
    ):
        return "na demonstração, o simulador aceita até 10 movimentos"
    return None


def _motivo_recusa_jsonrpc(dados: Any) -> tuple[str, Any] | None:
    """Valida o corpo JSON-RPC; devolve (motivo, id) ou None se liberado."""
    mensagens = dados if isinstance(dados, list) else [dados]
    if not mensagens:
        return "lote JSON-RPC vazio", None
    for mensagem in mensagens:
        if not isinstance(mensagem, dict):
            return "mensagem JSON-RPC inválida", None
        metodo = mensagem.get("method")
        if metodo not in METODOS_DEMONSTRACAO:
            return (
                f"método {metodo!r} não é de leitura liberado na "
                "demonstração",
                mensagem.get("id"),
            )
        if metodo == "tools/call":
            parametros = mensagem.get("params") or {}
            if not isinstance(parametros, dict):
                return "parâmetros da chamada inválidos", mensagem.get("id")
            motivo = _motivo_recusa_chamada(
                parametros.get("name"), parametros.get("arguments")
            )
            if motivo:
                return motivo, mensagem.get("id")
    return None


def _formatar_reais(valor: float) -> str:
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


class ModoDemonstracao:
    """Middleware ASGI do endpoint público somente leitura.

    Antes de a requisição chegar ao servidor MCP: só POST no caminho do
    MCP, corpo até `MAX_CORPO_DEMONSTRACAO`, métodos e ferramentas da
    lista de leitura, argumentos caros com teto, limite de taxa por
    origem (endereço resumido em hash, só em memória, nunca em log) e
    global, tetos diário/mensal de requisições (UTC) e teto de chamadas
    simultâneas. O teto de chamadas à API do Tesouro fica no cliente da
    fonte (`cliente.definir_orcamento_fonte`, ligado em `criar_app`).
    `GET /` e `GET /demonstracao` servem a página de limites; `/health`
    passa direto. Requisição ao endpoint não é pessoa: os contadores
    servem para conter custo e volume, não para contar usuários.
    """

    def __init__(
        self,
        app: Any,
        config: Demonstracao,
        caminho: str,
        *,
        relogio: Callable[[], float] = time.time,
    ):
        self.app = app
        self._config = config
        self._caminho = caminho.rstrip("/") or "/mcp"
        self._relogio = relogio
        self._minuto = -1
        self._por_origem: dict[str, int] = {}
        self._global_minuto = 0
        self._dia = ""
        self._mes = ""
        self._requisicoes_dia = 0
        self._requisicoes_mes = 0
        self._simultaneas = 0

    async def _responder(
        self, send, status, corpo: bytes, tipo: bytes, cabecalhos=(), head=False
    ):
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": [
                    (b"content-type", tipo),
                    (b"cache-control", b"no-store"),
                    (b"x-content-type-options", b"nosniff"),
                    (b"content-length", str(len(corpo)).encode()),
                    *cabecalhos,
                ],
            }
        )
        await send(
            {"type": "http.response.body", "body": b"" if head else corpo}
        )

    async def _responder_erro(self, send, status, mensagem, *, retry_after=None):
        cabecalhos = []
        if retry_after is not None:
            cabecalhos.append((b"retry-after", str(max(1, retry_after)).encode()))
        corpo = json.dumps(
            {"erro": mensagem, "modo": "demonstracao"}, ensure_ascii=False
        ).encode()
        await self._responder(
            send, status, corpo, b"application/json", cabecalhos
        )

    async def _responder_recusa_jsonrpc(self, send, motivo, id_mensagem):
        corpo = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": id_mensagem,
                "error": {"code": -32000, "message": f"Demonstração somente leitura: {motivo}."},
            },
            ensure_ascii=False,
        ).encode()
        await self._responder(send, 403, corpo, b"application/json")

    def _pagina(self) -> bytes:
        config = self._config
        caminho = html.escape(self._caminho)
        teto = (
            f"<li>Teto mensal de custo declarado por quem opera: "
            f"{html.escape(_formatar_reais(config.teto_mensal_reais))} "
            "(imposto no painel do provedor; ao atingir, a demonstração "
            "é desligada).</li>"
            if config.teto_mensal_reais is not None
            else ""
        )
        desligada = (
            "<p><strong>A demonstração está desligada no momento.</strong> "
            "A instalação local segue gratuita e completa.</p>"
            if config.desligada
            else ""
        )
        pagina = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SICONFI — minha cidade fiscal: demonstração</title></head>
<body>
<h1>SICONFI — minha cidade fiscal (demonstração)</h1>
{desligada}
<p>Endpoint MCP público <strong>somente leitura</strong>, sem chave nem
conta, para experimentar as finanças de estados e municípios do
SICONFI (Tesouro Nacional): cole a URL deste servidor com o caminho
<code>{caminho}</code> num cliente MCP e pergunte pela sua cidade.
Dado público autodeclarado pelo ente, não auditoria; o extrato de
entregas decide o estado antes de qualquer número, e ausência nunca
vira zero.</p>
<h2>Limites da demonstração</h2>
<ul>
<li>Até {config.limite_origem_minuto} requisições por minuto por origem
e {config.limite_global_minuto} por minuto no total.</li>
<li>Teto de {config.teto_requisicoes_dia} requisições por dia e
{config.teto_requisicoes_mes} por mês (UTC); no máximo
{config.max_simultaneas} chamadas simultâneas.</li>
<li>Teto de {config.teto_fonte_dia} chamadas por dia e
{config.teto_fonte_mes} por mês à API do Tesouro (acerto de cache não
conta; cache em memória: entes 24 h, extrato de entregas 1 h, anexos
6 h).</li>
<li><code>ranking_municipios_uf</code> não roda aqui (varredura da UF
inteira); pares e anos têm teto menor que no modo local.</li>
{teto}
<li>Sem promessa de disponibilidade: a demonstração pode sair do ar,
ser desligada ao atingir um teto ou encerrar sem aviso. Nenhum dado
pessoal é pedido; requisições não são contadas como pessoas.</li>
</ul>
<h2>Uso completo, gratuito e local</h2>
<p>Instale localmente com <code>uvx siconfi-mcp</code> (stdio, todas as
ferramentas, sem os tetos da demonstração). Projeto, documentação e
instalação: <a href="https://github.com/gersonfreire/siconfi-mcp">
github.com/gersonfreire/siconfi-mcp</a>. Saúde do processo:
<code>GET /health</code>.</p>
</body></html>
"""
        return pagina.encode()

    def _origem(self, scope) -> str:
        cliente = scope.get("client") or ("", 0)
        endereco = str(cliente[0] or "sem-origem")
        # Só o resumo fica em memória, para o limite por origem; o
        # endereço em si não é guardado nem registrado.
        return hashlib.sha256(endereco.encode()).hexdigest()[:16]

    def _conferir_limites(self, origem: str) -> tuple[str, int] | None:
        """Confere e conta uma requisição; devolve (motivo, retry) ou None."""
        config = self._config
        agora = self._relogio()
        momento = datetime.fromtimestamp(agora, timezone.utc)
        minuto = int(agora // 60)
        if minuto != self._minuto:
            self._minuto = minuto
            self._por_origem = {}
            self._global_minuto = 0
        dia, mes = momento.strftime("%Y-%m-%d"), momento.strftime("%Y-%m")
        if dia != self._dia:
            self._dia, self._requisicoes_dia = dia, 0
        if mes != self._mes:
            self._mes, self._requisicoes_mes = mes, 0
        espera_minuto = 60 - int(agora % 60)
        if self._requisicoes_mes >= config.teto_requisicoes_mes:
            proximo = (momento.replace(day=1) + timedelta(days=32)).replace(
                day=1, hour=0, minute=0, second=0, microsecond=0
            )
            return (
                "teto mensal de requisições da demonstração atingido; "
                "ela volta no mês seguinte (UTC) ou instale localmente "
                "(uvx siconfi-mcp)",
                int((proximo - momento).total_seconds()),
            )
        if self._requisicoes_dia >= config.teto_requisicoes_dia:
            proximo = (momento + timedelta(days=1)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            return (
                "teto diário de requisições da demonstração atingido; "
                "ela volta amanhã (UTC) ou instale localmente "
                "(uvx siconfi-mcp)",
                int((proximo - momento).total_seconds()),
            )
        if self._global_minuto >= config.limite_global_minuto:
            return (
                "limite global de requisições por minuto da "
                "demonstração atingido; tente de novo em instantes",
                espera_minuto,
            )
        if origem not in self._por_origem and len(self._por_origem) >= MAX_ORIGENS_RASTREADAS:
            # Origens demais no mesmo minuto: as novas dividem um balde
            # comum, em vez de a memória crescer sem teto.
            origem = "excedente"
        if self._por_origem.get(origem, 0) >= config.limite_origem_minuto:
            return (
                "limite de requisições por minuto desta origem na "
                "demonstração atingido; tente de novo em instantes ou "
                "instale localmente (uvx siconfi-mcp)",
                espera_minuto,
            )
        self._por_origem[origem] = self._por_origem.get(origem, 0) + 1
        self._global_minuto += 1
        self._requisicoes_dia += 1
        self._requisicoes_mes += 1
        return None

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        caminho = scope.get("path", "").rstrip("/") or "/"
        metodo = scope.get("method", "")
        if caminho in ("/", "/demonstracao"):
            if metodo not in ("GET", "HEAD"):
                await self._responder_erro(send, 405, "metodo nao permitido")
                return
            await self._responder(
                send,
                200,
                self._pagina(),
                b"text/html; charset=utf-8",
                head=metodo == "HEAD",
            )
            return
        if caminho != self._caminho:
            await self.app(scope, receive, send)
            return
        if self._config.desligada:
            await self._responder_erro(
                send,
                503,
                "demonstração desligada por quem opera; a instalação "
                "local segue gratuita e completa (uvx siconfi-mcp)",
            )
            return
        if metodo != "POST":
            await self._responder_erro(
                send, 405, "na demonstração, o endpoint MCP aceita só POST"
            )
            return
        corpo = b""
        while True:
            mensagem = await receive()
            if mensagem["type"] == "http.disconnect":
                return
            if mensagem["type"] != "http.request":
                continue
            corpo += mensagem.get("body", b"")
            if len(corpo) > MAX_CORPO_DEMONSTRACAO:
                await self._responder_erro(
                    send,
                    413,
                    f"corpo acima de {MAX_CORPO_DEMONSTRACAO} bytes, o "
                    "teto da demonstração",
                )
                return
            if not mensagem.get("more_body"):
                break
        try:
            dados = json.loads(corpo.decode("utf-8")) if corpo else None
        except (UnicodeDecodeError, json.JSONDecodeError):
            dados = None
        if dados is not None:
            recusa = _motivo_recusa_jsonrpc(dados)
            if recusa is not None:
                await self._responder_recusa_jsonrpc(send, recusa[0], recusa[1])
                return
        # Corpo que não é JSON não é chamada de ferramenta: segue para o
        # servidor MCP responder o erro dele, contando no limite.
        origem = self._origem(scope)
        limite = self._conferir_limites(origem)
        if limite is not None:
            await self._responder_erro(
                send, 429, limite[0], retry_after=limite[1]
            )
            return
        if self._simultaneas >= self._config.max_simultaneas:
            await self._responder_erro(
                send,
                429,
                "demonstração com todas as chamadas simultâneas "
                "ocupadas; tente de novo em instantes",
                retry_after=5,
            )
            return
        self._simultaneas += 1
        entregue = False

        async def receive_corpo():
            nonlocal entregue
            if not entregue:
                entregue = True
                return {"type": "http.request", "body": corpo, "more_body": False}
            return await receive()

        # Identidade só para a contagem do pedido de estrela por origem,
        # no mesmo resumo usado no limite de taxa.
        marca = _usuario_http.set(f"demonstracao:{origem}")
        try:
            await self.app(scope, receive_corpo, send)
        finally:
            _usuario_http.reset(marca)
            self._simultaneas -= 1


def criar_app(
    mcp: Any,
    *,
    host: str,
    caminho_base: str = "/mcp",
    protecao: Protecao | None = None,
    transport_security: Any = None,
    demonstracao: Demonstracao | None = None,
    relogio_demonstracao: Callable[[], float] | None = None,
) -> tuple[Any, str]:
    """Devolve (app ASGI, caminho efetivo do endpoint MCP).

    O app é stateless e responde JSON: cada requisição se basta, sem
    sessão guardada no processo — a identidade, quando há token nomeado,
    vem do cabeçalho de cada chamada. Os limites de sessões, ociosidade e
    tamanho de corpo são os declarados no topo deste módulo.

    Com `demonstracao`, o app é o endpoint público somente leitura:
    sem token, caminho secreto nem OAuth (combinar é erro de
    configuração), com os limites de `ModoDemonstracao` e o teto de
    chamadas à API do Tesouro ligado no cliente da fonte. Sem
    demonstração, esse teto é desligado — o processo roda um modo só.
    """
    protecao = protecao or Protecao()
    if demonstracao is not None and protecao.ativa:
        raise ConfiguracaoInvalida(
            "O modo demonstração é público e sem chave: não combine "
            f"{ENV_MODO_DEMONSTRACAO} com {ENV_TOKEN}, "
            f"{ENV_TOKENS_POR_USUARIO}, {ENV_SEGREDO} nem OAuth. Para "
            "endpoint com acesso controlado, desligue a demonstração."
        )
    from . import cliente

    if demonstracao is not None:
        cliente.definir_orcamento_fonte(
            demonstracao.teto_fonte_dia,
            demonstracao.teto_fonte_mes,
            relogio=relogio_demonstracao or time.time,
        )
    else:
        cliente.limpar_orcamento_fonte()
    caminho = caminho_mcp(caminho_base, protecao)
    app = mcp.streamable_http_app(
        streamable_http_path=caminho,
        stateless_http=True,
        json_response=True,
        transport_security=transport_security,
        host=host,
        max_sessions=MAX_SESSOES_HTTP,
        session_idle_timeout=TIMEOUT_SESSAO_HTTP,
        max_request_body_size=(
            MAX_CORPO_DEMONSTRACAO if demonstracao is not None else MAX_CORPO_HTTP
        ),
    )
    if protecao.exige_token:
        # O lifespan do app continua funcionando: o middleware repassa
        # tudo que não é o endpoint MCP (inclusive /health).
        app = ExigirToken(app, protecao, caminho, caminho_base)
    if demonstracao is not None:
        app = ModoDemonstracao(
            app,
            demonstracao,
            caminho,
            relogio=relogio_demonstracao or time.time,
        )
    return app, caminho


def hosts_permitidos_do_ambiente() -> list[str]:
    return [
        h.strip()
        for h in os.environ.get(ENV_HOSTS_PERMITIDOS, "").split(",")
        if h.strip()
    ]


def aviso_hosts_permitidos(host: str, hosts: list[str]) -> str | None:
    """Avisa quando um servidor fora da máquina local fica sem validação
    de Host/Origin."""
    if hosts or host_local(host):
        return None
    return (
        f"Aviso: {ENV_HOSTS_PERMITIDOS} não foi definido; fora da máquina "
        "local, o servidor não valida os cabeçalhos Host e Origin. Defina "
        "o domínio público ou faça essa validação no proxy."
    )


def proxies_confiaveis_do_ambiente() -> list[str]:
    """Proxies cujo `X-Forwarded-For` pode definir a origem do limite.

    Sem isso, atrás de um proxy o limite por origem enxerga o endereço
    do proxy (todas as origens dividem o balde — seguro, mas injusto) e
    vale o limite global. Nunca confie em qualquer origem: `*` e redes
    que cobrem tudo são recusados, porque `X-Forwarded-For` forjado
    furaria o limite por origem.
    """
    proxies = [
        p.strip()
        for p in os.environ.get(ENV_PROXIES_CONFIAVEIS, "").split(",")
        if p.strip()
    ]
    for proxy in proxies:
        try:
            rede = ipaddress.ip_network(proxy, strict=False)
        except ValueError:
            raise ConfiguracaoInvalida(
                f"{ENV_PROXIES_CONFIAVEIS}: {proxy!r} não é endereço nem "
                "rede IP válida."
            ) from None
        if rede.prefixlen == 0:
            raise ConfiguracaoInvalida(
                f"{ENV_PROXIES_CONFIAVEIS} não aceita {proxy!r}: confiar "
                "em qualquer origem deixa forjar X-Forwarded-For e furar "
                "o limite por origem."
            )
    return proxies


def verificar_exposicao(
    host: str,
    protecao: Protecao,
    demonstracao: Demonstracao | None = None,
    hosts_permitidos: list[str] | None = None,
) -> None:
    """Recusa servir sem proteção fora da máquina local, salvo dispensa
    explícita de quem opera ou o modo demonstração com suas travas."""
    if demonstracao is not None:
        if protecao.ativa:
            raise ConfiguracaoInvalida(
                "O modo demonstração é público e sem chave: não combine "
                f"{ENV_MODO_DEMONSTRACAO} com token, caminho secreto nem "
                "OAuth."
            )
        if host_local(host):
            return
        # Hospedar é decisão de quem opera, com teto declarado: sem
        # domínio validado e sem teto mensal de custo, não sobe público.
        hosts = (
            hosts_permitidos
            if hosts_permitidos is not None
            else hosts_permitidos_do_ambiente()
        )
        faltas = []
        if not hosts:
            faltas.append(
                f"{ENV_HOSTS_PERMITIDOS} com o domínio público "
                "(validação de Host/Origin)"
            )
        if demonstracao.teto_mensal_reais is None:
            faltas.append(
                f"{ENV_DEMONSTRACAO_TETO_MENSAL_REAIS} com o teto mensal "
                "de custo declarado em reais (e o mesmo teto imposto no "
                "painel do provedor)"
            )
        if faltas:
            raise ConfiguracaoInvalida(
                "Demonstração fora da máquina local exige decisão "
                "registrada antes de hospedar: defina "
                + " e ".join(faltas)
                + ". Ver docs/demonstracao-hospedada.md."
            )
        return
    if protecao.ativa or host_local(host):
        return
    if os.environ.get(ENV_SEM_AUTENTICACAO, "").strip().lower() in (
        "1",
        "true",
        "sim",
        "yes",
    ):
        print(
            f"Aviso: servindo em {host} sem {ENV_TOKEN}, "
            f"{ENV_TOKENS_POR_USUARIO}, OAuth nem {ENV_SEGREDO}. Quem souber a "
            "URL usa o servidor e consome a cota de consultas de quem opera.",
            file=sys.stderr,
        )
        return
    raise ConfiguracaoInvalida(
        f"O servidor vai escutar em {host} sem proteção: qualquer pessoa "
        "que achar a URL usaria o servidor e consumiria a cota de consultas de quem "
        f"opera. Defina {ENV_TOKENS_POR_USUARIO} (um token por pessoa), "
        f"{ENV_TOKEN} (token compartilhado) ou MCP_OAUTH_ISSUER + "
        "MCP_OAUTH_AUDIENCE (OAuth de um provedor externo), para clientes "
        f"que mandam cabeçalho Authorization, e/ou {ENV_SEGREDO} (caminho "
        "secreto, para clientes que não mandam cabeçalho). Para servir "
        f"assim mesmo, defina {ENV_SEM_AUTENTICACAO}=1."
    )
