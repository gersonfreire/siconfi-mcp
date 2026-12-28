"""OAuth 2.1 no modo HTTP: este servidor como *resource server* (issue #8).

Quem opera um servidor HTTP público pode delegar a identidade a um
provedor OAuth/OIDC externo (o *authorization server*): o cliente MCP
obtém um access token JWT lá e o envia como `Authorization: Bearer
<jwt>`; este módulo só **valida** o token — assinatura contra o JWKS do
provedor, emissor (`iss`), audiência (`aud`), validade (`exp`/`nbf`) e,
se configurados, escopos. Não há servidor de autorização, contas,
cadastro nem cobrança aqui: nenhuma ferramenta é paga ou exclusiva, e o
modo local/stdio segue gratuito e completo, sem OAuth nenhum. O OAuth é
só uma forma a mais de proteger o HTTP hospedado, ao lado dos tokens
estáticos e do caminho secreto, que continuam valendo.

Configuração (variáveis de ambiente, só no modo HTTP):

- `MCP_OAUTH_ISSUER`: emissor do provedor, ex.:
  `https://login.exemplo.com/` (HTTPS obrigatório; HTTP só em
  `localhost`, para desenvolvimento).
- `MCP_OAUTH_AUDIENCE`: audiência esperada no token — o identificador
  deste recurso, em geral a URL pública do endpoint MCP, ex.:
  `https://mcp.exemplo.com.br/mcp`. Obrigatória com OAuth ligado: sem
  ela, um token emitido para outro serviço do mesmo provedor entraria
  aqui.
- `MCP_OAUTH_JWKS_URL`: URL do JWKS do provedor. Sem ela, o endereço é
  descoberto em `<issuer>/.well-known/openid-configuration`
  (`jwks_uri`), na primeira validação.
- `MCP_OAUTH_ESCOPOS`: escopos exigidos, separados por espaço ou
  vírgula, ex.: `siconfi:ler`. Vazio (padrão) = nenhum escopo exigido
  além de um token válido para esta audiência.
- `MCP_OAUTH_ALGORITMOS`: algoritmos de assinatura aceitos, separados
  por vírgula (padrão `RS256,ES256`). Só assimétricos: `none` e
  `HS*` são recusados na configuração, para o segredo compartilhado
  nunca virar chave de assinatura.
- `MCP_OAUTH_RESOURCE_URL`: URL pública deste recurso para o documento
  de descoberta (RFC 9728). Padrão: a audiência, quando ela é uma URL.

Descoberta: com OAuth ligado, o servidor publica
`GET /.well-known/oauth-protected-resource` (e a variante com o caminho
do endpoint, `/.well-known/oauth-protected-resource/mcp`), apontando o
`authorization_servers` para o emissor configurado, e a resposta 401 do
endpoint MCP traz `WWW-Authenticate: Bearer resource_metadata="..."`
para o cliente achar esse documento — o fluxo que a especificação de
autorização do MCP descreve.

A validação de JWT usa PyJWT com criptografia, dependência **opcional**
(`pip install "siconfi-mcp[oauth]"`): quem usa stdio ou só tokens
estáticos não instala nada a mais. O JWKS fica em cache por
`CACHE_JWKS_SEGUNDOS`; `kid` desconhecido força uma recarga (rotação de
chave do provedor), com intervalo mínimo entre recargas para um token
forjado não virar amplificação de requisições ao provedor.

Identidade: o `sub` do token identifica quem chamou dentro do processo
(contagem do pedido de estrela por pessoa), guardado só como resumo
SHA-256 truncado — o `sub` em si, que pode ser e-mail, não fica em
memória nem em log.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable
from urllib.parse import urlparse

ENV_ISSUER = "MCP_OAUTH_ISSUER"
ENV_AUDIENCE = "MCP_OAUTH_AUDIENCE"
ENV_JWKS_URL = "MCP_OAUTH_JWKS_URL"
ENV_ESCOPOS = "MCP_OAUTH_ESCOPOS"
ENV_ALGORITMOS = "MCP_OAUTH_ALGORITMOS"
ENV_RESOURCE_URL = "MCP_OAUTH_RESOURCE_URL"

ALGORITMOS_PERMITIDOS = ("RS256", "RS384", "RS512", "PS256", "PS384", "PS512",
                         "ES256", "ES384", "ES512", "EdDSA")
ALGORITMOS_PADRAO = ("RS256", "ES256")
CACHE_JWKS_SEGUNDOS = 3600.0
INTERVALO_MINIMO_RECARGA_JWKS = 60.0
TIMEOUT_JWKS_SEGUNDOS = 5.0
MAX_JWKS_BYTES = 256 * 1024
TOLERANCIA_RELOGIO_SEGUNDOS = 60

_ESCOPO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$")


class OAuthInvalido(Exception):
    """Configuração de OAuth inválida (erro de quem opera, na subida)."""


class TokenRecusado(Exception):
    """Token OAuth recusado; `escopo_insuficiente` distingue 403 de 401."""

    def __init__(self, motivo: str, *, escopo_insuficiente: bool = False):
        super().__init__(motivo)
        self.escopo_insuficiente = escopo_insuficiente


def _url_segura(nome: str, valor: str) -> str:
    partes = urlparse(valor)
    if partes.scheme == "https" and partes.netloc:
        return valor
    if partes.scheme == "http" and partes.hostname in (
        "localhost",
        "127.0.0.1",
        "::1",
    ):
        return valor
    raise OAuthInvalido(
        f"{nome} precisa ser uma URL https (http só em localhost, para "
        f"desenvolvimento): {valor!r}."
    )


def _buscar_json(url: str) -> dict[str, Any]:
    """GET JSON com teto de tamanho e timeout; só para JWKS/descoberta."""
    pedido = urllib.request.Request(
        url, headers={"Accept": "application/json", "User-Agent": "siconfi-mcp"}
    )
    with urllib.request.urlopen(pedido, timeout=TIMEOUT_JWKS_SEGUNDOS) as resposta:
        bruto = resposta.read(MAX_JWKS_BYTES + 1)
    if len(bruto) > MAX_JWKS_BYTES:
        raise ValueError(f"resposta maior que {MAX_JWKS_BYTES} bytes: {url}")
    dados = json.loads(bruto.decode("utf-8"))
    if not isinstance(dados, dict):
        raise ValueError(f"resposta não é um objeto JSON: {url}")
    return dados


@dataclass
class OAuth:
    """Validador de access tokens JWT de um provedor externo."""

    issuer: str
    audience: str
    jwks_url: str | None = None
    escopos: tuple[str, ...] = ()
    algoritmos: tuple[str, ...] = ALGORITMOS_PADRAO
    resource_url: str | None = None
    # Injetável nos testes: recebe a URL e devolve o JSON já lido.
    buscar_json: Callable[[str], dict[str, Any]] = field(
        default=_buscar_json, repr=False
    )
    _jwks: dict[str, Any] | None = field(default=None, repr=False)
    _jwks_em: float = field(default=0.0, repr=False)
    _jwks_url_resolvida: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        self.issuer = _url_segura(ENV_ISSUER, self.issuer.strip())
        if not self.audience.strip():
            raise OAuthInvalido(
                f"{ENV_AUDIENCE} é obrigatória com OAuth ligado: é o "
                "identificador deste recurso (em geral a URL pública do "
                "endpoint MCP) e precisa constar no `aud` do token."
            )
        self.audience = self.audience.strip()
        if self.jwks_url:
            self.jwks_url = _url_segura(ENV_JWKS_URL, self.jwks_url.strip())
        for escopo in self.escopos:
            if not _ESCOPO.match(escopo):
                raise OAuthInvalido(f"Escopo inválido em {ENV_ESCOPOS}: {escopo!r}.")
        if not self.algoritmos:
            raise OAuthInvalido(f"{ENV_ALGORITMOS} não pode ficar vazio.")
        for algoritmo in self.algoritmos:
            if algoritmo not in ALGORITMOS_PERMITIDOS:
                raise OAuthInvalido(
                    f"Algoritmo não aceito em {ENV_ALGORITMOS}: {algoritmo!r}. "
                    "Só assimétricos do JWKS: "
                    + ", ".join(ALGORITMOS_PERMITIDOS)
                    + "."
                )
        if self.resource_url:
            self.resource_url = _url_segura(
                ENV_RESOURCE_URL, self.resource_url.strip()
            )
        elif urlparse(self.audience).scheme in ("https", "http"):
            self.resource_url = self.audience

    @classmethod
    def do_ambiente(cls) -> "OAuth | None":
        issuer = (os.environ.get(ENV_ISSUER) or "").strip()
        outras = [
            nome
            for nome in (ENV_AUDIENCE, ENV_JWKS_URL, ENV_ESCOPOS,
                         ENV_ALGORITMOS, ENV_RESOURCE_URL)
            if (os.environ.get(nome) or "").strip()
        ]
        if not issuer:
            if outras:
                raise OAuthInvalido(
                    f"{', '.join(outras)} definido sem {ENV_ISSUER}: o OAuth "
                    "só liga com o emissor do provedor configurado."
                )
            return None
        escopos = tuple(
            parte
            for parte in re.split(
                r"[\s,]+", (os.environ.get(ENV_ESCOPOS) or "").strip()
            )
            if parte
        )
        algoritmos_brutos = (os.environ.get(ENV_ALGORITMOS) or "").strip()
        algoritmos = (
            tuple(p.strip() for p in algoritmos_brutos.split(",") if p.strip())
            if algoritmos_brutos
            else ALGORITMOS_PADRAO
        )
        return cls(
            issuer=issuer,
            audience=(os.environ.get(ENV_AUDIENCE) or "").strip(),
            jwks_url=(os.environ.get(ENV_JWKS_URL) or "").strip() or None,
            escopos=escopos,
            algoritmos=algoritmos,
            resource_url=(os.environ.get(ENV_RESOURCE_URL) or "").strip() or None,
        )

    def conferir_dependencia(self) -> None:
        """Falha na subida, não na primeira chamada, se faltar o PyJWT."""
        try:
            import jwt  # noqa: F401
            from jwt.algorithms import get_default_algorithms  # noqa: F401
        except ImportError as exc:
            raise OAuthInvalido(
                "OAuth ligado, mas a dependência opcional de validação de "
                'JWT não está instalada. Instale com: pip install '
                '"siconfi-mcp[oauth]" (o modo stdio e os tokens estáticos '
                "não precisam dela)."
            ) from exc

    # ------------------------------------------------------------ JWKS

    def _url_jwks(self) -> str:
        if self.jwks_url:
            return self.jwks_url
        if self._jwks_url_resolvida:
            return self._jwks_url_resolvida
        descoberta = self.buscar_json(
            self.issuer.rstrip("/") + "/.well-known/openid-configuration"
        )
        if descoberta.get("issuer") not in (None, self.issuer):
            raise ValueError("descoberta OIDC com emissor diferente do configurado")
        jwks_uri = descoberta.get("jwks_uri")
        if not isinstance(jwks_uri, str) or not jwks_uri:
            raise ValueError("descoberta OIDC sem jwks_uri")
        self._jwks_url_resolvida = _url_segura(ENV_JWKS_URL, jwks_uri)
        return self._jwks_url_resolvida

    def _chaves(self, *, forcar: bool = False) -> dict[str, Any]:
        agora = time.monotonic()
        if self._jwks is not None and not forcar:
            if agora - self._jwks_em < CACHE_JWKS_SEGUNDOS:
                return self._jwks
        if (
            forcar
            and self._jwks is not None
            and agora - self._jwks_em < INTERVALO_MINIMO_RECARGA_JWKS
        ):
            return self._jwks
        jwks = self.buscar_json(self._url_jwks())
        if not isinstance(jwks.get("keys"), list) or not jwks["keys"]:
            raise ValueError("JWKS sem chaves")
        self._jwks = jwks
        self._jwks_em = agora
        return jwks

    def _chave_para(self, kid: str | None) -> Any:
        from jwt import PyJWK

        for tentativa in (False, True):
            jwks = self._chaves(forcar=tentativa)
            for chave in jwks["keys"]:
                if not isinstance(chave, dict):
                    continue
                if kid is not None and chave.get("kid") != kid:
                    continue
                if chave.get("use") not in (None, "sig"):
                    continue
                return PyJWK(chave).key
            if kid is None:
                break
        raise TokenRecusado("chave de assinatura não encontrada no JWKS")

    # -------------------------------------------------------- validação

    def validar(self, token: str) -> str | None:
        """Valida o JWT; devolve a identidade interna (resumo do `sub`).

        Levanta `TokenRecusado` para qualquer problema do token e
        `TokenRecusado(escopo_insuficiente=True)` quando o token é
        válido, mas sem os escopos exigidos. Falha de rede ao buscar o
        JWKS também recusa (fechado), sem detalhe para quem chamou.
        """
        import jwt
        from jwt.exceptions import InvalidTokenError

        try:
            cabecalho = jwt.get_unverified_header(token)
        except InvalidTokenError as exc:
            raise TokenRecusado("token malformado") from exc
        if cabecalho.get("alg") not in self.algoritmos:
            raise TokenRecusado("algoritmo de assinatura não aceito")
        if cabecalho.get("typ") not in (None, "JWT", "at+jwt"):
            raise TokenRecusado("tipo de token não aceito")
        try:
            chave = self._chave_para(cabecalho.get("kid"))
        except TokenRecusado:
            raise
        except Exception as exc:  # rede, JSON, chave ilegível: fecha
            raise TokenRecusado("não foi possível obter as chaves do provedor") from exc
        try:
            claims = jwt.decode(
                token,
                key=chave,
                algorithms=list(self.algoritmos),
                audience=self.audience,
                issuer=self.issuer,
                leeway=TOLERANCIA_RELOGIO_SEGUNDOS,
                options={"require": ["exp", "iss", "aud"]},
            )
        except InvalidTokenError as exc:
            raise TokenRecusado("token inválido ou expirado") from exc
        if self.escopos:
            concedidos = set(str(claims.get("scope") or "").split())
            concedidos |= {
                str(e) for e in claims.get("scp") or [] if isinstance(e, str)
            }
            if not set(self.escopos) <= concedidos:
                raise TokenRecusado(
                    "escopo insuficiente", escopo_insuficiente=True
                )
        sub = claims.get("sub")
        if not isinstance(sub, str) or not sub:
            return None
        resumo = hashlib.sha256(sub.encode()).hexdigest()[:16]
        return f"oauth-{resumo}"

    # -------------------------------------------------------- descoberta

    def metadados_recurso(self) -> dict[str, Any]:
        """Documento RFC 9728 (protected resource metadata)."""
        metadados: dict[str, Any] = {
            "authorization_servers": [self.issuer],
            "bearer_methods_supported": ["header"],
            "resource_name": "SICONFI — minha cidade fiscal (siconfi-mcp)",
        }
        if self.resource_url:
            metadados["resource"] = self.resource_url
        if self.escopos:
            metadados["scopes_supported"] = list(self.escopos)
        return metadados
