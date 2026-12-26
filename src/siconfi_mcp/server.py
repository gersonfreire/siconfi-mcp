"""Servidor MCP das finanças de estados e municípios (SICONFI).

Estado atual: estrutura inicial com a ferramenta de cobertura e metodologia.
As ferramentas fiscais do MVP entram no item 2 do roadmap, sobre o mapa
anexo × pergunta provado no spike de validação da fonte. A lógica vive em
`consultas.py`; aqui ficam só as descrições e o transporte stdio.
"""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from . import __version__, consultas

INSTRUCOES = """\
Consulta as finanças de estados e municípios brasileiros na API pública de
dados abertos do SICONFI (Secretaria do Tesouro Nacional): quanto a prefeitura
arrecadou e gastou, saúde e educação por habitante, limites da Lei de
Responsabilidade Fiscal e entregas dos relatórios fiscais.

Como usar:
- Estado atual: em desenvolvimento, ainda não lançado. O spike de validação
  da fonte foi concluído e a ferramenta disponível é
  cobertura_e_metodologia, que declara cobertura, frescor e limites. As
  ferramentas fiscais do MVP ainda não foram anunciadas; não prometa número
  fiscal a partir deste servidor por enquanto.
- O dado é autodeclarado pelo ente ao SICONFI, não auditoria. Empenhado,
  liquidado e pago são etapas distintas; empenhado nunca é chamado de pago.
- Frescor: RREO bimestral, RGF quadrimestral (semestral no simplificado de
  município pequeno), DCA anual. Toda resposta declara exercício e período;
  dado bimestral nunca é apresentado como tempo real.
- Ente que não entregou o período aparece como não entregue, nunca como zero.
- Não há chave nem cadastro: a fonte é dado aberto e o servidor não pede
  credencial nenhuma.
- Projetos irmãos, citáveis pelo código IBGE do município:
  mcp-portal-transparencia (governo federal), preco-na-bomba-mcp (preços de
  combustíveis e GLP) e escola-da-minha-cidade-mcp (escolas e IDEB). Nenhum
  servidor chama o outro: quem cruza é o assistente, com os conectores
  instalados.
"""

LEITURA = ToolAnnotations(
    read_only_hint=True, open_world_hint=False, idempotent_hint=True, destructive_hint=False
)

mcp = MCPServer(
    "siconfi",
    title="SICONFI — minha cidade fiscal",
    instructions=INSTRUCOES,
    version=__version__,
    website_url="https://github.com/gersonfreire/siconfi-mcp",
)


@mcp.tool(
    annotations=LEITURA,
    description=(
        "O que a fonte cobre e como este servidor trabalha: entes e relatórios "
        "do SICONFI (RREO, RGF, DCA, extrato de entregas), frescor, método do "
        "per capita e dos limites da LRF, e limites honestos (dado "
        "autodeclarado, atrasos, retificações). Traz o bloco fonte e o estado "
        "do projeto: em desenvolvimento, ferramentas fiscais não anunciadas."
    ),
)
def cobertura_e_metodologia() -> dict[str, Any]:
    return consultas.cobertura_e_metodologia()


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
