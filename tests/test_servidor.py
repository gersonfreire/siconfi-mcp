"""Testes offline da estrutura inicial: servidor mínimo e convenções da casa."""

from __future__ import annotations

import json
from pathlib import Path

from siconfi_mcp import __version__, consultas
from siconfi_mcp.server import mcp

RAIZ = Path(__file__).resolve().parents[1]


def test_versao() -> None:
    assert __version__ == "0.17.0"


def test_cobertura_tem_fonte_e_limites() -> None:
    resposta = consultas.cobertura_e_metodologia()
    assert resposta["fonte"]["fonte_oficial"].startswith("Secretaria do Tesouro Nacional")
    assert resposta["fonte"]["limitacoes"]
    assert resposta["limitacoes"]
    assert "0.17.0" in resposta["estado_do_projeto"]
    # A décima terceira ferramenta saiu na 0.7.0; projeção (#9) e
    # credibilidade (#10) saíram na 0.9.0, o cartão (#11) na 0.10.0 e
    # a calculadora do IPTU (#12) na 0.11.0 e a pauta de audiência
    # pública (#13) na 0.12.0, o que mudou no bimestre (#14) na
    # 0.13.0 e o simulador cidadão do orçamento (#15) na 0.14.0:
    assert "cidades_do_mesmo_porte" in resposta["estado_do_projeto"]
    assert "vinte" in resposta["estado_do_projeto"]
    assert "para_onde_foi_meu_iptu" in resposta["estado_do_projeto"]
    assert "cartao_do_cidadao" in resposta["estado_do_projeto"]
    assert "projecao_fechamento_exercicio" in resposta["estado_do_projeto"]
    assert "credibilidade_do_orcamento" in resposta["estado_do_projeto"]
    assert "cidades_do_mesmo_porte" in resposta["ferramentas"]
    assert "projecao_fechamento_exercicio" in resposta["ferramentas"]
    assert "credibilidade_do_orcamento" in resposta["ferramentas"]
    assert "cartao_do_cidadao" in resposta["ferramentas"]
    assert "para_onde_foi_meu_iptu" in resposta["ferramentas"]
    # Pauta (#13) publicada na 0.12.0.
    assert "pauta_audiencia_publica" in resposta["estado_do_projeto"]
    assert "pauta_audiencia_publica" in resposta["ferramentas"]
    # O que mudou no bimestre (#14) publicado na 0.13.0.
    assert "o_que_mudou_no_bimestre" in resposta["estado_do_projeto"]
    assert "o_que_mudou_no_bimestre" in resposta["ferramentas"]
    # Simulador cidadão do orçamento (#15) publicado na 0.14.0:
    # vigésima ferramenta, vinte ferramentas publicadas.
    assert "simulador_orcamento_cidadao" in resposta["estado_do_projeto"]
    assert "vigésima" in resposta["estado_do_projeto"]
    assert "simulador_orcamento_cidadao" in resposta["ferramentas"]
    # De onde vem cada real (#19) publicado na 0.16.0:
    # vigésima primeira ferramenta.
    assert "de_onde_vem_cada_real" in resposta["estado_do_projeto"]
    assert "vigésima primeira" in resposta["estado_do_projeto"]
    assert "de_onde_vem_cada_real" in resposta["ferramentas"]
    # Quanto custa a Câmara (#16) e painel visual (#18) publicados
    # na 0.17.0: vigésima segunda ferramenta, vinte e duas no total.
    assert "custo_da_camara_cidade" in resposta["estado_do_projeto"]
    assert "vigésima segunda" in resposta["estado_do_projeto"]
    assert "vinte e duas" in resposta["estado_do_projeto"]
    assert "painel visual" in resposta["estado_do_projeto"]
    assert "custo_da_camara_cidade" in resposta["ferramentas"]
    # Para onde foi cada real (#20) na main, ainda não publicada:
    # vigésima terceira ferramenta, vinte e três no total.
    assert "para_onde_foi_cada_real" in resposta["estado_do_projeto"]
    assert "vigésima terceira" in resposta["estado_do_projeto"]
    assert "vinte e três" in resposta["estado_do_projeto"]
    assert "ainda não publicada" in resposta["estado_do_projeto"]
    assert "para_onde_foi_cada_real" in resposta["ferramentas"]
    assert len(resposta["ferramentas"]) == 23
    # Modo demonstração somente leitura (#17) na 0.15.0, sem
    # ferramenta nova e nada hospedado ainda:
    assert "demonstração" in resposta["estado_do_projeto"]
    assert "nada hospedado ainda" in resposta["estado_do_projeto"]
    assert "Codex" in resposta["estado_do_projeto"]
    assert "Cursor" in resposta["estado_do_projeto"]


def test_cobertura_cita_os_quatro_projetos() -> None:
    texto = json.dumps(consultas.cobertura_e_metodologia(), ensure_ascii=False)
    for projeto in (
        "mcp-portal-transparencia",
        "preco-na-bomba-mcp",
        "escola-da-minha-cidade-mcp",
    ):
        assert projeto in texto


def test_ferramentas_registradas() -> None:
    nomes = {ferramenta.name for ferramenta in mcp._tool_manager.list_tools()}
    assert nomes == {
        "buscar_ente",
        "panorama_fiscal",
        "receitas_do_ente",
        "despesas_por_funcao",
        "limites_lrf",
        "entregas_e_prazos",
        "historico_fiscal",
        "comparar_cidades",
        "dependencia_transferencias",
        "ranking_municipios_uf",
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


def test_descricoes_dentro_do_teto() -> None:
    descricoes = [f.description or "" for f in mcp._tool_manager.list_tools()]
    assert all(len(descricao) <= 400 for descricao in descricoes)
    assert sum(len(descricao) for descricao in descricoes) <= 10_000


def test_server_json_e_marcador() -> None:
    server = json.loads((RAIZ / "server.json").read_text(encoding="utf-8"))
    assert server["name"] == "io.github.gersonfreire/siconfi-mcp"
    assert server["version"] == __version__
    assert server["packages"][0]["version"] == __version__
    assert len(server["description"]) <= 100
    for readme in ("README.md", "README.en.md"):
        texto = (RAIZ / readme).read_text(encoding="utf-8")
        assert "<!-- mcp-name: io.github.gersonfreire/siconfi-mcp -->" in texto


def test_readmes_citam_os_quatro_e_pedem_estrela() -> None:
    for readme in ("README.md", "README.en.md"):
        texto = (RAIZ / readme).read_text(encoding="utf-8")
        for projeto in (
            "mcp-portal-transparencia",
            "preco-na-bomba-mcp",
            "escola-da-minha-cidade-mcp",
            "siconfi-mcp",
        ):
            assert projeto in texto
        assert "estrela" in texto or "star" in texto


def test_spike_dentro_do_repositorio() -> None:
    spike = RAIZ / "docs" / "validacao-fonte-siconfi.md"
    assert spike.exists()
    assert "Fonte aprovada" in spike.read_text(encoding="utf-8")
