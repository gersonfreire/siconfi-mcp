"""Regras de negócio e tradução cidadã das consultas ao SICONFI.

Estado atual: só a cobertura e metodologia, nascida do spike de validação da
fonte (docs/validacao-fonte-siconfi.md). As ferramentas fiscais do MVP entram
no item 2 do roadmap, sobre o mapa anexo × pergunta provado no spike. Nada
aqui inventa número: sem consulta à fonte, nenhuma resposta fiscal sai.
"""

from __future__ import annotations

from typing import Any

from .fonte import montar_fonte


def cobertura_e_metodologia() -> dict[str, Any]:
    """O que a fonte cobre, o frescor de cada relatório e os limites honestos."""
    return {
        "estado_do_projeto": (
            "Em desenvolvimento, ainda não lançado. Spike de validação da "
            "fonte concluído em 25/12/2026; as ferramentas fiscais do MVP "
            "são o item 2 do roadmap e ainda não foram anunciadas."
        ),
        "fonte": montar_fonte(
            metodo=(
                "Consulta ao vivo à API pública de dados abertos do SICONFI, "
                "sem chave nem cadastro, com cache longo e filtro por anexo."
            )
        ),
        "cobertura": {
            "entes": "5.570 municípios, 26 estados, Distrito Federal e União (5.598 registros no endpoint de entes, medido no spike).",
            "relatorios": [
                {
                    "nome": "RREO",
                    "descricao": "Relatório Resumido da Execução Orçamentária",
                    "periodicidade": "bimestral",
                    "responde": "receita arrecadada, despesa por etapa e por função, RCL, restos a pagar, mínimos de educação e saúde (Anexo 14)",
                },
                {
                    "nome": "RGF",
                    "descricao": "Relatório de Gestão Fiscal",
                    "periodicidade": "quadrimestral; semestral no demonstrativo simplificado de município pequeno",
                    "responde": "despesa com pessoal, dívida consolidada e limites da LRF, já calculados no Anexo 06",
                },
                {
                    "nome": "DCA",
                    "descricao": "Declaração de Contas Anuais",
                    "periodicidade": "anual",
                    "responde": "balanço patrimonial e receitas/despesas detalhadas do exercício encerrado",
                },
                {
                    "nome": "Extrato de entregas",
                    "descricao": "O que cada ente entregou, quando e se retificou",
                    "periodicidade": "por período de cada relatório",
                    "responde": "entrega, atraso, retificação e ausência — vazio nunca se interpreta sem ele",
                },
            ],
            "fora_do_mvp": "MSC (Matriz de Saldos Contábeis), detalhe contábil mensal de valor cidadão baixo.",
        },
        "identificadores": {
            "chave_principal": "código IBGE do município (7 dígitos) ou da UF (2 dígitos)",
            "tambem": ["CNPJ do ente", "UF", "esfera (M/E/D/U)"],
            "cruzamento": (
                "O código IBGE é a chave comum com os projetos irmãos "
                "mcp-portal-transparencia, preco-na-bomba-mcp e "
                "escola-da-minha-cidade-mcp. Nenhum servidor chama o outro."
            ),
        },
        "metodo": [
            "Per capita usa a população do próprio relatório e exercício, declarada na resposta; sem população confiável, o per capita é recusado com motivo, nunca estimado.",
            "Percentual de limite só com numerador e denominador do mesmo período; período incompatível recusa o percentual e mantém os valores absolutos.",
            "Conferências entre anexos (receita, despesa liquidada, RCL) rodam quando a resposta usa os dois lados; divergência vira alerta com os dois valores.",
            "Tipo de demonstrativo e periodicidade derivam de esfera/população e são confirmados no extrato de entregas; município pequeno entrega simplificado.",
            "Valores em série histórica são nominais e declarados como nominais, salvo correção com índice e ano-base declarados.",
        ],
        "limitacoes": [
            "Dado autodeclarado pelo ente; não é auditoria e divergência não é prova de irregularidade.",
            "Atrasos, ausências e retificações existem: não entregue nunca vira zero, e a data da entrega usada é declarada.",
            "Comparação entre cidades de portes muito diferentes é frágil; porte, ano da população e período são declarados, e ranking sem denominador não sai.",
            "Empenhado, liquidado e pago são etapas distintas; superávit de execução não é lucro; restos a pagar não é dívida escondida.",
            "Anexos 08 e 12 não existem na API: mínimos de educação (MDE/FUNDEB) e saúde (ASPS) só pelo Anexo 14 do RREO.",
            "População muda de patamar entre exercícios (efeito censo); série per capita longa avisa da quebra.",
        ],
        "alertas": [],
    }
