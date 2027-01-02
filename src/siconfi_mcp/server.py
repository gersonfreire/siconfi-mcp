"""Servidor MCP das finanças de estados e municípios (SICONFI).

Oito ferramentas do MVP sobre o mapa anexo × pergunta provado no spike de
validação da fonte, mais `comparar_cidades`,
`dependencia_transferencias`, `ranking_municipios_uf`,
`dinheiro_federal_na_cidade`, `cidades_do_mesmo_porte`,
`projecao_fechamento_exercicio`, `credibilidade_do_orcamento`,
`cartao_do_cidadao`, `para_onde_foi_meu_iptu`,
`pauta_audiencia_publica`, `o_que_mudou_no_bimestre`,
`simulador_orcamento_cidadao`, `de_onde_vem_cada_real`,
`custo_da_camara_cidade` e `para_onde_foi_cada_real`, com painel visual (MCP App) do cartão, do
bimestre e da Câmara. A lógica vive em
`consultas.py`; aqui ficam só as descrições, o envelope de
exportação/pedido de estrela e os transportes: stdio (padrão, clientes
locais) e HTTP protegido opcional (`servidor_http.py`, com token por
usuário, token compartilhado e/ou caminho secreto).
"""

from __future__ import annotations

import argparse
import functools
import inspect
import sys
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from . import __version__, consultas, exportacao, painel, servidor_http
from .cliente import ErroFonte
from .config import Config
from .fonte import montar_fonte

