"""Modo demonstração hospedado (issue #17): somente leitura, sem chave,
com limite de taxa, tetos e desligamento. Sem internet: app ASGI em
processo e relógio falso para as janelas de minuto/dia/mês.
"""

import asyncio
import json
from datetime import datetime, timezone

import pytest

try:
    import httpx2 as httpx
except ImportError:  # pragma: no cover
    import httpx

from siconfi_mcp import cliente, server, servidor_http
from siconfi_mcp.servidor_http import ConfiguracaoInvalida, Demonstracao, Protecao

CAB = {"accept": "application/json, text/event-stream", "content-type": "application/json"}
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
# Meio-dia UTC de um dia comum: janelas de minuto/dia/mês previsíveis.
AGORA = datetime(2026, 12, 31, 12, 0, 30, tzinfo=timezone.utc).timestamp()


def _chamada(ferramenta, argumentos=None):
    return {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": ferramenta, "arguments": argumentos or {}},
    }


@pytest.fixture(autouse=True)
def _limpar_orcamento():
    yield
    cliente.limpar_orcamento_fonte()


async def _requisitar(config, metodo, caminho, corpo=None, relogio=None, app_pronto=None):
    if app_pronto is None:
        app, _ = servidor_http.criar_app(
            server.mcp,
            host="127.0.0.1",
            demonstracao=config,
            relogio_demonstracao=relogio or (lambda: AGORA),
        )
    else:
        app = app_pronto
    interno = app.app if isinstance(app, servidor_http.ModoDemonstracao) else app
    async with interno.router.lifespan_context(interno):
        transporte = httpx.ASGITransport(app=app, client=("203.0.113.7", 1234))
        async with httpx.AsyncClient(
            transport=transporte, base_url="http://127.0.0.1:8000"
        ) as cliente_http:
            if metodo == "GET":
                return app, await cliente_http.get(caminho)
            return app, await cliente_http.post(
                caminho, json=corpo if corpo is not None else INIT, headers=CAB
            )


def _post(config, corpo=None, relogio=None, app_pronto=None):
    return asyncio.run(
        _requisitar(config, "POST", "/mcp", corpo, relogio, app_pronto)
    )


async def _varias(config, itens, relogio_mutavel):
    """Vários POST no mesmo app/lifespan; item pode trocar o relógio."""
    app, _ = servidor_http.criar_app(
        server.mcp,
        host="127.0.0.1",
        demonstracao=config,
        relogio_demonstracao=lambda: relogio_mutavel["agora"],
    )
    interno = app.app
    respostas = []
    async with interno.router.lifespan_context(interno):
        transporte = httpx.ASGITransport(app=app, client=("203.0.113.7", 1234))
        async with httpx.AsyncClient(
            transport=transporte, base_url="http://127.0.0.1:8000"
        ) as cliente_http:
            for corpo, novo_agora in itens:
                if novo_agora is not None:
                    relogio_mutavel["agora"] = novo_agora
                respostas.append(
                    await cliente_http.post(
                        "/mcp", json=corpo if corpo is not None else INIT, headers=CAB
                    )
                )
    return respostas


def test_demonstracao_sem_chave_responde_initialize_e_ferramenta_de_leitura():
    _, resposta = _post(Demonstracao())
    assert resposta.status_code == 200
    _, resposta = _post(Demonstracao(), _chamada("cobertura_e_metodologia"))
    assert resposta.status_code == 200
    assert "cobertura" in resposta.text or "ferramentas" in resposta.text


def test_pagina_de_limites_e_health():
    config = Demonstracao(teto_mensal_reais=50)
    for caminho in ("/", "/demonstracao"):
        _, resposta = asyncio.run(_requisitar(config, "GET", caminho))
        assert resposta.status_code == 200
        assert "somente leitura" in resposta.text
        assert "20 requisições por minuto por origem" in resposta.text
        assert "R$ 50,00" in resposta.text
        assert "uvx siconfi-mcp" in resposta.text
        assert "ranking_municipios_uf" in resposta.text
    _, resposta = asyncio.run(_requisitar(config, "GET", "/health"))
    assert resposta.status_code == 200
    assert set(resposta.json()) == {"status", "versao"}


def test_recusa_metodo_e_ferramenta_fora_da_lista_de_leitura():
    config = Demonstracao()
    _, resposta = _post(
        config, {"jsonrpc": "2.0", "id": 9, "method": "tools/delete", "params": {}}
    )
    assert resposta.status_code == 403
    assert "somente leitura" in resposta.text
    _, resposta = _post(config, _chamada("apagar_tudo"))
    assert resposta.status_code == 403
    assert "lista de leitura" in resposta.text


