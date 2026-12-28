"""OAuth 2.1 no modo HTTP (issue #8): resource server com JWT via JWKS.

Sem internet e sem provedor de verdade: um par de chaves RSA gerado no
teste assina os tokens e o JWKS é servido por uma função injetada, no
lugar da busca de rede. O que se prova aqui é a validação (assinatura,
emissor, audiência, validade, escopo), a descoberta RFC 9728 e a
coexistência com os tokens estáticos — não um provedor real nem um
cliente MCP fazendo o fluxo de autorização completo.
"""

import asyncio
import base64
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

try:
    import httpx2 as httpx
except ImportError:  # pragma: no cover
    import httpx

from siconfi_mcp import server, servidor_http
from siconfi_mcp.oauth import OAuth, OAuthInvalido, TokenRecusado
from siconfi_mcp.servidor_http import ConfiguracaoInvalida, Protecao

ISSUER = "https://login.exemplo.com"
AUDIENCE = "https://mcp.exemplo.com.br/mcp"
TOKEN_ESTATICO = "t" * 32
INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "teste", "version": "1"},
    },
}
CAB = {"accept": "application/json, text/event-stream", "content-type": "application/json"}


def _b64u(numero: int) -> str:
    bruto = numero.to_bytes((numero.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(bruto).rstrip(b"=").decode()


def _provedor(kid="chave-1"):
    """Devolve (chave privada, JWKS) de um provedor de mentira."""
    privada = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    numeros = privada.public_key().public_numbers()
    jwks = {
        "keys": [
            {
                "kty": "RSA",
                "kid": kid,
                "use": "sig",
                "alg": "RS256",
                "n": _b64u(numeros.n),
                "e": _b64u(numeros.e),
            }
        ]
    }
    return privada, jwks


PRIVADA, JWKS = _provedor()
OUTRA_PRIVADA, _ = _provedor("outra")


def _token(privada=PRIVADA, kid="chave-1", **claims):
    agora = int(time.time())
    dados = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "ana@exemplo.com",
        "iat": agora,
        "exp": agora + 600,
        "scope": "siconfi:ler",
    }
    dados.update(claims)
    return jwt.encode(dados, privada, algorithm="RS256", headers={"kid": kid})


def _oauth(**kwargs):
    kwargs.setdefault("jwks_url", f"{ISSUER}/jwks.json")
    kwargs.setdefault("buscar_json", lambda url: JWKS)
    return OAuth(issuer=ISSUER, audience=AUDIENCE, **kwargs)


def _protecao(**kwargs):
    return Protecao(oauth=_oauth(**kwargs))


async def _requisitar(protecao, metodo, caminho, cabecalhos=None):
    app, _ = servidor_http.criar_app(server.mcp, host="127.0.0.1", protecao=protecao)
    starlette_app = app.app if isinstance(app, servidor_http.ExigirToken) else app
    async with starlette_app.router.lifespan_context(starlette_app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8000"
        ) as cliente:
            if metodo == "GET":
                return await cliente.get(caminho, headers=cabecalhos or {})
            return await cliente.post(
                caminho, json=INIT, headers={**CAB, **(cabecalhos or {})}
            )


def _post(protecao, cabecalhos=None, caminho="/mcp"):
    return asyncio.run(_requisitar(protecao, "POST", caminho, cabecalhos))


def _get(protecao, caminho):
    return asyncio.run(_requisitar(protecao, "GET", caminho))


def test_jwt_valido_entra_e_sem_token_recusa():
    protecao = _protecao()
    assert _post(protecao).status_code == 401
    resposta = _post(protecao, {"authorization": f"Bearer {_token()}"})
    assert resposta.status_code == 200


def test_desafio_401_aponta_a_descoberta():
    resposta = _post(_protecao(escopos=("siconfi:ler",)))
    assert resposta.status_code == 401
    desafio = resposta.headers["www-authenticate"]
    assert 'resource_metadata="https://mcp.exemplo.com.br/.well-known/oauth-protected-resource"' in desafio
    assert 'scope="siconfi:ler"' in desafio


def test_descoberta_rfc9728():
    protecao = _protecao(escopos=("siconfi:ler",))
    for caminho in (
        "/.well-known/oauth-protected-resource",
        "/.well-known/oauth-protected-resource/mcp",
    ):
        resposta = _get(protecao, caminho)
        assert resposta.status_code == 200
        dados = resposta.json()
        assert dados["resource"] == AUDIENCE
        assert dados["authorization_servers"] == [ISSUER]
        assert dados["scopes_supported"] == ["siconfi:ler"]
        assert dados["bearer_methods_supported"] == ["header"]


def test_sem_oauth_nao_ha_descoberta():
    resposta = _get(Protecao(token=TOKEN_ESTATICO), "/.well-known/oauth-protected-resource")
    assert resposta.status_code == 404


@pytest.mark.parametrize(
    "token",
    [
        _token(exp=int(time.time()) - 3600),  # expirado
        _token(aud="https://outro-servico.exemplo.com/mcp"),  # outra audiência
        _token(iss="https://outro-provedor.exemplo.com"),  # outro emissor
        _token(privada=OUTRA_PRIVADA),  # assinatura de outra chave
        _token(kid="chave-que-nao-existe"),  # kid fora do JWKS
        "nao.e.jwt",
        "token-qualquer",
    ],
)
def test_jwt_invalido_recusa(token):
    assert _post(_protecao(), {"authorization": f"Bearer {token}"}).status_code == 401


def test_escopo_exigido_e_403_quando_falta():
    protecao = _protecao(escopos=("siconfi:ler",))
    sem_escopo = _post(
        protecao, {"authorization": f"Bearer {_token(scope='outro:escopo')}"}
    )
    assert sem_escopo.status_code == 403
    assert 'error="insufficient_scope"' in sem_escopo.headers["www-authenticate"]
    com_escopo = _post(protecao, {"authorization": f"Bearer {_token()}"})
    assert com_escopo.status_code == 200


def test_token_estatico_continua_valendo_com_oauth():
    protecao = Protecao(token=TOKEN_ESTATICO, oauth=_oauth())
    assert _post(protecao, {"authorization": f"Bearer {TOKEN_ESTATICO}"}).status_code == 200
    assert _post(protecao, {"authorization": f"Bearer {_token()}"}).status_code == 200
    assert _post(protecao, {"authorization": "Bearer errado"}).status_code == 401


def test_oauth_sozinho_conta_como_protecao():
    protecao = _protecao()
    assert protecao.ativa and protecao.exige_token
    servidor_http.verificar_exposicao("0.0.0.0", protecao)  # não recusa


def test_identidade_e_resumo_do_sub_sem_expor_o_sub():
    oauth = _oauth()
    identidade = oauth.validar(_token())
    assert identidade.startswith("oauth-")
    assert "ana@exemplo.com" not in identidade
    # Mesmo sub, mesma identidade; sub diferente, identidade diferente.
    assert oauth.validar(_token()) == identidade
    assert oauth.validar(_token(sub="bruno@exemplo.com")) != identidade
    with pytest.raises(TokenRecusado):
        oauth.validar(_token(exp=int(time.time()) - 3600))


def test_jwks_descoberto_pelo_oidc_e_cacheado():
    chamadas = []

    def buscar(url):
        chamadas.append(url)
        if url.endswith("/.well-known/openid-configuration"):
            return {"issuer": ISSUER, "jwks_uri": f"{ISSUER}/jwks.json"}
        return JWKS

    oauth = OAuth(issuer=ISSUER, audience=AUDIENCE, buscar_json=buscar)
    oauth.validar(_token())
    oauth.validar(_token())
    assert chamadas == [
        f"{ISSUER}/.well-known/openid-configuration",
        f"{ISSUER}/jwks.json",
    ]


def test_provedor_fora_do_ar_recusa_fechado():
    def buscar(url):
        raise OSError("rede fora")

    oauth = OAuth(issuer=ISSUER, audience=AUDIENCE, buscar_json=buscar)
    with pytest.raises(TokenRecusado):
        oauth.validar(_token())


def test_configuracao_do_ambiente(monkeypatch):
    monkeypatch.setenv("MCP_OAUTH_ISSUER", ISSUER)
    monkeypatch.setenv("MCP_OAUTH_AUDIENCE", AUDIENCE)
    monkeypatch.setenv("MCP_OAUTH_ESCOPOS", "siconfi:ler outro:escopo")
    protecao = Protecao.do_ambiente()
    assert protecao.oauth.issuer == ISSUER
    assert protecao.oauth.escopos == ("siconfi:ler", "outro:escopo")
    assert protecao.oauth.resource_url == AUDIENCE


@pytest.mark.parametrize(
    "ambiente",
    [
        {"MCP_OAUTH_ISSUER": ISSUER},  # sem audiência
        {"MCP_OAUTH_AUDIENCE": AUDIENCE},  # sem emissor
        {"MCP_OAUTH_ISSUER": "http://login.exemplo.com", "MCP_OAUTH_AUDIENCE": AUDIENCE},
        {
            "MCP_OAUTH_ISSUER": ISSUER,
            "MCP_OAUTH_AUDIENCE": AUDIENCE,
            "MCP_OAUTH_ALGORITMOS": "none",
        },
        {
            "MCP_OAUTH_ISSUER": ISSUER,
            "MCP_OAUTH_AUDIENCE": AUDIENCE,
            "MCP_OAUTH_ALGORITMOS": "HS256",
        },
        {
            "MCP_OAUTH_ISSUER": ISSUER,
            "MCP_OAUTH_AUDIENCE": AUDIENCE,
            "MCP_OAUTH_JWKS_URL": "http://login.exemplo.com/jwks",
        },
    ],
)
def test_configuracao_invalida_recusa_na_subida(monkeypatch, ambiente):
    for nome in (
        "MCP_OAUTH_ISSUER",
        "MCP_OAUTH_AUDIENCE",
        "MCP_OAUTH_JWKS_URL",
        "MCP_OAUTH_ESCOPOS",
        "MCP_OAUTH_ALGORITMOS",
        "MCP_OAUTH_RESOURCE_URL",
    ):
        monkeypatch.delenv(nome, raising=False)
    for nome, valor in ambiente.items():
        monkeypatch.setenv(nome, valor)
    with pytest.raises(ConfiguracaoInvalida):
        Protecao.do_ambiente()


def test_issuer_http_localhost_e_aceito_para_desenvolvimento():
    oauth = OAuth(issuer="http://localhost:8080", audience="http://localhost:8000/mcp")
    assert oauth.issuer == "http://localhost:8080"
    with pytest.raises(OAuthInvalido):
        OAuth(issuer="http://login.exemplo.com", audience=AUDIENCE)