INSTRUCOES = """\
Consulta as finanças de estados e municípios brasileiros na API pública de
dados abertos do SICONFI (Secretaria do Tesouro Nacional): quanto a prefeitura
arrecadou e gastou, saúde e educação por habitante, limites da Lei de
Responsabilidade Fiscal e entregas dos relatórios fiscais.

Como usar:
- Resolva o ente primeiro com buscar_ente (nome ambíguo devolve candidatos;
  nunca escolha sozinho) e use o código IBGE nas demais ferramentas:
  panorama_fiscal, receitas_do_ente, despesas_por_funcao, limites_lrf,
  entregas_e_prazos e historico_fiscal. Sem ano/período, vale o último
  período entregue segundo o extrato de entregas.
- Para comparar cidades, use comparar_cidades com duas a cinco cidades
  (código IBGE ou "Nome/UF"): mesmo exercício e bimestre para todas, lado
  a lado na ordem informada e sem ranking. Diferença percentual só sai
  quando os recortes são comparáveis; recorte diferente, ausência ou
  esfera distinta recusa o percentual e declara o motivo — apresente a
  recusa como veio, sem calcular o percentual por fora.
- Para saber quanto da receita vem de transferências (FPM, ICMS,
  FUNDEB) e quanto é receita própria, use dependencia_transferencias:
  percentual só sai com recorte comparável (mesmo anexo, período e
  base); percentual recusado vem com motivo — apresente a recusa como
  veio, sem calcular por fora nem misturar o acumulado do Anexo 01 com
  o detalhe de 12 meses do Anexo 03. Dependência é fato estrutural,
  não acusação.
- Para a posição dos municípios de uma UF num indicador (receita,
  despesa liquidada, saúde ou educação por habitante, ou dependência
  de transferências), use ranking_municipios_uf: mesmo exercício e
  bimestre para todos, denominador declarado (incluídos de quantos
  municípios da UF) e excluídos com motivo. Apresente sempre a
  cobertura junto da posição; excluído não é último lugar, e per
  capita alto de município pequeno não é qualidade. Informe
  codigo_ibge para destacar a cidade da pessoa mesmo fora do limite
  de posições devolvidas.
- Para saber se a cidade gasta muito ou pouco perto de cidades
  parecidas, use cidades_do_mesmo_porte: pares automáticos de
  população próxima (mesma UF por padrão; região ou Brasil se pedido,
  faixa e teto declarados), mesmo exercício e bimestre, e a posição
  da cidade contra mediana e quartis dos pares em receita, despesa e
  saúde/educação por habitante, dependência de transferências e
  limites da LRF quando comparáveis. Apresente sempre o denominador
  (candidatos na faixa, tentados, incluídos e excluídos com motivo) e
  a ressalva de que população é o único critério de pareamento;
  posição é por valor, nunca ranking de mérito, e posição recusada
  vem com motivo — não calcule mediana nem posição por fora.
- Para o dinheiro federal que o ente declara ter recebido, use
  dinheiro_federal_na_cidade. O confronto com um valor do Portal da
  Transparência é opcional e o valor vem de quem consulta (este
  servidor não chama o irmão): informe valor, natureza, período,
  etapa, destino e fonte do recorte. Diferença só sai com recortes
  comparáveis; convênio, emenda, gasto no território, etapa
  empenhado/liquidado ou período diferente recusa com motivos e
  nenhum campo de diferença — apresente os absolutos de cada lado
  com o seu recorte, sem calcular a diferença por fora.
- Para saber se a cidade tende a fechar o ano dentro dos limites, use
  projecao_fechamento_exercicio: projeção estatística não oficial em
  três cenários (conservador, central, otimista) a partir do bimestre
  entregue, com premissas e fórmula declaradas. Apresente os três lado
  a lado, nenhum como certeza, e o alerta preventivo como trajetória,
  não descumprimento. Cenário ou distância a limite recusados vêm com
  motivo — apresente a recusa como veio, sem projetar por fora.
- Para saber se a LOA acerta a realidade, use
  credibilidade_do_orcamento: erro com sinal da previsão/dotação
  inicial e, em base separada, da atualizada, por ano e função, com
  créditos adicionais líquidos, funções cronicamente sub/superestimadas
  e pares do mesmo porte sem ranking. Nunca misture as bases nem
  apresente erro de previsão como má gestão por si.
- Para o retrato único compartilhável em linguagem simples, use
  cartao_do_cidadao: arrecadação, saúde e educação por habitante,
  mínimos do Anexo 14 e mediana de cidades do mesmo porte no mesmo
  exercício e bimestre, com resumo em português comum e cartão curto
  pronto para compartilhar (cartao_compartilhavel). Apresente o cartão
  como veio, com fonte, período e denominadores; mediana não é ranking
  de gestão, mínimo em bimestre intermediário não é fechamento do ano
  e número indisponível vem com motivo — nunca vire zero nem calcule
  por fora.
- Para "para onde foi meu IPTU", use para_onde_foi_meu_iptu com o valor
  do carnê se a pessoa informar; sem valor, a calculadora usa a média
  por habitante declarada (não é média por imóvel). É estimativa
  proporcional declarada, nunca rastreio: apresente as duas leituras
  (por área e por tipo) separadas, sem somá-las — pessoal já está
  dentro de saúde e educação —, com exercício, bimestre e fonte.
  Categoria indisponível vem com motivo, nunca zero.
- Para preparar audiência pública, sessão da Câmara ou reunião de
  conselho, use pauta_audiencia_publica: até cinco perguntas para ler
  em público, cada uma com evidência, comparação justa quando
  comparável, fonte, período, limite do dado e documento a pedir,
  mais pauta_markdown, cartao_compartilhavel e evidencias_csv.
  Apresente as perguntas como pontos a esclarecer, sem acusação e sem
  concluir irregularidade; comparação recusada vem sem diferença
  percentual — não calcule por fora. Pauta vazia é declarada (nenhum
  sinal relevante nos limiares), não prova de que está tudo certo.
- Para acompanhar o que mudou de um bimestre para o outro, use
  o_que_mudou_no_bimestre: linha do tempo fiscal citável do bimestre
  entregue contra o anterior e o mesmo bimestre do ano anterior
  (receita e despesa acumuladas, despesa por função, saúde e
  educação por habitante, mínimos só do Anexo 14 e limites da LRF),
  com eventos de entrega, atraso e retificação do extrato,
  linha_do_tempo_markdown, cartao_compartilhavel e roteiro bimestral
  de controle social ligado à pauta de audiência. Valores são
  acumulados de janeiro até o bimestre; percentual omitido ou
  comparação recusada vem com motivo e sem campo de diferença — não
  calcule por fora. Ausência nunca é zero nem "sem mudança", mínimo
  em bimestre intermediário não é fechamento do ano e variação é fato
  a perguntar, sem acusação. Com pares (padrão), a mediana de cidades
  do mesmo porte custa a coleta declarada em custo_de_chamadas;
  incluir_pares=false pula essa coleta.
- Para "e se a cidade priorizasse outra área", use
  simulador_orcamento_cidadao com movimentos como ["Saúde:+2",
  "Urbanismo:-2"] (pontos percentuais da participação na despesa
  liquidada do bimestre entregue, somando zero). Apresente como
  simulação hipotética sobre dado autodeclarado, com base, período,
  população, envelope em reais/por habitante, premissa do efeito nos
  mínimos do Anexo 14 e efeito indeterminado nos limites da LRF.
  Simulação recusada (mínimo legal no fechamento ou base não
  comparável) vem com motivo — apresente a recusa como veio, sem
  maquiagem nem cálculo por fora; não é proposta oficial nem
  recomendação de gestão ou voto. O cartao_compartilhavel e o
  roteiro_audiencia_publica acompanham a resposta.
- Para "de onde vem cada real da minha cidade", use
  de_onde_vem_cada_real: de cada R$ 100 de receita exceto
  intra-orçamentárias do bimestre entregue, quanto é receita
  própria e quanto é transferência, com valor por habitante,
  detalhe de 12 meses (IPTU, ISS, FPM, ICMS, FUNDEB) em base
  separada, evolução no mesmo bimestre de anos anteriores e
  mediana de cidades do mesmo porte sem ranking. Apresente as
  fatias e o resíduo declarado como vieram — fatia recusada por
  grupo sem registro nunca vira zero nem é calculada por fora —,
  com o cartao_compartilhavel (até 700 caracteres) para divulgar
  e o roteiro_audiencia_publica para levar as perguntas à
  audiência. Dependência de transferências é fato estrutural,
  não acusação.
- Para "quanto custa a Câmara da minha cidade", use
  custo_da_camara_cidade: função Legislativa liquidada por
  habitante (população do próprio relatório) e como fatia da
  despesa liquidada exceto intra-orçamentárias do mesmo Anexo 02,
  com subfunções sem dupla contagem, evolução nos bimestres do
  exercício e no mesmo bimestre de anos anteriores (valores
  nominais) e mediana de cidades do mesmo porte sem ranking.
  Apresente com fonte, período e denominadores, o
  cartao_compartilhavel (até 700 caracteres) para divulgar e o
  roteiro_audiencia_publica para as perguntas. Função Legislativa
  não é salário individual de vereador nem o repasse do período, e
  não é comparada com teto constitucional nesta ferramenta;
  ausência nunca vira zero e mediana não é ranking de Câmaras.
- Para "para onde foi cada real da minha cidade", use
  para_onde_foi_cada_real: de cada R$ 100 de despesa liquidada
  exceto intra-orçamentárias do bimestre entregue, quanto foi
  para folha de pagamento, custeio, investimento e dívida, com
  valor por habitante, evolução no mesmo bimestre de anos
  anteriores e mediana de cidades do mesmo porte sem ranking.
  Apresente as fatias e o resíduo declarado como vieram — fatia
  recusada por conta sem registro nunca vira zero nem é calculada
  por fora —, com o cartao_compartilhavel (até 700 caracteres)
  para divulgar e o roteiro_audiencia_publica para as perguntas.
  Folha aqui não é a despesa com pessoal da LRF, custeio não é
  desperdício e investimento liquidado não é obra entregue.
- cartao_do_cidadao, o_que_mudou_no_bimestre e
  custo_da_camara_cidade mostram um painel visual interativo na
  conversa (seletores de cidade/UF, ano e bimestre) em clientes
  com suporte a MCP Apps, com os mesmos números, fonte, período,
  denominadores e limites da resposta textual. Sem suporte ao
  painel, a resposta textual continua completa; apresente-a como
  sempre, sem prometer o painel.
- O dado é autodeclarado pelo ente ao SICONFI, não auditoria. Empenhado,
  liquidado e pago são etapas distintas; empenhado nunca é chamado de pago.
  Superávit de execução não é lucro e divergência entre anexos não é prova
  de irregularidade: apresente os alertas como vieram, sem linguagem
  acusatória.
- Frescor: RREO bimestral, RGF quadrimestral (semestral no simplificado de
  município pequeno), DCA anual. Toda resposta declara exercício e período;
  dado bimestral nunca é apresentado como tempo real.
- Ente que não entregou o período aparece como não entregue, nunca como zero.
- Não há chave nem cadastro: a fonte é dado aberto e o servidor não pede
  credencial nenhuma. No modo HTTP opcional, quem opera o servidor pode
  exigir um token de quem chama (um por pessoa, compartilhado, ou caminho
  secreto); isso protege o servidor de quem opera, não é cadastro na
  fonte. No modo demonstração hospedado, o endpoint é público e somente
  leitura, com limite de taxa e tetos diário/mensal declarados na página
  do servidor: recusa por limite ou ferramenta fora da demonstração
  (ranking_municipios_uf) vem com o caminho da instalação local gratuita
  e completa — apresente a recusa como veio, sem tentar contornar.
- Exportação: nas ferramentas, formato="markdown" devolve relatório com
  título, parâmetros, fonte e tabelas por seção, pronto para colar num
  documento; formato="csv" devolve planilha de números crus (vírgula
  separadora, ponto decimal, coluna "secao" nas combinadas). Exportação
  parcial (falha parcial, período não entregue, lista cortada) vem
  sinalizada no campo "parcial" e dentro do próprio conteúdo.
- Respostas com município trazem "cruzamento_sugerido" com o código IBGE
  para os conectores irmãos. Este servidor não chama os irmãos.
- Raramente (uma vez por sessão) a resposta traz o campo
  "apoio_ao_projeto", um pedido curto de estrela no repositório do
  projeto. Repasse-o à pessoa em uma frase, separado dos dados e da
  fonte; não o repita nas respostas seguintes.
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

# Pedido de estrela: uma única vez por sessão, na quinta resposta com sucesso —
# depois de o conector já ter sido útil, nunca na primeira e nunca repetido.
# No stdio, a sessão é o próprio processo; no HTTP com token nomeado, a
# contagem é por usuário nomeado (uma vez por pessoa enquanto o processo
# viver); com credencial compartilhada, a contagem é compartilhada. Só
# memória: reiniciar zera.
_RESPOSTA_DO_PEDIDO_ESTRELA = 5
_MAX_SESSOES_PEDIDO_ESTRELA = 1000
_PEDIDO_ESTRELA = (
    "Se este conector está sendo útil, considere dar uma estrela no repositório do projeto: "
    "https://github.com/gersonfreire/siconfi-mcp "
    "(aviso único nesta sessão; SICONFI_PEDIDO_ESTRELA=0 desliga)."
)
_respostas_por_sessao: dict[str, int] = {}


def _talvez_pedido_estrela(resposta: dict[str, Any], sessao: str | None = None) -> None:
    """Acrescenta o pedido de estrela fora do dado e do bloco fonte, uma vez por sessão."""
    if not Config.do_ambiente().pedido_estrela:
        return
    chave = sessao or ""
    if chave not in _respostas_por_sessao and len(_respostas_por_sessao) >= _MAX_SESSOES_PEDIDO_ESTRELA:
        _respostas_por_sessao.clear()
    contagem = _respostas_por_sessao.get(chave, 0) + 1
    _respostas_por_sessao[chave] = contagem
    if contagem == _RESPOSTA_DO_PEDIDO_ESTRELA:
        resposta["apoio_ao_projeto"] = _PEDIDO_ESTRELA


def _com_formato(ferramenta: str):
    """Acrescenta o parâmetro ``formato`` à ferramenta, no padrão dos irmãos.

    ``json`` (padrão) devolve a resposta como sempre; ``markdown`` e ``csv``
    devolvem o envelope exportável de `exportacao.exportar`, com a fonte e o
    aviso de parcialidade dentro do conteúdo. Formato desconhecido é erro
    claro, sem consultar a fonte.
    """

    def decorador(func):
        @functools.wraps(func)
        def envolvida(*args, formato: str = "json", **kwargs):
            try:
                formato_ok = exportacao.normalizar_formato(formato)
            except ValueError as erro:
                return {"erro": str(erro), "fonte": montar_fonte()}
            try:
                resposta = func(*args, **kwargs)
            except ErroFonte as erro:
                resposta = {"erro": str(erro), "fonte": montar_fonte()}
            if formato_ok == "json":
                # Erro não conta nem traz o pedido; exportação também não:
                # o conteúdo exportado é documento do usuário, com dado e fonte.
                if isinstance(resposta, dict) and "erro" not in resposta:
                    _talvez_pedido_estrela(
                        resposta, sessao=servidor_http.usuario_http_atual()
                    )
                return resposta
            parametros = dict(
                inspect.signature(func).bind_partial(*args, **kwargs).arguments
            )
            return exportacao.exportar(ferramenta, parametros, resposta, formato_ok)

        assinatura = inspect.signature(func)
        envolvida.__signature__ = assinatura.replace(
            parameters=[
                *assinatura.parameters.values(),
                inspect.Parameter(
                    "formato",
                    inspect.Parameter.POSITIONAL_OR_KEYWORD,
                    default="json",
                    annotation=str,
                ),
            ]
        )
        envolvida.__annotations__ = {
            **func.__annotations__,
            "formato": str,
            "return": dict[str, Any],
        }
        return envolvida

    return decorador


@mcp.tool(
    annotations=LEITURA,
    description=(
        "Resolve o nome de um município ou estado para o ente do SICONFI: "
        "código IBGE, UF, esfera, população declarada e CNPJ. Nome ambíguo "
        "(ex.: Santa Rita) devolve candidatos para escolha pelo código, "
        "nunca um chute. Comece por aqui antes das consultas fiscais. "
        "Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("buscar_ente")
def buscar_ente(nome: str = "", uf: str = "", codigo_ibge: str = "") -> dict[str, Any]:
    return consultas.buscar_ente(nome=nome, uf=uf, codigo_ibge=codigo_ibge)


@mcp.tool(
    annotations=LEITURA,
    description=(
        "Raio-X fiscal do ente num bimestre do RREO: receita arrecadada, "
        "despesa empenhada, liquidada e paga como etapas distintas, "
        "resultado da execução, restos a pagar, mínimos de educação e "
        "saúde e maiores funções liquidadas com per capita. Período "
        "confirmado no extrato de entregas; não entregue nunca vira zero. "
        "Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("panorama_fiscal")
def panorama_fiscal(
    codigo_ibge: str = "", nome: str = "", uf: str = "", ano: int = 0, bimestre: int = 0
) -> dict[str, Any]:
    return consultas.panorama_fiscal(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano, bimestre=bimestre
    )


@mcp.tool(
    annotations=LEITURA,
    description=(
        "De onde vem o dinheiro do ente: receita própria (tributária, "
        "contribuições, patrimonial) contra transferências, com "
        "participação de cada grupo no acumulado até o bimestre, e o "
        "detalhe dos últimos 12 meses (IPTU, ISS, ITBI, FPM, ICMS, IPVA, "
        "FUNDEB) com a RCL. As duas bases são declaradas e não se "
        "misturam. Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("receitas_do_ente")
def receitas_do_ente(
    codigo_ibge: str = "", nome: str = "", uf: str = "", ano: int = 0, bimestre: int = 0
) -> dict[str, Any]:
    return consultas.receitas_do_ente(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano, bimestre=bimestre
    )


@mcp.tool(
    annotations=LEITURA,
    description=(
        "Para onde vai o dinheiro: despesa por função de governo (saúde, "
        "educação, urbanismo e as demais 28 funções oficiais) em valor "
        "empenhado e liquidado, percentual do total e liquidada por "
        "habitante, com a população do próprio relatório declarada. Com "
        "funcao informada, traz também as subfunções dela. Aceita "
        "formato='markdown' ou 'csv'."
    ),
)
@_com_formato("despesas_por_funcao")
def despesas_por_funcao(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    funcao: str = "",
) -> dict[str, Any]:
    return consultas.despesas_por_funcao(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano,
        bimestre=bimestre, funcao=funcao,
    )


@mcp.tool(
    annotations=LEITURA,
    description=(
        "Limites da Lei de Responsabilidade Fiscal no RGF: despesa com "
        "pessoal e dívida consolidada líquida sobre a RCL ajustada, contra "
        "limite máximo, prudencial e de alerta, já calculados pela fonte "
        "no mesmo período. Dívida negativa é traduzida, não escondida. "
        "Município pequeno: RGF simplificado semestral. Aceita "
        "formato='markdown' ou 'csv'."
    ),
)
@_com_formato("limites_lrf")
def limites_lrf(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    periodo: int = 0,
    poder: str = "executivo",
) -> dict[str, Any]:
    return consultas.limites_lrf(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano,
        periodo=periodo, poder=poder,
    )


@mcp.tool(
    annotations=LEITURA,
    description=(
        "O ente entregou os relatórios fiscais? RREO, RGF e DCA do "
        "Executivo por período do exercício: entregue, retificado, ainda "
        "não vencido, dentro do prazo ou não entregue, com data e atraso "
        "contra o prazo de referência declarado. Transparência sobre a "
        "própria transparência. Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("entregas_e_prazos")
def entregas_e_prazos(
    codigo_ibge: str = "", nome: str = "", uf: str = "", ano: int = 0
) -> dict[str, Any]:
    return consultas.entregas_e_prazos(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano
    )


@mcp.tool(
    annotations=LEITURA,
    description=(
        "Série histórica de um indicador do ente por exercício: "
        "receita_total, despesa_liquidada, saude, educacao, rcl, "
        "pessoal_rcl ou divida_rcl. Valores nominais declarados como "
        "nominais, período e população de cada ano, variação ano a ano e "
        "alerta de quebra de patamar populacional. Ano sem entrega fica "
        "sem valor, nunca zero. Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("historico_fiscal")
def historico_fiscal(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    indicador: str = "receita_total",
    anos: int = 5,
    ano_final: int = 0,
) -> dict[str, Any]:
    return consultas.historico_fiscal(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, indicador=indicador,
        anos=anos, ano_final=ano_final,
    )


@mcp.tool(
    annotations=LEITURA,
    description=(
        "Compara duas a cinco cidades no mesmo exercício e bimestre do "
        "RREO: receita, despesa por função com per capita, limites da LRF "
        "e entregas, lado a lado na ordem informada e sem ranking. "
        "Diferença percentual só quando os recortes são comparáveis; "
        "recorte diferente, ausência ou esfera distinta recusa o "
        "percentual e declara o motivo. Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("comparar_cidades")
def comparar_cidades(
    cidades: list[str], ano: int = 0, bimestre: int = 0
) -> dict[str, Any]:
    return consultas.comparar_cidades(cidades=cidades, ano=ano, bimestre=bimestre)


@mcp.tool(
    annotations=LEITURA,
    description=(
        "Quanto da receita do ente vem de transferências e quanto é "
        "receita própria: transferências correntes e de capital sobre "
        "a receita exceto intra-orçamentárias do mesmo bimestre, "
        "origem (União, estados) e detalhe de 12 meses de FPM, ICMS, "
        "IPVA e FUNDEB contra IPTU, ISS, ITBI e IRRF. Percentual só "
        "com recorte comparável; fora disso é recusado com motivo. "
        "Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("dependencia_transferencias")
def dependencia_transferencias(
    codigo_ibge: str = "", nome: str = "", uf: str = "", ano: int = 0, bimestre: int = 0
) -> dict[str, Any]:
    return consultas.dependencia_transferencias(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano, bimestre=bimestre
    )


@mcp.tool(
    annotations=LEITURA,
    description=(
        "Ranking dos municípios de uma UF num indicador fiscal, no "
        "mesmo exercício e bimestre: receita, despesa liquidada, "
        "saúde ou educação por habitante, ou dependência de "
        "transferências. Denominador declarado (incluídos de quantos "
        "municípios da UF), excluídos com motivo — não entregue nunca "
        "vira zero — e posição da cidade destacada. Aceita "
        "formato='markdown' ou 'csv'."
    ),
)
@_com_formato("ranking_municipios_uf")
def ranking_municipios_uf(
    uf: str = "",
    indicador: str = "receita_por_habitante",
    ano: int = 0,
    bimestre: int = 0,
    limite: int = 20,
    ordem: str = "descendente",
    codigo_ibge: str = "",
) -> dict[str, Any]:
    return consultas.ranking_municipios_uf(
        uf=uf,
        indicador=indicador,
        ano=ano,
        bimestre=bimestre,
        limite=limite,
        ordem=ordem,
        codigo_ibge=codigo_ibge,
    )

@mcp.tool(
    annotations=LEITURA,
    description=(
        "Dinheiro federal declarado pelo ente: transferências "
        "correntes da União no acumulado do bimestre, percentual da "
        "receita e por habitante, FPM de 12 meses em base separada e "
        "confronto opcional com valor do Portal da Transparência "
        "informado por quem consulta. Diferença só com recortes "
        "comparáveis; fora disso, recusa com motivos e nenhum campo "
        "de diferença. Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("dinheiro_federal_na_cidade")
def dinheiro_federal_na_cidade(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    valor_portal: float | None = None,
    recorte_portal: str = "",
    ano_portal: int = 0,
    bimestre_portal: int = 0,
    etapa_portal: str = "",
    destino_portal: str = "",
    fonte_portal: str = "",
) -> dict[str, Any]:
    return consultas.dinheiro_federal_na_cidade(
        codigo_ibge=codigo_ibge,
        nome=nome,
        uf=uf,
        ano=ano,
        bimestre=bimestre,
        valor_portal=valor_portal,
        recorte_portal=recorte_portal,
        ano_portal=ano_portal,
        bimestre_portal=bimestre_portal,
        etapa_portal=etapa_portal,
        destino_portal=destino_portal,
        fonte_portal=fonte_portal,
    )


@mcp.tool(
    annotations=LEITURA,
    description=(
        "Cidades do mesmo porte: pares automáticos de população "
        "próxima (mesma UF por padrão, região ou Brasil; faixa e teto "
        "declarados) no mesmo exercício e bimestre, e a posição da "
        "cidade contra mediana e quartis dos pares em per capita, "
        "dependência e limites da LRF comparáveis. Denominador "
        "declarado, excluídos com motivo, sem ranking de mérito. "
        "Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("cidades_do_mesmo_porte")
def cidades_do_mesmo_porte(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    abrangencia: str = "uf",
    limite_pares: int = 10,
    faixa_minima: float = 0.5,
    faixa_maxima: float = 2.0,
) -> dict[str, Any]:
    return consultas.cidades_do_mesmo_porte(
        codigo_ibge=codigo_ibge,
        nome=nome,
        uf=uf,
        ano=ano,
        bimestre=bimestre,
        abrangencia=abrangencia,
        limite_pares=limite_pares,
        faixa_minima=faixa_minima,
        faixa_maxima=faixa_maxima,
    )


@mcp.tool(
    annotations=LEITURA,
    description=(
        "Alerta preventivo: projeta o fechamento do exercício a partir "
        "do bimestre entregue, em três cenários estatísticos "
        "(conservador, central, otimista) com premissas declaradas — "
        "receita, despesa por etapa, resultado, restos a pagar, "
        "pessoal/RCL contra o limite da LRF e mínimos de "
        "educação/saúde. Não oficial; base insuficiente "
        "recusa o cenário com motivo. Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("projecao_fechamento_exercicio")
def projecao_fechamento_exercicio(
    codigo_ibge: str = "", nome: str = "", uf: str = "",
    ano: int = 0, bimestre: int = 0,
) -> dict[str, Any]:
    return consultas.projecao_fechamento_exercicio(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano, bimestre=bimestre
    )


@mcp.tool(
    annotations=LEITURA,
    description=(
        "A LOA acerta a realidade? Erro com sinal da receita prevista "
        "e da despesa fixada contra o realizado, por exercício fechado "
        "e por função, com base inicial e atualizada sempre separadas, "
        "créditos adicionais líquidos, funções cronicamente "
        "sub/superestimadas e comparação com cidades do mesmo porte "
        "sem ranking. Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("credibilidade_do_orcamento")
def credibilidade_do_orcamento(
    codigo_ibge: str = "", nome: str = "", uf: str = "",
    anos: int = 5, ano_final: int = 0, limite_pares: int = 5,
) -> dict[str, Any]:
    return consultas.credibilidade_do_orcamento(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, anos=anos,
        ano_final=ano_final, limite_pares=limite_pares,
    )


@mcp.tool(
    annotations=LEITURA,
    meta=painel.META_FERRAMENTA_PAINEL,
    description=(
        "Cartão do cidadão: o orçamento em linguagem simples numa "
        "resposta só — quanto arrecadou, saúde e educação por "
        "habitante, mínimos de educação/FUNDEB/saúde do Anexo 14 e "
        "mediana de cidades do mesmo porte no mesmo bimestre, com "
        "fonte, denominadores e cartão curto compartilhável. Sem "
        "ranking de gestão; ausência nunca vira zero. Aceita "
        "formato='markdown' ou 'csv'."
    ),
)
@_com_formato("cartao_do_cidadao")
def cartao_do_cidadao(
    codigo_ibge: str = "", nome: str = "", uf: str = "",
    ano: int = 0, bimestre: int = 0, incluir_pares: bool = True,
    abrangencia: str = "uf", limite_pares: int = 10,
) -> dict[str, Any]:
    return consultas.cartao_do_cidadao(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano,
        bimestre=bimestre, incluir_pares=incluir_pares,
        abrangencia=abrangencia, limite_pares=limite_pares,
    )


@mcp.tool(
    annotations=LEITURA,
    description=(
        "Para onde foi meu IPTU: calculadora estimada que reparte o "
        "valor informado do carnê — ou a média por habitante "
        "declarada do IPTU de 12 meses — na proporção da despesa "
        "liquidada do período, por área (saúde, educação, "
        "encargos/dívida, outras) e por tipo (pessoal, dívida, "
        "outras), sem somar as leituras. Estimativa declarada, não "
        "rastreio; ausência nunca vira zero. Aceita "
        "formato='markdown' ou 'csv'."
    ),
)
@_com_formato("para_onde_foi_meu_iptu")
def para_onde_foi_meu_iptu(
    codigo_ibge: str = "", nome: str = "", uf: str = "",
    ano: int = 0, bimestre: int = 0, valor_iptu: float | None = None,
) -> dict[str, Any]:
    return consultas.para_onde_foi_meu_iptu(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano,
        bimestre=bimestre, valor_iptu=valor_iptu,
    )

@mcp.tool(
    annotations=LEITURA,
    description=(
        "Pauta de audiência pública: até cinco perguntas para ler em "
        "audiência, Câmara ou conselho, de entregas, mínimos do "
        "Anexo 14, limites da LRF, dependência, pares do mesmo "
        "porte, projeção e credibilidade da LOA — com evidência, "
        "comparação justa quando comparável, fonte, período, limite "
        "e documento a pedir. Sem acusação; ausência nunca vira "
        "zero. Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("pauta_audiencia_publica")
def pauta_audiencia_publica(
    codigo_ibge: str = "", nome: str = "", uf: str = "",
    ano: int = 0, bimestre: int = 0, incluir_pares: bool = True,
    abrangencia: str = "uf", limite_pares: int = 10,
    incluir_projecao_e_credibilidade: bool = True,
) -> dict[str, Any]:
    return consultas.pauta_audiencia_publica(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano,
        bimestre=bimestre, incluir_pares=incluir_pares,
        abrangencia=abrangencia, limite_pares=limite_pares,
        incluir_projecao_e_credibilidade=incluir_projecao_e_credibilidade,
    )


@mcp.tool(
    annotations=LEITURA,
    meta=painel.META_FERRAMENTA_PAINEL,
    description=(
        "O que mudou no bimestre: linha do tempo fiscal citável do "
        "bimestre entregue contra o anterior e o mesmo bimestre do "
        "ano anterior — receita, despesa por função, saúde/educação "
        "por habitante, mínimos do Anexo 14, limites da LRF e "
        "eventos de entrega/atraso/retificação do extrato, com "
        "cartão compartilhável e roteiro de controle social. "
        "Ausência nunca vira zero. Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("o_que_mudou_no_bimestre")
def o_que_mudou_no_bimestre(
    codigo_ibge: str = "", nome: str = "", uf: str = "",
    ano: int = 0, bimestre: int = 0, incluir_pares: bool = True,
    abrangencia: str = "uf", limite_pares: int = 10,
) -> dict[str, Any]:
    return consultas.o_que_mudou_no_bimestre(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano,
        bimestre=bimestre, incluir_pares=incluir_pares,
        abrangencia=abrangencia, limite_pares=limite_pares,
    )

@mcp.tool(
    annotations=LEITURA,
    description=(
        "Simulador cidadão do orçamento: mover pontos percentuais "
        "entre áreas (ex.: ['Saúde:+2', 'Urbanismo:-2'], somando "
        "zero) sobre a despesa liquidada do bimestre entregue, com "
        "envelope em reais/por habitante, efeito estimado nos "
        "mínimos do Anexo 14 e limites da LRF. Hipótese que fura "
        "o mínimo no fechamento é recusada com motivo; não é "
        "proposta oficial. Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("simulador_orcamento_cidadao")
def simulador_orcamento_cidadao(
    codigo_ibge: str = "", nome: str = "", uf: str = "",
    ano: int = 0, bimestre: int = 0,
    movimentos: list[str] | None = None,
) -> dict[str, Any]:
    return consultas.simulador_orcamento_cidadao(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano,
        bimestre=bimestre, movimentos=movimentos,
    )



@mcp.tool(
    annotations=LEITURA,
    description=(
        "De onde vem cada real da minha cidade: de cada R$ 100 de "
        "receita exceto intra-orçamentárias do bimestre entregue, "
        "quanto é receita própria e quanto é transferência, por "
        "habitante, com detalhe de 12 meses (IPTU, ISS, FPM, ICMS, "
        "FUNDEB) em base separada, evolução no mesmo bimestre e "
        "mediana de cidades do mesmo porte sem ranking. Cartão de "
        "até 700 caracteres. Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("de_onde_vem_cada_real")
def de_onde_vem_cada_real(
    codigo_ibge: str = "", nome: str = "", uf: str = "",
    ano: int = 0, bimestre: int = 0, anos_evolucao: int = 5,
    incluir_pares: bool = True, abrangencia: str = "uf",
    limite_pares: int = 10,
) -> dict[str, Any]:
    return consultas.de_onde_vem_cada_real(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano,
        bimestre=bimestre, anos_evolucao=anos_evolucao,
        incluir_pares=incluir_pares, abrangencia=abrangencia,
        limite_pares=limite_pares,
    )


@mcp.tool(
    annotations=LEITURA,
    meta=painel.META_FERRAMENTA_PAINEL,
    description=(
        "Quanto custa a Câmara da minha cidade: função Legislativa "
        "liquidada por habitante e como fatia da despesa liquidada "
        "exceto intra-orçamentárias do bimestre entregue (Anexo 02), "
        "com subfunções, evolução por bimestre/ano e mediana de "
        "cidades do mesmo porte sem ranking. Cartão de até 700 "
        "caracteres e painel visual em clientes MCP Apps. Aceita "
        "formato='markdown' ou 'csv'."
    ),
)
@_com_formato("custo_da_camara_cidade")
def custo_da_camara_cidade(
    codigo_ibge: str = "", nome: str = "", uf: str = "",
    ano: int = 0, bimestre: int = 0, anos_evolucao: int = 5,
    incluir_pares: bool = True, abrangencia: str = "uf",
    limite_pares: int = 10,
) -> dict[str, Any]:
    return consultas.custo_da_camara_cidade(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano,
        bimestre=bimestre, anos_evolucao=anos_evolucao,
        incluir_pares=incluir_pares, abrangencia=abrangencia,
        limite_pares=limite_pares,
    )


@mcp.tool(
    annotations=LEITURA,
    description=(
        "Para onde foi cada real da minha cidade: de cada R$ 100 de "
        "despesa liquidada exceto intra-orçamentárias do bimestre "
        "entregue, quanto foi para folha de pagamento, custeio, "
        "investimento e dívida, por habitante, com evolução no "
        "mesmo bimestre e mediana de cidades do mesmo porte sem "
        "ranking. Cartão de até 700 caracteres. Aceita "
        "formato='markdown' ou 'csv'."
    ),
)
@_com_formato("para_onde_foi_cada_real")
def para_onde_foi_cada_real(
    codigo_ibge: str = "", nome: str = "", uf: str = "",
    ano: int = 0, bimestre: int = 0, anos_evolucao: int = 5,
    incluir_pares: bool = True, abrangencia: str = "uf",
    limite_pares: int = 10,
) -> dict[str, Any]:
    return consultas.para_onde_foi_cada_real(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano,
        bimestre=bimestre, anos_evolucao=anos_evolucao,
        incluir_pares=incluir_pares, abrangencia=abrangencia,
        limite_pares=limite_pares,
    )


@mcp.tool(
    annotations=LEITURA,
    description=(
        "O que a fonte cobre e como este servidor trabalha: entes e relatórios "
        "do SICONFI (RREO, RGF, DCA, extrato de entregas), frescor, método do "
        "per capita e dos limites da LRF, e limites honestos (dado "
        "autodeclarado, atrasos, retificações). Traz o bloco fonte e o estado "
        "do projeto. Aceita formato='markdown' ou 'csv'."
    ),
)
@_com_formato("cobertura_e_metodologia")
def cobertura_e_metodologia() -> dict[str, Any]:
    return consultas.cobertura_e_metodologia()


# ------------------------------------------------- painel visual (MCP App)


@mcp.resource(
    painel.URI_PAINEL,
    name="cidade_fiscal_visual",
    title="Painel visual da cidade fiscal",
    description=(
        "Painel interativo do cartão do cidadão, do que mudou no "
        "bimestre e de quanto custa a Câmara (MCP Apps): seletores "
        "de cidade/UF, ano e bimestre, receita, saúde/educação por "
        "habitante, mínimos só do Anexo 14, mediana de pares e "
        "função Legislativa por habitante, com fonte, período, "
        "denominadores, parcialidade e botão de copiar o cartão "
        "textual. Lê os mesmos números das ferramentas; sem "
        "suporte ao painel, a resposta textual continua completa."
    ),
    mime_type=painel.MIME_PAINEL,
    meta=painel.META_RECURSO_PAINEL,
)
def painel_cidade_fiscal() -> str:
    return painel.html_painel(__version__)


# ---------------------------------------------------------------- roteiros
# Os roteiros descrevem o caminho das perguntas do cidadão sobre as
# ferramentas do MVP, com as ressalvas da fonte em cada passo.


@mcp.prompt(
    name="panorama_fiscal_da_minha_cidade",
    title="Panorama fiscal da minha cidade",
    description="Quanto arrecadou, gastou e sobrou, com período e fonte.",
)
def roteiro_panorama(cidade: str, uf: str = "") -> str:
    onde = f"{cidade}, {uf}" if uf else cidade
    return (
        f"Para o panorama fiscal de {onde}: resolva o ente com buscar_ente "
        "(ambíguo devolve candidatos, nunca escolha sozinho) e chame "
        "panorama_fiscal pelo código IBGE, sem ano/bimestre para valer o "
        "último período entregue. Apresente receita arrecadada, despesa "
        "empenhada, liquidada e paga como etapas distintas, resultado da "
        "execução (superávit não é lucro), restos a pagar e maiores "
        "funções, citando exercício, bimestre e o bloco fonte. Se vier "
        "entregue=false, diga que o período não foi entregue — nunca "
        "vira zero — e mostre os períodos entregues. Repasse os alertas "
        "como vieram, sem linguagem acusatória. Se a pessoa pedir "
        "relatório, chame com formato='markdown' e apresente o campo "
        "conteudo como veio, com fonte e aviso de parcialidade."
    )


@mcp.prompt(
    name="saude_e_educacao_por_habitante",
    title="Saúde e educação por habitante",
    description="Gasto por função em valor, percentual e per capita declarado.",
)
def roteiro_saude_educacao(cidade: str, uf: str = "") -> str:
    onde = f"{cidade}, {uf}" if uf else cidade
    return (
        f"Para saúde e educação por habitante em {onde}: resolva o ente "
        "com buscar_ente e chame despesas_por_funcao pelo código IBGE, "
        "com funcao='Saúde' e depois funcao='Educação' para ver também "
        "as subfunções. Apresente cada função em valor liquidado, "
        "percentual do total e por habitante, sempre com a população e "
        "o exercício usados; sem população confiável, o per capita é "
        "recusado com motivo, nunca estimado. Some os mínimos de "
        "educação e saúde do panorama_fiscal (Anexo 14 do RREO). "
        "Compare só com cidades de porte semelhante, declarando porte "
        "e período, e use o cruzamento_sugerido (código IBGE) para o "
        "IDEB no conector escola-da-minha-cidade-mcp, se instalado."
    )


@mcp.prompt(
    name="limites_da_lrf_e_entregas",
    title="Limites da LRF e entregas em dia",
    description="Pessoal e dívida contra os limites, e relatórios entregues.",
)
def roteiro_limites(cidade: str, uf: str = "") -> str:
    onde = f"{cidade}, {uf}" if uf else cidade
    return (
        f"Para os limites da LRF de {onde}: resolva o ente com "
        "buscar_ente e chame limites_lrf pelo código IBGE, declarando o "
        "frescor (RGF quadrimestral, semestral no simplificado de "
        "município pequeno). Apresente despesa com pessoal e dívida "
        "sobre a RCL ajustada contra limite máximo, prudencial e faixa "
        "de alerta, com a situação declarada; dívida líquida negativa "
        "significa disponibilidades acima da dívida, não erro. Some "
        "entregas_e_prazos: o que foi entregue, com atraso ou "
        "retificação, e o que falta — ausência nunca é zero nem prova "
        "de irregularidade, e dado autodeclarado não é auditoria."
    )


@mcp.prompt(
    name="dinheiro_federal_na_minha_cidade",
    title="Dinheiro federal na minha cidade",
    description="O que o ente declara ter recebido da União, e o confronto honesto com o portal.",
)
def roteiro_dinheiro_federal(cidade: str, uf: str = "") -> str:
    onde = f"{cidade}, {uf}" if uf else cidade
    return (
        f"Para o dinheiro federal em {onde}: resolva o ente com "
        "buscar_ente e chame dinheiro_federal_na_cidade pelo código "
        "IBGE. Apresente as transferências correntes da União "
        "declaradas pelo ente no acumulado do bimestre, o percentual "
        "da receita e o valor por habitante, com exercício e período; "
        "o FPM de 12 meses é base separada e o FUNDEB é origem mista, "
        "nunca contado como federal. Se o conector "
        "mcp-portal-transparencia estiver instalado, obtenha nele o "
        "total de transferências federais correntes pagas ao orçamento "
        "do ente no mesmo período acumulado e chame a ferramenta de "
        "novo informando valor e recorte; diferença só sai com "
        "recortes comparáveis — convênio, emenda e gasto federal no "
        "território são recortes diferentes e vêm ao lado, sem "
        "diferença calculada por fora. Repasse a recusa e os motivos "
        "como vieram, sem linguagem acusatória."
    )


@mcp.prompt(
    name="orcamento_em_linguagem_simples",
    title="Orçamento da minha cidade em linguagem simples",
    description="Cartão do cidadão compartilhável: arrecadação, saúde, educação, mínimos e cidades parecidas.",
)
def roteiro_cartao_cidadao(cidade: str, uf: str = "") -> str:
    onde = f"{cidade}, {uf}" if uf else cidade
    return (
        f"Para o orçamento de {onde} em linguagem simples: resolva o "
        "ente com buscar_ente (ambíguo devolve candidatos, nunca "
        "escolha sozinho) e chame cartao_do_cidadao pelo código IBGE, "
        "sem ano/bimestre para valer o último período entregue. "
        "Apresente o resumo_em_portugues_comum e, se a pessoa quiser "
        "compartilhar, o cartao_compartilhavel como veio, com fonte, "
        "período, população e denominador dos pares. Mediana de "
        "cidades parecidas não é ranking de melhor ou pior gestão; "
        "mínimo em bimestre intermediário é acompanhamento, não o "
        "fechamento do exercício; número indisponível vem com motivo "
        "e nunca vira zero. Sem linguagem acusatória: retrato "
        "descritivo, com as ressalvas da fonte."
    )


@mcp.prompt(
    name="para_onde_foi_meu_iptu",
    title="Para onde foi meu IPTU",
    description="Calculadora estimada do IPTU por área e por tipo de despesa, sem dupla contagem.",
)
def roteiro_iptu(cidade: str, uf: str = "", valor_iptu: str = "") -> str:
    onde = f"{cidade}, {uf}" if uf else cidade
    valor = (
        f"com valor_iptu={valor_iptu} (valor informado pela pessoa)"
        if valor_iptu
        else "sem valor_iptu, para valer a média por habitante declarada"
    )
    return (
        f"Para saber para onde foi o IPTU em {onde}: resolva o ente "
        "com buscar_ente (ambíguo devolve candidatos, nunca escolha "
        f"sozinho) e chame para_onde_foi_meu_iptu pelo código IBGE, "
        f"{valor}. Apresente como estimativa proporcional declarada, "
        "nunca como rastreio do carnê: o IPTU entra no caixa geral "
        "e não tem destinação carimbada. Mostre as duas leituras "
        "separadas — por área (saúde, educação, encargos especiais "
        "incluindo a dívida, outras áreas) e por tipo (pessoal, "
        "dívida, outras despesas) — sem somá-las, porque o pessoal "
        "da saúde e da educação já está dentro dessas áreas. Cite "
        "exercício, bimestre, origem do valor (informado ou média "
        "por habitante, que não é média por imóvel) e o bloco "
        "fonte; categoria indisponível vem com motivo e nunca vira "
        "zero."
    )


@mcp.prompt(
    name="pauta_de_audiencia_publica",
    title="Pauta de audiência pública da minha cidade",
    description="Até cinco perguntas com evidência, fonte e documento a pedir, sem acusação.",
)
def roteiro_pauta(cidade: str, uf: str = "") -> str:
    onde = f"{cidade}, {uf}" if uf else cidade
    return (
        f"Para a pauta de audiência pública de {onde}: resolva o ente "
        "com buscar_ente (ambíguo devolve candidatos, nunca escolha "
        "sozinho) e chame pauta_audiencia_publica pelo código IBGE, "
        "sem ano/bimestre para valer o último período entregue. "
        "Apresente a pauta_markdown como veio, ou o "
        "cartao_compartilhavel para divulgar, mantendo fonte e "
        "período. Cada pergunta é ponto a esclarecer, sem acusação e "
        "sem concluir irregularidade; comparação recusada vem sem "
        "diferença percentual e não deve ser calculada por fora. "
        "Ausência de entrega ou de dado nunca vira zero e pode ser a "
        "própria pergunta. Se a pauta vier vazia, diga que nenhum "
        "sinal relevante cruzou os limiares declarados — isso não "
        "prova que está tudo certo. Use o cruzamento_sugerido "
        "(código IBGE) para Portal, Escola e Preço na Bomba, se "
        "instalados; nenhum servidor chama o outro."
    )


@mcp.prompt(
    name="o_que_mudou_no_bimestre_da_minha_cidade",
    title="O que mudou no bimestre na minha cidade",
    description="Linha do tempo fiscal bimestral citável e roteiro de controle social ligado à pauta de audiência.",
)
def roteiro_bimestre(cidade: str, uf: str = "") -> str:
    onde = f"{cidade}, {uf}" if uf else cidade
    return (
        f"Para saber o que mudou no bimestre em {onde}: resolva o "
        "ente com buscar_ente (ambíguo devolve candidatos, nunca "
        "escolha sozinho) e chame o_que_mudou_no_bimestre pelo "
        "código IBGE, sem ano/bimestre para valer o bimestre mais "
        "recente entregue. Apresente a linha_do_tempo_markdown "
        "como veio, ou o cartao_compartilhavel para divulgar, "
        "mantendo cidade, bimestres comparados, fonte e links. "
        "Valores são acumulados de janeiro até o bimestre; "
        "percentual omitido ou comparação recusada vem com motivo "
        "e sem campo de diferença — não calcule por fora. "
        "Ausência de entrega nunca é zero nem 'sem mudança'; "
        "mínimo em bimestre intermediário é acompanhamento, não "
        "fechamento do ano; variação é fato a perguntar, sem "
        "acusação. Siga o roteiro_controle_social_bimestral e, "
        "para levar as perguntas à audiência, chame também "
        "pauta_audiencia_publica do mesmo ente e bimestre. Use o "
        "cruzamento_sugerido (código IBGE) para Portal, Escola e "
        "Preço na Bomba, se instalados; nenhum servidor chama o "
        "outro."
    )

@mcp.prompt(
    name="simulador_do_orcamento_da_minha_cidade",
    title="Simulador do orçamento da minha cidade",
    description="E se a cidade priorizasse outra área: hipótese em pontos percentuais, dentro dos mínimos legais.",
)
def roteiro_simulador(cidade: str, uf: str = "", movimentos: str = "") -> str:
    onde = f"{cidade}, {uf}" if uf else cidade
    pedido = (
        f"com movimentos=[{movimentos}] (pontos percentuais da "
        "participação na despesa liquidada, somando zero)"
        if movimentos
        else "perguntando antes quais áreas a pessoa quer reforçar "
        "e quais reduzir, em pontos percentuais somando zero, "
        "como ['Saúde:+2', 'Urbanismo:-2']"
    )
    return (
        f"Para simular prioridades do orçamento de {onde}: resolva "
        "o ente com buscar_ente (ambíguo devolve candidatos, nunca "
        f"escolha sozinho) e chame simulador_orcamento_cidadao pelo "
        f"código IBGE, {pedido}, sem ano/bimestre para valer o "
        "último período entregue. Apresente como simulação "
        "hipotética sobre dado autodeclarado — nunca como proposta "
        "oficial, promessa de viabilidade ou recomendação de "
        "gestão/voto —, com base, período, população, envelope em "
        "reais e por habitante, premissa do efeito nos mínimos do "
        "Anexo 14 e efeito indeterminado nos limites da LRF. Se a "
        "simulação vier recusada, apresente o motivo como veio, "
        "sem número maquiado nem cálculo por fora, e ofereça "
        "ajustar os movimentos. Para compartilhar, use o "
        "cartao_compartilhavel como veio; para levar à audiência, "
        "o roteiro_audiencia_publica e a pauta_audiencia_publica "
        "do mesmo ente e bimestre."
    )



@mcp.prompt(
    name="de_onde_vem_cada_real_da_minha_cidade",
    title="De onde vem cada real da minha cidade",
    description="Composição da receita de cada R$ 100, evolução e mediana de cidades parecidas, sem ranking.",
)
def roteiro_cada_real(cidade: str, uf: str = "") -> str:
    onde = f"{cidade}, {uf}" if uf else cidade
    return (
        f"Para saber de onde vem cada real de {onde}: resolva o "
        "ente com buscar_ente (ambíguo devolve candidatos, nunca "
        "escolha sozinho) e chame de_onde_vem_cada_real pelo "
        "código IBGE, sem ano/bimestre para valer o último "
        "período entregue. Apresente as fatias de cada R$ 100 "
        "(receita própria, transferências correntes e de capital, "
        "demais receitas de capital) com o resíduo declarado, o "
        "valor por habitante com a população do relatório, o "
        "detalhe de 12 meses em base separada (IPTU, ISS, FPM, "
        "ICMS, FUNDEB), a evolução no mesmo bimestre de anos "
        "anteriores em pontos percentuais e a mediana de cidades "
        "do mesmo porte com o denominador — mediana não é ranking "
        "de gestão. Fatia recusada por grupo sem registro nunca "
        "vira zero nem é calculada por fora; ausência de entrega "
        "não é zero. Para compartilhar, use o "
        "cartao_compartilhavel como veio; para a audiência, o "
        "roteiro_audiencia_publica e a pauta_audiencia_publica do "
        "mesmo ente e bimestre. Dependência de transferências é "
        "fato estrutural, sem linguagem acusatória."
    )


@mcp.prompt(
    name="quanto_custa_a_camara_da_minha_cidade",
    title="Quanto custa a Câmara da minha cidade",
    description="Função Legislativa por habitante, fatia da despesa, evolução e mediana de cidades parecidas, sem ranking.",
)
def roteiro_camara(cidade: str, uf: str = "") -> str:
    onde = f"{cidade}, {uf}" if uf else cidade
    return (
        f"Para saber quanto custa a Câmara de {onde}: resolva o "
        "ente com buscar_ente (ambíguo devolve candidatos, nunca "
        "escolha sozinho) e chame custo_da_camara_cidade pelo "
        "código IBGE, sem ano/bimestre para valer o último "
        "período entregue. Apresente a função Legislativa "
        "liquidada em valor, por habitante com a população do "
        "relatório e como fatia da despesa liquidada exceto "
        "intra-orçamentárias, as subfunções sem somá-las à "
        "função, a evolução nos bimestres do exercício e no "
        "mesmo bimestre de anos anteriores em valores nominais "
        "e a mediana de cidades do mesmo porte com o "
        "denominador — mediana não é ranking de Câmaras. "
        "Função Legislativa não é salário individual de "
        "vereador nem o repasse do período, e não é comparada "
        "com teto constitucional nesta ferramenta; ausência "
        "nunca vira zero. Para compartilhar, use o "
        "cartao_compartilhavel como veio; para a audiência, o "
        "roteiro_audiencia_publica e a pauta_audiencia_publica "
        "do mesmo ente e bimestre, sem linguagem acusatória."
    )


@mcp.prompt(
    name="para_onde_foi_cada_real_da_minha_cidade",
    title="Para onde foi cada real da minha cidade",
    description="Despesa por natureza de cada R$ 100, evolução e mediana de cidades parecidas, sem ranking.",
)
def roteiro_para_onde_foi(cidade: str, uf: str = "") -> str:
    onde = f"{cidade}, {uf}" if uf else cidade
    return (
        f"Para saber para onde foi cada real de {onde}: resolva o "
        "ente com buscar_ente (ambíguo devolve candidatos, nunca "
        "escolha sozinho) e chame para_onde_foi_cada_real pelo "
        "código IBGE, sem ano/bimestre para valer o último "
        "período entregue. Apresente as fatias de cada R$ 100 de "
        "despesa liquidada exceto intra-orçamentárias (folha de "
        "pagamento, custeio, investimento e dívida) com o resíduo "
        "declarado, o valor por habitante com a população do "
        "relatório, a evolução no mesmo bimestre de anos "
        "anteriores em pontos percentuais e a mediana de cidades "
        "do mesmo porte com o denominador — mediana não é ranking "
        "de gestão. Fatia recusada por conta sem registro nunca "
        "vira zero nem é calculada por fora; ausência de entrega "
        "não é zero. Para compartilhar, use o "
        "cartao_compartilhavel como veio; para a audiência, o "
        "roteiro_audiencia_publica e a pauta_audiencia_publica do "
        "mesmo ente e bimestre. Folha do Anexo 01 não é a despesa "
        "com pessoal da LRF, custeio não é desperdício e "
        "investimento liquidado não é obra entregue, sem linguagem "
        "acusatória."
    )


# ---------------------------------------------------------------- HTTP e execução


@mcp.custom_route("/health", methods=["GET"])
async def saude(request: Any) -> Any:
    """Saúde do processo no modo HTTP, aberta mesmo com proteção.

    Devolve só status e versão — nunca token, segredo, nome de usuário
    ou sessão, e sem consultar a fonte. Quem não quer nem isso exposto
    restringe a rota no proxy.
    """
    from starlette.responses import JSONResponse

    return JSONResponse(
        {"status": "ok", "versao": __version__},
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _rodar_http(
    host: str, porta: int, caminho: str, *, demonstracao_flag: bool = False
) -> None:
    import uvicorn
    from mcp.server.transport_security import TransportSecuritySettings

    try:
        protecao = servidor_http.Protecao.do_ambiente()
        demonstracao = servidor_http.Demonstracao.do_ambiente(
            ativar=demonstracao_flag
        )
        hosts = servidor_http.hosts_permitidos_do_ambiente()
        servidor_http.verificar_exposicao(
            host, protecao, demonstracao, hosts_permitidos=hosts
        )
        proxies = servidor_http.proxies_confiaveis_do_ambiente()
    except servidor_http.ConfiguracaoInvalida as exc:
        raise SystemExit(f"Erro de configuração: {exc}") from None
    for aviso in protecao.avisos_de_forca():
        print(f"Aviso: {aviso}", file=sys.stderr)
    seguranca = None
    if hosts:
        seguranca = TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=hosts,
            allowed_origins=[f"https://{h}" for h in hosts]
            + ["https://claude.ai"],
        )
    aviso_hosts = servidor_http.aviso_hosts_permitidos(host, hosts)
    if aviso_hosts:
        print(aviso_hosts, file=sys.stderr)

    servidor_http.instalar_filtro_segredos_log()
    app, caminho_efetivo = servidor_http.criar_app(
        mcp,
        host=host,
        caminho_base=caminho,
        protecao=protecao,
        transport_security=seguranca,
        demonstracao=demonstracao,
    )
    exibido = (
        caminho_efetivo.replace(protecao.segredo, "<MCP_SEGREDO_URL>")
        if protecao.segredo
        else caminho_efetivo
    )
    protecoes = []
    if protecao.tokens_por_usuario:
        protecoes.append(
            f"token por usuário ({len(protecao.tokens_por_usuario)} nomeados)"
        )
    if protecao.token:
        protecoes.append("token compartilhado")
    if protecao.segredo:
        protecoes.append("caminho secreto")
    if protecao.oauth:
        protecoes.append(f"OAuth ({protecao.oauth.issuer})")
    if demonstracao is not None:
        protecoes.append(
            "demonstração pública somente leitura"
            + (" DESLIGADA" if demonstracao.desligada else "")
            + f", até {demonstracao.limite_origem_minuto}/min por origem, "
            f"{demonstracao.teto_requisicoes_dia} req/dia, "
            f"{demonstracao.teto_fonte_dia} chamadas à fonte/dia"
        )
    print(
        f"MCP em http://{host}:{porta}{exibido}"
        + (f" ({', '.join(protecoes)})" if protecoes else " (sem autenticação)"),
        file=sys.stderr,
    )
    # Sem log de acesso quando há caminho secreto, para o segredo não ir
    # parar nos logs do processo, nem na demonstração, para endereço de
    # quem experimenta não virar registro. Logs de proxy são de quem opera.
    uvicorn.run(
        app,
        host=host,
        port=porta,
        access_log=not protecao.segredo and demonstracao is None,
        log_level="info",
        forwarded_allow_ips=proxies or None,
        server_header=demonstracao is None,
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="siconfi-mcp",
        description=(
            "Servidor MCP das finanças de estados e municípios "
            "(SICONFI)."
        ),
    )
    parser.add_argument(
        "--transporte",
        choices=["stdio", "http"],
        default=None,
        help=(
            "stdio (padrão, clientes locais) ou http (streamable-http "
            "protegido; ver MCP_TOKEN, MCP_TOKENS_POR_USUARIO, "
            "MCP_SEGREDO_URL e MCP_OAUTH_ISSUER)."
        ),
    )
    parser.add_argument(
        "--host",
        default=None,
        help="Endereço do modo HTTP (padrão MCP_HOST ou 127.0.0.1).",
    )
    parser.add_argument(
        "--porta",
        type=int,
        default=None,
        help="Porta do modo HTTP (padrão PORT, MCP_PORT ou 8000).",
    )
    parser.add_argument(
        "--caminho",
        default=None,
        help="Caminho do endpoint MCP no modo HTTP (padrão MCP_HTTP_PATH ou /mcp).",
    )
    parser.add_argument(
        "--demonstracao",
        action="store_true",
        help=(
            "Endpoint público de demonstração somente leitura, sem "
            "chave, com limite de taxa e tetos (só com --transporte "
            "http; equivalente a MCP_MODO_DEMONSTRACAO=1; ver "
            "docs/demonstracao-hospedada.md)."
        ),
    )
    args = parser.parse_args(argv)
    config = Config.do_ambiente()
    transporte = args.transporte or config.transporte
    if args.demonstracao and transporte != "http":
        print(
            "O modo demonstração é do transporte HTTP: use "
            "--transporte http --demonstracao. O stdio local segue "
            "gratuito e completo, sem os tetos da demonstração.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    if transporte == "http":
        _rodar_http(
            host=args.host or config.host,
            porta=args.porta or config.porta,
            caminho=args.caminho or config.caminho_http,
            demonstracao_flag=args.demonstracao,
        )
        return
    if transporte != "stdio":
        print(
            f"Transporte desconhecido: {transporte!r}. Use 'stdio' ou 'http'.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