def test_ranking_fora_da_demonstracao_com_caminho_local():
    _, resposta = _post(
        Demonstracao(), _chamada("ranking_municipios_uf", {"uf": "ES"})
    )
    assert resposta.status_code == 403
    assert "uvx siconfi-mcp" in resposta.text


def test_argumentos_caros_com_teto_na_demonstracao():
    config = Demonstracao()
    _, resposta = _post(
        config,
        _chamada("cidades_do_mesmo_porte", {"nome": "Vitória", "limite_pares": 20}),
    )
    assert resposta.status_code == 403
    assert "limite_pares vai até 5" in resposta.text
    _, resposta = _post(
        config, _chamada("historico_fiscal", {"nome": "Vitória", "anos": 8})
    )
    assert resposta.status_code == 403
    _, resposta = _post(
        config,
        _chamada("comparar_cidades", {"cidades": ["a", "b", "c", "d", "e", "f"]}),
    )
    assert resposta.status_code == 403


def test_limite_por_origem_e_global_por_minuto():
    config = Demonstracao(limite_origem_minuto=2, limite_global_minuto=3)
    respostas = asyncio.run(
        _varias(config, [(None, None)] * 3, {"agora": AGORA})
    )
    assert [r.status_code for r in respostas] == [200, 200, 429]
    assert respostas[2].headers["retry-after"]
    assert "por minuto desta origem" in respostas[2].text


def test_teto_diario_e_mensal_de_requisicoes():
    relogio = {"agora": AGORA}
    config = Demonstracao(
        limite_origem_minuto=100,
        limite_global_minuto=100,
        teto_requisicoes_dia=2,
        teto_requisicoes_mes=3,
    )
    # 31/12: duas passam, a terceira bate no teto diário. Dia seguinte
    # (01/01): diário e mensal zeram na virada do mês, então usa um
    # relógio dentro do mês para o mensal: ver abaixo com AGORA-1dia.
    relogio["agora"] = AGORA - 24 * 60 * 60  # 30/12
    respostas = asyncio.run(
        _varias(
            config,
            [
                (None, None),
                (None, None),
                (None, None),
                # Dia seguinte, mesmo mês: diário zera, mensal conta.
                (None, AGORA),
                (None, None),
            ],
            relogio,
        )
    )
    assert [r.status_code for r in respostas] == [200, 200, 429, 200, 429]
    assert "teto diário" in respostas[2].text
    assert "teto mensal" in respostas[4].text


def test_desligada_responde_503_e_pagina_avisa():
    config = Demonstracao(desligada=True)
    _, resposta = _post(config)
    assert resposta.status_code == 503
    assert "desligada" in resposta.text
    _, resposta = asyncio.run(_requisitar(config, "GET", "/demonstracao"))
    assert "está desligada" in resposta.text
    _, resposta = asyncio.run(_requisitar(config, "GET", "/health"))
    assert resposta.status_code == 200


def test_so_post_e_corpo_com_teto():
    config = Demonstracao()
    _, resposta = asyncio.run(_requisitar(config, "GET", "/mcp"))
    assert resposta.status_code == 405

    async def corpo_grande():
        app, _ = servidor_http.criar_app(
            server.mcp, host="127.0.0.1", demonstracao=config,
            relogio_demonstracao=lambda: AGORA,
        )
        interno = app.app
        async with interno.router.lifespan_context(interno):
            transporte = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(
                transport=transporte, base_url="http://127.0.0.1:8000"
            ) as cliente_http:
                return await cliente_http.post(
                    "/mcp",
                    content=b"x" * (servidor_http.MAX_CORPO_DEMONSTRACAO + 1),
                    headers=CAB,
                )

    assert asyncio.run(corpo_grande()).status_code == 413


def test_publico_exige_hosts_e_teto_mensal_declarado():
    config = Demonstracao()
    servidor_http.verificar_exposicao("127.0.0.1", Protecao(), config)
    with pytest.raises(ConfiguracaoInvalida, match="MCP_ALLOWED_HOSTS"):
        servidor_http.verificar_exposicao(
            "0.0.0.0", Protecao(), config, hosts_permitidos=[]
        )
    with pytest.raises(ConfiguracaoInvalida, match="TETO_MENSAL"):
        servidor_http.verificar_exposicao(
            "0.0.0.0", Protecao(), config, hosts_permitidos=["demo.exemplo.com.br"]
        )
    servidor_http.verificar_exposicao(
        "0.0.0.0",
        Protecao(),
        Demonstracao(teto_mensal_reais=50),
        hosts_permitidos=["demo.exemplo.com.br"],
    )


def test_demonstracao_nao_combina_com_protecao():
    with pytest.raises(ConfiguracaoInvalida):
        servidor_http.verificar_exposicao(
            "127.0.0.1", Protecao(token="t" * 32), Demonstracao()
        )
    with pytest.raises(ConfiguracaoInvalida):
        servidor_http.criar_app(
            server.mcp,
            host="127.0.0.1",
            protecao=Protecao(segredo="s" * 24),
            demonstracao=Demonstracao(),
        )


def test_configuracao_do_ambiente(monkeypatch):
    for nome in list(__import__("os").environ):
        if nome.startswith("MCP_DEMONSTRACAO") or nome == "MCP_MODO_DEMONSTRACAO":
            monkeypatch.delenv(nome, raising=False)
    assert Demonstracao.do_ambiente() is None
    monkeypatch.setenv("MCP_MODO_DEMONSTRACAO", "1")
    monkeypatch.setenv("MCP_DEMONSTRACAO_TETO_MENSAL_REAIS", "49,90")
    monkeypatch.setenv("MCP_DEMONSTRACAO_LIMITE_ORIGEM_MINUTO", "10")
    config = Demonstracao.do_ambiente()
    assert config is not None
    assert config.teto_mensal_reais == 49.90
    assert config.limite_origem_minuto == 10
    # Teto zero ou ilimitado é recusado: demonstração sem teto não existe.
    monkeypatch.setenv("MCP_DEMONSTRACAO_TETO_REQUISICOES_DIA", "0")
    with pytest.raises(ConfiguracaoInvalida):
        Demonstracao.do_ambiente()
    monkeypatch.setenv("MCP_DEMONSTRACAO_TETO_REQUISICOES_DIA", "999999999")
    with pytest.raises(ConfiguracaoInvalida):
        Demonstracao.do_ambiente()


def test_proxies_confiaveis(monkeypatch):
    monkeypatch.delenv("MCP_PROXIES_CONFIAVEIS", raising=False)
    assert servidor_http.proxies_confiaveis_do_ambiente() == []
    monkeypatch.setenv("MCP_PROXIES_CONFIAVEIS", "10.0.0.0/8, 192.168.1.1")
    assert servidor_http.proxies_confiaveis_do_ambiente() == [
        "10.0.0.0/8",
        "192.168.1.1",
    ]
    for invalido in ("*", "0.0.0.0/0", "banana"):
        monkeypatch.setenv("MCP_PROXIES_CONFIAVEIS", invalido)
        with pytest.raises(ConfiguracaoInvalida):
            servidor_http.proxies_confiaveis_do_ambiente()


def test_orcamento_da_fonte_conta_pagina_e_cache_nao_conta():
    chamadas = {"n": 0}

    def transporte(url, params):
        chamadas["n"] += 1
        return {"items": [{"id": 1}], "hasMore": False}

    cliente.definir_orcamento_fonte(2, 3, relogio=lambda: AGORA)
    fonte = cliente.ClienteSiconfi(transporte=transporte, cache_segundos=3600)
    assert fonte.consultar("/entes")
    assert fonte.consultar("/entes")  # cache: não chama a fonte
    assert chamadas["n"] == 1
    assert fonte.consultar("/rreo", id_ente=1)
    with pytest.raises(cliente.OrcamentoFonteExcedido, match="Teto diário"):
        fonte.consultar("/rgf", id_ente=1)
    estado = cliente.estado_orcamento_fonte()
    assert estado["usadas_dia"] == 2 and estado["usadas_mes"] == 2


def test_criar_app_liga_e_desliga_orcamento_da_fonte():
    servidor_http.criar_app(
        server.mcp, host="127.0.0.1", demonstracao=Demonstracao(teto_fonte_dia=7, teto_fonte_mes=70)
    )
    estado = cliente.estado_orcamento_fonte()
    assert estado["limite_diario"] == 7 and estado["limite_mensal"] == 70
    servidor_http.criar_app(server.mcp, host="127.0.0.1")
    assert cliente.estado_orcamento_fonte() is None


def test_lista_de_leitura_cobre_todas_menos_ranking():
    registradas = {f.name for f in server.mcp._tool_manager.list_tools()}
    assert servidor_http.FERRAMENTAS_DEMONSTRACAO | {"ranking_municipios_uf"} == registradas


def test_flag_demonstracao_exige_http():
    with pytest.raises(SystemExit):
        server.main(["--demonstracao"])
    # Pública sem teto/hosts declarados: recusa antes de subir.
    with pytest.raises(SystemExit):
        server.main(
            ["--transporte", "http", "--demonstracao", "--host", "0.0.0.0", "--porta", "8765"]
        )
