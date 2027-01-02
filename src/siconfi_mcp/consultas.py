"""Regras de negócio e tradução cidadã das consultas ao SICONFI.

Oito ferramentas do MVP sobre o mapa anexo × pergunta provado no spike
(docs/validacao-fonte-siconfi.md), mais `comparar_cidades`,
`dependencia_transferencias`, `ranking_municipios_uf`,
`dinheiro_federal_na_cidade`, `cidades_do_mesmo_porte`,
`projecao_fechamento_exercicio`, `credibilidade_do_orcamento`,
`cartao_do_cidadao`, `para_onde_foi_meu_iptu`,
`pauta_audiencia_publica`, `o_que_mudou_no_bimestre`,
`simulador_orcamento_cidadao`, `de_onde_vem_cada_real`,
`custo_da_camara_cidade` e `para_onde_foi_cada_real`:
comparação lado a lado, quanto da receita vem de transferências, o
ranking dos municípios de uma UF com denominador declarado, o dinheiro
federal declarado pelo ente, os pares automáticos de população próxima
com a posição da cidade entre eles, a projeção estatística (não
oficial) do fechamento do exercício em três cenários, o erro da LOA
contra a realidade, o cartão do cidadão em linguagem simples numa
resposta só, a calculadora estimada do IPTU (repartição proporcional
declarada, nunca rastreio do imposto), a pauta de audiência pública,
a linha do tempo fiscal bimestral e o simulador cidadão do
orçamento (hipótese de remanejamento entre funções, com recusa
quando fecha o exercício abaixo do mínimo do Anexo 14) e a
composição de cada R$ 100 de receita, o custo da função Legislativa
(Câmara) por habitante e a composição de cada R$ 100 de despesa
liquidada por natureza (folha, custeio, investimento e dívida), sempre com percentual, diferença, distância a
limite ou posição só quando os recortes são comparáveis — e, na
projeção e na credibilidade, sem misturar bases (previsão/dotação
inicial da LOA nunca se mistura com a atualizada).
Regras que atravessam todas:

- Vazio nunca se interpreta sozinho: o extrato de entregas decide entre
  entregue, retificado, ainda não vencido, dentro do prazo e não entregue.
- Município pequeno entrega demonstrativo simplificado (RGF semestral); tipo
  e periodicidade vêm do extrato, não de chute por população.
- Per capita usa a população do próprio relatório/exercício, declarada; sem
  população confiável, é recusado com motivo, nunca estimado.
- Negativo é normal (deduções, dívida líquida negativa); zero não é
  ausência e ausência nunca vira zero.
- Conferências entre anexos rodam quando a resposta usa os dois lados;
  divergência vira alerta com os dois valores, sem correção silenciosa.
- Nenhum alerta usa linguagem acusatória: fato verificável, com o campo
  que o sustenta. Dado autodeclarado não é auditoria.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import math
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from zoneinfo import ZoneInfo

from . import anexos
from .cliente import ClienteSiconfi, ErroFonte, cliente_padrao
from .fonte import cruzamento_sugerido, montar_fonte

FUSO = ZoneInfo("America/Sao_Paulo")
ESFERAS = {"M": "município", "E": "estado", "D": "Distrito Federal", "U": "União"}


def _hoje() -> dt.date:
    return dt.datetime.now(FUSO).date()


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in sem_acento if not unicodedata.combining(c)).strip().lower()


def _numero(valor: Any) -> float | None:
    if isinstance(valor, bool) or valor is None:
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    try:
        return float(str(valor).replace(".", "").replace(",", "."))
    except ValueError:
        return None


def _percentual(parte: float | None, total: float | None) -> float | None:
    if parte is None or not total:
        return None
    return round(100.0 * parte / total, 2)


def _per_capita(valor: float | None, populacao: int | None) -> float | None:
    if valor is None or not populacao:
        return None
    return round(valor / populacao, 2)


# ------------------------------------------------------------------- entes


def _ente_publico(linha: dict[str, Any]) -> dict[str, Any]:
    esfera = str(linha.get("esfera") or "").strip()
    return {
        "nome": linha.get("ente"),
        "codigo_ibge": str(linha.get("cod_ibge") or ""),
        "uf": linha.get("uf"),
        "regiao": linha.get("regiao"),
        "esfera": esfera,
        "esfera_nome": ESFERAS.get(esfera, esfera),
        "capital": str(linha.get("capital") or "").strip() == "1",
        "populacao": linha.get("populacao"),
        "populacao_exercicio": linha.get("exercicio"),
        "cnpj": linha.get("cnpj"),
    }


def _buscar_entes(
    cliente: ClienteSiconfi, nome: str = "", uf: str = "", codigo_ibge: str = ""
) -> list[dict[str, Any]]:
    linhas = cliente.entes()
    codigo = "".join(c for c in (codigo_ibge or "") if c.isdigit())
    if codigo:
        return [linha for linha in linhas if str(linha.get("cod_ibge")) == codigo]
    alvo = _normalizar(nome)
    uf_norm = (uf or "").strip().upper()
    exatos: list[dict[str, Any]] = []
    parciais: list[dict[str, Any]] = []
    for linha in linhas:
        if uf_norm and str(linha.get("uf") or "").upper() != uf_norm:
            continue
        nome_ente = _normalizar(str(linha.get("ente") or ""))
        if nome_ente == alvo:
            exatos.append(linha)
        elif alvo and alvo in nome_ente:
            parciais.append(linha)
    return exatos or parciais


def buscar_ente(
    nome: str = "",
    uf: str = "",
    codigo_ibge: str = "",
    *,
    cliente: ClienteSiconfi | None = None,
) -> dict[str, Any]:
    """Resolve nome de município/UF para o ente; ambíguo devolve candidatos."""
    cliente = cliente or cliente_padrao()
    cliente.limpar_trilha()
    if not (nome or "").strip() and not (codigo_ibge or "").strip():
        return {
            "erro": "Informe o nome do município/estado ou o código IBGE do ente.",
            "fonte": montar_fonte(),
        }
    encontrados = _buscar_entes(cliente, nome, uf, codigo_ibge)
    entes = [_ente_publico(linha) for linha in encontrados[:20]]
    resposta: dict[str, Any] = {
        "encontrados": len(encontrados),
        "ambiguo": len(encontrados) > 1,
        "entes": entes,
        "alertas": [],
        "fonte": montar_fonte(
            metodo=(
                "Lista oficial de entes do SICONFI (endpoint /entes). A "
                "população é a do exercício declarado em cada ente; nas "
                "consultas fiscais vale a população do próprio relatório."
            ),
            consultas=list(cliente.trilha),
        ),
    }
    if not encontrados:
        resposta["alertas"].append(
            "Nenhum ente encontrado com esse nome/código. Confira a grafia "
            "ou informe a UF; nome ambíguo devolve candidatos, nunca um chute."
        )
    elif len(encontrados) > 1:
        resposta["alertas"].append(
            "Nome ambíguo: mais de um ente com esse nome. Escolha pelo "
            "código IBGE (e pela UF) antes de consultar os números."
        )
    elif entes and len(entes[0]["codigo_ibge"]) == 7:
        resposta["cruzamento_sugerido"] = cruzamento_sugerido(entes[0]["codigo_ibge"])
    if len(encontrados) > len(entes):
        resposta["pode_haver_mais"] = True
    return resposta


def _resolver_ente(
    cliente: ClienteSiconfi, codigo_ibge: str, nome: str, uf: str
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Ente único ou resposta de erro pronta (ambíguo, ausente, União)."""
    if not (codigo_ibge or "").strip() and not (nome or "").strip():
        return None, {
            "erro": "Informe o código IBGE do ente ou o nome do município/estado (com UF se ambíguo).",
            "fonte": montar_fonte(consultas=list(cliente.trilha)),
        }
    encontrados = _buscar_entes(cliente, nome, uf, codigo_ibge)
    if not encontrados:
        return None, {
            "erro": (
                "Ente não encontrado na lista oficial do SICONFI. Confira o "
                "código IBGE ou o nome; código inexistente também devolve "
                "vazio na API, por isso a validação é feita aqui."
            ),
            "fonte": montar_fonte(consultas=list(cliente.trilha)),
        }
    if len(encontrados) > 1:
        return None, {
            "erro": "Nome ambíguo: escolha o ente pelo código IBGE.",
            "candidatos": [_ente_publico(linha) for linha in encontrados[:20]],
            "fonte": montar_fonte(consultas=list(cliente.trilha)),
        }
    ente = _ente_publico(encontrados[0])
    if ente["esfera"] == "U":
        return None, {
            "erro": (
                "Este servidor cobre estados, Distrito Federal e municípios. "
                "Para o governo federal, use o conector irmão "
                "mcp-portal-transparencia."
            ),
            "ente": ente,
            "fonte": montar_fonte(consultas=list(cliente.trilha)),
        }
    return ente, None


# ----------------------------------------------------------------- extrato

# Entregável do extrato -> (sigla, nome cidadão). MSC fica fora do MVP.
ENTREGAVEIS = {
    "Relatório Resumido de Execução Orçamentária": ("RREO", "RREO (execução orçamentária)"),
    "Relatório Resumido de Execução Orçamentária Simplificado": (
        "RREO",
        "RREO simplificado (execução orçamentária)",
    ),
    "Relatório de Gestão Fiscal": ("RGF", "RGF (gestão fiscal e limites da LRF)"),
    "Relatório de Gestão Fiscal Simplificado": (
        "RGF",
        "RGF simplificado (gestão fiscal e limites da LRF)",
    ),
    "Balanço Anual (DCA)": ("DCA", "DCA (contas anuais)"),
}


def _instituicao_executivo(instituicao: str, esfera: str) -> bool:
    nome = _normalizar(instituicao)
    if esfera == "M":
        return nome.startswith("prefeitura")
    if esfera == "E":
        return nome.startswith("governo do estado") or nome.startswith("governo de")
    if esfera == "D":
        return "distrito federal" in nome and "camara" not in nome
    return False


def _entregas_executivo(
    cliente: ClienteSiconfi, ente: dict[str, Any], ano: int
) -> list[dict[str, Any]]:
    linhas = cliente.extrato_entregas(int(ente["codigo_ibge"]), ano)
    entregas = []
    for linha in linhas:
        entregavel = str(linha.get("entregavel") or "")
        if entregavel not in ENTREGAVEIS:
            continue  # MSC e demais entregáveis fora do MVP
        if not _instituicao_executivo(str(linha.get("instituicao") or ""), ente["esfera"]):
            continue
        sigla, _nome = ENTREGAVEIS[entregavel]
        entregas.append(
            {
                "relatorio": sigla,
                "entregavel": entregavel,
                "instituicao": linha.get("instituicao"),
                "periodo": linha.get("periodo"),
                "periodicidade": linha.get("periodicidade"),
                "status": linha.get("status_relatorio"),
                "data_status": linha.get("data_status"),
                "tipo_relatorio": linha.get("tipo_relatorio"),
                "populacao": linha.get("populacao"),
            }
        )
    return entregas


def _fim_do_periodo(ano: int, periodicidade: str, periodo: int) -> dt.date:
    meses = {"B": 2, "Q": 4, "S": 6, "A": 12}.get(periodicidade, 2)
    mes_fim = min(12, meses * periodo)
    if mes_fim == 12:
        return dt.date(ano, 12, 31)
    return dt.date(ano, mes_fim + 1, 1) - dt.timedelta(days=1)


def _prazo_referencia(ano: int, periodicidade: str, periodo: int, relatorio: str) -> dt.date:
    """Prazo de referência da entrega.

    RREO: até 30 dias após o bimestre (LRF, art. 52) — confirmado no spike.
    RGF: até 30 dias após o quadrimestre/semestre (LRF, art. 54). DCA: até
    30 de abril do ano seguinte (LRF, art. 51). Exceções por poder/porte
    não foram provadas no spike: o prazo é referência declarada, e o atraso
    calculado a partir dele também.
    """
    if relatorio == "DCA":
        return dt.date(ano + 1, 4, 30)
    return _fim_do_periodo(ano, periodicidade, periodo) + dt.timedelta(days=30)


def _situacao_periodo(
    entrega: dict[str, Any] | None,
    ano: int,
    periodicidade: str,
    periodo: int,
    relatorio: str,
    hoje: dt.date,
) -> dict[str, Any]:
    """Entregue/retificado/ainda não venceu/dentro do prazo/não entregue."""
    fim = _fim_do_periodo(ano, periodicidade, periodo)
    prazo = _prazo_referencia(ano, periodicidade, periodo, relatorio)
    base = {
        "periodo": periodo,
        "fim_do_periodo": fim.isoformat(),
        "prazo_referencia": prazo.isoformat(),
    }
    if entrega is not None:
        data = str(entrega.get("data_status") or "")[:10]
        situacao = "retificado" if entrega.get("status") == "RE" else "entregue"
        resultado = {
            **base,
            "entregue": True,
            "situacao": situacao,
            "data_entrega": data or None,
            "status": entrega.get("status"),
        }
        if situacao == "retificado":
            resultado["atraso_dias"] = None
            resultado["nota"] = (
                "A data é a da retificação; a data da entrega original não "
                "fica no extrato, então o atraso não é calculável."
            )
        elif data:
            try:
                dias = (dt.date.fromisoformat(data) - prazo).days
            except ValueError:
                dias = None
            resultado["atraso_dias"] = max(0, dias) if dias is not None else None
        return resultado
    if hoje <= fim:
        situacao = "ainda_nao_venceu"
    elif hoje <= prazo:
        situacao = "dentro_do_prazo"
    else:
        situacao = "nao_entregue"
    return {**base, "entregue": False, "situacao": situacao, "data_entrega": None}


def _tipo_e_periodos(
    entregas: list[dict[str, Any]], relatorio: str
) -> tuple[str, str, list[int]]:
    """Tipo do demonstrativo, periodicidade e períodos entregues, do extrato."""
    do_relatorio = [e for e in entregas if e["relatorio"] == relatorio]
    if not do_relatorio:
        return relatorio, ("B" if relatorio == "RREO" else "Q"), []
    simplificado = any(e.get("tipo_relatorio") == "S" for e in do_relatorio)
    tipo = f"{relatorio} Simplificado" if simplificado else relatorio
    periodicidade = str(
        do_relatorio[0].get("periodicidade") or ("B" if relatorio == "RREO" else "Q")
    )
    periodos = sorted({int(e["periodo"]) for e in do_relatorio if e.get("periodo")})
    return tipo, periodicidade, periodos


def _preparar_rreo(
    cliente: ClienteSiconfi,
    ente: dict[str, Any],
    ano: int,
    bimestre: int,
    hoje: dt.date,
) -> dict[str, Any]:
    """Resolve ano/bimestre/tipo pelo extrato antes de consultar os anexos."""
    if not ano:
        ano = hoje.year
        entregas = _entregas_executivo(cliente, ente, ano)
        _tipo, _per, periodos = _tipo_e_periodos(entregas, "RREO")
        if not periodos:
            ano -= 1
            entregas = _entregas_executivo(cliente, ente, ano)
    else:
        entregas = _entregas_executivo(cliente, ente, ano)
    tipo, _periodicidade, periodos = _tipo_e_periodos(entregas, "RREO")
    if bimestre:
        escolhido = bimestre
    elif periodos:
        escolhido = max(periodos)
    else:
        escolhido = 6 if ano < hoje.year else max(1, min(6, (hoje.month - 1) // 2))
    entrega = next(
        (e for e in entregas if e["relatorio"] == "RREO" and e.get("periodo") == escolhido),
        None,
    )
    situacao = _situacao_periodo(entrega, ano, "B", escolhido, "RREO", hoje)
    return {
        "ano": ano,
        "bimestre": escolhido,
        "tipo_demonstrativo": tipo,
        "simplificado": tipo.endswith("Simplificado"),
        "periodos_entregues": periodos,
        "entrega": entrega,
        "situacao": situacao,
    }


def _resposta_nao_entregue(
    ente: dict[str, Any],
    prep: dict[str, Any],
    relatorio: str,
    cliente: ClienteSiconfi,
    metodo: str,
) -> dict[str, Any]:
    situacao = prep["situacao"]
    textos = {
        "ainda_nao_venceu": "o período ainda não terminou",
        "dentro_do_prazo": "o período terminou, mas ainda está dentro do prazo de entrega",
        "nao_entregue": "o prazo de referência já passou e não há entrega registrada",
    }
    periodo_nome = (
        f"{prep['bimestre']}º bimestre de {prep['ano']}"
        if relatorio == "RREO"
        else f"período {prep['periodo']} de {prep['ano']}"
    )
    resposta: dict[str, Any] = {
        "ente": ente,
        "exercicio": prep["ano"],
        "entregue": False,
        "situacao": situacao["situacao"],
        "periodos_entregues": prep["periodos_entregues"],
        "alertas": [
            f"{relatorio} do {periodo_nome} não consta no extrato de "
            f"entregas: {textos.get(situacao['situacao'], situacao['situacao'])}. "
            "Ausência não é zero: nenhum número fiscal é apresentado para "
            "este período."
        ],
        "fonte": montar_fonte(
            exercicio=prep["ano"],
            periodo=periodo_nome,
            metodo=metodo,
            consultas=list(cliente.trilha),
        ),
    }
    if relatorio == "RREO":
        resposta["bimestre"] = prep["bimestre"]
    else:
        resposta["periodo"] = prep["periodo"]
        resposta["periodicidade"] = prep["periodicidade"]
    if len(ente["codigo_ibge"]) == 7:
        resposta["cruzamento_sugerido"] = cruzamento_sugerido(ente["codigo_ibge"])
    return resposta


def _base_resposta(
    ente: dict[str, Any],
    prep: dict[str, Any],
    cliente: ClienteSiconfi,
    metodo: str,
    periodo_nome: str,
    falhas: list[str] | None = None,
) -> dict[str, Any]:
    entrega = prep.get("entrega") or {}
    fonte_entrega = None
    if entrega:
        fonte_entrega = {
            "relatorio": entrega.get("entregavel"),
            "instituicao": entrega.get("instituicao"),
            "status": entrega.get("status"),
            "data_status": entrega.get("data_status"),
            "tipo_relatorio": entrega.get("tipo_relatorio"),
        }
    resposta: dict[str, Any] = {
        "ente": ente,
        "exercicio": prep["ano"],
        "entregue": True,
        "alertas": [],
        "fonte": montar_fonte(
            exercicio=prep["ano"],
            periodo=periodo_nome,
            metodo=metodo,
            consultas=list(cliente.trilha),
            entrega=fonte_entrega,
            falhas=falhas or None,
        ),
    }
    if entrega.get("status") == "RE":
        resposta["alertas"].append(
            "O relatório deste período foi retificado em "
            f"{str(entrega.get('data_status') or '')[:10]}; os valores são "
            "os da versão vigente na fonte."
        )
    if prep.get("simplificado"):
        resposta["alertas"].append(
            "Demonstrativo simplificado (município pequeno): menos anexos "
            "e, no RGF, periodicidade semestral. Comparação com ente de "
            "demonstrativo padrão precisa declarar essa diferença."
        )
    if len(ente["codigo_ibge"]) == 7:
        resposta["cruzamento_sugerido"] = cruzamento_sugerido(ente["codigo_ibge"])
    return resposta


def _populacao_das_linhas(
    linhas: list[dict[str, Any]], ente: dict[str, Any], ano: int, alertas: list[str]
) -> tuple[int | None, str]:
    for linha in linhas:
        populacao = linha.get("populacao")
        if isinstance(populacao, (int, float)) and populacao > 0:
            return int(populacao), f"população do próprio relatório, exercício {ano}"
    if ente.get("populacao") and ente.get("populacao_exercicio") == ano:
        return int(ente["populacao"]), f"população da lista de entes, exercício {ano}"
    alertas.append(
        "Sem população confiável do exercício na fonte: valores por "
        "habitante recusados, nunca estimados."
    )
    return None, "indisponível"


def _valor(linhas: list[dict[str, Any]], cod_conta: str, coluna: str) -> float | None:
    for linha in linhas:
        if linha.get("cod_conta") == cod_conta and linha.get("coluna") == coluna:
            return _numero(linha.get("valor"))
    return None


def _valor_e_percentual(
    linhas: list[dict[str, Any]], cod_conta: str
) -> tuple[float | None, float | None]:
    """Valor e percentual sobre a RCL ajustada de uma conta do RGF Anexo 06."""
    percentual = _valor(linhas, cod_conta, anexos.COL_PERCENTUAL_RCL)
    valor = None
    for linha in linhas:
        if linha.get("cod_conta") == cod_conta and linha.get("coluna") != anexos.COL_PERCENTUAL_RCL:
            valor = _numero(linha.get("valor"))
            break
    return valor, percentual


def _conferencia(
    nome: str, valor_a: float | None, rotulo_a: str, valor_b: float | None, rotulo_b: str
) -> dict[str, Any] | None:
    if valor_a is None or valor_b is None:
        return None
    diferenca = round(valor_a - valor_b, 2)
    return {
        "conferencia": nome,
        rotulo_a: valor_a,
        rotulo_b: valor_b,
        "diferenca": diferenca,
        "confere": abs(diferenca) <= 0.01,
    }


def _alertas_conferencias(conferencias: list[dict[str, Any]], alertas: list[str]) -> None:
    for conferencia in conferencias:
        if not conferencia["confere"]:
            alertas.append(
                f"Divergência entre anexos em {conferencia['conferencia']}: "
                f"diferença de R$ {conferencia['diferenca']:,.2f} entre os "
                "valores declarados. Mostrado como está na fonte; "
                "divergência não é, por si só, prova de irregularidade."
            )


def _funcoes_do_anexo02(
    linhas: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], float | None, list[str]]:
    """Funções (28 oficiais) e subfunções pela ordem do demonstrativo.

    O Anexo 02 mistura função e subfunção numa lista plana, com o mesmo
    cod_conta em tudo: a separação é pelo nome oficial da função, e as
    linhas seguintes até a próxima função são as subfunções dela.
    """
    por_conta: dict[str, dict[str, float | None]] = {}
    ordem: list[str] = []
    for linha in linhas:
        if linha.get("rotulo") != anexos.ROTULO_EXCETO_INTRA:
            continue
        conta = str(linha.get("conta") or "")
        coluna = str(linha.get("coluna") or "")
        if conta not in por_conta:
            por_conta[conta] = {}
            ordem.append(conta)
        por_conta[conta][coluna] = _numero(linha.get("valor"))

    total = por_conta.get(anexos.CONTA_TOTAL_FUNCAO, {}).get(anexos.COL_FUNCAO_LIQUIDADA)
    funcoes: dict[str, dict[str, Any]] = {}
    atual: str | None = None
    for conta in ordem:
        if conta in anexos.NOMES_FUNCOES:
            atual = conta
            valores = por_conta[conta]
            funcoes[conta] = {
                "codigo": anexos.CODIGO_FUNCAO[conta],
                "funcao": conta,
                "dotacao_inicial": valores.get(anexos.COL_FUNCAO_DOTACAO_INICIAL),
                "dotacao_atualizada": valores.get(anexos.COL_FUNCAO_DOTACAO),
                "empenhada": valores.get(anexos.COL_FUNCAO_EMPENHADA),
                "liquidada": valores.get(anexos.COL_FUNCAO_LIQUIDADA),
                "subfuncoes": [],
            }
        elif atual and not conta.startswith("DESPESAS (") and not conta.startswith("TOTAL"):
            valores = por_conta[conta]
            funcoes[atual]["subfuncoes"].append(
                {
                    "subfuncao": conta,
                    "empenhada": valores.get(anexos.COL_FUNCAO_EMPENHADA),
                    "liquidada": valores.get(anexos.COL_FUNCAO_LIQUIDADA),
                }
            )
    sem_registro = [nome for _c, nome in anexos.FUNCOES if nome not in funcoes]
    return funcoes, total, sem_registro


# -------------------------------------------------------------- panorama


def panorama_fiscal(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Raio-X do ente: receita, despesa por etapa, resultado, restos, funções."""
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    prep = _preparar_rreo(cliente, ente, ano, bimestre, hoje)
    metodo = (
        "RREO Anexos 01, 02 e 14 do período entregue, confirmado no extrato "
        "de entregas. Empenhado reserva, liquidado reconhece a entrega, "
        "pago é saída de caixa."
    )
    if not prep["situacao"]["entregue"]:
        return _resposta_nao_entregue(ente, prep, "RREO", cliente, metodo)

    codigo = int(ente["codigo_ibge"])
    falhas: list[str] = []
    balanco = cliente.rreo(codigo, prep["ano"], prep["bimestre"], prep["tipo_demonstrativo"], anexos.ANEXO_RREO_BALANCO)
    try:
        funcao_linhas = cliente.rreo(codigo, prep["ano"], prep["bimestre"], prep["tipo_demonstrativo"], anexos.ANEXO_RREO_FUNCAO)
    except ErroFonte as exc:
        funcao_linhas, falhas = [], [f"Anexo 02 (funções) indisponível: {exc}"]
    try:
        resumo = cliente.rreo(codigo, prep["ano"], prep["bimestre"], prep["tipo_demonstrativo"], anexos.ANEXO_RREO_RESUMO)
    except ErroFonte as exc:
        resumo, falhas = [], falhas + [f"Anexo 14 (resumo e mínimos) indisponível: {exc}"]

    periodo_nome = f"{prep['bimestre']}º bimestre de {prep['ano']}"
    resposta = _base_resposta(ente, prep, cliente, metodo, periodo_nome, falhas)
    resposta["bimestre"] = prep["bimestre"]
    resposta["tipo_demonstrativo"] = prep["tipo_demonstrativo"]
    alertas: list[str] = resposta["alertas"]
    if falhas:
        resposta["falhas_parciais"] = falhas
    if not balanco:
        alertas.append(
            "O extrato registra a entrega, mas o Anexo 01 voltou vazio na "
            "API. Nenhum número é apresentado; tente de novo mais tarde."
        )
        resposta["parcial"] = True
        return resposta

    populacao, populacao_origem = _populacao_das_linhas(balanco, ente, prep["ano"], alertas)
    receita_total = _valor(balanco, anexos.CONTA_RECEITA_TOTAL, anexos.COL_RECEITA_ATE_BIMESTRE)
    receita_excepto = _valor(balanco, anexos.CONTA_RECEITA_EXCETO_INTRA, anexos.COL_RECEITA_ATE_BIMESTRE)
    empenhada = _valor(balanco, anexos.CONTA_DESPESA_TOTAL, anexos.COL_EMPENHADA_ATE_BIMESTRE)
    liquidada = _valor(balanco, anexos.CONTA_DESPESA_TOTAL, anexos.COL_LIQUIDADA_ATE_BIMESTRE)
    paga = _valor(balanco, anexos.CONTA_DESPESA_TOTAL, anexos.COL_PAGA_ATE_BIMESTRE)
    liquidada_excepto = _valor(balanco, anexos.CONTA_DESPESA_EXCETO_INTRA, anexos.COL_LIQUIDADA_ATE_BIMESTRE)
    resultado = (
        round(receita_total - empenhada, 2)
        if receita_total is not None and empenhada is not None
        else None
    )
    resposta["populacao"] = populacao
    resposta["populacao_origem"] = populacao_origem
    resposta["receita_arrecadada"] = receita_total
    resposta["receita_exceto_intra_orcamentarias"] = receita_excepto
    resposta["despesa_empenhada"] = empenhada
    resposta["despesa_liquidada"] = liquidada
    resposta["despesa_paga"] = paga
    resposta["resultado_execucao"] = resultado
    resposta["resultado_leitura"] = (
        "Receita arrecadada menos despesa empenhada no período acumulado. "
        "Superávit de execução não é lucro; déficit de execução não é, por "
        "si só, irregularidade."
    )
    resposta["execucao_em_andamento"] = prep["ano"] == hoje.year and prep["bimestre"] < 6
    if resposta["execucao_em_andamento"]:
        alertas.append(
            "Exercício em andamento: os valores são acumulados até o "
            "bimestre, não o resultado final do ano."
        )

    if resumo:
        restos = {}
        for chave, conta in (
            ("processados", anexos.CONTA_RESTOS_PROCESSADOS),
            ("nao_processados", anexos.CONTA_RESTOS_NAO_PROCESSADOS),
            ("total", anexos.CONTA_RESTOS_TOTAL),
        ):
            restos[chave] = {
                "inscricao": _valor(resumo, conta, "Inscrição"),
                "cancelamento": _valor(resumo, conta, "Cancelamento Até o Bimestre"),
                "pagamento": _valor(resumo, conta, "Pagamento Até o Bimestre"),
                "saldo_a_pagar": _valor(resumo, conta, "Saldo a Pagar"),
            }
        resposta["restos_a_pagar"] = restos
        resposta["rcl"] = _valor(resumo, anexos.CONTA_RESUMO_RCL, anexos.COL_RESUMO_ATE_BIMESTRE)
        minimos = []
        for conta, nome_minimo in anexos.MINIMOS:
            valor = _valor(resumo, conta, anexos.COL_MINIMO_VALOR)
            if valor is None:
                continue
            minimos.append(
                {
                    "minimo": nome_minimo,
                    "valor_apurado": valor,
                    "percentual_minimo": _valor(resumo, conta, anexos.COL_MINIMO_PERCENTUAL),
                    "percentual_aplicado": _valor(resumo, conta, anexos.COL_MINIMO_APLICADO),
                }
            )
        if minimos:
            resposta["minimos_educacao_saude"] = minimos

    funcoes, total_funcao, _sem = _funcoes_do_anexo02(funcao_linhas)
    maiores = sorted(
        funcoes.values(),
        key=lambda f: f["liquidada"] if f["liquidada"] is not None else -1,
        reverse=True,
    )[:5]
    resposta["maiores_funcoes_liquidadas"] = [
        {
            "funcao": f["funcao"],
            "liquidada": f["liquidada"],
            "percentual_do_total_exceto_intra": _percentual(f["liquidada"], total_funcao),
            "por_habitante": _per_capita(f["liquidada"], populacao),
        }
        for f in maiores
    ]

    conferencias = []
    for conferencia in (
        _conferencia(
            "receita realizada (Anexo 01 × Anexo 14)",
            receita_total,
            "anexo_01",
            _valor(resumo, anexos.CONTA_RESUMO_RECEITAS, anexos.COL_RESUMO_ATE_BIMESTRE),
            "anexo_14",
        ),
        _conferencia(
            "despesa liquidada exceto intra (Anexo 01 × Anexo 02)",
            liquidada_excepto,
            "anexo_01",
            total_funcao,
            "anexo_02",
        ),
        _conferencia(
            "resultado da execução (calculado × superávit do Anexo 14)",
            resultado,
            "calculado",
            _valor(resumo, anexos.CONTA_RESUMO_SUPERAVIT, anexos.COL_RESUMO_ATE_BIMESTRE),
            "anexo_14",
        ),
    ):
        if conferencia:
            conferencias.append(conferencia)
    if conferencias:
        resposta["conferencias_entre_anexos"] = conferencias
        _alertas_conferencias(conferencias, alertas)
    return resposta


# --------------------------------------------------------------- receitas


def receitas_do_ente(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """De onde vem o dinheiro: própria × transferências, com participação."""
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    prep = _preparar_rreo(cliente, ente, ano, bimestre, hoje)
    metodo = (
        "RREO Anexo 01 (acumulado até o bimestre) para os grupos e Anexo 03 "
        "(últimos 12 meses) para o detalhe IPTU/ISS/FPM/ICMS/FUNDEB e a RCL. "
        "As duas bases são declaradas e os percentuais não se misturam."
    )
    if not prep["situacao"]["entregue"]:
        return _resposta_nao_entregue(ente, prep, "RREO", cliente, metodo)

    codigo = int(ente["codigo_ibge"])
    balanco = cliente.rreo(codigo, prep["ano"], prep["bimestre"], prep["tipo_demonstrativo"], anexos.ANEXO_RREO_BALANCO)
    falhas: list[str] = []
    try:
        rcl_linhas = cliente.rreo(codigo, prep["ano"], prep["bimestre"], prep["tipo_demonstrativo"], anexos.ANEXO_RREO_RCL)
    except ErroFonte as exc:
        rcl_linhas, falhas = [], [f"Anexo 03 (detalhe 12 meses e RCL) indisponível: {exc}"]

    periodo_nome = f"{prep['bimestre']}º bimestre de {prep['ano']}"
    resposta = _base_resposta(ente, prep, cliente, metodo, periodo_nome, falhas)
    resposta["bimestre"] = prep["bimestre"]
    resposta["tipo_demonstrativo"] = prep["tipo_demonstrativo"]
    alertas: list[str] = resposta["alertas"]
    if falhas:
        resposta["falhas_parciais"] = falhas
    if not balanco:
        alertas.append("O extrato registra a entrega, mas o Anexo 01 voltou vazio na API.")
        resposta["parcial"] = True
        return resposta

    total_excepto = _valor(balanco, anexos.CONTA_RECEITA_EXCETO_INTRA, anexos.COL_RECEITA_ATE_BIMESTRE)
    resposta["base_grupos"] = (
        f"acumulado até o {prep['bimestre']}º bimestre de {prep['ano']}, "
        "exceto receitas intra-orçamentárias"
    )
    resposta["receita_exceto_intra_orcamentarias"] = total_excepto
    resposta["receita_intra_orcamentarias"] = _valor(
        balanco, anexos.CONTA_RECEITA_INTRA, anexos.COL_RECEITA_ATE_BIMESTRE
    )
    grupos = []
    somas = {"propria": 0.0, "transferencias": 0.0, "capital": 0.0}
    for conta, nome_grupo, grupo in anexos.GRUPOS_RECEITA:
        valor = _valor(balanco, conta, anexos.COL_RECEITA_ATE_BIMESTRE)
        if valor is None:
            continue
        somas[grupo] += valor
        grupos.append(
            {
                "grupo": nome_grupo,
                "classificacao": grupo,
                "valor": valor,
                "percentual_do_total_exceto_intra": _percentual(valor, total_excepto),
            }
        )
    resposta["grupos"] = grupos
    resposta["resumo_propria_transferencias"] = {
        "receita_propria_e_outras_correntes": round(somas["propria"], 2),
        "transferencias_correntes_e_de_capital": round(somas["transferencias"], 2),
        "receitas_de_capital_demais": round(somas["capital"], 2),
        "percentual_transferencias": _percentual(somas["transferencias"], total_excepto),
        "leitura": (
            "Dependência de transferências é fato estrutural de município "
            "pequeno, não acusação de má gestão. Receita própria aqui soma "
            "tributária, contribuições, patrimonial, serviços e outras "
            "receitas correntes."
        ),
    }
    detalhe_transferencias = []
    for conta, nome_detalhe in anexos.DETALHE_TRANSFERENCIAS:
        valor = _valor(balanco, conta, anexos.COL_RECEITA_ATE_BIMESTRE)
        if valor is not None:
            detalhe_transferencias.append({"origem": nome_detalhe, "valor": valor})
    if detalhe_transferencias:
        resposta["transferencias_correntes_por_origem"] = detalhe_transferencias

    if rcl_linhas:
        detalhe = []
        for conta, nome_detalhe in anexos.DETALHE_12_MESES:
            valor = _valor(rcl_linhas, conta, anexos.COL_RCL_12_MESES)
            if valor is not None:
                detalhe.append({"item": nome_detalhe, "valor_12_meses": valor})
        resposta["detalhe_ultimos_12_meses"] = detalhe
        resposta["rcl_12_meses"] = _valor(rcl_linhas, anexos.CONTA_RCL, anexos.COL_RCL_12_MESES)
        resposta["rcl_ajustada_endividamento_12_meses"] = _valor(
            rcl_linhas, anexos.CONTA_RCL_AJUSTADA_ENDIVIDAMENTO, anexos.COL_RCL_12_MESES
        )
        resposta["rcl_ajustada_pessoal_12_meses"] = _valor(
            rcl_linhas, anexos.CONTA_RCL_AJUSTADA_PESSOAL, anexos.COL_RCL_12_MESES
        )
    elif not falhas:
        alertas.append(
            "Anexo 03 voltou vazio: detalhe de 12 meses e RCL indisponíveis "
            "neste período, sem substituir por estimativa."
        )
        resposta["parcial"] = True
    return resposta


# ------------------------------------------- dependência de transferências

# Detalhe dos últimos 12 meses (Anexo 03), separado por natureza: a
# participação de cada item é só entre os itens detalhados da mesma
# natureza, nunca sobre a receita total — a soma das linhas detalhadas
# não é a receita do ente, e as duas bases não se misturam.
DETALHE_12_MESES_TRANSFERENCIAS = [
    ("RREO3CotaParteDoFPM", "Cota-parte do FPM (União)"),
    ("RREO3CotaParteDoICMS", "Cota-parte do ICMS (estado)"),
    ("RREO3CotaParteDoIPVA", "Cota-parte do IPVA (estado)"),
    ("RREO3TransferenciasDoFUNDEB", "Transferências do FUNDEB"),
    ("RREO3OutrasTransferenciasCorrentes", "Outras transferências correntes"),
]
DETALHE_12_MESES_IMPOSTOS_PROPRIOS = [
    ("IPTULiquidoExcetoTransferenciasEFUNDEB", "IPTU"),
    ("ISSLiquidoExcetoTransferenciasEFUNDEB", "ISS"),
    ("ITBILiquidoExcetoTransferenciasEFUNDEB", "ITBI"),
    ("IRRFLiquidoExcetoTransferenciasEFUNDEB", "IRRF"),
]


def dependencia_transferencias(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Quanto da receita vem de transferências, com a receita própria ao lado.

    Percentual só com recorte comparável: numerador e denominador do mesmo
    anexo, do mesmo período entregue e da mesma base (exceto
    intra-orçamentárias). Conta ausente, total ausente ou não positivo
    recusa o percentual afetado e declara o motivo, mantendo os valores
    absolutos — ausência nunca vira zero nem percentual estimado. O
    detalhe de FPM/ICMS/IPVA/FUNDEB é dos últimos 12 meses (Anexo 03),
    base diferente da do acumulado do Anexo 01: participação ali é só
    entre as linhas detalhadas, declarada como tal.
    """
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    if bimestre and not 1 <= bimestre <= 6:
        return {
            "erro": "Bimestre fora do intervalo: use de 1 a 6 (ou 0 para o último entregue).",
            "fonte": montar_fonte(),
        }
    if ano and ano > hoje.year:
        return {
            "erro": f"Exercício {ano} ainda não começou; o ano corrente é {hoje.year}.",
            "fonte": montar_fonte(),
        }
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    prep = _preparar_rreo(cliente, ente, ano, bimestre, hoje)
    metodo = (
        "RREO Anexo 01 (acumulado até o bimestre, exceto receitas "
        "intra-orçamentárias) para a dependência: transferências "
        "correntes e de capital sobre a receita exceto intra do mesmo "
        "período entregue, com a receita própria (tributária, "
        "contribuições, patrimonial, serviços e outras correntes) ao "
        "lado. Percentual só quando numerador e denominador são do "
        "mesmo recorte; conta ausente ou total não positivo recusa o "
        "percentual e declara o motivo. Detalhe FPM/ICMS/IPVA/FUNDEB e "
        "IPTU/ISS/ITBI/IRRF do Anexo 03, últimos 12 meses, base "
        "declarada e separada: participação só entre as linhas "
        "detalhadas da mesma natureza, nunca sobre a receita total."
    )
    if not prep["situacao"]["entregue"]:
        return _resposta_nao_entregue(ente, prep, "RREO", cliente, metodo)

    codigo = int(ente["codigo_ibge"])
    balanco = cliente.rreo(
        codigo, prep["ano"], prep["bimestre"], prep["tipo_demonstrativo"],
        anexos.ANEXO_RREO_BALANCO,
    )
    falhas: list[str] = []
    try:
        rcl_linhas = cliente.rreo(
            codigo, prep["ano"], prep["bimestre"], prep["tipo_demonstrativo"],
            anexos.ANEXO_RREO_RCL,
        )
    except ErroFonte as exc:
        rcl_linhas, falhas = [], [
            f"Anexo 03 (detalhe FPM/ICMS/FUNDEB de 12 meses) indisponível: {exc}"
        ]

    periodo_nome = f"{prep['bimestre']}º bimestre de {prep['ano']}"
    resposta = _base_resposta(ente, prep, cliente, metodo, periodo_nome, falhas)
    resposta["bimestre"] = prep["bimestre"]
    resposta["tipo_demonstrativo"] = prep["tipo_demonstrativo"]
    resposta["execucao_em_andamento"] = (
        prep["ano"] == hoje.year and prep["bimestre"] < 6
    )
    alertas: list[str] = resposta["alertas"]
    if falhas:
        resposta["falhas_parciais"] = falhas
        resposta["parcial"] = True
    if resposta["execucao_em_andamento"]:
        alertas.append(
            "Exercício em andamento: valores acumulados até o bimestre, "
            "não o resultado final do ano; a composição da receita muda "
            "ao longo do ano."
        )
    if not balanco:
        alertas.append(
            "O extrato registra a entrega, mas o Anexo 01 voltou vazio na "
            "API. Nenhum percentual é apresentado; tente de novo mais tarde."
        )
        resposta["parcial"] = True
        return resposta

    populacao, populacao_origem = _populacao_das_linhas(
        balanco, ente, prep["ano"], alertas
    )
    resposta["populacao"] = populacao
    resposta["populacao_origem"] = populacao_origem
    resposta["base"] = (
        f"acumulado até o {prep['bimestre']}º bimestre de {prep['ano']}, "
        "exceto receitas intra-orçamentárias (RREO Anexo 01)"
    )

    total = _valor(
        balanco, anexos.CONTA_RECEITA_EXCETO_INTRA, anexos.COL_RECEITA_ATE_BIMESTRE
    )
    motivos: list[str] = []
    if total is None:
        motivos.append(
            "receita exceto intra-orçamentárias não consta no Anexo 01 "
            "deste período: sem denominador do mesmo recorte, nenhum "
            "percentual sobre a receita é calculado"
        )
    elif total <= 0:
        motivos.append(
            "receita exceto intra-orçamentárias não positiva no período: "
            "percentual sobre ela não tem leitura, recusado"
        )
    denominador_ok = total is not None and total > 0

    def percentual_recorte(valor: float | None) -> float | None:
        return _percentual(valor, total) if denominador_ok else None

    valores: dict[str, float | None] = {}
    composicao: list[dict[str, Any]] = []
    grupos_sem_registro: list[str] = []
    for conta, nome_grupo, grupo in anexos.GRUPOS_RECEITA:
        valor = _valor(balanco, conta, anexos.COL_RECEITA_ATE_BIMESTRE)
        valores[conta] = valor
        if valor is None:
            grupos_sem_registro.append(nome_grupo)
            continue
        composicao.append(
            {
                "componente": nome_grupo,
                "classificacao": grupo,
                "valor": valor,
                "percentual_do_total_exceto_intra": percentual_recorte(valor),
                "por_habitante": _per_capita(valor, populacao),
            }
        )
    resposta["composicao"] = composicao
    if grupos_sem_registro:
        resposta["grupos_sem_registro"] = grupos_sem_registro

    def soma_grupos(grupo: str) -> tuple[float | None, list[str]]:
        contas = [
            (conta, nome_grupo)
            for conta, nome_grupo, classificacao in anexos.GRUPOS_RECEITA
            if classificacao == grupo
        ]
        ausentes = [nome_grupo for conta, nome_grupo in contas if valores[conta] is None]
        presentes = [valores[conta] for conta, _n in contas if valores[conta] is not None]
        soma = round(sum(presentes), 2) if presentes else None
        return soma, ausentes

    propria_soma, propria_ausentes = soma_grupos("propria")
    capital_soma, capital_ausentes = soma_grupos("capital")
    transf_correntes = valores.get("TransferenciasCorrentes")
    transf_capital = valores.get("TransferenciasDeCapital")
    if transf_correntes is None:
        motivos.append(
            "transferências correntes não constam no Anexo 01 deste "
            "período: dependência total recusada, sem tratar ausência "
            "como zero"
        )
    if transf_capital is None:
        motivos.append(
            "transferências de capital não constam no Anexo 01 deste "
            "período: dependência total recusada, sem tratar ausência "
            "como zero"
        )
    if propria_ausentes:
        motivos.append(
            "grupos da receita própria sem registro no período ("
            + ", ".join(propria_ausentes)
            + "): a soma mostrada é só dos grupos presentes e o "
            "percentual da receita própria é recusado"
        )
    transf_total = (
        round(transf_correntes + transf_capital, 2)
        if transf_correntes is not None and transf_capital is not None
        else None
    )
    percentual_dependencia = percentual_recorte(transf_total)
    resposta["resumo"] = {
        "receita_exceto_intra_orcamentarias": total,
        "transferencias_correntes": transf_correntes,
        "percentual_transferencias_correntes": percentual_recorte(transf_correntes),
        "transferencias_de_capital": transf_capital,
        "percentual_transferencias_de_capital": percentual_recorte(transf_capital),
        "transferencias_total": transf_total,
        "percentual_dependencia_transferencias": percentual_dependencia,
        "transferencias_por_habitante": _per_capita(transf_total, populacao),
        "receita_propria_soma_grupos_presentes": propria_soma,
        "percentual_receita_propria": (
            percentual_recorte(propria_soma) if not propria_ausentes else None
        ),
        "receita_propria_por_habitante": (
            _per_capita(propria_soma, populacao) if not propria_ausentes else None
        ),
        "receitas_de_capital_demais_soma_grupos_presentes": capital_soma,
        "leitura": (
            "De cada R$ 100 de receita (exceto intra-orçamentárias) no "
            "período, o percentual de dependência é quanto veio de "
            "transferências de outros entes, e o da receita própria é "
            "quanto o próprio ente arrecadou. Dependência de "
            "transferências é fato estrutural, sobretudo de município "
            "pequeno, não acusação de má gestão: FPM e cota-parte do "
            "ICMS são repartição constitucional de receita, e o FUNDEB "
            "é redistribuição vinculada à educação — não são favor "
            "discricionário de outro governo. Este recorte não separa "
            "convênios voluntários dentro das demais transferências."
        ),
    }
    if percentual_dependencia is not None and percentual_dependencia > 100:
        alertas.append(
            "Transferências acima da receita exceto intra do período "
            f"({percentual_dependencia}%): possível quando outros "
            "componentes da receita são negativos (deduções). Mostrado "
            "como está na fonte, com os valores absolutos ao lado."
        )
    if transf_total is not None and transf_total < 0:
        alertas.append(
            "Transferências líquidas negativas no período (deduções "
            "superam os repasses nas linhas do demonstrativo): o "
            "percentual é mostrado com os valores absolutos, sem "
            "tratar negativo como erro."
        )

    # Origem das transferências correntes, no mesmo recorte do Anexo 01.
    origens: list[dict[str, Any]] = []
    soma_origens = 0.0
    for conta, nome_origem in anexos.DETALHE_TRANSFERENCIAS:
        valor = _valor(balanco, conta, anexos.COL_RECEITA_ATE_BIMESTRE)
        if valor is None:
            continue
        soma_origens += valor
        origens.append(
            {
                "origem": nome_origem,
                "valor": valor,
                "percentual_das_transferencias_correntes": _percentual(
                    valor, transf_correntes
                )
                if transf_correntes is not None and transf_correntes > 0
                else None,
                "percentual_do_total_exceto_intra": percentual_recorte(valor),
            }
        )
    if origens and transf_correntes is not None:
        residuo = round(transf_correntes - soma_origens, 2)
        tolerancia = max(0.01, abs(transf_correntes) * 0.001)
        if residuo > tolerancia:
            origens.append(
                {
                    "origem": "Origens não detalhadas nas linhas retornadas",
                    "valor": residuo,
                    "percentual_das_transferencias_correntes": _percentual(
                        residuo, transf_correntes
                    )
                    if transf_correntes > 0
                    else None,
                    "percentual_do_total_exceto_intra": percentual_recorte(residuo),
                }
            )
        elif residuo < -tolerancia:
            alertas.append(
                "A soma das origens detalhadas supera as transferências "
                f"correntes em R$ {-residuo:,.2f} no mesmo recorte. "
                "Mostrado como está na fonte; divergência não é, por si "
                "só, prova de irregularidade."
            )
            for origem in origens:
                origem["percentual_das_transferencias_correntes"] = None
    if origens:
        resposta["transferencias_correntes_por_origem"] = origens
    elif transf_correntes is not None:
        alertas.append(
            "Detalhe de origem das transferências correntes não consta "
            "nas linhas retornadas do Anexo 01; só o total é mostrado, "
            "sem estimar a origem."
        )

    # Conferência: soma dos grupos presentes contra o denominador.
    soma_todos = round(
        sum(v for v in valores.values() if v is not None), 2
    ) if any(v is not None for v in valores.values()) else None
    if total is not None and soma_todos is not None:
        conferencia = {
            "conferencia": "soma dos grupos de receita × receita exceto intra (Anexo 01)",
            "soma_dos_grupos_presentes": soma_todos,
            "receita_exceto_intra": total,
            "diferenca": round(soma_todos - total, 2),
            "grupos_sem_registro": grupos_sem_registro,
        }
        conferencia["confere"] = (
            not grupos_sem_registro and abs(conferencia["diferenca"]) <= 0.01
        )
        resposta["conferencias"] = [conferencia]
        if not grupos_sem_registro and not conferencia["confere"]:
            alertas.append(
                "Soma dos grupos de receita diverge da receita exceto "
                f"intra em R$ {conferencia['diferenca']:,.2f} no mesmo "
                "anexo. Mostrado como está na fonte."
            )

    resposta["comparabilidade"] = {
        "comparavel": percentual_dependencia is not None,
        "motivos_recusa_percentual": motivos,
        "criterio": (
            "Percentual só com numerador e denominador do mesmo recorte: "
            "mesmo anexo (RREO Anexo 01), mesmo período entregue "
            "confirmado no extrato e mesma base exceto "
            "intra-orçamentárias, com as contas presentes e denominador "
            "positivo. Fora disso, o percentual afetado é recusado com "
            "motivo e os valores absolutos seguem com a base declarada."
        ),
    }
    if motivos:
        alertas.append(
            "Percentual recusado onde o recorte não é comparável: "
            + "; ".join(motivos)
            + "."
        )
        resposta["parcial"] = True

    # Detalhe de 12 meses (Anexo 03): base separada, declarada.
    if rcl_linhas:
        detalhe: list[dict[str, Any]] = []
        sem_registro_12: list[str] = []
        somas_12: dict[str, float | None] = {}
        for natureza, itens in (
            ("transferencia", DETALHE_12_MESES_TRANSFERENCIAS),
            ("imposto_proprio", DETALHE_12_MESES_IMPOSTOS_PROPRIOS),
        ):
            lidos: list[tuple[str, float]] = []
            for conta, nome_item in itens:
                valor = _valor(rcl_linhas, conta, anexos.COL_RCL_12_MESES)
                if valor is None:
                    sem_registro_12.append(nome_item)
                else:
                    lidos.append((nome_item, valor))
            soma = round(sum(v for _n, v in lidos), 2) if lidos else None
            somas_12[natureza] = soma
            for nome_item, valor in lidos:
                detalhe.append(
                    {
                        "item": nome_item,
                        "natureza": natureza,
                        "valor_12_meses": valor,
                        "participacao_entre_as_linhas_detalhadas_da_natureza": (
                            _percentual(valor, soma)
                            if soma is not None and soma > 0
                            else None
                        ),
                    }
                )
        if detalhe:
            resposta["detalhe_ultimos_12_meses"] = detalhe
        if sem_registro_12:
            resposta["itens_sem_registro_12_meses"] = sem_registro_12
        soma_transf_12 = somas_12.get("transferencia")
        soma_impostos_12 = somas_12.get("imposto_proprio")
        razao = (
            round(soma_transf_12 / soma_impostos_12, 2)
            if soma_transf_12 is not None
            and soma_impostos_12 is not None
            and soma_impostos_12 > 0
            else None
        )
        resposta["resumo_ultimos_12_meses"] = {
            "base": (
                "últimos 12 meses até o bimestre (RREO Anexo 03), linhas "
                "detalhadas do demonstrativo; não é a receita total nem "
                "se mistura com o acumulado do Anexo 01"
            ),
            "soma_transferencias_detalhadas": soma_transf_12,
            "soma_impostos_proprios_detalhados": soma_impostos_12,
            "transferencias_detalhadas_por_real_de_imposto_proprio_detalhado": razao,
            "rcl_12_meses": _valor(
                rcl_linhas, anexos.CONTA_RCL, anexos.COL_RCL_12_MESES
            ),
            "leitura": (
                "A razão compara só as linhas detalhadas no Anexo 03 "
                "(FPM, ICMS, IPVA, FUNDEB e outras transferências "
                "correntes contra IPTU, ISS, ITBI e IRRF), nos mesmos "
                "12 meses. Item sem registro fica fora da soma e é "
                "declarado; a soma das linhas detalhadas não é a "
                "receita do ente."
            ),
        }
    elif not falhas:
        alertas.append(
            "Anexo 03 voltou vazio: detalhe FPM/ICMS/FUNDEB de 12 meses "
            "indisponível neste período, sem substituir por estimativa."
        )
        resposta["parcial"] = True
    return resposta


# --------------------------------------------- dinheiro federal na cidade

# Critérios de comparabilidade do confronto com o recorte do Portal da
# Transparência, escritos antes de qualquer número: o lado do SICONFI é
# a transferência corrente da União e de suas entidades que o ente
# declara ter recebido (receita realizada, acumulado até o bimestre,
# RREO Anexo 01). Só confronta com recorte do portal da mesma natureza,
# do mesmo destino (o orçamento do ente), da mesma etapa (pago/repassado)
# e do mesmo período acumulado. Convênio e emenda são subconjuntos;
# gasto federal no território inclui pagamento direto a beneficiários e
# órgãos federais, que não entra no orçamento do ente; transferência de
# capital não tem origem detalhada provada nesta fonte. Fora dos
# critérios: comparavel false, motivos declarados e nenhum campo de
# diferença — os valores absolutos dos dois lados seguem apresentados,
# cada um com o seu recorte. Este servidor não chama o irmão: o valor
# do portal vem de quem consulta, declarado como informado.
RECORTES_PORTAL_RECUSADOS = {
    "convenios": (
        "convênios são um subconjunto dos repasses federais ao ente (com "
        "contrapartida e execução que pode atravessar exercícios); o "
        "SICONFI declara o total das transferências correntes da União, "
        "sem separar convênios — subconjunto não confronta com total"
    ),
    "emendas": (
        "emendas são um subconjunto dos repasses federais e parte do "
        "valor indicado ou empenhado pode nem chegar ao ente no período; "
        "o SICONFI declara o total recebido da União, sem separar "
        "emendas — subconjunto não confronta com total"
    ),
    "transferencias_constitucionais": (
        "transferências constitucionais (como o FPM) são um subconjunto "
        "das transferências correntes da União declaradas pelo ente, que "
        "também incluem repasses legais e voluntários — subconjunto não "
        "confronta com total"
    ),
    "fpm": (
        "o FPM é um subconjunto das transferências correntes da União "
        "declaradas pelo ente — subconjunto não confronta com total"
    ),
    "transferencias_correntes_e_capital_ao_ente": (
        "o recorte do portal soma transferências de capital, mas nesta "
        "fonte a origem das transferências de capital não é detalhada "
        "de forma provada; o lado do SICONFI é só o das correntes da "
        "União — naturezas diferentes não confrontam"
    ),
    "transferencias_ao_ente": (
        "o recorte do portal não declara a natureza (correntes, capital "
        "ou as duas); sem essa declaração não dá para saber se é o "
        "mesmo universo das transferências correntes da União do SICONFI"
    ),
    "gasto_federal_no_municipio": (
        "gasto federal no território do município inclui pagamento "
        "direto a beneficiários, empresas e órgãos federais, que não "
        "entra no orçamento do ente; o SICONFI só enxerga o que o ente "
        "declara ter recebido — universos diferentes não confrontam"
    ),
    "gasto_federal_no_territorio": (
        "gasto federal no território inclui pagamento direto a "
        "beneficiários, empresas e órgãos federais, que não entra no "
        "orçamento do ente; o SICONFI só enxerga o que o ente declara "
        "ter recebido — universos diferentes não confrontam"
    ),
    "beneficios_diretos": (
        "benefícios pagos diretamente a pessoas não entram no orçamento "
        "do ente; o SICONFI só enxerga o que o ente declara ter "
        "recebido — universos diferentes não confrontam"
    ),
}
RECORTE_PORTAL_COMPARAVEL = "transferencias_correntes_ao_ente"
ETAPAS_PORTAL_COMPARAVEIS = {"pago", "repassado", "recebido"}
ETAPAS_PORTAL_RECUSADAS = {
    "empenhado": "empenhado é reserva orçamentária da União, não repasse recebido pelo ente",
    "liquidado": "liquidado reconhece a entrega do lado federal, mas ainda não é o repasse recebido que o ente declara como receita realizada",
    "indicado": "valor indicado (emenda) não é repasse recebido pelo ente",
    "previsto": "valor previsto ou autorizado não é repasse recebido pelo ente",
    "autorizado": "valor previsto ou autorizado não é repasse recebido pelo ente",
}
DESTINOS_PORTAL_RECUSADOS = {
    "municipio": "destino declarado como o município/território, não o orçamento do ente",
    "territorio": "destino declarado como o território, não o orçamento do ente",
    "beneficiarios": "destino declarado como beneficiários, não o orçamento do ente",
    "pessoas": "destino declarado como pessoas, não o orçamento do ente",
    "empresas": "destino declarado como empresas, não o orçamento do ente",
}


def _chave_recorte(texto: str) -> str:
    return _normalizar(texto).replace(" ", "_").replace("-", "_")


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
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Dinheiro federal declarado pelo ente, com confronto honesto.

    Lado do SICONFI: transferências correntes da União e de suas
    entidades que o ente declara ter recebido (RREO Anexo 01, acumulado
    até o bimestre), percentual da receita e por habitante, origem das
    demais transferências correntes ao lado, transferências de capital
    com origem não detalhada declarada e detalhe de 12 meses do Anexo
    03 (FPM federal; FUNDEB de origem mista, nunca contado como
    federal) em base separada.

    Confronto opcional com um valor do Portal da Transparência
    informado por quem consulta (este servidor não chama o irmão):
    diferença só quando os recortes são comparáveis pelos critérios
    escritos — mesma natureza (transferências correntes ao ente),
    mesmo destino (orçamento do ente), mesma etapa (pago/repassado) e
    mesmo período acumulado, com a fonte do valor declarada. Fora
    disso, ``comparavel: false``, motivos declarados e nenhum campo
    de diferença.
    """
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    if bimestre and not 1 <= bimestre <= 6:
        return {
            "erro": "Bimestre fora do intervalo: use de 1 a 6 (ou 0 para o último entregue).",
            "fonte": montar_fonte(),
        }
    if bimestre_portal and not 1 <= bimestre_portal <= 6:
        return {
            "erro": "Bimestre do recorte do portal fora do intervalo: use de 1 a 6 (ano inteiro é o bimestre 6).",
            "fonte": montar_fonte(),
        }
    if ano and ano > hoje.year:
        return {
            "erro": f"Exercício {ano} ainda não começou; o ano corrente é {hoje.year}.",
            "fonte": montar_fonte(),
        }
    if valor_portal is not None and (
        not math.isfinite(valor_portal) or valor_portal < 0
    ):
        return {
            "erro": "Valor do portal inválido: informe um valor maior ou igual a zero, em reais.",
            "fonte": montar_fonte(),
        }
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    prep = _preparar_rreo(cliente, ente, ano, bimestre, hoje)
    metodo = (
        "RREO Anexo 01 (acumulado até o bimestre, exceto receitas "
        "intra-orçamentárias): transferências correntes da União e de "
        "suas entidades declaradas pelo ente como receita realizada, "
        "com percentual da receita exceto intra e por habitante "
        "(população do próprio relatório). Transferências de capital "
        "entram só como total, com a origem não detalhada declarada. "
        "Detalhe do Anexo 03 (últimos 12 meses, base separada): FPM "
        "como repasse federal constitucional e FUNDEB como origem "
        "mista, nunca contado como federal. O confronto com um valor "
        "do Portal da Transparência informado por quem consulta só "
        "calcula diferença com recortes comparáveis: mesma natureza "
        "(transferências correntes ao ente), mesmo destino (orçamento "
        "do ente), mesma etapa (pago/repassado) e mesmo período "
        "acumulado, com a fonte do valor declarada. Este servidor não "
        "chama o conector irmão."
    )
    criterio = (
        "Comparável só quando os dois lados medem a mesma coisa: "
        "transferências correntes da União repassadas ao orçamento do "
        "ente e declaradas por ele como receita realizada, no mesmo "
        "exercício e no mesmo acumulado até o bimestre, com a fonte do "
        "valor do portal declarada. Convênio, emenda e transferência "
        "constitucional são subconjuntos; gasto federal no território "
        "e benefício direto não entram no orçamento do ente; empenhado "
        "e liquidado não são repasse recebido; capital não tem origem "
        "detalhada provada nesta fonte. Fora dos critérios, nenhum "
        "campo de diferença é calculado."
    )
    if not prep["situacao"]["entregue"]:
        resposta = _resposta_nao_entregue(ente, prep, "RREO", cliente, metodo)
        resposta["comparavel"] = False
        resposta["comparabilidade"] = {
            "comparavel": False,
            "motivos_recusa": [
                "o período não foi entregue pelo ente: sem o lado do "
                "SICONFI, nenhum confronto é calculado e a ausência "
                "nunca vira zero"
            ],
            "criterio": criterio,
        }
        return resposta

    codigo = int(ente["codigo_ibge"])
    balanco = cliente.rreo(
        codigo, prep["ano"], prep["bimestre"], prep["tipo_demonstrativo"],
        anexos.ANEXO_RREO_BALANCO,
    )
    falhas: list[str] = []
    try:
        rcl_linhas = cliente.rreo(
            codigo, prep["ano"], prep["bimestre"], prep["tipo_demonstrativo"],
            anexos.ANEXO_RREO_RCL,
        )
    except ErroFonte as exc:
        rcl_linhas, falhas = [], [
            f"Anexo 03 (detalhe FPM/FUNDEB de 12 meses) indisponível: {exc}"
        ]

    periodo_nome = f"{prep['bimestre']}º bimestre de {prep['ano']}"
    resposta = _base_resposta(ente, prep, cliente, metodo, periodo_nome, falhas)
    resposta["bimestre"] = prep["bimestre"]
    resposta["tipo_demonstrativo"] = prep["tipo_demonstrativo"]
    resposta["execucao_em_andamento"] = (
        prep["ano"] == hoje.year and prep["bimestre"] < 6
    )
    alertas: list[str] = resposta["alertas"]
    if falhas:
        resposta["falhas_parciais"] = falhas
        resposta["parcial"] = True
    if resposta["execucao_em_andamento"]:
        alertas.append(
            "Exercício em andamento: valores acumulados até o bimestre, "
            "não o resultado final do ano."
        )
    if not balanco:
        alertas.append(
            "O extrato registra a entrega, mas o Anexo 01 voltou vazio na "
            "API. Nenhum confronto é calculado; tente de novo mais tarde."
        )
        resposta["parcial"] = True
        resposta["comparavel"] = False
        resposta["comparabilidade"] = {
            "comparavel": False,
            "motivos_recusa": [
                "o Anexo 01 voltou vazio: sem o lado do SICONFI, nenhum "
                "confronto é calculado"
            ],
            "criterio": criterio,
        }
        return resposta

    populacao, populacao_origem = _populacao_das_linhas(
        balanco, ente, prep["ano"], alertas
    )
    resposta["populacao"] = populacao
    resposta["populacao_origem"] = populacao_origem
    base = (
        f"acumulado até o {prep['bimestre']}º bimestre de {prep['ano']}, "
        "exceto receitas intra-orçamentárias (RREO Anexo 01)"
    )
    resposta["base"] = base

    total = _valor(
        balanco, anexos.CONTA_RECEITA_EXCETO_INTRA, anexos.COL_RECEITA_ATE_BIMESTRE
    )
    transf_correntes = _valor(
        balanco, "TransferenciasCorrentes", anexos.COL_RECEITA_ATE_BIMESTRE
    )
    uniao = _valor(
        balanco,
        "TransferenciasCorrentesDaUniaoEDeSuasEntidades",
        anexos.COL_RECEITA_ATE_BIMESTRE,
    )
    transf_capital = _valor(
        balanco, "TransferenciasDeCapital", anexos.COL_RECEITA_ATE_BIMESTRE
    )
    denominador_ok = total is not None and total > 0

    def percentual_receita(valor: float | None) -> float | None:
        return _percentual(valor, total) if denominador_ok else None

    # Composição: cada linha com a sua base declarada; percentual só
    # dentro da mesma base do Anexo 01.
    composicao: list[dict[str, Any]] = []
    classificacoes_origem = {
        "TransferenciasCorrentesDaUniaoEDeSuasEntidades": "federal_declarado",
        "TransferenciasCorrentesDosEstadosEDoDistritoFederalEDeSuasEntidades": (
            "estadual_declarado"
        ),
    }
    for conta, nome_origem in anexos.DETALHE_TRANSFERENCIAS:
        valor = _valor(balanco, conta, anexos.COL_RECEITA_ATE_BIMESTRE)
        if valor is None:
            continue
        composicao.append(
            {
                "componente": nome_origem,
                "classificacao": classificacoes_origem.get(conta, "outra_origem"),
                "valor": valor,
                "base": base,
                "percentual_do_total_exceto_intra": percentual_receita(valor),
                "por_habitante": _per_capita(valor, populacao),
            }
        )
    if transf_capital is not None:
        composicao.append(
            {
                "componente": "Transferências de capital (total, origem não detalhada)",
                "classificacao": "capital_origem_nao_detalhada",
                "valor": transf_capital,
                "base": base,
                "percentual_do_total_exceto_intra": percentual_receita(transf_capital),
                "por_habitante": _per_capita(transf_capital, populacao),
            }
        )
        alertas.append(
            "Transferências de capital entram só como total: a origem "
            "(União, estados ou outra) não é detalhada de forma provada "
            "nesta fonte, então nenhuma parte delas é contada como "
            "dinheiro federal declarado."
        )

    fpm_12 = fundeb_12 = None
    if rcl_linhas:
        fpm_12 = _valor(
            rcl_linhas, "RREO3CotaParteDoFPM", anexos.COL_RCL_12_MESES
        )
        fundeb_12 = _valor(
            rcl_linhas, "RREO3TransferenciasDoFUNDEB", anexos.COL_RCL_12_MESES
        )
        base_12 = "últimos 12 meses até o bimestre (RREO Anexo 03)"
        if fpm_12 is not None:
            composicao.append(
                {
                    "componente": "Cota-parte do FPM (União)",
                    "classificacao": "federal_constitucional_detalhe_12_meses",
                    "valor": fpm_12,
                    "base": base_12,
                    "percentual_do_total_exceto_intra": None,
                    "por_habitante": None,
                }
            )
        if fundeb_12 is not None:
            composicao.append(
                {
                    "componente": "Transferências do FUNDEB (origem mista)",
                    "classificacao": "origem_mista_nao_contado_como_federal",
                    "valor": fundeb_12,
                    "base": base_12,
                    "percentual_do_total_exceto_intra": None,
                    "por_habitante": None,
                }
            )
            alertas.append(
                "FUNDEB é redistribuição de origem mista (impostos "
                "estaduais e municipais, com complementação federal que "
                "este recorte não separa): nunca é contado como dinheiro "
                "federal declarado."
            )
    elif not falhas:
        alertas.append(
            "Anexo 03 voltou vazio: detalhe FPM/FUNDEB de 12 meses "
            "indisponível neste período, sem substituir por estimativa."
        )
        resposta["parcial"] = True
    resposta["composicao"] = composicao

    resposta["resumo"] = {
        "receita_exceto_intra_orcamentarias": total,
        "transferencias_correntes_total": transf_correntes,
        "transferencias_correntes_da_uniao_declaradas": uniao,
        "percentual_uniao_na_receita_exceto_intra": percentual_receita(uniao),
        "percentual_uniao_nas_transferencias_correntes": (
            _percentual(uniao, transf_correntes)
            if uniao is not None
            and transf_correntes is not None
            and transf_correntes > 0
            else None
        ),
        "uniao_por_habitante": _per_capita(uniao, populacao),
        "transferencias_de_capital_total_origem_nao_detalhada": transf_capital,
        "fpm_ultimos_12_meses": fpm_12,
        "fundeb_ultimos_12_meses_origem_mista": fundeb_12,
        "leitura": (
            "O dinheiro federal declarado é o que o ente registra ter "
            "recebido da União e de suas entidades como transferência "
            "corrente no período — FPM e demais repasses constitucionais "
            "e legais são repartição de receita, não favor "
            "discricionário. Gasto federal direto no território "
            "(benefícios a pessoas, órgãos federais, contratos pagos a "
            "empresas) não passa pelo orçamento do ente e não aparece "
            "aqui; quem enxerga esse lado é o conector irmão do Portal "
            "da Transparência."
        ),
    }
    if uniao is None:
        alertas.append(
            "Transferências correntes da União não constam nas linhas "
            "retornadas do Anexo 01: o dinheiro federal declarado fica "
            "indisponível neste período, sem tratar ausência como zero."
        )
        resposta["parcial"] = True
    if not denominador_ok:
        alertas.append(
            "Receita exceto intra-orçamentárias ausente ou não positiva "
            "no período: percentuais sobre a receita recusados, com os "
            "valores absolutos mantidos."
        )
        resposta["parcial"] = True

    # Confronto com o recorte do portal informado por quem consulta.
    motivos: list[str] = []
    if valor_portal is None:
        motivos.append(
            "valor do Portal da Transparência não informado: sem o "
            "outro lado, nenhum confronto é calculado — obtenha o "
            "recorte no conector irmão e informe valor, natureza, "
            "período, etapa, destino e fonte"
        )
    else:
        resposta["recorte_portal_informado"] = {
            "valor": round(valor_portal, 2),
            "recorte": recorte_portal or None,
            "ano": ano_portal or None,
            "bimestre_acumulado": bimestre_portal or None,
            "etapa": etapa_portal or None,
            "destino": destino_portal or None,
            "fonte_declarada": fonte_portal or None,
            "nota": (
                "Valor informado por quem consulta, não verificado por "
                "este servidor, que não chama o conector irmão."
            ),
        }
        recorte = _chave_recorte(recorte_portal)
        if not recorte:
            motivos.append(
                "natureza do recorte do portal não declarada (informe "
                "recorte_portal; o comparável é "
                "'transferencias_correntes_ao_ente')"
            )
        elif recorte in RECORTES_PORTAL_RECUSADOS:
            motivos.append(RECORTES_PORTAL_RECUSADOS[recorte])
        elif recorte != RECORTE_PORTAL_COMPARAVEL:
            motivos.append(
                f"recorte do portal não reconhecido ({recorte_portal!r}): "
                "o comparável é 'transferencias_correntes_ao_ente'; "
                "convênios, emendas, constitucionais e gasto no "
                "território são recortes diferentes e também recusam"
            )
        etapa = _chave_recorte(etapa_portal)
        if not etapa:
            motivos.append(
                "etapa do valor do portal não declarada (informe "
                "etapa_portal; o comparável é pago/repassado)"
            )
        elif etapa in ETAPAS_PORTAL_RECUSADAS:
            motivos.append(ETAPAS_PORTAL_RECUSADAS[etapa])
        elif etapa not in ETAPAS_PORTAL_COMPARAVEIS:
            motivos.append(
                f"etapa do valor do portal não reconhecida "
                f"({etapa_portal!r}): o comparável é pago/repassado, a "
                "etapa do repasse recebido que o ente declara"
            )
        destino = _chave_recorte(destino_portal)
        if not destino:
            motivos.append(
                "destino do valor do portal não declarado (informe "
                "destino_portal; o comparável é o orçamento do ente)"
            )
        elif destino in DESTINOS_PORTAL_RECUSADOS:
            motivos.append(DESTINOS_PORTAL_RECUSADOS[destino])
        elif destino == "prefeitura" and ente["esfera"] != "M":
            motivos.append(
                "destino declarado como prefeitura, mas o ente "
                "consultado não é município"
            )
        elif destino in ("governo_estadual", "estado") and ente["esfera"] != "E":
            motivos.append(
                "destino declarado como governo estadual, mas o ente "
                "consultado não é estado"
            )
        elif destino not in ("ente", "prefeitura", "governo_estadual", "estado"):
            motivos.append(
                f"destino do valor do portal não reconhecido "
                f"({destino_portal!r}): o comparável é o orçamento do "
                "ente (destino_portal='ente')"
            )
        if not ano_portal or not bimestre_portal:
            motivos.append(
                "período do recorte do portal não declarado por "
                "completo (informe ano_portal e bimestre_portal "
                "acumulado; ano inteiro é o bimestre 6)"
            )
        elif ano_portal != prep["ano"] or bimestre_portal != prep["bimestre"]:
            motivos.append(
                f"períodos diferentes: o portal cobre o acumulado até "
                f"o {bimestre_portal}º bimestre de {ano_portal} e o "
                f"SICONFI, até o {prep['bimestre']}º bimestre de "
                f"{prep['ano']} — acumulado de períodos diferentes não "
                "confronta"
            )
        if not (fonte_portal or "").strip():
            motivos.append(
                "fonte do valor do portal não declarada (informe "
                "fonte_portal, por exemplo a ferramenta e a consulta do "
                "conector irmão): valor sem origem declarada não "
                "confronta"
            )
    if uniao is None:
        motivos.append(
            "o lado do SICONFI está indisponível neste período "
            "(transferências correntes da União não constam no Anexo "
            "01): nenhum confronto é calculado"
        )

    comparavel = valor_portal is not None and not motivos
    resposta["comparavel"] = comparavel
    resposta["comparabilidade"] = {
        "comparavel": comparavel,
        "motivos_recusa": motivos,
        "criterio": criterio,
    }
    if comparavel:
        diferenca = round(valor_portal - uniao, 2)
        confronto: dict[str, Any] = {
            "base_siconfi": base,
            "valor_declarado_uniao_correntes": uniao,
            "valor_portal_informado": round(valor_portal, 2),
            "diferenca_portal_menos_declarado": diferenca,
            "diferenca_percentual_sobre_declarado": (
                _percentual(diferenca, uniao) if uniao > 0 else None
            ),
            "leitura": (
                "Recortes comparáveis pelos critérios escritos. "
                "Diferença diferente de zero pode refletir defasagem "
                "entre repasse e registro, deduções, classificação "
                "contábil ou retificação do relatório — é ponto de "
                "partida para conferir, não prova de irregularidade."
            ),
        }
        if uniao <= 0:
            confronto["percentual_recusado_motivo"] = (
                "declarado da União não positivo no período: diferença "
                "percentual sobre ele não tem leitura, só a absoluta é "
                "apresentada"
            )
        resposta["confronto"] = confronto
    else:
        alertas.append(
            "Confronto com o recorte do portal recusado: "
            + "; ".join(motivos)
            + ". Nenhum campo de diferença é calculado; apresente os "
            "valores absolutos de cada lado com o seu recorte, sem "
            "calcular a diferença por fora."
        )
        if valor_portal is not None:
            resposta["parcial"] = True

    resposta["cruzamento_com_portal"] = {
        "projeto_irmao": "mcp-portal-transparencia",
        "identificador": {
            "tipo": "codigo_ibge",
            "valor": ente["codigo_ibge"],
        },
        "o_que_pedir": (
            "No conector irmão, o total de transferências federais "
            "correntes pagas/repassadas ao orçamento deste ente "
            f"(código IBGE {ente['codigo_ibge']}), acumulado até o "
            f"{prep['bimestre']}º bimestre de {prep['ano']}, e informe "
            "aqui valor_portal com recorte_portal="
            "'transferencias_correntes_ao_ente', ano_portal, "
            "bimestre_portal, etapa_portal='pago', destino_portal="
            "'ente' e fonte_portal declarada. Convênios, emendas e "
            "gasto federal no território são recortes diferentes: "
            "apresente-os ao lado, sem diferença calculada."
        ),
    }
    return resposta


# ----------------------------------------------------- despesas por função


def despesas_por_funcao(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    funcao: str = "",
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Para onde vai: funções em valor, percentual e por habitante."""
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    prep = _preparar_rreo(cliente, ente, ano, bimestre, hoje)
    metodo = (
        "RREO Anexo 02, total exceto intra-orçamentárias; função separada de "
        "subfunção pela lista oficial das 28 funções (o cod_conta é o mesmo "
        "para todas as linhas). Per capita sobre a despesa liquidada."
    )
    if not prep["situacao"]["entregue"]:
        return _resposta_nao_entregue(ente, prep, "RREO", cliente, metodo)

    codigo = int(ente["codigo_ibge"])
    linhas = cliente.rreo(codigo, prep["ano"], prep["bimestre"], prep["tipo_demonstrativo"], anexos.ANEXO_RREO_FUNCAO)
    falhas: list[str] = []
    try:
        balanco = cliente.rreo(codigo, prep["ano"], prep["bimestre"], prep["tipo_demonstrativo"], anexos.ANEXO_RREO_BALANCO)
    except ErroFonte as exc:
        balanco, falhas = [], [f"Anexo 01 (conferência do total) indisponível: {exc}"]

    periodo_nome = f"{prep['bimestre']}º bimestre de {prep['ano']}"
    resposta = _base_resposta(ente, prep, cliente, metodo, periodo_nome, falhas)
    resposta["bimestre"] = prep["bimestre"]
    resposta["tipo_demonstrativo"] = prep["tipo_demonstrativo"]
    alertas: list[str] = resposta["alertas"]
    if falhas:
        resposta["falhas_parciais"] = falhas
    if not linhas:
        alertas.append("O extrato registra a entrega, mas o Anexo 02 voltou vazio na API.")
        resposta["parcial"] = True
        return resposta

    populacao, populacao_origem = _populacao_das_linhas(linhas, ente, prep["ano"], alertas)
    funcoes, total_liquidada, sem_registro = _funcoes_do_anexo02(linhas)
    resposta["populacao"] = populacao
    resposta["populacao_origem"] = populacao_origem
    resposta["total_liquidada_exceto_intra"] = total_liquidada

    filtro = _normalizar(funcao)
    selecionadas = [
        f
        for f in funcoes.values()
        if not filtro or _normalizar(f["funcao"]) == filtro or filtro in _normalizar(f["funcao"])
    ]
    if filtro and not selecionadas:
        alertas.append(
            f"Função '{funcao}' não encontrada entre as 28 funções oficiais "
            "com registro neste período. Funções sem registro aparecem em "
            "funcoes_sem_registro; ausência não é zero declarado pela fonte."
        )
    ordenadas = sorted(
        selecionadas,
        key=lambda f: f["liquidada"] if f["liquidada"] is not None else -1,
        reverse=True,
    )
    saida = []
    for f in ordenadas:
        item = {
            "codigo": f["codigo"],
            "funcao": f["funcao"],
            "dotacao_atualizada": f["dotacao_atualizada"],
            "empenhada": f["empenhada"],
            "liquidada": f["liquidada"],
            "percentual_do_total": _percentual(f["liquidada"], total_liquidada),
            "liquidada_por_habitante": _per_capita(f["liquidada"], populacao),
        }
        if filtro:
            item["subfuncoes"] = [
                {**sub, "liquidada_por_habitante": _per_capita(sub["liquidada"], populacao)}
                for sub in f["subfuncoes"]
            ]
        saida.append(item)
    resposta["funcoes"] = saida
    if sem_registro:
        resposta["funcoes_sem_registro"] = sem_registro

    conferencia = _conferencia(
        "despesa liquidada exceto intra (Anexo 02 × Anexo 01)",
        total_liquidada,
        "anexo_02",
        _valor(balanco, anexos.CONTA_DESPESA_EXCETO_INTRA, anexos.COL_LIQUIDADA_ATE_BIMESTRE),
        "anexo_01",
    )
    if conferencia:
        resposta["conferencias_entre_anexos"] = [conferencia]
        _alertas_conferencias([conferencia], alertas)
    return resposta


# ------------------------------------------------------------ limites LRF


def _situacao_limite(
    percentual: float | None,
    alerta: float | None,
    prudencial: float | None,
    maximo: float | None,
) -> str | None:
    if percentual is None or maximo is None:
        return None
    if percentual > maximo:
        return "acima_do_limite_maximo"
    if prudencial is not None and percentual > prudencial:
        return "acima_do_limite_prudencial"
    if alerta is not None and percentual > alerta:
        return "na_faixa_de_alerta"
    return "abaixo_da_faixa_de_alerta"


def limites_lrf(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    periodo: int = 0,
    poder: str = "executivo",
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Pessoal e dívida sobre a RCL contra os limites, já calculados no RGF."""
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    poder_norm = _normalizar(poder)
    if poder_norm in ("executivo", "e"):
        co_poder, poder_nome = "E", "Executivo"
    elif poder_norm in ("legislativo", "l"):
        co_poder, poder_nome = "L", "Legislativo"
    else:
        return {
            "erro": "Poder desconhecido: use 'executivo' ou 'legislativo'.",
            "fonte": montar_fonte(consultas=list(cliente.trilha)),
        }

    ano_escolhido = ano or hoje.year
    entregas = _entregas_executivo(cliente, ente, ano_escolhido)
    tipo, periodicidade, periodos = _tipo_e_periodos(entregas, "RGF")
    if not ano and not periodos:
        ano_escolhido -= 1
        entregas = _entregas_executivo(cliente, ente, ano_escolhido)
        tipo, periodicidade, periodos = _tipo_e_periodos(entregas, "RGF")
    escolhido = periodo or (max(periodos) if periodos else (3 if periodicidade == "Q" else 2))
    entrega = next(
        (e for e in entregas if e["relatorio"] == "RGF" and e.get("periodo") == escolhido),
        None,
    )
    situacao = _situacao_periodo(entrega, ano_escolhido, periodicidade, escolhido, "RGF", hoje)
    prep = {
        "ano": ano_escolhido,
        "periodo": escolhido,
        "periodicidade": periodicidade,
        "tipo_demonstrativo": tipo,
        "simplificado": tipo.endswith("Simplificado"),
        "periodos_entregues": periodos,
        "entrega": entrega,
        "situacao": situacao,
    }
    metodo = (
        "RGF Anexo 06 (demonstrativo simplificado do RGF), limites já "
        "calculados pela fonte sobre a RCL ajustada do mesmo período; o "
        "percentual de pessoal é conferido contra valor e RCL ajustada."
    )
    if not situacao["entregue"]:
        return _resposta_nao_entregue(ente, prep, "RGF", cliente, metodo)

    linhas = cliente.rgf(
        int(ente["codigo_ibge"]), ano_escolhido, escolhido, periodicidade,
        tipo, ente["esfera"], co_poder,
    )
    rotulo_periodo = "quadrimestre" if periodicidade == "Q" else "semestre"
    periodo_nome = f"{escolhido}º {rotulo_periodo} de {ano_escolhido}"
    resposta = _base_resposta(ente, prep, cliente, metodo, periodo_nome)
    resposta["periodo"] = escolhido
    resposta["periodicidade"] = periodicidade
    resposta["tipo_demonstrativo"] = tipo
    resposta["poder"] = poder_nome
    alertas: list[str] = resposta["alertas"]
    if not linhas:
        alertas.append(
            "O extrato registra a entrega, mas o Anexo 06 do RGF voltou "
            "vazio para este poder. Nenhum percentual é apresentado."
        )
        resposta["parcial"] = True
        return resposta

    def valor_e_percentual(conta: str) -> tuple[float | None, float | None]:
        return _valor_e_percentual(linhas, conta)

    resposta["rcl"] = valor_e_percentual(anexos.CONTA_RGF_RCL)[0]
    resposta["rcl_ajustada_endividamento"] = valor_e_percentual(
        anexos.CONTA_RGF_RCL_AJUSTADA_ENDIVIDAMENTO
    )[0]
    rcl_pessoal = valor_e_percentual(anexos.CONTA_RGF_RCL_AJUSTADA_PESSOAL)[0]
    resposta["rcl_ajustada_pessoal"] = rcl_pessoal

    pessoal_valor, pessoal_pct = valor_e_percentual(anexos.CONTA_PESSOAL)
    maximo_valor, maximo_pct = valor_e_percentual(anexos.CONTA_PESSOAL_MAXIMO)
    prudencial_valor, prudencial_pct = valor_e_percentual(anexos.CONTA_PESSOAL_PRUDENCIAL)
    alerta_valor, alerta_pct = valor_e_percentual(anexos.CONTA_PESSOAL_ALERTA)
    resposta["despesa_com_pessoal"] = {
        "valor": pessoal_valor,
        "percentual_sobre_rcl_ajustada": pessoal_pct,
        "limite_maximo": {"valor": maximo_valor, "percentual": maximo_pct},
        "limite_prudencial": {"valor": prudencial_valor, "percentual": prudencial_pct},
        "limite_de_alerta": {"valor": alerta_valor, "percentual": alerta_pct},
        "situacao": _situacao_limite(pessoal_pct, alerta_pct, prudencial_pct, maximo_pct),
        "leitura": (
            "Percentual da fonte, sobre a RCL ajustada para pessoal do "
            "mesmo período. Faixa de alerta e prudencial são marcos da LRF "
            "para acompanhamento, não acusação."
        ),
    }
    recalculado = _percentual(pessoal_valor, rcl_pessoal)
    if recalculado is not None and pessoal_pct is not None and abs(recalculado - pessoal_pct) > 0.05:
        alertas.append(
            f"Percentual de pessoal declarado ({pessoal_pct}%) diverge do "
            f"recalculado sobre a RCL ajustada ({recalculado}%). Mostrado "
            "como está na fonte."
        )

    divida_valor, divida_pct = valor_e_percentual(anexos.CONTA_DIVIDA)
    divida_limite_valor, divida_limite_pct = valor_e_percentual(anexos.CONTA_DIVIDA_LIMITE)
    if divida_valor is not None or divida_pct is not None:
        divida = {
            "valor": divida_valor,
            "percentual_sobre_rcl_ajustada": divida_pct,
            "limite_senado": {"valor": divida_limite_valor, "percentual": divida_limite_pct},
            "situacao": _situacao_limite(divida_pct, None, None, divida_limite_pct),
        }
        if divida_valor is not None and divida_valor < 0:
            divida["leitura"] = (
                "Dívida consolidada líquida negativa: as disponibilidades "
                "superam a dívida consolidada no cálculo da fonte. É fato "
                "contábil a traduzir, não erro de sinal."
            )
            alertas.append(divida["leitura"])
        resposta["divida_consolidada_liquida"] = divida
    else:
        alertas.append(
            "Dívida consolidada não consta no Anexo 06 deste poder/período; "
            "indisponível, nunca zero."
        )

    for chave, conta, conta_limite in (
        ("garantias_concedidas", anexos.CONTA_GARANTIAS, anexos.CONTA_GARANTIAS_LIMITE),
        ("operacoes_de_credito", anexos.CONTA_OPERACOES_CREDITO, anexos.CONTA_OPERACOES_LIMITE),
    ):
        valor, pct = valor_e_percentual(conta)
        if valor is None and pct is None:
            continue
        limite_valor, limite_pct = valor_e_percentual(conta_limite)
        resposta[chave] = {
            "valor": valor,
            "percentual_sobre_rcl_ajustada": pct,
            "limite_senado": {"valor": limite_valor, "percentual": limite_pct},
            "situacao": _situacao_limite(pct, None, None, limite_pct),
        }
    if ano_escolhido == hoje.year:
        alertas.append(
            "Exercício em andamento: percentual de limite no meio do ano "
            "não é o resultado final do exercício."
        )
    return resposta


# --------------------------------------------------------- entregas/prazos


def entregas_e_prazos(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """RREO, RGF e DCA do Executivo: entregue, atraso, retificação, ausência."""
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    ano_escolhido = ano or hoje.year
    entregas = _entregas_executivo(cliente, ente, ano_escolhido)
    metodo = (
        "Extrato de entregas do SICONFI, instituição do Executivo, "
        "entregáveis RREO, RGF e DCA (MSC fora do MVP). Prazo de referência: "
        "RREO e RGF até 30 dias após o período; DCA até 30 de abril do ano "
        "seguinte. Exceções por poder/porte não provadas no spike: atraso é "
        "calculado contra essa referência declarada."
    )
    resposta: dict[str, Any] = {
        "ente": ente,
        "exercicio": ano_escolhido,
        "alertas": [],
        "fonte": montar_fonte(
            exercicio=ano_escolhido, metodo=metodo, consultas=list(cliente.trilha)
        ),
    }
    if len(ente["codigo_ibge"]) == 7:
        resposta["cruzamento_sugerido"] = cruzamento_sugerido(ente["codigo_ibge"])

    relatorios = []
    for sigla in ("RREO", "RGF", "DCA"):
        tipo, periodicidade, _periodos = _tipo_e_periodos(entregas, sigla)
        if sigla == "RREO":
            periodicidade, esperados = "B", list(range(1, 7))
        elif sigla == "RGF":
            esperados = [1, 2] if periodicidade == "S" else [1, 2, 3]
        else:
            periodicidade, esperados = "A", [1]
        periodos = []
        for periodo in esperados:
            entrega = next(
                (e for e in entregas if e["relatorio"] == sigla and e.get("periodo") == periodo),
                None,
            )
            periodos.append(
                _situacao_periodo(entrega, ano_escolhido, periodicidade, periodo, sigla, hoje)
            )
        relatorios.append(
            {
                "relatorio": sigla,
                "tipo_demonstrativo": tipo,
                "periodicidade": periodicidade,
                "simplificado": tipo.endswith("Simplificado"),
                "periodos": periodos,
            }
        )
    resposta["relatorios"] = relatorios
    faltando = [
        f"{rel['relatorio']} período {p['periodo']}"
        for rel in relatorios
        for p in rel["periodos"]
        if p["situacao"] == "nao_entregue"
    ]
    if faltando:
        resposta["alertas"].append(
            "Sem entrega registrada após o prazo de referência: "
            + ", ".join(faltando)
            + ". Ausência de entrega é fato do extrato, não prova de "
            "irregularidade, e nunca vira zero nas consultas."
        )
    retificados = [
        f"{rel['relatorio']} período {p['periodo']}"
        for rel in relatorios
        for p in rel["periodos"]
        if p["situacao"] == "retificado"
    ]
    if retificados:
        resposta["alertas"].append(
            "Retificados (a data é a da retificação; a original não fica no "
            "extrato): " + ", ".join(retificados) + "."
        )
    return resposta


# ---------------------------------------------------------------- histórico

INDICADORES = {
    "receita_total": "Receita arrecadada total (RREO Anexo 01)",
    "despesa_liquidada": "Despesa liquidada total (RREO Anexo 01)",
    "saude": "Despesa liquidada com Saúde (RREO Anexo 02)",
    "educacao": "Despesa liquidada com Educação (RREO Anexo 02)",
    "rcl": "Receita Corrente Líquida, últimos 12 meses (RREO Anexo 03)",
    "pessoal_rcl": "Despesa com pessoal sobre a RCL ajustada, % (RGF Anexo 06)",
    "divida_rcl": "Dívida consolidada líquida sobre a RCL ajustada, % (RGF Anexo 06)",
}


def historico_fiscal(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    indicador: str = "receita_total",
    anos: int = 5,
    ano_final: int = 0,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Série por exercício, valores nominais declarados, período por ano."""
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    indicador_norm = _normalizar(indicador).replace(" ", "_")
    if indicador_norm not in INDICADORES:
        return {
            "erro": "Indicador desconhecido. Use um de: " + ", ".join(sorted(INDICADORES)) + ".",
            "fonte": montar_fonte(),
        }
    anos = max(1, min(8, int(anos or 5)))
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro

    codigo = int(ente["codigo_ibge"])
    falhas: list[str] = []
    serie: list[dict[str, Any]] = []
    ano_teto = ano_final or hoje.year
    for ano in range(ano_teto - anos + 1, ano_teto + 1):
        try:
            entregas = _entregas_executivo(cliente, ente, ano)
        except ErroFonte as exc:
            falhas.append(f"{ano}: extrato indisponível ({exc})")
            serie.append({"exercicio": ano, "entregue": False, "valor": None})
            continue
        if indicador_norm in ("pessoal_rcl", "divida_rcl"):
            tipo, periodicidade, periodos = _tipo_e_periodos(entregas, "RGF")
            if not periodos:
                serie.append({"exercicio": ano, "entregue": False, "valor": None})
                continue
            periodo = max(periodos)
            try:
                linhas = cliente.rgf(codigo, ano, periodo, periodicidade, tipo, ente["esfera"], "E")
            except ErroFonte as exc:
                falhas.append(f"{ano}: RGF indisponível ({exc})")
                serie.append({"exercicio": ano, "entregue": True, "valor": None})
                continue
            conta = anexos.CONTA_PESSOAL if indicador_norm == "pessoal_rcl" else anexos.CONTA_DIVIDA
            valor = _valor(linhas, conta, anexos.COL_PERCENTUAL_RCL)
            populacao = next((int(l["populacao"]) for l in linhas if l.get("populacao")), None)
            serie.append(
                {
                    "exercicio": ano,
                    "entregue": True,
                    "periodo": periodo,
                    "periodicidade": periodicidade,
                    "tipo_demonstrativo": tipo,
                    "valor": valor,
                    "populacao": populacao,
                }
            )
            continue

        tipo, _periodicidade, periodos = _tipo_e_periodos(entregas, "RREO")
        if not periodos:
            serie.append({"exercicio": ano, "entregue": False, "valor": None})
            continue
        bimestre = 6 if 6 in periodos else max(periodos)
        anexo = {
            "receita_total": anexos.ANEXO_RREO_BALANCO,
            "despesa_liquidada": anexos.ANEXO_RREO_BALANCO,
            "saude": anexos.ANEXO_RREO_FUNCAO,
            "educacao": anexos.ANEXO_RREO_FUNCAO,
            "rcl": anexos.ANEXO_RREO_RCL,
        }[indicador_norm]
        try:
            linhas = cliente.rreo(codigo, ano, bimestre, tipo, anexo)
        except ErroFonte as exc:
            falhas.append(f"{ano}: {anexo} indisponível ({exc})")
            serie.append({"exercicio": ano, "entregue": True, "valor": None})
            continue
        if indicador_norm == "receita_total":
            valor = _valor(linhas, anexos.CONTA_RECEITA_TOTAL, anexos.COL_RECEITA_ATE_BIMESTRE)
        elif indicador_norm == "despesa_liquidada":
            valor = _valor(linhas, anexos.CONTA_DESPESA_TOTAL, anexos.COL_LIQUIDADA_ATE_BIMESTRE)
        elif indicador_norm == "rcl":
            valor = _valor(linhas, anexos.CONTA_RCL, anexos.COL_RCL_12_MESES)
        else:
            funcoes, _total, _sem = _funcoes_do_anexo02(linhas)
            nome_funcao = "Saúde" if indicador_norm == "saude" else "Educação"
            valor = (funcoes.get(nome_funcao) or {}).get("liquidada")
        populacao = next((int(l["populacao"]) for l in linhas if l.get("populacao")), None)
        serie.append(
            {
                "exercicio": ano,
                "entregue": True,
                "bimestre": bimestre,
                "tipo_demonstrativo": tipo,
                "valor": valor,
                "populacao": populacao,
                "por_habitante": _per_capita(valor, populacao),
            }
        )

    anterior: float | None = None
    populacao_anterior: int | None = None
    alertas: list[str] = []
    for item in serie:
        valor = item.get("valor")
        if valor is not None and anterior:
            item["variacao_nominal_percentual"] = round(
                100.0 * (valor - anterior) / abs(anterior), 2
            )
        else:
            item["variacao_nominal_percentual"] = None
        if valor is not None:
            anterior = valor
        populacao = item.get("populacao")
        if populacao and populacao_anterior:
            if abs(populacao - populacao_anterior) / populacao_anterior > 0.05:
                alertas.append(
                    f"População mudou de patamar entre {item['exercicio'] - 1} "
                    f"({populacao_anterior}) e {item['exercicio']} ({populacao}), "
                    "efeito de reestimativa/censo: compare per capita com "
                    "cautela nessa virada."
                )
        if populacao:
            populacao_anterior = populacao
    bimestres = {item.get("bimestre") for item in serie if item.get("bimestre")}
    if len(bimestres) > 1:
        alertas.append(
            "Nem todos os anos usam o 6º bimestre (ano sem fechamento "
            "entregue usa o último bimestre disponível, declarado por ano): "
            "a série mistura acumulados de períodos diferentes."
        )
    sem_entrega = [str(item["exercicio"]) for item in serie if not item["entregue"]]
    if sem_entrega:
        alertas.append(
            "Sem entrega registrada no extrato para: "
            + ", ".join(sem_entrega)
            + ". Ano sem entrega fica sem valor, nunca zero."
        )
    alertas.append(
        "Valores nominais, em reais correntes de cada exercício, sem "
        "correção monetária: crescimento nominal superestima crescimento real."
    )

    resposta: dict[str, Any] = {
        "ente": ente,
        "indicador": indicador_norm,
        "indicador_nome": INDICADORES[indicador_norm],
        "valores_nominais": True,
        "serie": serie,
        "alertas": alertas,
        "fonte": montar_fonte(
            metodo=(
                "Um período por exercício, confirmado no extrato de "
                "entregas (6º bimestre quando entregue; senão o último "
                "disponível, declarado). Percentuais de limite vêm "
                "calculados do RGF Anexo 06."
            ),
            consultas=list(cliente.trilha),
            falhas=falhas or None,
        ),
    }
    if falhas:
        resposta["falhas_parciais"] = falhas
    if len(ente["codigo_ibge"]) == 7:
        resposta["cruzamento_sugerido"] = cruzamento_sugerido(ente["codigo_ibge"])
    return resposta


# ---------------------------------------------------------- comparar cidades
#
# Duas ou mais cidades no mesmo exercício e bimestre do RREO, lado a lado e
# na ordem informada — sem ranking. A diferença percentual entre cidades só
# sai quando os recortes são comparáveis: mesmo exercício e bimestre
# entregues por todas, mesma esfera e valores presentes. Recorte diferente
# (uma não entregou o bimestre, esferas distintas, anexo vazio) recusa o
# percentual e declara o motivo; os valores absolutos de cada cidade
# continuam, cada um com o seu recorte. Per capita e limites da LRF têm
# comparabilidade própria: per capita exige população do exercício de
# todas; limites exigem RGF entregue com o mesmo fim de período (o
# quadrimestre e o semestre que terminam em 31/12 são comparáveis entre si,
# com o tipo de demonstrativo declarado).


def _parse_cidade(item: str) -> tuple[str, str, str]:
    """'3205309', 'Vitória/ES', 'Vitória, ES' ou 'Vitória' -> (código, nome, UF)."""
    texto = str(item or "").strip()
    digitos = "".join(c for c in texto if c.isdigit())
    if digitos and all(c.isdigit() or c in ".- " for c in texto):
        return digitos, "", ""
    for separador in ("/", ",", " - "):
        if separador in texto:
            nome, _, uf = texto.rpartition(separador)
            uf = uf.strip().upper()
            if len(uf) == 2 and uf.isalpha() and nome.strip():
                return "", nome.strip(), uf
    return "", texto, ""


def _periodos_rreo(entregas: list[dict[str, Any]]) -> list[int]:
    return _tipo_e_periodos(entregas, "RREO")[2]


def _limites_resumo(
    cliente: ClienteSiconfi,
    ente: dict[str, Any],
    entregas: list[dict[str, Any]],
    ano: int,
    bimestre: int,
    hoje: dt.date,
    falhas: list[str],
) -> dict[str, Any]:
    """Limites da LRF no RGF que fecha junto (ou logo antes) do bimestre."""
    tipo, periodicidade, periodos = _tipo_e_periodos(entregas, "RGF")
    meses = 4 if periodicidade == "Q" else 6
    mes_fim_rreo = bimestre * 2
    if mes_fim_rreo % meses == 0:
        periodo: int | None = mes_fim_rreo // meses
    else:
        encerrados = [p for p in periodos if p * meses <= mes_fim_rreo]
        periodo = max(encerrados) if encerrados else None
    base: dict[str, Any] = {
        "tipo_demonstrativo": tipo,
        "periodicidade": periodicidade,
        "periodo": periodo,
        "periodos_entregues": periodos,
    }
    if periodo is None:
        return {
            **base,
            "entregue": False,
            "situacao": "sem_periodo_rgf_encerrado_no_recorte",
            "fim_do_periodo": None,
            "nota": (
                "Nenhum período do RGF termina até o fim deste bimestre "
                f"para este ente (periodicidade {periodicidade}); limite "
                "indisponível neste recorte, nunca zero."
            ),
        }
    entrega = next(
        (e for e in entregas if e["relatorio"] == "RGF" and e.get("periodo") == periodo),
        None,
    )
    situacao = _situacao_periodo(entrega, ano, periodicidade, periodo, "RGF", hoje)
    base["fim_do_periodo"] = situacao["fim_do_periodo"]
    base["situacao"] = situacao["situacao"]
    if not situacao["entregue"]:
        return {**base, "entregue": False}
    try:
        linhas = cliente.rgf(
            int(ente["codigo_ibge"]), ano, periodo, periodicidade,
            tipo, ente["esfera"], "E",
        )
    except ErroFonte as exc:
        falhas.append(f"{ente['nome']}: RGF Anexo 06 indisponível ({exc})")
        return {**base, "entregue": True, "parcial": True}
    if not linhas:
        falhas.append(
            f"{ente['nome']}: o extrato registra a entrega do RGF, mas o "
            "Anexo 06 voltou vazio; limites indisponíveis, nunca zero."
        )
        return {**base, "entregue": True, "parcial": True}

    pessoal_valor, pessoal_pct = _valor_e_percentual(linhas, anexos.CONTA_PESSOAL)
    _max_valor, maximo_pct = _valor_e_percentual(linhas, anexos.CONTA_PESSOAL_MAXIMO)
    _prud_valor, prudencial_pct = _valor_e_percentual(linhas, anexos.CONTA_PESSOAL_PRUDENCIAL)
    _alerta_valor, alerta_pct = _valor_e_percentual(linhas, anexos.CONTA_PESSOAL_ALERTA)
    divida_valor, divida_pct = _valor_e_percentual(linhas, anexos.CONTA_DIVIDA)
    _div_lim_valor, divida_limite_pct = _valor_e_percentual(linhas, anexos.CONTA_DIVIDA_LIMITE)
    resultado = {
        **base,
        "entregue": True,
        "poder": "Executivo",
        "despesa_com_pessoal": {
            "valor": pessoal_valor,
            "percentual_sobre_rcl_ajustada": pessoal_pct,
            "limite_maximo_percentual": maximo_pct,
            "limite_prudencial_percentual": prudencial_pct,
            "limite_de_alerta_percentual": alerta_pct,
            "situacao": _situacao_limite(pessoal_pct, alerta_pct, prudencial_pct, maximo_pct),
        },
        "divida_consolidada_liquida": None,
    }
    if divida_valor is not None or divida_pct is not None:
        divida: dict[str, Any] = {
            "valor": divida_valor,
            "percentual_sobre_rcl_ajustada": divida_pct,
            "limite_senado_percentual": divida_limite_pct,
            "situacao": _situacao_limite(divida_pct, None, None, divida_limite_pct),
        }
        if divida_valor is not None and divida_valor < 0:
            divida["leitura"] = (
                "Dívida consolidada líquida negativa: as disponibilidades "
                "superam a dívida consolidada no cálculo da fonte."
            )
        resultado["divida_consolidada_liquida"] = divida
    return resultado


def _entregas_resumo(
    entregas: list[dict[str, Any]], ano: int, hoje: dt.date
) -> list[dict[str, Any]]:
    """Entregas do Executivo por relatório: períodos, último e faltantes."""
    resumo = []
    for sigla in ("RREO", "RGF", "DCA"):
        tipo, periodicidade, periodos = _tipo_e_periodos(entregas, sigla)
        if sigla == "RREO":
            periodicidade, esperados = "B", list(range(1, 7))
        elif sigla == "RGF":
            esperados = [1, 2] if periodicidade == "S" else [1, 2, 3]
        else:
            periodicidade, esperados = "A", [1]
        faltando = []
        for periodo in esperados:
            entrega = next(
                (e for e in entregas if e["relatorio"] == sigla and e.get("periodo") == periodo),
                None,
            )
            situacao = _situacao_periodo(entrega, ano, periodicidade, periodo, sigla, hoje)
            if situacao["situacao"] == "nao_entregue":
                faltando.append(periodo)
        ultimo = max(periodos) if periodos else None
        entrega_ultimo = next(
            (e for e in entregas if e["relatorio"] == sigla and e.get("periodo") == ultimo),
            None,
        )
        resumo.append(
            {
                "relatorio": sigla,
                "tipo_demonstrativo": tipo,
                "periodicidade": periodicidade,
                "simplificado": tipo.endswith("Simplificado"),
                "periodos_entregues": periodos,
                "ultimo_periodo_entregue": ultimo,
                "situacao_ultimo_periodo": (
                    "retificado"
                    if entrega_ultimo and entrega_ultimo.get("status") == "RE"
                    else "entregue" if entrega_ultimo else None
                ),
                "data_ultima_entrega": (
                    str(entrega_ultimo.get("data_status") or "")[:10] or None
                    if entrega_ultimo
                    else None
                ),
                "faltando_apos_prazo_referencia": faltando,
            }
        )
    return resumo


def _coletar_cidade(
    cliente: ClienteSiconfi,
    ente: dict[str, Any],
    entregas: list[dict[str, Any]],
    ano: int,
    bimestre: int,
    hoje: dt.date,
    falhas: list[str],
) -> dict[str, Any]:
    tipo, _periodicidade, periodos = _tipo_e_periodos(entregas, "RREO")
    entrega = next(
        (e for e in entregas if e["relatorio"] == "RREO" and e.get("periodo") == bimestre),
        None,
    )
    situacao = _situacao_periodo(entrega, ano, "B", bimestre, "RREO", hoje)
    cidade: dict[str, Any] = {
        "ente": ente,
        "entregue": situacao["entregue"],
        "situacao": situacao["situacao"],
        "tipo_demonstrativo": tipo,
        "simplificado": tipo.endswith("Simplificado"),
        "periodos_entregues_rreo": periodos,
        "alertas": [],
    }
    if entrega and entrega.get("status") == "RE":
        cidade["alertas"].append(
            "RREO deste bimestre retificado em "
            f"{str(entrega.get('data_status') or '')[:10]}; valores da "
            "versão vigente na fonte."
        )
    if situacao["entregue"]:
        codigo = int(ente["codigo_ibge"])
        balanco: list[dict[str, Any]] = []
        funcao_linhas: list[dict[str, Any]] = []
        try:
            balanco = cliente.rreo(codigo, ano, bimestre, tipo, anexos.ANEXO_RREO_BALANCO)
        except ErroFonte as exc:
            falhas.append(f"{ente['nome']}: RREO Anexo 01 indisponível ({exc})")
        try:
            funcao_linhas = cliente.rreo(codigo, ano, bimestre, tipo, anexos.ANEXO_RREO_FUNCAO)
        except ErroFonte as exc:
            falhas.append(f"{ente['nome']}: RREO Anexo 02 indisponível ({exc})")
        if not balanco:
            cidade["alertas"].append(
                "O extrato registra a entrega, mas o Anexo 01 voltou vazio "
                "ou indisponível: nenhum número de receita/despesa é "
                "apresentado para esta cidade."
            )
        populacao, populacao_origem = _populacao_das_linhas(
            balanco or funcao_linhas, ente, ano, cidade["alertas"]
        )
        receita = _valor(balanco, anexos.CONTA_RECEITA_TOTAL, anexos.COL_RECEITA_ATE_BIMESTRE)
        empenhada = _valor(balanco, anexos.CONTA_DESPESA_TOTAL, anexos.COL_EMPENHADA_ATE_BIMESTRE)
        liquidada = _valor(balanco, anexos.CONTA_DESPESA_TOTAL, anexos.COL_LIQUIDADA_ATE_BIMESTRE)
        paga = _valor(balanco, anexos.CONTA_DESPESA_TOTAL, anexos.COL_PAGA_ATE_BIMESTRE)
        cidade["populacao"] = populacao
        cidade["populacao_origem"] = populacao_origem
        cidade["receita_arrecadada"] = receita
        cidade["receita_por_habitante"] = _per_capita(receita, populacao)
        cidade["despesa_empenhada"] = empenhada
        cidade["despesa_liquidada"] = liquidada
        cidade["despesa_liquidada_por_habitante"] = _per_capita(liquidada, populacao)
        cidade["despesa_paga"] = paga
        cidade["resultado_execucao"] = (
            round(receita - empenhada, 2)
            if receita is not None and empenhada is not None
            else None
        )
        # Dependência de transferências no mesmo recorte do Anexo 01,
        # como em dependencia_transferencias: percentual só com as duas
        # contas de transferência presentes e denominador positivo;
        # ausência nunca vira zero nem percentual estimado.
        transf_correntes = _valor(
            balanco, "TransferenciasCorrentes", anexos.COL_RECEITA_ATE_BIMESTRE
        )
        transf_capital = _valor(
            balanco, "TransferenciasDeCapital", anexos.COL_RECEITA_ATE_BIMESTRE
        )
        receita_exceto_intra = _valor(
            balanco,
            anexos.CONTA_RECEITA_EXCETO_INTRA,
            anexos.COL_RECEITA_ATE_BIMESTRE,
        )
        transf_total = (
            round(transf_correntes + transf_capital, 2)
            if transf_correntes is not None and transf_capital is not None
            else None
        )
        # Natureza da despesa no mesmo Anexo 01 já coletado (sem
        # chamada nova por par): folha e investimento como fatia da
        # despesa liquidada exceto intra-orçamentárias e investimento
        # por habitante. Conta ausente recusa o indicador, nunca zero;
        # inversões financeiras sem registro são declaradas à parte e
        # só entram no investimento quando declaradas.
        despesa_exceto_intra = _valor(
            balanco,
            anexos.CONTA_DESPESA_EXCETO_INTRA,
            anexos.COL_LIQUIDADA_ATE_BIMESTRE,
        )
        folha = _valor(
            balanco,
            anexos.CONTA_PESSOAL_NATUREZA,
            anexos.COL_LIQUIDADA_ATE_BIMESTRE,
        )
        investimentos = _valor(
            balanco,
            anexos.CONTA_INVESTIMENTOS,
            anexos.COL_LIQUIDADA_ATE_BIMESTRE,
        )
        inversoes = _valor(
            balanco,
            anexos.CONTA_INVERSOES_FINANCEIRAS,
            anexos.COL_LIQUIDADA_ATE_BIMESTRE,
        )
        investimento = (
            round(investimentos + (inversoes or 0.0), 2)
            if investimentos is not None
            else None
        )
        cidade["despesa_liquidada_exceto_intra_orcamentarias"] = (
            despesa_exceto_intra
        )
        cidade["folha_de_pagamento"] = folha
        cidade["investimento"] = investimento
        cidade["inversoes_financeiras_sem_registro"] = inversoes is None
        cidade["folha_percentual_despesa"] = (
            _percentual(folha, despesa_exceto_intra)
            if folha is not None
            and despesa_exceto_intra is not None
            and despesa_exceto_intra > 0
            else None
        )
        cidade["investimento_percentual_despesa"] = (
            _percentual(investimento, despesa_exceto_intra)
            if investimento is not None
            and despesa_exceto_intra is not None
            and despesa_exceto_intra > 0
            else None
        )
        cidade["investimento_por_habitante"] = _per_capita(
            investimento, populacao
        )
        cidade["transferencias_correntes"] = transf_correntes
        cidade["transferencias_de_capital"] = transf_capital
        cidade["transferencias_total"] = transf_total
        cidade["receita_exceto_intra_orcamentarias"] = receita_exceto_intra
        cidade["dependencia_transferencias_percentual"] = (
            _percentual(transf_total, receita_exceto_intra)
            if transf_total is not None
            and receita_exceto_intra is not None
            and receita_exceto_intra > 0
            else None
        )
        funcoes, total_funcao, sem_registro = _funcoes_do_anexo02(funcao_linhas)
        ordenadas = sorted(
            funcoes.values(),
            key=lambda f: f["liquidada"] if f["liquidada"] is not None else -1,
            reverse=True,
        )
        cidade["total_liquidada_exceto_intra"] = total_funcao
        cidade["funcoes"] = [
            {
                "codigo": f["codigo"],
                "funcao": f["funcao"],
                "empenhada": f["empenhada"],
                "liquidada": f["liquidada"],
                "percentual_do_total": _percentual(f["liquidada"], total_funcao),
                "liquidada_por_habitante": _per_capita(f["liquidada"], populacao),
            }
            for f in ordenadas
        ]
        if sem_registro:
            cidade["funcoes_sem_registro"] = sem_registro
    else:
        cidade["alertas"].append(
            f"RREO do {bimestre}º bimestre de {ano} não consta no extrato "
            f"de entregas ({situacao['situacao']}): ausência não é zero e "
            "nenhum número fiscal é apresentado para esta cidade neste "
            "recorte."
        )
    cidade["limites_lrf"] = _limites_resumo(
        cliente, ente, entregas, ano, bimestre, hoje, falhas
    )
    cidade["entregas"] = _entregas_resumo(entregas, ano, hoje)
    if len(ente["codigo_ibge"]) == 7:
        cidade["cruzamento_sugerido"] = cruzamento_sugerido(ente["codigo_ibge"])
    return cidade


def _diferenca_percentual(valor: float | None, base: float | None) -> float | None:
    if valor is None or base is None or base <= 0:
        return None
    return round(100.0 * (valor - base) / base, 2)


def _funcao_por_habitante(cidade: dict[str, Any], nome_funcao: str) -> float | None:
    for funcao in cidade.get("funcoes") or []:
        if funcao["funcao"] == nome_funcao:
            return funcao["liquidada_por_habitante"]
    return None


def _funcao_percentual(cidade: dict[str, Any], nome_funcao: str) -> float | None:
    for funcao in cidade.get("funcoes") or []:
        if funcao["funcao"] == nome_funcao:
            return funcao["percentual_do_total"]
    return None


def comparar_cidades(
    cidades: list[str] | str,
    ano: int = 0,
    bimestre: int = 0,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Duas ou mais cidades no mesmo exercício e bimestre, sem ranking."""
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    if isinstance(cidades, str):
        cidades = [parte.strip() for parte in cidades.split(";")]
    pedidos = [str(c).strip() for c in (cidades or []) if str(c).strip()]
    if not 2 <= len(pedidos) <= 5:
        return {
            "erro": (
                "Informe de duas a cinco cidades para comparar, cada uma "
                "pelo código IBGE ou por 'Nome/UF'."
            ),
            "fonte": montar_fonte(),
        }
    if bimestre and not 1 <= bimestre <= 6:
        return {
            "erro": "Bimestre fora do intervalo: use de 1 a 6 (ou 0 para o último entregue por todas).",
            "fonte": montar_fonte(),
        }
    if ano and ano > hoje.year:
        return {
            "erro": f"Exercício {ano} ainda não começou; o ano corrente é {hoje.year}.",
            "fonte": montar_fonte(),
        }

    entes: list[dict[str, Any]] = []
    for pedido in pedidos:
        codigo, nome, uf = _parse_cidade(pedido)
        ente, erro = _resolver_ente(cliente, codigo, nome, uf)
        if erro:
            erro["cidade_informada"] = pedido
            return erro
        if any(e["codigo_ibge"] == ente["codigo_ibge"] for e in entes):
            return {
                "erro": f"Cidade repetida na comparação: {ente['nome']} ({ente['codigo_ibge']}).",
                "fonte": montar_fonte(consultas=list(cliente.trilha)),
            }
        entes.append(ente)

    # Exercício/bimestre comuns: sem ano, o exercício mais recente com
    # bimestre entregue por todas; sem bimestre, o último comum entregue.
    def entregas_do_ano(ano_tentativa: int) -> dict[str, list[dict[str, Any]]]:
        return {
            ente["codigo_ibge"]: _entregas_executivo(cliente, ente, ano_tentativa)
            for ente in entes
        }

    def comuns(entregas_por_ente: dict[str, list[dict[str, Any]]]) -> list[int]:
        conjuntos = [set(_periodos_rreo(e)) for e in entregas_por_ente.values()]
        return sorted(set.intersection(*conjuntos)) if conjuntos else []

    alertas: list[str] = []
    if ano:
        ano_escolhido = ano
        entregas_por_ente = entregas_do_ano(ano_escolhido)
    else:
        ano_escolhido = hoje.year
        entregas_por_ente = entregas_do_ano(ano_escolhido)
        if bimestre:
            todas_entregaram = all(
                bimestre in _periodos_rreo(e) for e in entregas_por_ente.values()
            )
        else:
            todas_entregaram = bool(comuns(entregas_por_ente))
        if not todas_entregaram:
            anteriores = entregas_do_ano(hoje.year - 1)
            if bimestre:
                serve = all(
                    bimestre in _periodos_rreo(e) for e in anteriores.values()
                )
            else:
                serve = bool(comuns(anteriores))
            if serve:
                ano_escolhido = hoje.year - 1
                entregas_por_ente = anteriores
                alertas.append(
                    "Sem exercício informado, vale o mais recente com o "
                    f"recorte entregue por todas as cidades: {ano_escolhido}."
                )
    if bimestre:
        bimestre_escolhido = bimestre
    else:
        comuns_ano = comuns(entregas_por_ente)
        if comuns_ano:
            bimestre_escolhido = max(comuns_ano)
        else:
            todos = [
                periodo
                for entregas in entregas_por_ente.values()
                for periodo in _periodos_rreo(entregas)
            ]
            bimestre_escolhido = (
                max(todos)
                if todos
                else 6 if ano_escolhido < hoje.year
                else max(1, min(6, (hoje.month - 1) // 2))
            )
            alertas.append(
                "Nenhum bimestre foi entregue por todas as cidades neste "
                f"exercício; o recorte mostrado é o {bimestre_escolhido}º "
                "bimestre e a diferença percentual é recusada."
            )

    falhas: list[str] = []
    coletadas = [
        _coletar_cidade(
            cliente, ente, entregas_por_ente[ente["codigo_ibge"]],
            ano_escolhido, bimestre_escolhido, hoje, falhas,
        )
        for ente in entes
    ]

    # Comparabilidade: percentual comparativo só com recortes iguais.
    motivos: list[str] = []
    motivos_per_capita: list[str] = []
    motivos_limites: list[str] = []
    declaradas: list[str] = []
    esferas = {c["ente"]["esfera"] for c in coletadas}
    if len(esferas) > 1:
        motivos.append(
            "esferas diferentes ("
            + ", ".join(sorted({c['ente']['esfera_nome'] for c in coletadas}))
            + "): responsabilidades distintas, percentual comparativo recusado"
        )
        motivos_limites.append("esferas diferentes")
    nao_entregues = [c for c in coletadas if not c["entregue"]]
    if nao_entregues:
        motivos.append(
            "recorte não entregue por "
            + ", ".join(
                f"{c['ente']['nome']} ({c['situacao']})" for c in nao_entregues
            )
            + ": ausência não é zero"
        )
    sem_valores = [
        c for c in coletadas
        if c["entregue"]
        and (c.get("receita_arrecadada") is None or c.get("despesa_liquidada") is None)
    ]
    if sem_valores:
        motivos.append(
            "Anexo 01 vazio ou indisponível em "
            + ", ".join(c["ente"]["nome"] for c in sem_valores)
        )
    sem_populacao = [c for c in coletadas if c["entregue"] and not c.get("populacao")]
    if sem_populacao:
        motivos_per_capita.append(
            "sem população confiável do exercício em "
            + ", ".join(c["ente"]["nome"] for c in sem_populacao)
            + ": per capita comparativo recusado, nunca estimado"
        )
    tipos = {c["tipo_demonstrativo"] for c in coletadas}
    if len(tipos) > 1:
        declaradas.append(
            "tipos de demonstrativo diferentes ("
            + " × ".join(sorted(tipos))
            + "): os anexos usados são os mesmos conceitos, com menos "
            "detalhe no simplificado"
        )
    populacoes = [c["populacao"] for c in coletadas if c.get("populacao")]
    if len(populacoes) == len(coletadas) and min(populacoes) > 0:
        razao = max(populacoes) / min(populacoes)
        if razao >= 10:
            declaradas.append(
                f"portes muito diferentes (maior população {razao:.1f}× a "
                "menor): valor absoluto engana, leia o per capita"
            )
            alertas.append(
                "Cidades de portes muito diferentes: a comparação honesta "
                "é a por habitante, com porte e população declarados."
            )
    fins_rgf = {
        c["limites_lrf"].get("fim_do_periodo")
        for c in coletadas
        if c["limites_lrf"].get("entregue")
    }
    limites_todas = all(
        c["limites_lrf"].get("entregue")
        and (c["limites_lrf"].get("despesa_com_pessoal") or {}).get(
            "percentual_sobre_rcl_ajustada"
        )
        is not None
        for c in coletadas
    )
    if not limites_todas:
        motivos_limites.append(
            "RGF do recorte não entregue ou sem percentual de pessoal em "
            + ", ".join(
                c["ente"]["nome"]
                for c in coletadas
                if not c["limites_lrf"].get("entregue")
                or (c["limites_lrf"].get("despesa_com_pessoal") or {}).get(
                    "percentual_sobre_rcl_ajustada"
                )
                is None
            )
        )
    elif len(fins_rgf) > 1:
        motivos_limites.append(
            "períodos do RGF terminam em datas diferentes ("
            + ", ".join(sorted(f for f in fins_rgf if f))
            + "): diferença de pontos percentuais recusada"
        )

    comparavel = not motivos
    comparavel_per_capita = comparavel and not motivos_per_capita
    comparavel_limites = not motivos_limites
    base = coletadas[0]
    diferencas: list[dict[str, Any]] = []
    if comparavel or comparavel_limites:
        for cidade in coletadas[1:]:
            linha: dict[str, Any] = {
                "codigo_ibge": cidade["ente"]["codigo_ibge"],
                "cidade": cidade["ente"]["nome"],
                "uf": cidade["ente"]["uf"],
                "base_codigo_ibge": base["ente"]["codigo_ibge"],
                "base_cidade": base["ente"]["nome"],
            }
            if comparavel:
                linha["receita_diferenca_percentual_vs_base"] = _diferenca_percentual(
                    cidade.get("receita_arrecadada"), base.get("receita_arrecadada")
                )
                linha["despesa_liquidada_diferenca_percentual_vs_base"] = (
                    _diferenca_percentual(
                        cidade.get("despesa_liquidada"), base.get("despesa_liquidada")
                    )
                )
            if comparavel_per_capita:
                linha["receita_por_habitante_diferenca_percentual_vs_base"] = (
                    _diferenca_percentual(
                        cidade.get("receita_por_habitante"),
                        base.get("receita_por_habitante"),
                    )
                )
                linha["despesa_liquidada_por_habitante_diferenca_percentual_vs_base"] = (
                    _diferenca_percentual(
                        cidade.get("despesa_liquidada_por_habitante"),
                        base.get("despesa_liquidada_por_habitante"),
                    )
                )
                linha["saude_por_habitante_diferenca_percentual_vs_base"] = (
                    _diferenca_percentual(
                        _funcao_por_habitante(cidade, "Saúde"),
                        _funcao_por_habitante(base, "Saúde"),
                    )
                )
                linha["educacao_por_habitante_diferenca_percentual_vs_base"] = (
                    _diferenca_percentual(
                        _funcao_por_habitante(cidade, "Educação"),
                        _funcao_por_habitante(base, "Educação"),
                    )
                )
            if comparavel_limites:
                pessoal = cidade["limites_lrf"]["despesa_com_pessoal"][
                    "percentual_sobre_rcl_ajustada"
                ]
                pessoal_base = base["limites_lrf"]["despesa_com_pessoal"][
                    "percentual_sobre_rcl_ajustada"
                ]
                linha["pessoal_diferenca_pontos_percentuais_vs_base"] = round(
                    pessoal - pessoal_base, 2
                )
                divida = (cidade["limites_lrf"].get("divida_consolidada_liquida") or {}).get(
                    "percentual_sobre_rcl_ajustada"
                )
                divida_base = (
                    base["limites_lrf"].get("divida_consolidada_liquida") or {}
                ).get("percentual_sobre_rcl_ajustada")
                linha["divida_diferenca_pontos_percentuais_vs_base"] = (
                    round(divida - divida_base, 2)
                    if divida is not None and divida_base is not None
                    else None
                )
            diferencas.append(linha)

    if ano_escolhido == hoje.year and bimestre_escolhido < 6:
        alertas.append(
            "Exercício em andamento: valores acumulados até o bimestre, "
            "não o resultado final do ano."
        )
    if not comparavel:
        alertas.append(
            "Diferença percentual entre as cidades recusada: "
            + "; ".join(motivos)
            + ". Os valores de cada cidade seguem com o recorte declarado."
        )

    metodo = (
        "Mesmo exercício e bimestre do RREO para todas as cidades, "
        "confirmados no extrato de entregas de cada uma: receita e despesa "
        "por etapa do Anexo 01, despesa por função com per capita do "
        "Anexo 02 (população do próprio relatório), limites da LRF do RGF "
        "Anexo 06 no período que fecha junto ou logo antes do bimestre, e "
        "entregas do extrato. Diferença percentual contra a primeira "
        "cidade só quando os recortes são comparáveis; percentual dentro "
        "de cada cidade (função sobre o total, limite sobre a RCL) é da "
        "própria fonte e não é comparação entre cidades. Ordem informada, "
        "sem ranking."
    )
    resposta: dict[str, Any] = {
        "exercicio": ano_escolhido,
        "bimestre": bimestre_escolhido,
        "periodo": f"{bimestre_escolhido}º bimestre de {ano_escolhido}",
        "execucao_em_andamento": ano_escolhido == hoje.year and bimestre_escolhido < 6,
        "comparabilidade": {
            "comparavel": comparavel,
            "comparavel_per_capita": comparavel_per_capita,
            "comparavel_limites_lrf": comparavel_limites,
            "motivos_recusa": motivos,
            "motivos_recusa_per_capita": motivos_per_capita,
            "motivos_recusa_limites_lrf": motivos_limites,
            "diferencas_declaradas": declaradas,
            "criterio": (
                "Mesmo exercício e bimestre entregues por todas, mesma "
                "esfera e valores presentes; per capita exige população "
                "do exercício de todas; limites exigem RGF entregue com "
                "o mesmo fim de período."
            ),
        },
        "cidades": coletadas,
        "resumo_por_cidade": [
            {
                "codigo_ibge": c["ente"]["codigo_ibge"],
                "cidade": c["ente"]["nome"],
                "uf": c["ente"]["uf"],
                "esfera": c["ente"]["esfera_nome"],
                "populacao": c.get("populacao"),
                "entregue": c["entregue"],
                "situacao": c["situacao"],
                "tipo_demonstrativo": c["tipo_demonstrativo"],
                "receita_arrecadada": c.get("receita_arrecadada"),
                "receita_por_habitante": c.get("receita_por_habitante"),
                "despesa_empenhada": c.get("despesa_empenhada"),
                "despesa_liquidada": c.get("despesa_liquidada"),
                "despesa_liquidada_por_habitante": c.get(
                    "despesa_liquidada_por_habitante"
                ),
                "despesa_paga": c.get("despesa_paga"),
                "resultado_execucao": c.get("resultado_execucao"),
            }
            for c in coletadas
        ],
        "funcoes_por_cidade": [
            {
                "codigo_ibge": c["ente"]["codigo_ibge"],
                "cidade": c["ente"]["nome"],
                "uf": c["ente"]["uf"],
                **funcao,
            }
            for c in coletadas
            for funcao in c.get("funcoes") or []
        ],
        "limites_por_cidade": [
            {
                "codigo_ibge": c["ente"]["codigo_ibge"],
                "cidade": c["ente"]["nome"],
                "uf": c["ente"]["uf"],
                "entregue": c["limites_lrf"].get("entregue"),
                "situacao": c["limites_lrf"].get("situacao"),
                "tipo_demonstrativo": c["limites_lrf"].get("tipo_demonstrativo"),
                "periodicidade": c["limites_lrf"].get("periodicidade"),
                "periodo": c["limites_lrf"].get("periodo"),
                "fim_do_periodo": c["limites_lrf"].get("fim_do_periodo"),
                "pessoal_percentual_sobre_rcl_ajustada": (
                    c["limites_lrf"].get("despesa_com_pessoal") or {}
                ).get("percentual_sobre_rcl_ajustada"),
                "pessoal_situacao": (
                    c["limites_lrf"].get("despesa_com_pessoal") or {}
                ).get("situacao"),
                "divida_percentual_sobre_rcl_ajustada": (
                    c["limites_lrf"].get("divida_consolidada_liquida") or {}
                ).get("percentual_sobre_rcl_ajustada"),
            }
            for c in coletadas
        ],
        "entregas_por_cidade": [
            {
                "codigo_ibge": c["ente"]["codigo_ibge"],
                "cidade": c["ente"]["nome"],
                "uf": c["ente"]["uf"],
                "relatorio": entrega["relatorio"],
                "tipo_demonstrativo": entrega["tipo_demonstrativo"],
                "periodicidade": entrega["periodicidade"],
                "periodos_entregues": ",".join(
                    str(p) for p in entrega["periodos_entregues"]
                ),
                "ultimo_periodo_entregue": entrega["ultimo_periodo_entregue"],
                "situacao_ultimo_periodo": entrega["situacao_ultimo_periodo"],
                "data_ultima_entrega": entrega["data_ultima_entrega"],
                "faltando_apos_prazo_referencia": ",".join(
                    str(p) for p in entrega["faltando_apos_prazo_referencia"]
                ),
            }
            for c in coletadas
            for entrega in c["entregas"]
        ],
        "comparacao": {
            "base_codigo_ibge": base["ente"]["codigo_ibge"],
            "base_cidade": base["ente"]["nome"],
            "leitura": (
                "Diferenças contra a primeira cidade informada, na ordem "
                "informada e sem ranking: porte, responsabilidades e "
                "contexto local diferem, e número maior não é número "
                "melhor. Pontos percentuais são diferença de percentuais "
                "da LRF, não variação percentual."
            ),
        },
        "diferencas_vs_base": diferencas,
        "cruzamentos_sugeridos": [
            c["cruzamento_sugerido"] for c in coletadas if "cruzamento_sugerido" in c
        ],
        "alertas": alertas,
        "fonte": montar_fonte(
            exercicio=ano_escolhido,
            periodo=f"{bimestre_escolhido}º bimestre de {ano_escolhido}",
            metodo=metodo,
            consultas=list(cliente.trilha),
            falhas=falhas or None,
        ),
    }
    if falhas:
        resposta["falhas_parciais"] = falhas
    if falhas or nao_entregues:
        resposta["parcial"] = True
    return resposta


# ------------------------------------------------- ranking de municípios
#
# A exceção declarada do spike: ranking estadual varre os municípios da UF
# (extrato + um anexo por município), com concorrência limitada e cache
# longo. O denominador é o coração da resposta: posição só sai com
# incluídos de quantos municípios da UF, excluídos listados com motivo
# (não entregue nunca vira zero nem entra disfarçado) e cobertura
# percentual. Mesmo exercício e bimestre para todos, mesma esfera (só
# municípios), tipo de demonstrativo declarado por município. Ranking de
# per capita não é ranking de qualidade: município pequeno tende a per
# capita alto por repartição mínima de transferências, e isso é dito.

INDICADORES_RANKING = {
    "receita_por_habitante": {
        "nome": "Receita arrecadada por habitante",
        "unidade": "R$/habitante",
        "anexo": anexos.ANEXO_RREO_BALANCO,
        "leitura": (
            "Receita total arrecadada (Anexo 01, acumulado até o "
            "bimestre) dividida pela população do próprio relatório."
        ),
    },
    "despesa_liquidada_por_habitante": {
        "nome": "Despesa liquidada por habitante",
        "unidade": "R$/habitante",
        "anexo": anexos.ANEXO_RREO_BALANCO,
        "leitura": (
            "Despesa total liquidada (Anexo 01, acumulado até o "
            "bimestre) dividida pela população do próprio relatório. "
            "Liquidado é entrega reconhecida, não pagamento."
        ),
    },
    "saude_por_habitante": {
        "nome": "Despesa liquidada em saúde por habitante",
        "unidade": "R$/habitante",
        "anexo": anexos.ANEXO_RREO_FUNCAO,
        "funcao": "Saúde",
        "leitura": (
            "Função Saúde liquidada exceto intra-orçamentárias (Anexo "
            "02, acumulado até o bimestre) dividida pela população do "
            "próprio relatório."
        ),
    },
    "educacao_por_habitante": {
        "nome": "Despesa liquidada em educação por habitante",
        "unidade": "R$/habitante",
        "anexo": anexos.ANEXO_RREO_FUNCAO,
        "funcao": "Educação",
        "leitura": (
            "Função Educação liquidada exceto intra-orçamentárias "
            "(Anexo 02, acumulado até o bimestre) dividida pela "
            "população do próprio relatório."
        ),
    },
    "dependencia_transferencias": {
        "nome": "Dependência de transferências",
        "unidade": "% da receita exceto intra-orçamentárias",
        "anexo": anexos.ANEXO_RREO_BALANCO,
        "leitura": (
            "Transferências correntes e de capital sobre a receita "
            "exceto intra-orçamentárias do mesmo bimestre (Anexo 01). "
            "Dependência é fato estrutural, não acusação: FPM/ICMS são "
            "repartição constitucional e FUNDEB é redistribuição."
        ),
    },
}

_ALIASES_RANKING = {
    "receita": "receita_por_habitante",
    "despesa": "despesa_liquidada_por_habitante",
    "despesa_liquidada": "despesa_liquidada_por_habitante",
    "saude": "saude_por_habitante",
    "educacao": "educacao_por_habitante",
    "dependencia": "dependencia_transferencias",
    "dependencia_de_transferencias": "dependencia_transferencias",
}

# Varredura da UF com concorrência limitada: a fonte não publica limite de
# taxa, o spike respeitou ~1 requisição/s e o desenho é cache longo. Quatro
# em paralelo encurtam a espera sem transformar a consulta em enxame; na
# repetição dentro da sessão, o cache responde.
_CONCORRENCIA_RANKING = 4


def _coletar_municipio_ranking(
    cliente: ClienteSiconfi,
    ente: dict[str, Any],
    ano: int,
    bimestre: int,
    indicador: str,
    hoje: dt.date,
) -> dict[str, Any]:
    """Um município do ranking: incluído com valor, ou excluído com motivo."""
    meta = INDICADORES_RANKING[indicador]
    base: dict[str, Any] = {
        "codigo_ibge": ente["codigo_ibge"],
        "cidade": ente["nome"],
        "uf": ente["uf"],
        "capital": ente["capital"],
    }
    try:
        entregas = _entregas_executivo(cliente, ente, ano)
    except ErroFonte as exc:
        return {
            **base,
            "incluido": False,
            "motivo_exclusao": "falha_na_fonte",
            "situacao": "extrato_indisponivel",
            "detalhe": f"Extrato de entregas indisponível ({exc})",
        }
    tipo, _periodicidade, _periodos = _tipo_e_periodos(entregas, "RREO")
    entrega = next(
        (e for e in entregas if e["relatorio"] == "RREO" and e.get("periodo") == bimestre),
        None,
    )
    situacao = _situacao_periodo(entrega, ano, "B", bimestre, "RREO", hoje)
    base.update(
        {
            "tipo_demonstrativo": tipo,
            "simplificado": tipo.endswith("Simplificado"),
            "situacao": situacao["situacao"],
            "retificado": bool(entrega and entrega.get("status") == "RE"),
        }
    )
    if not situacao["entregue"]:
        return {
            **base,
            "incluido": False,
            "motivo_exclusao": "nao_entregue",
            "detalhe": (
                f"RREO do {bimestre}º bimestre de {ano} não consta no "
                f"extrato ({situacao['situacao']}): ausência não é zero."
            ),
        }
    try:
        linhas = cliente.rreo(
            int(ente["codigo_ibge"]), ano, bimestre, tipo, meta["anexo"]
        )
    except ErroFonte as exc:
        return {
            **base,
            "incluido": False,
            "motivo_exclusao": "falha_na_fonte",
            "detalhe": f"{meta['anexo']} indisponível ({exc})",
        }
    if not linhas:
        return {
            **base,
            "incluido": False,
            "motivo_exclusao": "anexo_vazio",
            "detalhe": (
                f"O extrato registra a entrega, mas o {meta['anexo']} "
                "voltou vazio: nenhum número é apresentado."
            ),
        }
    populacao, populacao_origem = _populacao_das_linhas(linhas, ente, ano, [])
    numerador: float | None
    denominador: float | int | None
    denominador_nome: str
    if indicador == "receita_por_habitante":
        numerador = _valor(
            linhas, anexos.CONTA_RECEITA_TOTAL, anexos.COL_RECEITA_ATE_BIMESTRE
        )
        denominador, denominador_nome = populacao, "população do exercício"
    elif indicador == "despesa_liquidada_por_habitante":
        numerador = _valor(
            linhas, anexos.CONTA_DESPESA_TOTAL, anexos.COL_LIQUIDADA_ATE_BIMESTRE
        )
        denominador, denominador_nome = populacao, "população do exercício"
    elif "funcao" in meta:
        funcoes, _total, _sem = _funcoes_do_anexo02(linhas)
        funcao = funcoes.get(meta["funcao"])
        numerador = funcao["liquidada"] if funcao else None
        denominador, denominador_nome = populacao, "população do exercício"
    else:  # dependencia_transferencias
        correntes = _valor(
            linhas, "TransferenciasCorrentes", anexos.COL_RECEITA_ATE_BIMESTRE
        )
        capital = _valor(
            linhas, "TransferenciasDeCapital", anexos.COL_RECEITA_ATE_BIMESTRE
        )
        numerador = (
            round(correntes + capital, 2)
            if correntes is not None and capital is not None
            else None
        )
        denominador = _valor(
            linhas,
            anexos.CONTA_RECEITA_EXCETO_INTRA,
            anexos.COL_RECEITA_ATE_BIMESTRE,
        )
        denominador_nome = "receita exceto intra-orçamentárias do bimestre"
    if numerador is None:
        return {
            **base,
            "incluido": False,
            "motivo_exclusao": "conta_ausente",
            "detalhe": (
                f"Conta do indicador ausente no {meta['anexo']} "
                "entregue: ausência nunca vira zero."
            ),
            "populacao": populacao,
        }
    if denominador is None or denominador <= 0:
        motivo = (
            "sem_populacao_confiavel"
            if denominador_nome.startswith("população")
            else "denominador_nao_positivo"
        )
        return {
            **base,
            "incluido": False,
            "motivo_exclusao": motivo,
            "detalhe": (
                f"Sem {denominador_nome} confiável no recorte: "
                "indicador recusado, nunca estimado."
            ),
            "populacao": populacao,
            "valor_absoluto": numerador,
        }
    valor = (
        _percentual(numerador, float(denominador))
        if indicador == "dependencia_transferencias"
        else _per_capita(numerador, int(denominador))
    )
    return {
        **base,
        "incluido": True,
        "populacao": populacao,
        "populacao_origem": populacao_origem,
        "valor_indicador": valor,
        "valor_absoluto": numerador,
        "denominador": denominador,
        "denominador_nome": denominador_nome,
    }


def _consultas_resumidas(cliente: ClienteSiconfi) -> list[dict[str, Any]]:
    """Trilha agregada por endpoint: a varredura da UF não despeja centenas
    de entradas no bloco fonte, mas o custo da consulta fica declarado."""
    por_endpoint: dict[str, dict[str, Any]] = {}
    for consulta in cliente.trilha:
        resumo = por_endpoint.setdefault(
            consulta["consulta"],
            {
                "consulta": consulta["consulta"],
                "chamadas": 0,
                "registros": 0,
                "chamadas_do_cache": 0,
            },
        )
        resumo["chamadas"] += 1
        resumo["registros"] += consulta.get("registros") or 0
        if consulta.get("cache"):
            resumo["chamadas_do_cache"] += 1
    return list(por_endpoint.values())


def ranking_municipios_uf(
    uf: str = "",
    indicador: str = "receita_por_habitante",
    ano: int = 0,
    bimestre: int = 0,
    limite: int = 20,
    ordem: str = "descendente",
    codigo_ibge: str = "",
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Ranking dos municípios da UF, com denominador e excluídos declarados."""
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    uf_norm = (uf or "").strip().upper()
    indicador_norm = _normalizar(indicador).replace(" ", "_")
    indicador_norm = _ALIASES_RANKING.get(indicador_norm, indicador_norm)
    ordem_norm = _normalizar(ordem)
    if len(uf_norm) != 2 or not uf_norm.isalpha():
        return {
            "erro": "Informe a UF com duas letras (ex.: ES, MG, SP).",
            "fonte": montar_fonte(),
        }
    if indicador_norm not in INDICADORES_RANKING:
        return {
            "erro": (
                "Indicador desconhecido. Use um de: "
                + ", ".join(sorted(INDICADORES_RANKING))
                + "."
            ),
            "fonte": montar_fonte(),
        }
    if ordem_norm not in ("descendente", "ascendente", "desc", "asc"):
        return {
            "erro": "Ordem desconhecida: use 'descendente' (maior primeiro) ou 'ascendente'.",
            "fonte": montar_fonte(),
        }
    descendente = ordem_norm in ("descendente", "desc")
    if not 1 <= int(limite) <= 700:
        return {
            "erro": "Limite de posições fora do intervalo: use de 1 a 700.",
            "fonte": montar_fonte(),
        }
    if bimestre and not 1 <= bimestre <= 6:
        return {
            "erro": "Bimestre fora do intervalo: use de 1 a 6 (ou 0 para o padrão declarado).",
            "fonte": montar_fonte(),
        }
    if ano and ano > hoje.year:
        return {
            "erro": f"Exercício {ano} ainda não começou; o ano corrente é {hoje.year}.",
            "fonte": montar_fonte(),
        }

    municipios = [
        _ente_publico(linha)
        for linha in cliente.entes()
        if str(linha.get("esfera") or "").strip() == "M"
        and str(linha.get("uf") or "").strip().upper() == uf_norm
    ]
    if not municipios:
        detalhe = (
            "O Distrito Federal não tem municípios: use panorama_fiscal "
            "para o ente distrital."
            if uf_norm == "DF"
            else f"Nenhum município da UF {uf_norm} na lista oficial de entes."
        )
        return {"erro": detalhe, "fonte": montar_fonte(consultas=_consultas_resumidas(cliente))}

    destaque_codigo = "".join(c for c in (codigo_ibge or "") if c.isdigit())
    if destaque_codigo and not any(
        m["codigo_ibge"] == destaque_codigo for m in municipios
    ):
        return {
            "erro": (
                f"O município destacado ({destaque_codigo}) não é município "
                f"da UF {uf_norm} na lista oficial de entes."
            ),
            "fonte": montar_fonte(consultas=_consultas_resumidas(cliente)),
        }

    alertas: list[str] = []
    if not ano:
        # Ranking pede cobertura: o padrão é o exercício anterior fechado,
        # com mais entregas do 6º bimestre que o ano em andamento.
        ano = hoje.year - 1
        bimestre = bimestre or 6
        alertas.append(
            "Sem exercício informado, vale o exercício anterior fechado "
            f"({ano}, {bimestre}º bimestre), com mais entregas que o ano "
            "em andamento."
        )
    elif not bimestre:
        if ano < hoje.year:
            bimestre = 6
        else:
            bimestre = (hoje.month - 1) // 2
            if bimestre < 1:
                return {
                    "erro": (
                        f"Nenhum bimestre de {ano} terminou ainda; informe "
                        "um exercício anterior para o ranking."
                    ),
                    "fonte": montar_fonte(consultas=_consultas_resumidas(cliente)),
                }
            alertas.append(
                f"Exercício em andamento: ranking do {bimestre}º bimestre "
                f"de {ano}, execução parcial acumulada, não o ano fechado."
            )

    meta = INDICADORES_RANKING[indicador_norm]
    with ThreadPoolExecutor(max_workers=_CONCORRENCIA_RANKING) as executor:
        coletados = list(
            executor.map(
                lambda ente: _coletar_municipio_ranking(
                    cliente, ente, ano, bimestre, indicador_norm, hoje
                ),
                municipios,
            )
        )
    incluidos = [c for c in coletados if c["incluido"]]
    excluidos = [c for c in coletados if not c["incluido"]]
    incluidos.sort(
        key=lambda c: (
            -c["valor_indicador"] if descendente else c["valor_indicador"],
            _normalizar(c["cidade"]),
        )
    )
    posicao = 0
    valor_anterior: float | None = None
    for indice, cidade in enumerate(incluidos, start=1):
        if cidade["valor_indicador"] != valor_anterior:
            posicao = indice
            valor_anterior = cidade["valor_indicador"]
        cidade["posicao"] = posicao
        cidade["posicao_de"] = len(incluidos)

    motivos: dict[str, int] = {}
    for excluido in excluidos:
        motivos[excluido["motivo_exclusao"]] = (
            motivos.get(excluido["motivo_exclusao"], 0) + 1
        )
    universo = len(municipios)
    cobertura = _percentual(len(incluidos), universo)
    denominador = {
        "uf": uf_norm,
        "universo_municipios_uf": universo,
        "incluidos_no_ranking": len(incluidos),
        "excluidos": len(excluidos),
        "cobertura_percentual": cobertura,
        "motivos_exclusao": motivos,
        "leitura": (
            f"Posição entre os {len(incluidos)} municípios incluídos, de "
            f"{universo} municípios da UF {uf_norm} no mesmo exercício e "
            "bimestre. Excluído não é zero nem último lugar: é ausência "
            "de recorte comparável, com motivo listado."
        ),
    }
    simplificados = sum(1 for c in incluidos if c.get("simplificado"))
    retificados = sum(1 for c in incluidos if c.get("retificado"))
    comparabilidade = {
        "comparavel": len(incluidos) >= 2,
        "criterio": (
            "Mesmo exercício e bimestre do RREO entregues, mesma esfera "
            "(só municípios da UF), mesmo anexo e conta, denominador do "
            "próprio recorte (população do relatório ou receita exceto "
            "intra do bimestre). Fora disso, o município é excluído com "
            "motivo, nunca estimado."
        ),
        "incluidos_com_demonstrativo_simplificado": simplificados,
        "incluidos_retificados": retificados,
        "diferencas_declaradas": [
            "tipos de demonstrativo diferentes entre os incluídos "
            "(padrão × simplificado): os conceitos do anexo são os "
            "mesmos, com menos detalhe no simplificado"
        ]
        if 0 < simplificados < len(incluidos)
        else [],
    }
    if excluidos:
        alertas.append(
            f"{len(excluidos)} de {universo} municípios fora do ranking "
            f"(cobertura de {cobertura}%): motivos em "
            "denominador.motivos_exclusao e lista em excluidos."
        )
    if cobertura is not None and cobertura < 50:
        alertas.append(
            "Cobertura abaixo da metade dos municípios da UF: o ranking "
            "representa a minoria que entregou o recorte, não o estado."
        )
    if indicador_norm != "dependencia_transferencias":
        alertas.append(
            "Per capita alto não é qualidade nem desperdício: município "
            "pequeno tende a valor por habitante maior pela repartição "
            "mínima de transferências e pelo custo fixo da estrutura. "
            "Leia junto do porte (população declarada em cada linha)."
        )
    else:
        alertas.append(
            "Dependência alta não é acusação: municípios pequenos são "
            "estruturalmente financiados por repartição constitucional "
            "(FPM/ICMS) e FUNDEB."
        )
    if retificados:
        alertas.append(
            f"{retificados} município(s) incluído(s) com o RREO do "
            "bimestre retificado; valores da versão vigente na fonte."
        )

    valores = sorted(c["valor_indicador"] for c in incluidos)
    estatisticas: dict[str, Any] = {}
    if valores:
        meio = len(valores) // 2
        mediana = (
            valores[meio]
            if len(valores) % 2
            else round((valores[meio - 1] + valores[meio]) / 2, 2)
        )
        estatisticas = {
            "mediana": mediana,
            "minimo": valores[0],
            "maximo": valores[-1],
            "unidade": meta["unidade"],
        }
    destaque: dict[str, Any] | None = None
    if destaque_codigo:
        achado = next(
            (c for c in coletados if c["codigo_ibge"] == destaque_codigo), None
        )
        destaque = dict(achado) if achado else None
        if destaque and destaque.get("incluido") and estatisticas:
            destaque["diferenca_percentual_vs_mediana"] = _diferenca_percentual(
                destaque["valor_indicador"], estatisticas["mediana"]
            )
    metodo = (
        f"Ranking de {meta['nome'].lower()} dos municípios da UF "
        f"{uf_norm}, mesmo exercício e bimestre para todos: extrato de "
        f"entregas de cada município confirma a entrega e o tipo de "
        f"demonstrativo, e o {meta['anexo']} traz o valor. "
        f"{meta['leitura']} Denominador declarado: incluídos de quantos "
        "municípios da UF, excluídos com motivo (não entregue, anexo "
        "vazio, conta ausente, sem população/denominador ou falha na "
        "fonte). Empate divide a posição. A varredura consulta extrato "
        "e anexo por município com concorrência limitada e cache longo; "
        "o bloco fonte resume as chamadas por endpoint."
    )
    resposta: dict[str, Any] = {
        "uf": uf_norm,
        "indicador": indicador_norm,
        "indicador_nome": meta["nome"],
        "unidade": meta["unidade"],
        "ordem": "descendente" if descendente else "ascendente",
        "exercicio": ano,
        "bimestre": bimestre,
        "periodo": f"{bimestre}º bimestre de {ano}",
        "execucao_em_andamento": ano == hoje.year and bimestre < 6,
        "denominador": denominador,
        "comparabilidade": comparabilidade,
        "estatisticas_incluidos": estatisticas,
        "ranking": incluidos[: int(limite)],
        "posicoes_devolvidas": min(int(limite), len(incluidos)),
        "excluidos": sorted(
            excluidos, key=lambda c: _normalizar(c["cidade"])
        ),
        "alertas": alertas,
        "fonte": montar_fonte(
            exercicio=ano,
            periodo=f"{bimestre}º bimestre de {ano}",
            metodo=metodo,
            consultas=_consultas_resumidas(cliente),
        ),
    }
    if len(incluidos) < 2:
        resposta["alertas"].append(
            "Ranking recusado: menos de dois municípios com recorte "
            "comparável neste exercício e bimestre. Os incluídos e "
            "excluídos seguem listados com o denominador."
        )
        resposta["ranking"] = []
        resposta["posicoes_devolvidas"] = 0
    if destaque is not None:
        resposta["destaque"] = destaque
    referencia_cruzamento = (
        destaque
        if destaque and destaque.get("incluido")
        else (incluidos[0] if incluidos else None)
    )
    if referencia_cruzamento:
        resposta["cruzamento_sugerido"] = cruzamento_sugerido(
            referencia_cruzamento["codigo_ibge"]
        )
        resposta["cruzamentos_sugeridos"] = [resposta["cruzamento_sugerido"]]
    falhas = [
        f"{c['cidade']}: {c['detalhe']}"
        for c in excluidos
        if c["motivo_exclusao"] == "falha_na_fonte"
    ]
    if falhas:
        resposta["falhas_parciais"] = falhas
    if excluidos or len(incluidos) < 2:
        resposta["parcial"] = True
    if len(incluidos) > int(limite):
        resposta["pode_haver_mais"] = True
    return resposta


# ------------------------------------------- cidades do mesmo porte
#
# A peça do meio entre comparar_cidades (pares escolhidos à mão) e
# ranking_municipios_uf (a UF inteira, misturando portes): dado um
# município, os pares são os de população próxima, e a cidade é situada
# entre eles por mediana e quartis — posição por valor, nunca ranking de
# mérito. A população de pareamento é a da lista oficial de entes
# (/entes), conferida contra a API real em 27/12/2026: os 5.570
# municípios trazem população válida, todos do mesmo exercício declarado
# (2027 na conferência), com UF e região — selecionar pares custa uma
# consulta à lista (cache de 24 h), qualquer que seja a abrangência; o
# custo fiscal é só das cidades tentadas, com teto declarado. O per
# capita dos indicadores continua usando a população do próprio
# relatório e exercício fiscal, como nas demais ferramentas: população
# de pareamento e população do per capita são declaradas separadas e
# podem ser de exercícios diferentes. População é o único critério de
# pareamento: função regional, capitalidade e base econômica não são
# controladas, e isso é dito na resposta.

_ABRANGENCIAS_PORTE = {
    "uf": "uf",
    "estado": "uf",
    "regiao": "regiao",
    "brasil": "brasil",
    "nacional": "brasil",
    "pais": "brasil",
}

_REGIOES_NOME = {
    "NO": "Norte",
    "NE": "Nordeste",
    "SE": "Sudeste",
    "SU": "Sul",
    "CO": "Centro-Oeste",
}

# Indicadores da posição: (nome, unidade, tipo). Tipo decide a diferença
# contra a mediana: per capita em percentual; percentual em pontos
# percentuais, nunca variação percentual de percentual.
_INDICADORES_PORTE = {
    "receita_por_habitante": ("Receita arrecadada por habitante", "R$/habitante", "per_capita"),
    "despesa_liquidada_por_habitante": ("Despesa liquidada por habitante", "R$/habitante", "per_capita"),
    "saude_por_habitante": ("Despesa liquidada em saúde por habitante", "R$/habitante", "per_capita"),
    "educacao_por_habitante": ("Despesa liquidada em educação por habitante", "R$/habitante", "per_capita"),
    "legislativa_por_habitante": (
        "Despesa liquidada na função Legislativa (Câmara) por habitante",
        "R$/habitante",
        "per_capita",
    ),
    "legislativa_percentual_despesa": (
        "Função Legislativa (Câmara) na despesa liquidada",
        "% da despesa liquidada exceto intra-orçamentárias",
        "percentual",
    ),
    "folha_percentual_despesa": (
        "Folha de pagamento na despesa liquidada",
        "% da despesa liquidada exceto intra-orçamentárias",
        "percentual",
    ),
    "investimento_percentual_despesa": (
        "Investimento na despesa liquidada",
        "% da despesa liquidada exceto intra-orçamentárias",
        "percentual",
    ),
    "investimento_por_habitante": (
        "Investimento liquidado por habitante",
        "R$/habitante",
        "per_capita",
    ),
    "dependencia_transferencias_percentual": (
        "Dependência de transferências",
        "% da receita exceto intra-orçamentárias",
        "percentual",
    ),
    "pessoal_percentual_rcl": (
        "Despesa com pessoal sobre a RCL ajustada (LRF)",
        "% da RCL ajustada",
        "percentual",
    ),
    "divida_percentual_rcl": (
        "Dívida consolidada líquida sobre a RCL ajustada (LRF)",
        "% da RCL ajustada",
        "percentual",
    ),
}

# Mediana e quartis com menos de três pares viram enfeite estatístico:
# abaixo disso a posição do indicador é recusada com motivo e os valores
# seguem lado a lado.
_MINIMO_PARES_POSICAO = 3
# Tentativas além do teto de pares, para repor excluídos sem transformar
# a consulta em varredura: o teto de tentativas é declarado na resposta.
_MARGEM_TENTATIVAS_PORTE = 10


def _quantil(valores_ordenados: list[float], q: float) -> float:
    """Quantil por interpolação linear entre os valores ordenados."""
    if len(valores_ordenados) == 1:
        return valores_ordenados[0]
    posicao = (len(valores_ordenados) - 1) * q
    inferior = int(math.floor(posicao))
    superior = min(inferior + 1, len(valores_ordenados) - 1)
    fracao = posicao - inferior
    return round(
        valores_ordenados[inferior] * (1 - fracao)
        + valores_ordenados[superior] * fracao,
        2,
    )


def _valor_indicador_porte(
    cidade: dict[str, Any], indicador: str, fim_rgf_cidade: str | None
) -> tuple[float | None, str | None, str | None]:
    """Valor do indicador numa cidade coletada, ou (None, motivo, detalhe).

    A exclusão é por indicador: sem população do relatório sai do per
    capita, mas continua na dependência; RGF com fim de período
    diferente do da cidade sai dos limites, mas continua no RREO.
    """
    if indicador in (
        "receita_por_habitante",
        "despesa_liquidada_por_habitante",
        "saude_por_habitante",
        "educacao_por_habitante",
        "legislativa_por_habitante",
        "investimento_por_habitante",
    ):
        if not cidade.get("populacao"):
            return None, "sem_populacao_confiavel", (
                "sem população confiável do exercício no relatório: "
                "per capita recusado, nunca estimado"
            )
        if indicador == "receita_por_habitante":
            valor = cidade.get("receita_por_habitante")
        elif indicador == "despesa_liquidada_por_habitante":
            valor = cidade.get("despesa_liquidada_por_habitante")
        elif indicador == "saude_por_habitante":
            valor = _funcao_por_habitante(cidade, "Saúde")
        elif indicador == "educacao_por_habitante":
            valor = _funcao_por_habitante(cidade, "Educação")
        elif indicador == "investimento_por_habitante":
            valor = cidade.get("investimento_por_habitante")
        else:
            valor = _funcao_por_habitante(cidade, "Legislativa")
        if valor is None:
            return None, "conta_ausente", (
                "conta do indicador ausente no anexo entregue: "
                "ausência nunca vira zero"
            )
        return valor, None, None
    if indicador in ("folha_percentual_despesa", "investimento_percentual_despesa"):
        valor = cidade.get(indicador)
        if valor is None:
            return None, "conta_ausente", (
                "conta da natureza da despesa ou total liquidado exceto "
                "intra-orçamentárias ausentes no Anexo 01 do bimestre: "
                "participação recusada, sem tratar ausência como zero"
            )
        return valor, None, None
    if indicador == "legislativa_percentual_despesa":
        valor = _funcao_percentual(cidade, "Legislativa")
        if valor is None:
            return None, "conta_ausente", (
                "função Legislativa ou total liquidado exceto "
                "intra-orçamentárias ausentes no Anexo 02 do "
                "bimestre: participação recusada, sem tratar "
                "ausência como zero"
            )
        return valor, None, None
    if indicador == "dependencia_transferencias_percentual":
        valor = cidade.get("dependencia_transferencias_percentual")
        if valor is None:
            return None, "recorte_nao_comparavel", (
                "transferências ou receita exceto intra ausentes, ou "
                "denominador não positivo, no Anexo 01 do bimestre: "
                "percentual recusado, sem tratar ausência como zero"
            )
        return valor, None, None
    # Limites da LRF: só com RGF entregue e o mesmo fim de período da
    # cidade (quadrimestre e semestre que fecham na mesma data são
    # comparáveis, como em comparar_cidades; tipo e porte declarados).
    limites = cidade.get("limites_lrf") or {}
    if not limites.get("entregue"):
        return None, "rgf_nao_entregue", (
            "RGF do recorte não entregue ou sem período encerrado até "
            "o bimestre: limite indisponível, nunca zero"
        )
    if fim_rgf_cidade is None:
        return None, "rgf_cidade_indisponivel", (
            "a cidade consultada não tem RGF comparável neste recorte: "
            "posição nos limites recusada"
        )
    if limites.get("fim_do_periodo") != fim_rgf_cidade:
        return None, "rgf_fim_de_periodo_diferente", (
            f"RGF termina em {limites.get('fim_do_periodo')}, diferente "
            f"do fim do RGF da cidade ({fim_rgf_cidade}): recorte não "
            "comparável nos limites"
        )
    if indicador == "pessoal_percentual_rcl":
        valor = (limites.get("despesa_com_pessoal") or {}).get(
            "percentual_sobre_rcl_ajustada"
        )
    else:
        valor = (limites.get("divida_consolidada_liquida") or {}).get(
            "percentual_sobre_rcl_ajustada"
        )
    if valor is None:
        return None, "conta_ausente", (
            "percentual do limite ausente no RGF Anexo 06 entregue: "
            "ausência nunca vira zero"
        )
    return valor, None, None


def _coletar_par_porte(
    cliente: ClienteSiconfi,
    ente: dict[str, Any],
    ano: int,
    bimestre: int,
    hoje: dt.date,
) -> dict[str, Any]:
    """Um par tentado: incluído com a coleta, ou excluído com motivo.

    O extrato de entregas decide: não entregue no mesmo exercício e
    bimestre é exclusão nomeada, nunca zero nem último lugar. O
    demonstrativo simplificado do RREO é bimestral como o padrão e
    entra com o tipo declarado; a diferença de periodicidade que
    importa é a do RGF, tratada por indicador.
    """
    falhas: list[str] = []
    try:
        entregas = _entregas_executivo(cliente, ente, ano)
    except ErroFonte as exc:
        return {
            "incluido": False,
            "falhas": [f"{ente['nome']}: extrato de entregas indisponível ({exc})"],
            "exclusao": {
                "codigo_ibge": ente["codigo_ibge"],
                "cidade": ente["nome"],
                "uf": ente["uf"],
                "motivo_exclusao": "falha_na_fonte",
                "situacao": "extrato_indisponivel",
                "detalhe": f"Extrato de entregas indisponível ({exc}).",
            },
        }
    cidade = _coletar_cidade(cliente, ente, entregas, ano, bimestre, hoje, falhas)
    if not cidade["entregue"]:
        return {
            "incluido": False,
            "falhas": falhas,
            "exclusao": {
                "codigo_ibge": ente["codigo_ibge"],
                "cidade": ente["nome"],
                "uf": ente["uf"],
                "motivo_exclusao": "nao_entregue",
                "situacao": cidade["situacao"],
                "tipo_demonstrativo": cidade["tipo_demonstrativo"],
                "detalhe": (
                    f"RREO do {bimestre}º bimestre de {ano} não consta "
                    f"no extrato de entregas ({cidade['situacao']}): "
                    "ausência não é zero."
                ),
            },
        }
    if cidade.get("receita_arrecadada") is None or cidade.get("despesa_liquidada") is None:
        return {
            "incluido": False,
            "falhas": falhas,
            "exclusao": {
                "codigo_ibge": ente["codigo_ibge"],
                "cidade": ente["nome"],
                "uf": ente["uf"],
                "motivo_exclusao": "anexo_vazio_ou_indisponivel",
                "situacao": cidade["situacao"],
                "tipo_demonstrativo": cidade["tipo_demonstrativo"],
                "detalhe": (
                    "O extrato registra a entrega, mas o Anexo 01 voltou "
                    "vazio ou indisponível: nenhum número fiscal é "
                    "apresentado para este par."
                ),
            },
        }
    return {"incluido": True, "falhas": falhas, "cidade": cidade}


def _resumo_cidade_porte(
    cidade: dict[str, Any], papel: str, populacao_cidade: int
) -> dict[str, Any]:
    ente = cidade["ente"]
    populacao_pareamento = ente.get("populacao")
    limites = cidade.get("limites_lrf") or {}
    return {
        "papel": papel,
        "codigo_ibge": ente["codigo_ibge"],
        "cidade": ente["nome"],
        "uf": ente["uf"],
        "regiao": ente.get("regiao"),
        "capital": ente["capital"],
        "populacao_pareamento": populacao_pareamento,
        "razao_populacao_vs_cidade": (
            round(populacao_pareamento / populacao_cidade, 3)
            if populacao_pareamento and populacao_cidade
            else None
        ),
        "populacao_relatorio": cidade.get("populacao"),
        "entregue": cidade["entregue"],
        "situacao": cidade["situacao"],
        "tipo_demonstrativo": cidade["tipo_demonstrativo"],
        "simplificado": cidade["simplificado"],
        "receita_arrecadada": cidade.get("receita_arrecadada"),
        "receita_por_habitante": cidade.get("receita_por_habitante"),
        "despesa_liquidada": cidade.get("despesa_liquidada"),
        "despesa_liquidada_por_habitante": cidade.get(
            "despesa_liquidada_por_habitante"
        ),
        "saude_por_habitante": _funcao_por_habitante(cidade, "Saúde"),
        "educacao_por_habitante": _funcao_por_habitante(cidade, "Educação"),
        "legislativa_por_habitante": _funcao_por_habitante(cidade, "Legislativa"),
        "legislativa_percentual_despesa": _funcao_percentual(cidade, "Legislativa"),
        "folha_percentual_despesa": cidade.get("folha_percentual_despesa"),
        "investimento_percentual_despesa": cidade.get(
            "investimento_percentual_despesa"
        ),
        "investimento_por_habitante": cidade.get(
            "investimento_por_habitante"
        ),
        "dependencia_transferencias_percentual": cidade.get(
            "dependencia_transferencias_percentual"
        ),
        "pessoal_percentual_rcl": (limites.get("despesa_com_pessoal") or {}).get(
            "percentual_sobre_rcl_ajustada"
        ),
        "divida_percentual_rcl": (
            limites.get("divida_consolidada_liquida") or {}
        ).get("percentual_sobre_rcl_ajustada"),
        "rgf_fim_do_periodo": limites.get("fim_do_periodo"),
        "rgf_tipo_demonstrativo": limites.get("tipo_demonstrativo"),
    }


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
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Pares de população próxima e a posição da cidade entre eles.

    Seleção pela população da lista oficial de entes (exercício
    declarado), na abrangência pedida (mesma UF por padrão, região ou
    Brasil), dentro da faixa declarada e ordenada pela proximidade
    populacional. Cidade e pares no mesmo exercício e bimestre do RREO,
    confirmados no extrato de cada um; posição contra mediana e quartis
    dos pares em cada indicador, com denominador declarado e excluídos
    nomeados. Sem ranking de mérito: posição é por valor, maior
    primeiro, e número maior não é número melhor.
    """
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    abrangencia_norm = _ABRANGENCIAS_PORTE.get(
        _normalizar(abrangencia).replace(" ", "_")
    )
    if abrangencia_norm is None:
        return {
            "erro": (
                "Abrangência desconhecida: use 'uf' (mesma UF, padrão), "
                "'regiao' (mesma região) ou 'brasil' (faixa nacional)."
            ),
            "fonte": montar_fonte(),
        }
    if not 1 <= int(limite_pares) <= 20:
        return {
            "erro": "Limite de pares fora do intervalo: use de 1 a 20 (padrão 10).",
            "fonte": montar_fonte(),
        }
    limite_pares = int(limite_pares)
    try:
        faixa_minima = float(faixa_minima)
        faixa_maxima = float(faixa_maxima)
    except (TypeError, ValueError):
        return {
            "erro": "Faixa de população inválida: informe números (padrão 0,5 a 2,0 vezes a população da cidade).",
            "fonte": montar_fonte(),
        }
    if not (0.05 <= faixa_minima <= 1.0 <= faixa_maxima <= 10.0) or faixa_minima >= faixa_maxima:
        return {
            "erro": (
                "Faixa de população fora do intervalo: a mínima vai de "
                "0,05 a 1,0 e a máxima de 1,0 a 10,0 vezes a população "
                "da cidade, com a mínima menor que a máxima (padrão "
                "0,5 a 2,0)."
            ),
            "fonte": montar_fonte(),
        }
    if bimestre and not 1 <= bimestre <= 6:
        return {
            "erro": "Bimestre fora do intervalo: use de 1 a 6 (ou 0 para o padrão declarado).",
            "fonte": montar_fonte(),
        }
    if ano and ano > hoje.year:
        return {
            "erro": f"Exercício {ano} ainda não começou; o ano corrente é {hoje.year}.",
            "fonte": montar_fonte(),
        }

    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    if ente["esfera"] != "M":
        return {
            "erro": (
                "Cidades do mesmo porte é ferramenta de município: o ente "
                f"resolvido é {ente['nome']} ({ente['esfera_nome']}). Para "
                "estado ou Distrito Federal, use comparar_cidades com os "
                "entes escolhidos ou panorama_fiscal."
            ),
            "ente": ente,
            "fonte": montar_fonte(consultas=_consultas_resumidas(cliente)),
        }
    populacao_cidade = ente.get("populacao")
    if not isinstance(populacao_cidade, (int, float)) or populacao_cidade <= 0:
        return {
            "erro": (
                "A lista oficial de entes não traz população válida para "
                f"{ente['nome']}/{ente['uf']}: sem população de "
                "pareamento declarada, nenhum par é selecionado — "
                "população nunca é estimada nem tratada como zero."
            ),
            "ente": ente,
            "fonte": montar_fonte(consultas=_consultas_resumidas(cliente)),
        }
    populacao_cidade = int(populacao_cidade)
    exercicio_populacao = ente.get("populacao_exercicio")
    if abrangencia_norm == "regiao" and not ente.get("regiao"):
        return {
            "erro": (
                "A lista oficial de entes não declara a região de "
                f"{ente['nome']}/{ente['uf']}: use abrangência 'uf' ou "
                "'brasil'."
            ),
            "ente": ente,
            "fonte": montar_fonte(consultas=_consultas_resumidas(cliente)),
        }

    alertas: list[str] = []
    if not ano:
        # Como no ranking: cobertura pede o exercício anterior fechado.
        ano = hoje.year - 1
        bimestre = bimestre or 6
        alertas.append(
            "Sem exercício informado, vale o exercício anterior fechado "
            f"({ano}, {bimestre}º bimestre), com mais entregas que o ano "
            "em andamento."
        )
    elif not bimestre:
        if ano < hoje.year:
            bimestre = 6
        else:
            bimestre = (hoje.month - 1) // 2
            if bimestre < 1:
                return {
                    "erro": (
                        f"Nenhum bimestre de {ano} terminou ainda; informe "
                        "um exercício anterior."
                    ),
                    "fonte": montar_fonte(
                        consultas=_consultas_resumidas(cliente)
                    ),
                }
            alertas.append(
                f"Exercício em andamento: recorte do {bimestre}º bimestre "
                f"de {ano}, execução parcial acumulada, não o ano fechado."
            )

    # Seleção de pares: uma leitura da lista de entes (cache de 24 h),
    # sem consultar extrato nem anexo de quem não for tentado.
    linhas = cliente.entes()
    vistos: set[str] = set()
    universo: list[dict[str, Any]] = []
    for linha in linhas:
        if str(linha.get("esfera") or "").strip() != "M":
            continue
        candidato = _ente_publico(linha)
        if candidato["codigo_ibge"] == ente["codigo_ibge"]:
            continue
        if candidato["codigo_ibge"] in vistos:
            continue
        vistos.add(candidato["codigo_ibge"])
        if abrangencia_norm == "uf" and candidato["uf"] != ente["uf"]:
            continue
        if abrangencia_norm == "regiao" and candidato.get("regiao") != ente.get("regiao"):
            continue
        universo.append(candidato)
    sem_populacao = [
        c
        for c in universo
        if not isinstance(c.get("populacao"), (int, float)) or c["populacao"] <= 0
    ]
    ids_sem_populacao = {id(c) for c in sem_populacao}
    com_populacao = [c for c in universo if id(c) not in ids_sem_populacao]
    piso = faixa_minima * populacao_cidade
    teto = faixa_maxima * populacao_cidade
    candidatos = [
        c for c in com_populacao if piso <= c["populacao"] <= teto
    ]
    fora_da_faixa = len(com_populacao) - len(candidatos)
    candidatos.sort(
        key=lambda c: (
            abs(math.log(c["populacao"] / populacao_cidade)),
            abs(c["populacao"] - populacao_cidade),
            _normalizar(c["nome"]),
            c["codigo_ibge"],
        )
    )
    teto_tentativas = min(
        len(candidatos), limite_pares + _MARGEM_TENTATIVAS_PORTE
    )
    abrangencia_nome = {
        "uf": f"mesma UF ({ente['uf']})",
        "regiao": (
            f"mesma região ({_REGIOES_NOME.get(ente.get('regiao'), ente.get('regiao'))})"
        ),
        "brasil": "Brasil inteiro (faixa nacional)",
    }[abrangencia_norm]
    selecao = {
        "abrangencia": abrangencia_norm,
        "abrangencia_descricao": abrangencia_nome,
        "faixa_populacao": {
            "minima_vezes_a_cidade": faixa_minima,
            "maxima_vezes_a_cidade": faixa_maxima,
            "piso_habitantes": round(piso),
            "teto_habitantes": round(teto),
        },
        "populacao_pareamento": {
            "cidade": populacao_cidade,
            "exercicio_declarado_na_fonte": exercicio_populacao,
            "origem": (
                "lista oficial de entes do SICONFI (endpoint /entes), "
                "população e exercício declarados pela fonte para cada "
                "município; conferido contra a API real em 27/12/2026 "
                "(5.570 municípios, todos com população válida do "
                "mesmo exercício declarado)"
            ),
            "nota": (
                "A população de pareamento só seleciona os pares e pode "
                "ser de exercício diferente do fiscal; o per capita dos "
                "indicadores usa a população do próprio relatório e "
                "exercício de cada cidade, declarada em cada linha."
            ),
        },
        "criterio": (
            "População próxima é o único critério de pareamento, "
            "ordenado pela proximidade populacional (razão mais perto "
            "de 1 primeiro). Função regional, capitalidade, base "
            "econômica e responsabilidades locais não são controladas: "
            "porte parecido não significa realidade parecida."
        ),
        "limite_pares": limite_pares,
        "teto_tentativas": teto_tentativas,
    }
    custo_esperado = (
        "Selecionar os pares custa uma leitura da lista de entes "
        "(cache de 24 horas no processo), qualquer que seja a "
        "abrangência. O custo fiscal é só das cidades tentadas: a "
        "cidade consultada e até "
        f"{teto_tentativas} pares tentados, cada um com até 4 "
        "consultas (extrato de entregas, RREO Anexo 01, RREO Anexo 02 "
        "e RGF Anexo 06 quando há período encerrado), com concorrência "
        "limitada e cache longo; na repetição dentro da sessão, o "
        "cache responde. Abrangência Brasil não varre o país: só os "
        "pares tentados são consultados."
    )

    falhas: list[str] = []
    resultado_cidade = _coletar_par_porte(cliente, ente, ano, bimestre, hoje)
    falhas.extend(resultado_cidade["falhas"])

    def denominador(incluidos: int, tentados: int, excluidos_coleta: int) -> dict[str, Any]:
        return {
            "universo_municipios_abrangencia": len(universo),
            "excluidos_sem_populacao_pareamento": len(sem_populacao),
            "fora_da_faixa_populacao": fora_da_faixa,
            "candidatos_na_faixa": len(candidatos),
            "pares_tentados": tentados,
            "pares_incluidos": incluidos,
            "pares_excluidos_na_coleta": excluidos_coleta,
            "leitura": (
                f"Pares selecionados de {len(candidatos)} candidatos na "
                f"faixa de população, de {len(universo)} municípios da "
                f"abrangência ({abrangencia_nome}, sem contar a cidade "
                "consultada); incluídos são os que entregaram o mesmo "
                f"exercício e bimestre ({ano}, {bimestre}º bimestre) "
                "com o Anexo 01 presente. Fora da faixa é contagem, "
                "não lista; excluído tentado é nomeado com motivo e "
                "não é zero nem último lugar."
            ),
        }

    metodo = (
        "Pares por população próxima (lista oficial de entes, exercício "
        "declarado) na abrangência e faixa declaradas, ordenados pela "
        "proximidade populacional, com teto de pares e de tentativas. "
        "Cidade e pares no mesmo exercício e bimestre do RREO, "
        "confirmados no extrato de entregas de cada um: receita e "
        "despesa por etapa e dependência de transferências do Anexo 01, "
        "despesa por função com per capita do Anexo 02 (população do "
        "próprio relatório) e limites da LRF do RGF Anexo 06 no período "
        "que fecha junto ou logo antes do bimestre. Posição da cidade "
        "contra mediana e quartis dos pares incluídos em cada "
        "indicador, só com pelo menos três pares comparáveis no "
        "indicador; excluído por indicador é nomeado com motivo. "
        "Posição é por valor (maior primeiro, empate dividindo a "
        "posição), sem ranking de mérito."
    )

    if not resultado_cidade["incluido"]:
        exclusao_cidade = resultado_cidade["exclusao"]
        alertas.append(
            f"{ente['nome']}/{ente['uf']} fora do recorte "
            f"({exclusao_cidade['motivo_exclusao']}): sem a cidade no "
            "mesmo exercício e bimestre, nenhuma posição é calculada e "
            "os pares não são coletados, para não gastar consultas sem "
            "posição possível. Tente outro exercício/bimestre ou veja "
            "entregas_e_prazos."
        )
        resposta: dict[str, Any] = {
            "cidade": ente,
            "exercicio": ano,
            "bimestre": bimestre,
            "periodo": f"{bimestre}º bimestre de {ano}",
            "execucao_em_andamento": ano == hoje.year and bimestre < 6,
            "entregue": False,
            "situacao": exclusao_cidade.get("situacao"),
            "selecao": selecao,
            "denominador": denominador(0, 0, 0),
            "comparabilidade": {
                "comparavel": False,
                "motivos_recusa_posicao": [exclusao_cidade["detalhe"]],
                "criterio": (
                    "Posição só com a cidade e os pares no mesmo "
                    "exercício e bimestre entregues, mesma esfera "
                    "(municípios) e pelo menos três pares comparáveis "
                    "por indicador."
                ),
            },
            "excluidos": [exclusao_cidade],
            "custo_consultas": {
                "estimativa_declarada": custo_esperado,
                "chamadas_realizadas": sum(
                    c["chamadas"] for c in _consultas_resumidas(cliente)
                ),
                "chamadas_por_endpoint": _consultas_resumidas(cliente),
            },
            "parcial": True,
            "alertas": alertas,
            "cruzamento_sugerido": cruzamento_sugerido(ente["codigo_ibge"]),
            "fonte": montar_fonte(
                exercicio=ano,
                periodo=f"{bimestre}º bimestre de {ano}",
                metodo=metodo,
                consultas=_consultas_resumidas(cliente),
                falhas=falhas or None,
            ),
        }
        if falhas:
            resposta["falhas_parciais"] = falhas
        return resposta

    cidade = resultado_cidade["cidade"]
    incluidos: list[dict[str, Any]] = []
    excluidos: list[dict[str, Any]] = []
    tentados = 0
    indice = 0
    while (
        len(incluidos) < limite_pares
        and tentados < teto_tentativas
        and indice < len(candidatos)
    ):
        lote = candidatos[
            indice : indice
            + min(limite_pares - len(incluidos), teto_tentativas - tentados)
        ]
        indice += len(lote)
        tentados += len(lote)
        with ThreadPoolExecutor(max_workers=_CONCORRENCIA_RANKING) as executor:
            resultados = list(
                executor.map(
                    lambda par: _coletar_par_porte(
                        cliente, par, ano, bimestre, hoje
                    ),
                    lote,
                )
            )
        for resultado in resultados:
            falhas.extend(resultado["falhas"])
            if resultado["incluido"]:
                incluidos.append(resultado["cidade"])
            else:
                excluidos.append(resultado["exclusao"])

    motivos_exclusao: dict[str, int] = {}
    for excluido in excluidos:
        motivos_exclusao[excluido["motivo_exclusao"]] = (
            motivos_exclusao.get(excluido["motivo_exclusao"], 0) + 1
        )
    denominador_resposta = denominador(len(incluidos), tentados, len(excluidos))
    denominador_resposta["motivos_exclusao_coleta"] = motivos_exclusao

    fim_rgf_cidade = (cidade.get("limites_lrf") or {}).get("fim_do_periodo")
    if not (cidade.get("limites_lrf") or {}).get("entregue"):
        fim_rgf_cidade = None

    posicao_por_indicador: list[dict[str, Any]] = []
    excluidos_por_indicador: list[dict[str, Any]] = []
    for indicador, (nome_indicador, unidade, tipo) in _INDICADORES_PORTE.items():
        valor_cidade, motivo_cidade, detalhe_cidade = _valor_indicador_porte(
            cidade, indicador, fim_rgf_cidade
        )
        valores_pares: list[float] = []
        excluidos_indicador: list[dict[str, Any]] = []
        for par in incluidos:
            valor, motivo, detalhe = _valor_indicador_porte(
                par, indicador, fim_rgf_cidade
            )
            if valor is None:
                registro = {
                    "indicador": indicador,
                    "codigo_ibge": par["ente"]["codigo_ibge"],
                    "cidade": par["ente"]["nome"],
                    "uf": par["ente"]["uf"],
                    "motivo_exclusao": motivo,
                    "detalhe": detalhe,
                }
                excluidos_indicador.append(registro)
                excluidos_por_indicador.append(registro)
            else:
                valores_pares.append(valor)
        linha: dict[str, Any] = {
            "indicador": indicador,
            "indicador_nome": nome_indicador,
            "unidade": unidade,
            "valor_cidade": valor_cidade,
            "pares_incluidos_no_indicador": len(valores_pares),
            "pares_excluidos_no_indicador": len(excluidos_indicador),
        }
        motivos_recusa: list[str] = []
        if valor_cidade is None:
            motivos_recusa.append(
                f"cidade sem valor comparável no indicador ({detalhe_cidade})"
            )
        if len(valores_pares) < _MINIMO_PARES_POSICAO:
            motivos_recusa.append(
                f"menos de {_MINIMO_PARES_POSICAO} pares comparáveis no "
                f"indicador ({len(valores_pares)} de {len(incluidos)} "
                "pares incluídos): mediana, quartis e posição recusados"
            )
        if motivos_recusa:
            linha["posicao_recusada"] = True
            linha["motivos_recusa"] = motivos_recusa
        else:
            ordenados = sorted(valores_pares)
            mediana = _quantil(ordenados, 0.5)
            linha.update(
                {
                    "posicao_recusada": False,
                    "mediana_pares": mediana,
                    "primeiro_quartil_pares": _quantil(ordenados, 0.25),
                    "terceiro_quartil_pares": _quantil(ordenados, 0.75),
                    "minimo_pares": ordenados[0],
                    "maximo_pares": ordenados[-1],
                    "posicao_cidade": 1
                    + sum(1 for valor in valores_pares if valor > valor_cidade),
                    "posicao_de": len(valores_pares) + 1,
                    "empate_com_par": any(
                        valor == valor_cidade for valor in valores_pares
                    ),
                    "leitura_posicao": (
                        "Posição por valor entre a cidade e os pares "
                        "incluídos no indicador, maior primeiro e empate "
                        "dividindo a posição. Não é ranking de mérito: "
                        "valor maior não é valor melhor."
                    ),
                }
            )
            if tipo == "percentual":
                linha["diferenca_pontos_percentuais_vs_mediana"] = round(
                    valor_cidade - mediana, 2
                )
            else:
                linha["diferenca_percentual_vs_mediana"] = (
                    _diferenca_percentual(valor_cidade, mediana)
                    if mediana > 0
                    else None
                )
        posicao_por_indicador.append(linha)

    simplificados = sum(1 for par in incluidos if par.get("simplificado"))
    retificados = sum(
        1
        for par in incluidos
        if any("retificado" in alerta for alerta in par.get("alertas") or [])
    )
    capitais = [par["ente"]["nome"] for par in incluidos if par["ente"]["capital"]]
    diferencas_declaradas: list[str] = []
    tipos = {cidade["tipo_demonstrativo"]} | {
        par["tipo_demonstrativo"] for par in incluidos
    }
    if len(tipos) > 1:
        diferencas_declaradas.append(
            "tipos de demonstrativo diferentes ("
            + " × ".join(sorted(tipos))
            + "): o RREO simplificado é bimestral como o padrão, com "
            "menos detalhe; nos limites, o RGF simplificado é "
            "semestral e só entra com o mesmo fim de período da cidade"
        )
    if ente["capital"]:
        diferencas_declaradas.append(
            f"{ente['nome']} é capital: funções de capitalidade não são "
            "controladas pelo pareamento por população"
        )
    if capitais:
        diferencas_declaradas.append(
            "pares que são capitais: " + ", ".join(capitais)
        )
    comparavel = len(incluidos) >= _MINIMO_PARES_POSICAO
    motivos_recusa_posicao: list[str] = []
    if not comparavel:
        motivos_recusa_posicao.append(
            f"menos de {_MINIMO_PARES_POSICAO} pares incluídos no mesmo "
            f"recorte ({len(incluidos)} de {tentados} tentados, de "
            f"{len(candidatos)} candidatos na faixa): posição recusada, "
            "valores lado a lado com o denominador declarado"
        )
        alertas.append(
            "Posição entre pares recusada: " + motivos_recusa_posicao[0] + "."
        )
    if excluidos:
        alertas.append(
            f"{len(excluidos)} de {tentados} pares tentados fora da "
            "comparação, nomeados em excluidos com motivo; excluído "
            "não é zero nem último lugar."
        )
    if len(incluidos) < limite_pares and tentados >= teto_tentativas and indice < len(candidatos):
        alertas.append(
            f"Teto de tentativas atingido ({teto_tentativas}) antes de "
            f"completar {limite_pares} pares incluídos: há mais "
            "candidatos na faixa não tentados, declarados no "
            "denominador."
        )
    elif len(incluidos) < limite_pares and indice >= len(candidatos):
        alertas.append(
            "Candidatos na faixa esgotados antes do limite de pares: "
            "amplie a faixa ou a abrangência para mais pares, com o "
            "recorte novo declarado."
        )
    alertas.append(
        "População é o único critério de pareamento: função regional, "
        "capitalidade e base econômica não são controladas. Per capita "
        "alto não é qualidade nem desperdício, e dependência de "
        "transferências é fato estrutural, não acusação."
    )
    if retificados:
        alertas.append(
            f"{retificados} par(es) incluído(s) com o RREO do bimestre "
            "retificado; valores da versão vigente na fonte."
        )
    if ano == hoje.year and bimestre < 6:
        alertas.append(
            "Exercício em andamento: valores acumulados até o bimestre, "
            "não o resultado final do ano."
        )

    pares_resumo = [_resumo_cidade_porte(cidade, "cidade", populacao_cidade)] + [
        _resumo_cidade_porte(par, "par", populacao_cidade) for par in incluidos
    ]
    resposta = {
        "cidade": ente,
        "exercicio": ano,
        "bimestre": bimestre,
        "periodo": f"{bimestre}º bimestre de {ano}",
        "execucao_em_andamento": ano == hoje.year and bimestre < 6,
        "entregue": True,
        "situacao": cidade["situacao"],
        "selecao": selecao,
        "denominador": denominador_resposta,
        "comparabilidade": {
            "comparavel": comparavel,
            "motivos_recusa_posicao": motivos_recusa_posicao,
            "criterio": (
                "Mesmo exercício e bimestre do RREO entregues pela "
                "cidade e pelos pares, mesma esfera (só municípios), "
                "mesmos anexos e contas; per capita só com população "
                "do próprio relatório de cada cidade; limites da LRF "
                "só com RGF entregue de mesmo fim de período que o da "
                "cidade; posição por indicador só com pelo menos três "
                "pares comparáveis nele. Fora disso, exclusão nomeada "
                "com motivo ou posição recusada, nunca estimativa."
            ),
            "pares_com_demonstrativo_simplificado": simplificados,
            "pares_retificados": retificados,
            "diferencas_declaradas": diferencas_declaradas,
        },
        "cidade_resumo": pares_resumo[0],
        "pares": pares_resumo[1:],
        "ordem_pares": (
            "proximidade populacional em relação à cidade (razão mais "
            "perto de 1 primeiro), não por valor de indicador"
        ),
        "posicao_por_indicador": posicao_por_indicador,
        "funcoes_por_cidade": [
            {
                "papel": "cidade" if coletada is cidade else "par",
                "codigo_ibge": coletada["ente"]["codigo_ibge"],
                "cidade": coletada["ente"]["nome"],
                "uf": coletada["ente"]["uf"],
                **funcao,
            }
            for coletada in [cidade, *incluidos]
            for funcao in coletada.get("funcoes") or []
        ],
        "excluidos": excluidos,
        "excluidos_por_indicador": excluidos_por_indicador,
        "excluidos_sem_populacao_pareamento": [
            {
                "codigo_ibge": c["codigo_ibge"],
                "cidade": c["nome"],
                "uf": c["uf"],
                "motivo_exclusao": "sem_populacao_pareamento",
                "detalhe": (
                    "lista oficial de entes sem população válida: fora "
                    "da seleção, nunca tratada como zero"
                ),
            }
            for c in sem_populacao
        ],
        "custo_consultas": {
            "estimativa_declarada": custo_esperado,
            "chamadas_realizadas": sum(
                c["chamadas"] for c in _consultas_resumidas(cliente)
            ),
            "chamadas_por_endpoint": _consultas_resumidas(cliente),
        },
        "alertas": alertas,
        "cruzamento_sugerido": cruzamento_sugerido(ente["codigo_ibge"]),
        "cruzamentos_sugeridos": [
            cruzamento_sugerido(coletada["ente"]["codigo_ibge"])
            for coletada in [cidade, *incluidos]
        ],
        "fonte": montar_fonte(
            exercicio=ano,
            periodo=f"{bimestre}º bimestre de {ano}",
            metodo=metodo,
            consultas=_consultas_resumidas(cliente),
            falhas=falhas or None,
        ),
    }
    if falhas:
        resposta["falhas_parciais"] = falhas
    if excluidos or excluidos_por_indicador or not comparavel:
        resposta["parcial"] = True
    if indice < len(candidatos):
        resposta["pode_haver_mais"] = True
    return resposta


# --------------------------------- projeção do fechamento do exercício
#
# Alerta preventivo, não previsão oficial: a partir do bimestre entregue
# e confirmado no extrato, três estimadores declarados projetam o
# acumulado até dezembro — sazonalidade do ano anterior (mesmo bimestre
# -> fechamento), ritmo médio do exercício e ritmo do último bimestre.
# Os cenários conservador/central/otimista são, por variável, o pior, a
# mediana e o melhor dos três estimadores no sentido fiscal (receita
# menor é conservador; despesa maior é conservador). Sem bimestre
# anterior, sem ano anterior comparável ou com o exercício já fechado,
# a projeção é recusada com motivo e só os valores já entregues ficam.
# Pessoal/RCL projeta a janela de 12 meses mês a mês (RGF Anexo 01 e
# RREO Anexo 03, colunas <MR>): os meses que saem da janela são
# substituídos pela média de 12 meses, média dos últimos 3 ou último
# mês. Mínimos de educação/saúde projetam o percentual aplicado do
# Anexo 14 pela sazonalidade do próprio percentual, pelo ritmo entre
# bimestres e mantendo o percentual atual. Distância a limite só sai
# com recorte comparável; fora disso, recusa com motivo e nenhum campo
# de distância.


def _mediana(valores: list[float]) -> float:
    ordenados = sorted(valores)
    meio = len(ordenados) // 2
    if len(ordenados) % 2:
        return ordenados[meio]
    return (ordenados[meio - 1] + ordenados[meio]) / 2


def _valores_balanco(linhas: list[dict[str, Any]]) -> dict[str, float | None]:
    return {
        "receita": _valor(
            linhas, anexos.CONTA_RECEITA_TOTAL, anexos.COL_RECEITA_ATE_BIMESTRE
        ),
        "despesa_empenhada": _valor(
            linhas, anexos.CONTA_DESPESA_TOTAL, anexos.COL_EMPENHADA_ATE_BIMESTRE
        ),
        "despesa_liquidada": _valor(
            linhas, anexos.CONTA_DESPESA_TOTAL, anexos.COL_LIQUIDADA_ATE_BIMESTRE
        ),
        "despesa_paga": _valor(
            linhas, anexos.CONTA_DESPESA_TOTAL, anexos.COL_PAGA_ATE_BIMESTRE
        ),
    }


def _estimadores_fluxo(
    atual: float,
    bimestre_anterior: float,
    ano_anterior_bimestre: float,
    ano_anterior_fechamento: float,
    bimestre: int,
) -> dict[str, float]:
    restantes = 6 - bimestre
    return {
        "sazonalidade_ano_anterior": round(
            atual * ano_anterior_fechamento / ano_anterior_bimestre, 2
        ),
        "ritmo_medio_do_exercicio": round(
            atual + (atual / bimestre) * restantes, 2
        ),
        "ritmo_ultimo_bimestre": round(
            atual + (atual - bimestre_anterior) * restantes, 2
        ),
    }


def _cenarios_de_estimadores(
    estimadores: dict[str, float], *, maior_e_favoravel: bool
) -> dict[str, float]:
    valores = list(estimadores.values())
    baixo, central, alto = min(valores), round(_mediana(valores), 2), max(valores)
    if maior_e_favoravel:
        return {"conservador": baixo, "central": central, "otimista": alto}
    return {"conservador": alto, "central": central, "otimista": baixo}


def projecao_fechamento_exercicio(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Três cenários estatísticos de fechamento do ano, com premissas.

    Projeção não oficial a partir do bimestre entregue: receita,
    despesa por etapa, resultado, restos a pagar, pessoal sobre a RCL
    contra o limite da LRF e mínimos de educação/saúde quando a base
    sustenta. Base insuficiente recusa o cenário com motivo, sem
    transformar ausência em zero.
    """
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    if bimestre and not 1 <= bimestre <= 6:
        return {
            "erro": "Bimestre fora do intervalo: use de 1 a 6 (ou 0 para o último entregue).",
            "fonte": montar_fonte(),
        }
    if ano and ano > hoje.year:
        return {
            "erro": f"Exercício {ano} ainda não começou; o ano corrente é {hoje.year}.",
            "fonte": montar_fonte(),
        }
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    prep = _preparar_rreo(cliente, ente, ano, bimestre, hoje)
    ano, bimestre = prep["ano"], prep["bimestre"]
    metodo = (
        "Projeção estatística não oficial a partir do bimestre entregue "
        "e confirmado no extrato de entregas. Receita e despesa por "
        "etapa (RREO Anexo 01) projetadas por três estimadores "
        "declarados — sazonalidade do ano anterior (mesmo bimestre até "
        "o fechamento), ritmo médio do exercício e ritmo do último "
        "bimestre —; conservador/central/otimista são o pior, a mediana "
        "e o melhor estimador no sentido fiscal. Pessoal sobre a RCL "
        "projeta a janela de 12 meses mês a mês (RGF Anexo 01 e RREO "
        "Anexo 03) contra os limites do RGF Anexo 06. Mínimos de "
        "educação e saúde projetam o percentual aplicado do Anexo 14. "
        "Distância a limite só com recorte comparável; fora disso, "
        "recusa com motivo e nenhum campo de distância."
    )
    if not prep["situacao"]["entregue"]:
        return _resposta_nao_entregue(ente, prep, "RREO", cliente, metodo)

    codigo = int(ente["codigo_ibge"])
    tipo = prep["tipo_demonstrativo"]
    falhas: list[str] = []

    def buscar_rreo(ano_q: int, bim_q: int, tipo_q: str, anexo: str, rotulo: str):
        try:
            return cliente.rreo(codigo, ano_q, bim_q, tipo_q, anexo)
        except ErroFonte as exc:
            falhas.append(f"{rotulo} indisponível: {exc}")
            return []

    balanco = buscar_rreo(ano, bimestre, tipo, anexos.ANEXO_RREO_BALANCO, "Anexo 01")
    resumo = buscar_rreo(ano, bimestre, tipo, anexos.ANEXO_RREO_RESUMO, "Anexo 14")
    entregas = _entregas_executivo(cliente, ente, ano)
    entregas_anterior = _entregas_executivo(cliente, ente, ano - 1)
    tipo_anterior, _per, periodos_anterior = _tipo_e_periodos(
        entregas_anterior, "RREO"
    )

    atuais = _valores_balanco(balanco)
    motivos: list[str] = []
    if bimestre >= 6:
        motivos.append(
            "o 6º bimestre já é o fechamento do exercício: não há o que "
            "projetar, os valores são os realizados"
        )
    if bimestre < 2:
        motivos.append(
            "só o 1º bimestre entregue: ritmo do último bimestre e "
            "sazonalidade não sustentam cenário honesto"
        )
    if bimestre >= 2 and (bimestre - 1) not in prep["periodos_entregues"]:
        motivos.append(
            f"o {bimestre - 1}º bimestre de {ano} não consta no extrato "
            "de entregas: sem o ritmo do último bimestre, o cenário é "
            "recusado (ausência nunca vira zero)"
        )
    if bimestre not in periodos_anterior or 6 not in periodos_anterior:
        motivos.append(
            f"sem ano anterior comparável: o RREO de {ano - 1} não tem o "
            f"{bimestre}º e o 6º bimestres entregues no extrato, e a "
            "sazonalidade é premissa declarada da projeção"
        )
    if any(valor is None for valor in atuais.values()):
        motivos.append(
            "conta de receita ou despesa ausente no Anexo 01 entregue: "
            "ausência nunca vira zero nem projeção"
        )

    balanco_anterior_bim: list[dict[str, Any]] = []
    balanco_prev_bim: list[dict[str, Any]] = []
    balanco_prev_fim: list[dict[str, Any]] = []
    resumo_anterior_bim: list[dict[str, Any]] = []
    resumo_prev_bim: list[dict[str, Any]] = []
    resumo_prev_fim: list[dict[str, Any]] = []
    if not motivos:
        balanco_anterior_bim = buscar_rreo(
            ano, bimestre - 1, tipo, anexos.ANEXO_RREO_BALANCO,
            f"Anexo 01 do {bimestre - 1}º bimestre",
        )
        balanco_prev_bim = buscar_rreo(
            ano - 1, bimestre, tipo_anterior, anexos.ANEXO_RREO_BALANCO,
            f"Anexo 01 do {bimestre}º bimestre de {ano - 1}",
        )
        balanco_prev_fim = buscar_rreo(
            ano - 1, 6, tipo_anterior, anexos.ANEXO_RREO_BALANCO,
            f"Anexo 01 do fechamento de {ano - 1}",
        )
        resumo_anterior_bim = buscar_rreo(
            ano, bimestre - 1, tipo, anexos.ANEXO_RREO_RESUMO,
            f"Anexo 14 do {bimestre - 1}º bimestre",
        )
        resumo_prev_bim = buscar_rreo(
            ano - 1, bimestre, tipo_anterior, anexos.ANEXO_RREO_RESUMO,
            f"Anexo 14 do {bimestre}º bimestre de {ano - 1}",
        )
        resumo_prev_fim = buscar_rreo(
            ano - 1, 6, tipo_anterior, anexos.ANEXO_RREO_RESUMO,
            f"Anexo 14 do fechamento de {ano - 1}",
        )
        anteriores = _valores_balanco(balanco_anterior_bim)
        prev_bim = _valores_balanco(balanco_prev_bim)
        prev_fim = _valores_balanco(balanco_prev_fim)
        for variavel in atuais:
            if (
                anteriores[variavel] is None
                or not prev_bim[variavel]
                or prev_fim[variavel] is None
            ):
                motivos.append(
                    f"conta de {variavel.replace('_', ' ')} ausente ou não "
                    "positiva na base de comparação (bimestre anterior ou "
                    "ano anterior): cenário recusado para não projetar "
                    "sobre ausência"
                )
                break

    periodo_nome = f"{bimestre}º bimestre de {ano}"
    resposta = _base_resposta(ente, prep, cliente, metodo, periodo_nome, falhas)
    resposta["bimestre"] = bimestre
    resposta["tipo_demonstrativo"] = tipo
    resposta["projecao_oficial"] = False
    resposta["leitura"] = (
        "Projeção estatística, não previsão oficial nem compromisso do "
        "ente: mudanças de receita, decretos, emendas e decisões de "
        "gestão podem alterar o fechamento. Nenhum cenário é certeza; "
        "os três vão sempre lado a lado."
    )
    resposta["valores_ja_entregues"] = {
        "recorte": f"acumulado até o {periodo_nome}, RREO Anexo 01",
        **atuais,
        "resultado_execucao": (
            round(atuais["receita"] - atuais["despesa_empenhada"], 2)
            if atuais["receita"] is not None
            and atuais["despesa_empenhada"] is not None
            else None
        ),
    }
    resposta["premissas"] = [
        "Fórmula do fluxo (receita e cada etapa da despesa): "
        "sazonalidade = acumulado atual × (fechamento do ano anterior ÷ "
        "mesmo bimestre do ano anterior); ritmo médio = acumulado atual "
        "+ (acumulado atual ÷ bimestres decorridos) × bimestres "
        "restantes; ritmo do último bimestre = acumulado atual + "
        "(acumulado atual − acumulado do bimestre anterior) × bimestres "
        "restantes.",
        "Conservador é o pior estimador no sentido fiscal (receita "
        "menor, despesa maior), central é a mediana dos três e otimista "
        "é o melhor; resultado do cenário combina receita e despesa do "
        "mesmo cenário.",
        "Restos a pagar do cenário: inscrição potencial do exercício = "
        "empenhada projetada − paga projetada (processados = liquidada "
        "− paga; não processados = empenhada − liquidada, com piso "
        "zero), somada ao saldo atual de restos de exercícios "
        "anteriores do Anexo 14 sem projetar pagamento nem cancelamento "
        "desse saldo — premissa declarada, tende a superestimar o total.",
        "Pessoal/RCL: os meses que saem da janela de 12 meses até "
        "dezembro são substituídos, mês a mês, pela média dos 12 meses, "
        "pela média dos últimos 3 ou pelo último mês (despesa líquida "
        "mensal do RGF Anexo 01, mais as inscritas em restos a pagar "
        "não processados atuais mantidas constantes; RCL ajustada do "
        "RREO Anexo 03, mesmo fim de período); conservador combina "
        "pessoal maior com RCL menor.",
        "Mínimos: percentual aplicado projetado pela sazonalidade do "
        "próprio percentual no ano anterior, pelo ritmo entre os dois "
        "últimos bimestres e mantendo o percentual atual; distância em "
        "pontos percentuais ao mínimo legal do Anexo 14.",
        f"Recorte real usado: {tipo} do {periodo_nome}"
        + (
            " (demonstrativo simplificado de município pequeno; o RREO "
            "segue bimestral e o RGF, semestral)"
            if prep["simplificado"]
            else ""
        )
        + f", ano anterior {ano - 1} no mesmo bimestre e no fechamento.",
    ]
    alertas: list[str] = resposta["alertas"]
    if falhas:
        resposta["falhas_parciais"] = falhas

    if motivos:
        resposta["cenarios"] = []
        resposta["projecao_recusada"] = {"motivos": motivos}
        resposta["parcial"] = True
        alertas.append(
            "Projeção recusada: " + "; ".join(motivos) + ". Os valores "
            "já entregues ficam preservados acima, sem cenário inventado."
        )
        resposta["fonte"]["consultas"] = list(cliente.trilha)
        return resposta

    anteriores = _valores_balanco(balanco_anterior_bim)
    prev_bim = _valores_balanco(balanco_prev_bim)
    prev_fim = _valores_balanco(balanco_prev_fim)
    estimadores_por_variavel: list[dict[str, Any]] = []
    cenarios_fluxo: dict[str, dict[str, float]] = {}
    for variavel, favoravel_maior in (
        ("receita", True),
        ("despesa_empenhada", False),
        ("despesa_liquidada", False),
        ("despesa_paga", False),
    ):
        estimadores = _estimadores_fluxo(
            atuais[variavel], anteriores[variavel],
            prev_bim[variavel], prev_fim[variavel], bimestre,
        )
        cenarios = _cenarios_de_estimadores(
            estimadores, maior_e_favoravel=favoravel_maior
        )
        cenarios_fluxo[variavel] = cenarios
        estimadores_por_variavel.append(
            {
                "variavel": variavel,
                "valor_ate_o_bimestre": atuais[variavel],
                "ritmo_ultimo_bimestre_valor": round(
                    atuais[variavel] - anteriores[variavel], 2
                ),
                "ano_anterior_mesmo_bimestre": prev_bim[variavel],
                "ano_anterior_fechamento": prev_fim[variavel],
                "estimadores": estimadores,
                "cenarios": cenarios,
            }
        )
    resposta["estimadores_por_variavel"] = estimadores_por_variavel

    saldo_restos_anteriores = _valor(
        resumo, anexos.CONTA_RESTOS_TOTAL, "Saldo a Pagar"
    )

    # ---- pessoal sobre a RCL (janela de 12 meses, mês a mês)
    pessoal: dict[str, Any] = {}
    limites = _limites_resumo(cliente, ente, entregas, ano, bimestre, hoje, falhas)
    motivos_pessoal: list[str] = []
    if not limites.get("entregue"):
        motivos_pessoal.append(
            "RGF do recorte não entregue ou sem período encerrado até o "
            "bimestre: percentual de pessoal projetado e distância ao "
            "limite recusados, nunca zero"
        )
    mes_fim_rgf = None
    if limites.get("periodo"):
        meses_periodo = 4 if limites["periodicidade"] == "Q" else 6
        mes_fim_rgf = limites["periodo"] * meses_periodo
        if mes_fim_rgf >= 12:
            motivos_pessoal.append(
                "o RGF entregue já fecha em dezembro: percentual de "
                "pessoal é o realizado do exercício, sem projeção"
            )
    cenarios_pessoal_pct: dict[str, float] = {}
    if not motivos_pessoal and mes_fim_rgf:
        restantes_meses = 12 - mes_fim_rgf
        bimestre_rgf = mes_fim_rgf // 2
        try:
            rgf_pessoal = cliente.rgf(
                codigo, ano, limites["periodo"], limites["periodicidade"],
                limites["tipo_demonstrativo"], ente["esfera"], "E",
                anexos.ANEXO_RGF_PESSOAL,
            )
        except ErroFonte as exc:
            rgf_pessoal = []
            falhas.append(f"RGF Anexo 01 indisponível: {exc}")
        try:
            rgf_resumo = cliente.rgf(
                codigo, ano, limites["periodo"], limites["periodicidade"],
                limites["tipo_demonstrativo"], ente["esfera"], "E",
                anexos.ANEXO_RGF_RESUMO,
            )
        except ErroFonte as exc:
            rgf_resumo = []
            falhas.append(f"RGF Anexo 06 indisponível: {exc}")
        rcl_linhas = buscar_rreo(
            ano, bimestre_rgf, tipo, anexos.ANEXO_RREO_RCL,
            f"Anexo 03 do {bimestre_rgf}º bimestre (RCL mensal)",
        )
        mensal_pessoal = [
            _valor(rgf_pessoal, anexos.CONTA_PESSOAL_LIQUIDA_MENSAL, coluna)
            for coluna in anexos.COLUNAS_MENSAIS_12M
        ]
        total_pessoal_atual = _valor(
            rgf_pessoal, anexos.CONTA_PESSOAL_TOTAL, "Valor"
        )
        mensal_rcl = [
            _valor(rcl_linhas, anexos.CONTA_RCL_AJUSTADA_PESSOAL, coluna)
            for coluna in anexos.COLUNAS_MENSAIS_12M
        ]
        if (
            any(v is None for v in mensal_pessoal)
            or sum(v for v in mensal_pessoal if v) <= 0
            or total_pessoal_atual is None
        ):
            motivos_pessoal.append(
                "série mensal de pessoal do RGF Anexo 01 ausente ou "
                "incompleta neste recorte: projeção de pessoal recusada"
            )
        if any(v is None for v in mensal_rcl) or sum(
            v for v in mensal_rcl if v
        ) <= 0:
            motivos_pessoal.append(
                "série mensal da RCL ajustada do RREO Anexo 03 ausente "
                "ou incompleta no mesmo fim de período do RGF: "
                "percentual projetado recusado para não misturar bases"
            )
        if not motivos_pessoal:
            def projetar_janela(mensal: list[float]) -> dict[str, float]:
                ficam = sum(mensal[restantes_meses:])
                estimadores = {
                    "media_12_meses": ficam
                    + restantes_meses * (sum(mensal) / 12),
                    "media_ultimos_3_meses": ficam
                    + restantes_meses * (sum(mensal[-3:]) / 3),
                    "ultimo_mes": ficam + restantes_meses * mensal[-1],
                }
                return {k: round(v, 2) for k, v in estimadores.items()}

            # Total do limite = líquida de 12 meses + inscritas em
            # RPNP; a parcela de RPNP atual entra constante, declarada
            # nas premissas.
            rpnp_atual = round(
                total_pessoal_atual - sum(float(v) for v in mensal_pessoal), 2
            )
            est_pessoal = {
                nome: round(valor + rpnp_atual, 2)
                for nome, valor in projetar_janela(
                    [float(v) for v in mensal_pessoal]
                ).items()
            }
            est_rcl = projetar_janela([float(v) for v in mensal_rcl])
            cen_pessoal = _cenarios_de_estimadores(
                est_pessoal, maior_e_favoravel=False
            )
            cen_rcl = _cenarios_de_estimadores(est_rcl, maior_e_favoravel=True)
            _max_v, maximo_pct = _valor_e_percentual(
                rgf_resumo, anexos.CONTA_PESSOAL_MAXIMO
            )
            _prud_v, prudencial_pct = _valor_e_percentual(
                rgf_resumo, anexos.CONTA_PESSOAL_PRUDENCIAL
            )
            _alerta_v, alerta_pct = _valor_e_percentual(
                rgf_resumo, anexos.CONTA_PESSOAL_ALERTA
            )
            cenarios_pessoal: dict[str, Any] = {}
            for nome_cenario in ("conservador", "central", "otimista"):
                pct = _percentual(
                    cen_pessoal[nome_cenario], cen_rcl[nome_cenario]
                )
                cenarios_pessoal_pct[nome_cenario] = pct
                item: dict[str, Any] = {
                    "despesa_com_pessoal_12_meses_projetada": cen_pessoal[
                        nome_cenario
                    ],
                    "rcl_ajustada_12_meses_projetada": cen_rcl[nome_cenario],
                    "percentual_sobre_rcl_ajustada_projetado": pct,
                    "situacao_projetada": _situacao_limite(
                        pct, alerta_pct, prudencial_pct, maximo_pct
                    ),
                }
                if maximo_pct is not None and pct is not None:
                    distancia = {
                        "limite_maximo_pp": round(maximo_pct - pct, 2)
                    }
                    if prudencial_pct is not None:
                        distancia["limite_prudencial_pp"] = round(
                            prudencial_pct - pct, 2
                        )
                    if alerta_pct is not None:
                        distancia["limite_de_alerta_pp"] = round(
                            alerta_pct - pct, 2
                        )
                    item["distancia_ao_limite"] = distancia
                cenarios_pessoal[nome_cenario] = item
            pessoal = {
                "recorte": (
                    f"RGF {limites['tipo_demonstrativo']} período "
                    f"{limites['periodo']} ({limites['periodicidade']}), "
                    f"fim em {limites.get('fim_do_periodo')}; janela de "
                    f"12 meses projetada até dezembro substituindo "
                    f"{restantes_meses} mês(es)"
                ),
                "percentual_atual_sobre_rcl_ajustada": (
                    limites.get("despesa_com_pessoal") or {}
                ).get("percentual_sobre_rcl_ajustada"),
                "limite_maximo_percentual": maximo_pct,
                "limite_prudencial_percentual": prudencial_pct,
                "limite_de_alerta_percentual": alerta_pct,
                "estimadores_pessoal_12_meses": est_pessoal,
                "estimadores_rcl_ajustada_12_meses": est_rcl,
                "cenarios": cenarios_pessoal,
            }
            if maximo_pct is None:
                pessoal["distancia_recusada"] = (
                    "limite máximo de pessoal ausente no RGF Anexo 06 "
                    "deste recorte: distância recusada, sem campo de "
                    "diferença"
                )
            central_pessoal = cenarios_pessoal["central"]
            if central_pessoal["situacao_projetada"] in (
                "acima_do_limite_maximo",
                "acima_do_limite_prudencial",
            ):
                alertas.append(
                    "Alerta preventivo de pessoal: no cenário central a "
                    "despesa com pessoal projetada fecha em "
                    f"{central_pessoal['percentual_sobre_rcl_ajustada_projetado']}% "
                    "da RCL ajustada "
                    f"({central_pessoal['situacao_projetada'].replace('_', ' ')}). "
                    "É trajetória projetada, não descumprimento apurado."
                )
            elif (
                cenarios_pessoal["conservador"]["situacao_projetada"]
                == "acima_do_limite_maximo"
            ):
                alertas.append(
                    "Alerta preventivo de pessoal: só no cenário "
                    "conservador a despesa com pessoal projetada passa do "
                    "limite máximo; no central, fecha em "
                    f"{central_pessoal['percentual_sobre_rcl_ajustada_projetado']}% "
                    "da RCL ajustada."
                )
    if motivos_pessoal:
        pessoal = {
            "projecao_recusada": {"motivos": motivos_pessoal},
            "percentual_atual_sobre_rcl_ajustada": (
                (limites.get("despesa_com_pessoal") or {}).get(
                    "percentual_sobre_rcl_ajustada"
                )
                if limites.get("entregue")
                else None
            ),
        }
        resposta["parcial"] = True
    resposta["pessoal_sobre_rcl"] = pessoal

    # ---- mínimos de educação e saúde (Anexo 14)
    minimos: list[dict[str, Any]] = []
    cenarios_minimos: dict[str, list[dict[str, Any]]] = {
        "conservador": [], "central": [], "otimista": [],
    }
    for conta, nome_minimo in anexos.MINIMOS:
        pct_atual = _valor(resumo, conta, anexos.COL_MINIMO_APLICADO)
        pct_minimo = _valor(resumo, conta, anexos.COL_MINIMO_PERCENTUAL)
        valor_apurado = _valor(resumo, conta, anexos.COL_MINIMO_VALOR)
        if pct_atual is None and valor_apurado is None:
            continue
        item_minimo: dict[str, Any] = {
            "minimo": nome_minimo,
            "valor_apurado_ate_o_bimestre": valor_apurado,
            "percentual_aplicado_ate_o_bimestre": pct_atual,
            "percentual_minimo": pct_minimo,
        }
        pct_anterior = _valor(
            resumo_anterior_bim, conta, anexos.COL_MINIMO_APLICADO
        )
        pct_prev_bim = _valor(resumo_prev_bim, conta, anexos.COL_MINIMO_APLICADO)
        pct_prev_fim = _valor(resumo_prev_fim, conta, anexos.COL_MINIMO_APLICADO)
        motivos_minimo: list[str] = []
        if pct_atual is None:
            motivos_minimo.append(
                "percentual aplicado ausente no Anexo 14 deste bimestre"
            )
        if pct_anterior is None:
            motivos_minimo.append(
                "percentual aplicado do bimestre anterior ausente no "
                "Anexo 14: sem ritmo entre bimestres"
            )
        if not pct_prev_bim or pct_prev_fim is None:
            motivos_minimo.append(
                "sem percentual do ano anterior no mesmo bimestre e no "
                "fechamento: sem sazonalidade do próprio percentual"
            )
        if motivos_minimo:
            item_minimo["projecao_recusada"] = {"motivos": motivos_minimo}
            resposta["parcial"] = True
        else:
            restantes = 6 - bimestre
            estimadores = {
                "sazonalidade_ano_anterior": round(
                    pct_atual * pct_prev_fim / pct_prev_bim, 2
                ),
                "ritmo_entre_bimestres": round(
                    pct_atual + (pct_atual - pct_anterior) * restantes, 2
                ),
                "manter_percentual_atual": pct_atual,
            }
            cenarios = _cenarios_de_estimadores(
                estimadores, maior_e_favoravel=True
            )
            item_minimo["estimadores_percentual"] = estimadores
            item_minimo["cenarios_percentual"] = cenarios
            if pct_minimo is not None:
                item_minimo["distancia_ao_minimo_pp"] = {
                    nome_cenario: round(cenarios[nome_cenario] - pct_minimo, 2)
                    for nome_cenario in cenarios
                }
                if cenarios["central"] < pct_minimo:
                    alertas.append(
                        f"Alerta preventivo de mínimo: {nome_minimo} "
                        f"projeta {cenarios['central']}% no cenário "
                        f"central, abaixo do mínimo de {pct_minimo}% "
                        f"(aplicado até o bimestre: {pct_atual}%). "
                        "Trajetória projetada, não descumprimento apurado; "
                        "o percentual costuma subir no fechamento."
                    )
            else:
                item_minimo["distancia_recusada"] = (
                    "percentual mínimo ausente no Anexo 14 deste "
                    "recorte: distância recusada, sem campo de diferença"
                )
            for nome_cenario in cenarios:
                entrada: dict[str, Any] = {
                    "minimo": nome_minimo,
                    "percentual_projetado": cenarios[nome_cenario],
                }
                if pct_minimo is not None:
                    entrada["distancia_ao_minimo_pp"] = round(
                        cenarios[nome_cenario] - pct_minimo, 2
                    )
                cenarios_minimos[nome_cenario].append(entrada)
        minimos.append(item_minimo)
    if minimos:
        resposta["minimos_educacao_saude"] = minimos
    elif not resumo:
        resposta["minimos_educacao_saude"] = []
        resposta["parcial"] = True
        alertas.append(
            "Anexo 14 vazio ou indisponível neste recorte (no "
            "demonstrativo simplificado ele pode não vir): mínimos de "
            "educação e saúde e saldo de restos anteriores indisponíveis, "
            "nunca zero."
        )

    cenarios_saida: list[dict[str, Any]] = []
    for nome_cenario in ("conservador", "central", "otimista"):
        receita = cenarios_fluxo["receita"][nome_cenario]
        empenhada = cenarios_fluxo["despesa_empenhada"][nome_cenario]
        liquidada = cenarios_fluxo["despesa_liquidada"][nome_cenario]
        paga = cenarios_fluxo["despesa_paga"][nome_cenario]
        inscricao = round(max(0.0, empenhada - paga), 2)
        restos: dict[str, Any] = {
            "inscricao_potencial_do_exercicio": inscricao,
            "processados_potencial": round(max(0.0, liquidada - paga), 2),
            "nao_processados_potencial": round(
                max(0.0, empenhada - liquidada), 2
            ),
            "saldo_restos_anteriores_atual": saldo_restos_anteriores,
        }
        if saldo_restos_anteriores is not None:
            restos["total_estimado"] = round(
                saldo_restos_anteriores + inscricao, 2
            )
            restos["leitura"] = (
                "Total com a premissa declarada de não projetar "
                "pagamento nem cancelamento do saldo anterior."
            )
        else:
            restos["total_recusado_motivo"] = (
                "saldo de restos de exercícios anteriores ausente no "
                "Anexo 14: total recusado, só a inscrição potencial do "
                "exercício é projetada"
            )
        item_cenario: dict[str, Any] = {
            "cenario": nome_cenario,
            "receita_projetada": receita,
            "despesa_empenhada_projetada": empenhada,
            "despesa_liquidada_projetada": liquidada,
            "despesa_paga_projetada": paga,
            "resultado_orcamentario_projetado": round(receita - empenhada, 2),
            "resultado_liquidado_projetado": round(receita - liquidada, 2),
            "restos_a_pagar": restos,
        }
        if nome_cenario in cenarios_pessoal_pct:
            item_cenario["pessoal_percentual_rcl_projetado"] = (
                cenarios_pessoal_pct[nome_cenario]
            )
        if cenarios_minimos[nome_cenario]:
            item_cenario["minimos"] = cenarios_minimos[nome_cenario]
        cenarios_saida.append(item_cenario)
    resposta["cenarios"] = cenarios_saida

    central = cenarios_saida[1]
    conservador = cenarios_saida[0]
    if central["resultado_orcamentario_projetado"] < 0:
        alertas.append(
            "Alerta preventivo de resultado: no cenário central o "
            "exercício fecha com resultado orçamentário projetado de "
            f"R$ {central['resultado_orcamentario_projetado']:,.2f} "
            "(receita menos despesa empenhada). Déficit projetado não é "
            "irregularidade apurada; é trajetória a acompanhar antes do "
            "fechamento."
        )
    elif conservador["resultado_orcamentario_projetado"] < 0:
        alertas.append(
            "Resultado projetado positivo no cenário central "
            f"(R$ {central['resultado_orcamentario_projetado']:,.2f}), "
            "mas negativo no conservador "
            f"(R$ {conservador['resultado_orcamentario_projetado']:,.2f}): "
            "a margem depende do ritmo dos próximos bimestres."
        )
    if falhas:
        resposta["falhas_parciais"] = falhas
        resposta["parcial"] = True
        resposta["fonte"]["falhas"] = falhas
    resposta["fonte"]["consultas"] = list(cliente.trilha)
    return resposta


# --------------------------------------- credibilidade do orçamento (LOA)
#
# A LOA acerta a realidade? Receita prevista inicial (e, em base
# separada, a atualizada) contra a arrecadada, dotação inicial (e a
# atualizada) contra a liquidada, por função, nos exercícios fechados
# (6º bimestre entregue e confirmado no extrato). Erro com sinal:
# positivo é realizado acima do orçado. As duas bases nunca se misturam
# num mesmo percentual; base ausente ou não positiva recusa o erro com
# motivo e nenhum campo de diferença. Créditos adicionais aparecem como
# a variação líquida entre dotação inicial e atualizada, declarada como
# líquida de anulações e remanejamentos. Comparação com cidades do
# mesmo porte (mesma UF, faixa de população declarada) só com mediana e
# quartis dos pares, denominador declarado e sem ranking.


def _erro_vs_base(
    realizado: float | None, base: float | None, rotulo_base: str
) -> dict[str, Any]:
    """Erro com sinal contra uma base declarada, ou recusa sem diferença."""
    if realizado is None:
        return {
            "recusado": True,
            "motivo": (
                f"valor realizado ausente no anexo entregue: erro contra "
                f"a base {rotulo_base} recusado, ausência nunca vira zero"
            ),
        }
    if base is None or base <= 0:
        return {
            "recusado": True,
            "motivo": (
                f"base {rotulo_base} ausente ou não positiva no anexo "
                "entregue: percentual recusado para não dividir por "
                "ausência nem por zero"
            ),
        }
    diferenca = round(realizado - base, 2)
    return {
        "diferenca": diferenca,
        "percentual": round(100.0 * diferenca / base, 2),
    }


def _media(valores: list[float]) -> float | None:
    if not valores:
        return None
    return round(sum(valores) / len(valores), 2)


def _classificar_cronico(erros: list[float]) -> dict[str, Any]:
    """Crônico: >=3 anos, |média|>=10% e mesmo sinal em >=2/3 dos anos."""
    anos = len(erros)
    media = _media(erros)
    acima = sum(1 for e in erros if e > 0)
    abaixo = sum(1 for e in erros if e < 0)
    classificacao = "sem_padrao_cronico"
    if anos >= 3 and media is not None and abs(media) >= 10:
        if media > 0 and acima >= (2 * anos + 2) // 3:
            classificacao = "cronicamente_subestimada"
        elif media < 0 and abaixo >= (2 * anos + 2) // 3:
            classificacao = "cronicamente_superestimada"
    return {
        "anos_comparaveis": anos,
        "erro_medio_percentual": media,
        "anos_realizado_acima_do_orcado": acima,
        "anos_realizado_abaixo_do_orcado": abaixo,
        "classificacao": classificacao,
    }


def credibilidade_do_orcamento(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    anos: int = 5,
    ano_final: int = 0,
    limite_pares: int = 5,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Erro da LOA contra a realidade, por ano e função, com pares.

    Bases inicial e atualizada sempre separadas; exercício sem o 6º
    bimestre entregue fica sem valor, nunca zero. Erro de previsão não
    é má gestão por si: choques de receita e emendas alteram o quadro.
    """
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    if not 1 <= int(anos) <= 8:
        return {
            "erro": "Anos fora do intervalo: use de 1 a 8 exercícios (padrão 5).",
            "fonte": montar_fonte(),
        }
    anos = int(anos)
    if not 0 <= int(limite_pares) <= 10:
        return {
            "erro": (
                "Limite de pares fora do intervalo: use de 0 (sem "
                "comparação) a 10 (padrão 5)."
            ),
            "fonte": montar_fonte(),
        }
    limite_pares = int(limite_pares)
    if ano_final and ano_final > hoje.year:
        return {
            "erro": f"Exercício {ano_final} ainda não começou; o ano corrente é {hoje.year}.",
            "fonte": montar_fonte(),
        }
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    ano_final = ano_final or (hoje.year - 1)
    codigo = int(ente["codigo_ibge"])
    metodo = (
        "RREO Anexos 01 e 02 do 6º bimestre de cada exercício, "
        "confirmado no extrato de entregas antes de qualquer número. "
        "Erro com sinal = (realizado − orçado) ÷ orçado: positivo é "
        "realizado acima do orçado. Base inicial é a LOA (previsão e "
        "dotação iniciais); base atualizada é o orçamento vigente ao "
        "fim do ano — as duas são declaradas e nunca misturadas num "
        "mesmo percentual. Créditos adicionais são a variação líquida "
        "entre dotação inicial e atualizada (líquida de anulações e "
        "remanejamentos, como aparece entre as duas colunas). Função "
        "crônica: pelo menos 3 exercícios comparáveis, erro médio de "
        "pelo menos 10% em módulo e mesmo sinal em pelo menos dois "
        "terços dos anos. Pares do mesmo porte: mesma UF, população "
        "entre 0,5× e 2× a da cidade (lista oficial de entes), mesmo "
        "exercício fechado, mediana e quartis sem ranking."
    )
    falhas: list[str] = []
    serie: list[dict[str, Any]] = []
    for ano in range(ano_final - anos + 1, ano_final + 1):
        try:
            entregas = _entregas_executivo(cliente, ente, ano)
        except ErroFonte as exc:
            falhas.append(f"{ano}: extrato indisponível ({exc})")
            serie.append(
                {
                    "exercicio": ano,
                    "entregue": False,
                    "motivo_recusa": (
                        "extrato de entregas indisponível: ano sem valor, "
                        "nunca zero"
                    ),
                }
            )
            continue
        tipo, _per, periodos = _tipo_e_periodos(entregas, "RREO")
        if 6 not in periodos:
            entrega6 = None
            situacao = _situacao_periodo(entrega6, ano, "B", 6, "RREO", hoje)
            serie.append(
                {
                    "exercicio": ano,
                    "entregue": False,
                    "situacao": situacao["situacao"],
                    "periodos_entregues": periodos,
                    "tipo_demonstrativo": tipo,
                    "motivo_recusa": (
                        "6º bimestre não consta no extrato de entregas "
                        f"({situacao['situacao']}): exercício sem "
                        "fechamento entregue fica sem erro calculado, "
                        "nunca zero"
                    ),
                }
            )
            continue
        try:
            balanco = cliente.rreo(
                codigo, ano, 6, tipo, anexos.ANEXO_RREO_BALANCO
            )
        except ErroFonte as exc:
            balanco = []
            falhas.append(f"{ano}: Anexo 01 indisponível ({exc})")
        try:
            funcao_linhas = cliente.rreo(
                codigo, ano, 6, tipo, anexos.ANEXO_RREO_FUNCAO
            )
        except ErroFonte as exc:
            funcao_linhas = []
            falhas.append(f"{ano}: Anexo 02 indisponível ({exc})")
        if not balanco:
            serie.append(
                {
                    "exercicio": ano,
                    "entregue": True,
                    "tipo_demonstrativo": tipo,
                    "motivo_recusa": (
                        "o extrato registra a entrega do 6º bimestre, "
                        "mas o Anexo 01 voltou vazio ou indisponível: "
                        "nenhum erro é calculado para este ano"
                    ),
                }
            )
            continue
        previsao_inicial = _valor(
            balanco, anexos.CONTA_RECEITA_TOTAL,
            anexos.COL_RECEITA_PREVISAO_INICIAL,
        )
        previsao_atualizada = _valor(
            balanco, anexos.CONTA_RECEITA_TOTAL,
            anexos.COL_RECEITA_PREVISAO_ATUALIZADA,
        )
        realizada = _valor(
            balanco, anexos.CONTA_RECEITA_TOTAL, anexos.COL_RECEITA_ATE_BIMESTRE
        )
        dotacao_inicial = _valor(
            balanco, anexos.CONTA_DESPESA_TOTAL, anexos.COL_DOTACAO_INICIAL
        )
        dotacao_atualizada = _valor(
            balanco, anexos.CONTA_DESPESA_TOTAL, anexos.COL_DOTACAO_ATUALIZADA
        )
        empenhada = _valor(
            balanco, anexos.CONTA_DESPESA_TOTAL,
            anexos.COL_EMPENHADA_ATE_BIMESTRE,
        )
        liquidada = _valor(
            balanco, anexos.CONTA_DESPESA_TOTAL,
            anexos.COL_LIQUIDADA_ATE_BIMESTRE,
        )
        paga = _valor(
            balanco, anexos.CONTA_DESPESA_TOTAL, anexos.COL_PAGA_ATE_BIMESTRE
        )
        creditos = _erro_vs_base(
            dotacao_atualizada, dotacao_inicial, "dotação inicial (LOA)"
        )
        receita = {
            "previsao_inicial_loa": previsao_inicial,
            "previsao_atualizada": previsao_atualizada,
            "realizada": realizada,
            "erro_vs_inicial": _erro_vs_base(
                realizada, previsao_inicial, "previsão inicial (LOA)"
            ),
            "erro_vs_atualizada": _erro_vs_base(
                realizada, previsao_atualizada, "previsão atualizada"
            ),
            "revisao_da_previsao": _erro_vs_base(
                previsao_atualizada, previsao_inicial,
                "previsão inicial (LOA)",
            ),
        }
        despesa = {
            "dotacao_inicial_loa": dotacao_inicial,
            "dotacao_atualizada": dotacao_atualizada,
            "creditos_adicionais_liquidos": creditos,
            "empenhada": empenhada,
            "liquidada": liquidada,
            "paga": paga,
            "erro_liquidada_vs_inicial": _erro_vs_base(
                liquidada, dotacao_inicial, "dotação inicial (LOA)"
            ),
            "erro_liquidada_vs_atualizada": _erro_vs_base(
                liquidada, dotacao_atualizada, "dotação atualizada"
            ),
        }
        funcoes, _total, _sem = _funcoes_do_anexo02(funcao_linhas)
        funcoes_saida = []
        for funcao in sorted(
            funcoes.values(), key=lambda f: f["codigo"]
        ):
            funcoes_saida.append(
                {
                    "codigo": funcao["codigo"],
                    "funcao": funcao["funcao"],
                    "dotacao_inicial_loa": funcao.get("dotacao_inicial"),
                    "dotacao_atualizada": funcao.get("dotacao_atualizada"),
                    "liquidada": funcao.get("liquidada"),
                    "erro_liquidada_vs_inicial": _erro_vs_base(
                        funcao.get("liquidada"),
                        funcao.get("dotacao_inicial"),
                        "dotação inicial da função (LOA)",
                    ),
                    "erro_liquidada_vs_atualizada": _erro_vs_base(
                        funcao.get("liquidada"),
                        funcao.get("dotacao_atualizada"),
                        "dotação atualizada da função",
                    ),
                }
            )
        serie.append(
            {
                "exercicio": ano,
                "entregue": True,
                "tipo_demonstrativo": tipo,
                "simplificado": tipo.endswith("Simplificado"),
                "receita": receita,
                "despesa": despesa,
                "funcoes": funcoes_saida,
            }
        )

    comparaveis = [
        item for item in serie if item.get("entregue") and "receita" in item
    ]

    def erros_de(caminho: tuple[str, str]) -> list[float]:
        valores = []
        for item in comparaveis:
            erro_item = item[caminho[0]][caminho[1]]
            if not erro_item.get("recusado"):
                valores.append(erro_item["percentual"])
        return valores

    resumo = {
        "exercicios_pedidos": anos,
        "exercicios_com_fechamento_entregue": len(comparaveis),
        "leitura_do_sinal": (
            "Erro positivo: realizado acima do orçado (receita "
            "subestimada na LOA; despesa liquidada acima da dotação). "
            "Erro negativo: realizado abaixo do orçado (receita "
            "superestimada/otimista; dotação não executada). Erro de "
            "previsão não é má gestão por si — choques de receita, "
            "emendas e créditos ao longo do ano alteram o quadro."
        ),
        "receita_erro_medio_vs_inicial_percentual": _media(
            erros_de(("receita", "erro_vs_inicial"))
        ),
        "receita_erro_medio_vs_atualizada_percentual": _media(
            erros_de(("receita", "erro_vs_atualizada"))
        ),
        "despesa_erro_medio_liquidada_vs_inicial_percentual": _media(
            erros_de(("despesa", "erro_liquidada_vs_inicial"))
        ),
        "despesa_erro_medio_liquidada_vs_atualizada_percentual": _media(
            erros_de(("despesa", "erro_liquidada_vs_atualizada"))
        ),
        "creditos_adicionais_liquidos_percentual_medio_sobre_inicial": _media(
            erros_de(("despesa", "creditos_adicionais_liquidos"))
        ),
        "receita_cronica": _classificar_cronico(
            erros_de(("receita", "erro_vs_inicial"))
        ),
    }

    # Funções cronicamente sub/superestimadas (base inicial, declarada).
    por_funcao: dict[str, list[float]] = {}
    for item in comparaveis:
        for funcao in item["funcoes"]:
            erro_item = funcao["erro_liquidada_vs_inicial"]
            if not erro_item.get("recusado"):
                por_funcao.setdefault(funcao["funcao"], []).append(
                    erro_item["percentual"]
                )
    funcoes_cronicas = []
    for nome_funcao in sorted(por_funcao):
        classificacao = _classificar_cronico(por_funcao[nome_funcao])
        if classificacao["classificacao"] != "sem_padrao_cronico":
            funcoes_cronicas.append(
                {
                    "funcao": nome_funcao,
                    "base": "dotação inicial da função (LOA)",
                    **classificacao,
                    "leitura": (
                        "Subestimada: liquidou acima da dotação inicial "
                        "de forma repetida (a LOA nasce curta para a "
                        "função e os créditos completam). Superestimada: "
                        "liquidou abaixo de forma repetida (dotação que "
                        "não vira entrega). Padrão a perguntar na votação "
                        "da LOA seguinte, não acusação."
                    ),
                }
            )
    funcoes_cronicas.sort(
        key=lambda f: abs(f["erro_medio_percentual"] or 0), reverse=True
    )

    alertas: list[str] = [
        "Erro de previsão não é má gestão por si: choques de receita, "
        "emendas e decisões ao longo do ano alteram o quadro. O que a "
        "ferramenta mede é a qualidade do planejamento, para a pergunta "
        "antes da votação da LOA seguinte.",
        "Base inicial (LOA) e base atualizada nunca se misturam: erro "
        "contra a inicial mede o orçamento aprovado; erro contra a "
        "atualizada mede a execução contra o orçamento vigente.",
    ]
    sem_fechamento = [
        str(item["exercicio"])
        for item in serie
        if not (item.get("entregue") and "receita" in item)
    ]
    if sem_fechamento:
        alertas.append(
            "Sem fechamento comparável para: "
            + ", ".join(sem_fechamento)
            + " (motivo por ano na série). Ano sem 6º bimestre entregue "
            "fica sem valor, nunca zero."
        )

    # ---- comparação com cidades do mesmo porte (mesma UF)
    comparacao: dict[str, Any]
    motivos_pares: list[str] = []
    if limite_pares == 0:
        motivos_pares.append(
            "comparação com pares desligada por limite_pares=0"
        )
    if ente["esfera"] != "M":
        motivos_pares.append(
            "pares do mesmo porte são municípios; para estado ou DF a "
            "comparação é recusada e a série do ente fica sozinha"
        )
    anos_cidade = [
        item["exercicio"]
        for item in comparaveis
        if not item["receita"]["erro_vs_inicial"].get("recusado")
        and not item["despesa"]["erro_liquidada_vs_inicial"].get("recusado")
    ]
    if limite_pares and ente["esfera"] == "M" and not anos_cidade:
        motivos_pares.append(
            "a cidade não tem exercício fechado comparável na série: "
            "sem o erro da cidade, nenhuma mediana de pares é calculada"
        )
    populacao_cidade = ente.get("populacao")
    if (
        limite_pares
        and ente["esfera"] == "M"
        and (
            not isinstance(populacao_cidade, (int, float))
            or populacao_cidade <= 0
        )
    ):
        motivos_pares.append(
            "lista oficial de entes sem população válida para a cidade: "
            "nenhum par é selecionado, população nunca é estimada"
        )
    if motivos_pares:
        comparacao = {
            "comparavel": False,
            "motivos_recusa": motivos_pares,
        }
    else:
        ano_pares = max(anos_cidade)
        item_cidade = next(
            item for item in comparaveis if item["exercicio"] == ano_pares
        )
        populacao_cidade = int(populacao_cidade)
        universo: list[dict[str, Any]] = []
        vistos: set[str] = set()
        for linha in cliente.entes():
            if str(linha.get("esfera") or "").strip() != "M":
                continue
            candidato = _ente_publico(linha)
            if candidato["codigo_ibge"] == ente["codigo_ibge"]:
                continue
            if candidato["uf"] != ente["uf"]:
                continue
            if candidato["codigo_ibge"] in vistos:
                continue
            vistos.add(candidato["codigo_ibge"])
            universo.append(candidato)
        candidatos = [
            c
            for c in universo
            if isinstance(c.get("populacao"), (int, float))
            and c["populacao"] > 0
            and 0.5 * populacao_cidade <= c["populacao"] <= 2.0 * populacao_cidade
        ]
        candidatos.sort(
            key=lambda c: (
                abs(math.log(c["populacao"] / populacao_cidade)),
                abs(c["populacao"] - populacao_cidade),
                _normalizar(c["nome"]),
                c["codigo_ibge"],
            )
        )
        teto_tentativas = min(len(candidatos), limite_pares + 5)
        incluidos: list[dict[str, Any]] = []
        excluidos: list[dict[str, Any]] = []
        tentados = 0
        for candidato in candidatos:
            if len(incluidos) >= limite_pares or tentados >= teto_tentativas:
                break
            tentados += 1
            try:
                entregas_par = _entregas_executivo(
                    cliente, candidato, ano_pares
                )
            except ErroFonte as exc:
                falhas.append(
                    f"{candidato['nome']}: extrato indisponível ({exc})"
                )
                excluidos.append(
                    {
                        "codigo_ibge": candidato["codigo_ibge"],
                        "cidade": candidato["nome"],
                        "uf": candidato["uf"],
                        "motivo_exclusao": "falha_na_fonte",
                        "detalhe": f"Extrato indisponível ({exc}).",
                    }
                )
                continue
            tipo_par, _p, periodos_par = _tipo_e_periodos(
                entregas_par, "RREO"
            )
            if 6 not in periodos_par:
                excluidos.append(
                    {
                        "codigo_ibge": candidato["codigo_ibge"],
                        "cidade": candidato["nome"],
                        "uf": candidato["uf"],
                        "motivo_exclusao": "nao_entregue",
                        "detalhe": (
                            f"6º bimestre de {ano_pares} não consta no "
                            "extrato de entregas: ausência não é zero"
                        ),
                    }
                )
                continue
            try:
                balanco_par = cliente.rreo(
                    int(candidato["codigo_ibge"]), ano_pares, 6, tipo_par,
                    anexos.ANEXO_RREO_BALANCO,
                )
            except ErroFonte as exc:
                balanco_par = []
                falhas.append(
                    f"{candidato['nome']}: Anexo 01 indisponível ({exc})"
                )
            erro_receita_par = _erro_vs_base(
                _valor(
                    balanco_par, anexos.CONTA_RECEITA_TOTAL,
                    anexos.COL_RECEITA_ATE_BIMESTRE,
                ),
                _valor(
                    balanco_par, anexos.CONTA_RECEITA_TOTAL,
                    anexos.COL_RECEITA_PREVISAO_INICIAL,
                ),
                "previsão inicial (LOA)",
            )
            erro_despesa_par = _erro_vs_base(
                _valor(
                    balanco_par, anexos.CONTA_DESPESA_TOTAL,
                    anexos.COL_LIQUIDADA_ATE_BIMESTRE,
                ),
                _valor(
                    balanco_par, anexos.CONTA_DESPESA_TOTAL,
                    anexos.COL_DOTACAO_INICIAL,
                ),
                "dotação inicial (LOA)",
            )
            creditos_par = _erro_vs_base(
                _valor(
                    balanco_par, anexos.CONTA_DESPESA_TOTAL,
                    anexos.COL_DOTACAO_ATUALIZADA,
                ),
                _valor(
                    balanco_par, anexos.CONTA_DESPESA_TOTAL,
                    anexos.COL_DOTACAO_INICIAL,
                ),
                "dotação inicial (LOA)",
            )
            if erro_receita_par.get("recusado") or erro_despesa_par.get(
                "recusado"
            ):
                excluidos.append(
                    {
                        "codigo_ibge": candidato["codigo_ibge"],
                        "cidade": candidato["nome"],
                        "uf": candidato["uf"],
                        "motivo_exclusao": "base_incomparavel",
                        "detalhe": (
                            "Anexo 01 vazio ou base inicial ausente/não "
                            "positiva no fechamento: erro recusado, sem "
                            "campo de diferença"
                        ),
                    }
                )
                continue
            incluidos.append(
                {
                    "codigo_ibge": candidato["codigo_ibge"],
                    "cidade": candidato["nome"],
                    "uf": candidato["uf"],
                    "populacao_pareamento": candidato["populacao"],
                    "razao_populacao_vs_cidade": round(
                        candidato["populacao"] / populacao_cidade, 3
                    ),
                    "tipo_demonstrativo": tipo_par,
                    "receita_erro_vs_inicial_percentual": erro_receita_par[
                        "percentual"
                    ],
                    "despesa_erro_liquidada_vs_inicial_percentual": (
                        erro_despesa_par["percentual"]
                    ),
                    "creditos_adicionais_liquidos_percentual": (
                        None
                        if creditos_par.get("recusado")
                        else creditos_par["percentual"]
                    ),
                }
            )
        indicadores_pares: list[dict[str, Any]] = []
        for chave, rotulo, valor_cidade in (
            (
                "receita_erro_vs_inicial_percentual",
                "Erro da receita contra a previsão inicial (LOA), %",
                item_cidade["receita"]["erro_vs_inicial"]["percentual"],
            ),
            (
                "despesa_erro_liquidada_vs_inicial_percentual",
                "Erro da despesa liquidada contra a dotação inicial "
                "(LOA), %",
                item_cidade["despesa"]["erro_liquidada_vs_inicial"][
                    "percentual"
                ],
            ),
            (
                "creditos_adicionais_liquidos_percentual",
                "Créditos adicionais líquidos sobre a dotação inicial, %",
                (
                    None
                    if item_cidade["despesa"][
                        "creditos_adicionais_liquidos"
                    ].get("recusado")
                    else item_cidade["despesa"][
                        "creditos_adicionais_liquidos"
                    ]["percentual"]
                ),
            ),
        ):
            valores_pares = sorted(
                par[chave] for par in incluidos if par[chave] is not None
            )
            if len(valores_pares) < _MINIMO_PARES_POSICAO or valor_cidade is None:
                indicadores_pares.append(
                    {
                        "indicador": chave,
                        "indicador_nome": rotulo,
                        "comparavel": False,
                        "pares_comparaveis": len(valores_pares),
                        "motivo_recusa": (
                            "menos de três pares comparáveis no indicador "
                            "ou valor da cidade recusado: mediana e "
                            "diferença recusadas, sem campo de diferença"
                        ),
                    }
                )
                continue
            mediana = _quantil(valores_pares, 0.5)
            indicadores_pares.append(
                {
                    "indicador": chave,
                    "indicador_nome": rotulo,
                    "comparavel": True,
                    "pares_comparaveis": len(valores_pares),
                    "valor_cidade_percentual": valor_cidade,
                    "mediana_pares_percentual": mediana,
                    "primeiro_quartil_pares_percentual": _quantil(
                        valores_pares, 0.25
                    ),
                    "terceiro_quartil_pares_percentual": _quantil(
                        valores_pares, 0.75
                    ),
                    "diferenca_cidade_menos_mediana_pp": round(
                        valor_cidade - mediana, 2
                    ),
                }
            )
        comparacao = {
            "comparavel": any(
                item["comparavel"] for item in indicadores_pares
            ),
            "exercicio": ano_pares,
            "recorte": (
                f"6º bimestre de {ano_pares}, base inicial (LOA), mesma "
                f"UF ({ente['uf']}), população entre 0,5× e 2× a da "
                "cidade, ordenados por proximidade populacional; sem "
                "ranking, só mediana e quartis dos pares"
            ),
            "populacao_pareamento_cidade": populacao_cidade,
            "populacao_exercicio_declarado": ente.get("populacao_exercicio"),
            "denominador": {
                "universo_municipios_uf": len(universo),
                "candidatos_na_faixa": len(candidatos),
                "pares_tentados": tentados,
                "pares_incluidos": len(incluidos),
                "pares_excluidos": len(excluidos),
                "teto_tentativas": teto_tentativas,
                "leitura": (
                    f"Pares de {len(candidatos)} candidatos na faixa de "
                    f"população, de {len(universo)} municípios da UF "
                    "(sem contar a cidade); incluídos entregaram o "
                    f"fechamento de {ano_pares} com base inicial "
                    "comparável. Excluído é nomeado com motivo e não é "
                    "zero nem último lugar."
                ),
            },
            "pares": incluidos,
            "excluidos": excluidos,
            "indicadores": indicadores_pares,
        }
        if excluidos:
            alertas.append(
                f"{len(excluidos)} par(es) do mesmo porte excluído(s) com "
                "motivo declarado na comparação; denominador completo "
                "na resposta."
            )

    resposta: dict[str, Any] = {
        "ente": ente,
        "exercicio_final": ano_final,
        "anos_pedidos": anos,
        "serie": serie,
        "resumo": resumo,
        "funcoes_cronicas": funcoes_cronicas,
        "criterio_cronico": (
            "Pelo menos 3 exercícios comparáveis, erro médio de pelo "
            "menos 10% em módulo contra a base inicial (LOA) e mesmo "
            "sinal em pelo menos dois terços dos anos."
        ),
        "comparacao_pares_mesmo_porte": comparacao,
        "alertas": alertas,
        "fonte": montar_fonte(
            exercicio=ano_final,
            periodo=f"6º bimestre de cada exercício, {ano_final - anos + 1} a {ano_final}",
            metodo=metodo,
            consultas=_consultas_resumidas(cliente),
            falhas=falhas or None,
        ),
    }
    if falhas:
        resposta["falhas_parciais"] = falhas
        resposta["parcial"] = True
    if sem_fechamento or not comparacao.get("comparavel"):
        resposta["parcial"] = True
    if len(ente["codigo_ibge"]) == 7:
        resposta["cruzamento_sugerido"] = cruzamento_sugerido(
            ente["codigo_ibge"]
        )
    return resposta


# --------------------------------------- de onde vem cada real da cidade
#
# Composição da receita em linguagem de bolso (issue #19): de cada
# R$ 100 de receita exceto intra-orçamentárias, quanto a própria
# cidade arrecadou e quanto veio de transferências, sem dupla
# contagem — as fatias são os grupos do Anexo 01, que somam o
# denominador quando todos constam; grupo sem registro recusa a
# fatia afetada e o resíduo para fechar 100 é declarado sem dono,
# nunca atribuído por chute. O detalhe IPTU/ISS/FPM/ICMS/FUNDEB é
# dos últimos 12 meses (Anexo 03), base separada e declarada.
# Evolução no mesmo bimestre de exercícios anteriores (extrato
# decidindo ano a ano) e mediana de cidades do mesmo porte sem
# ranking. Dependência de transferências é fato estrutural, não
# acusação: FPM/ICMS são repartição constitucional e o FUNDEB é
# redistribuição vinculada à educação.

_FATIAS_CADA_REAL = [
    ("receita_propria", "Receita própria e outras correntes", "propria"),
    ("transferencias_correntes", "Transferências correntes", "transf_correntes"),
    ("transferencias_de_capital", "Transferências de capital", "transf_capital"),
    ("demais_receitas_de_capital", "Demais receitas de capital", "capital"),
]


def _composicao_cada_real(
    balanco: list[dict[str, Any]], populacao: int | None
) -> dict[str, Any]:
    """Fatias de cada R$ 100 a partir dos grupos do Anexo 01."""
    total = _valor(
        balanco, anexos.CONTA_RECEITA_EXCETO_INTRA, anexos.COL_RECEITA_ATE_BIMESTRE
    )
    denominador_ok = total is not None and total > 0
    valores: dict[str, float | None] = {}
    grupos: list[dict[str, Any]] = []
    sem_registro: list[str] = []
    for conta, nome_grupo, grupo in anexos.GRUPOS_RECEITA:
        valor = _valor(balanco, conta, anexos.COL_RECEITA_ATE_BIMESTRE)
        valores[conta] = valor
        if valor is None:
            sem_registro.append(nome_grupo)
        grupos.append(
            {
                "grupo": nome_grupo,
                "classificacao": grupo,
                "valor": valor,
                "de_cada_100_reais": (
                    _percentual(valor, total) if denominador_ok else None
                ),
                "por_habitante": _per_capita(valor, populacao),
                "disponivel": valor is not None,
            }
        )

    def soma_classificacao(classificacao: str) -> tuple[float | None, list[str]]:
        contas = [
            (conta, nome)
            for conta, nome, grupo in anexos.GRUPOS_RECEITA
            if grupo == classificacao
        ]
        ausentes = [nome for conta, nome in contas if valores[conta] is None]
        if ausentes:
            return None, ausentes
        return round(sum(valores[conta] for conta, _n in contas), 2), []

    fatias: list[dict[str, Any]] = []
    motivos: list[str] = []
    if total is None:
        motivos.append(
            "receita exceto intra-orçamentárias não consta no Anexo 01 "
            "deste período: sem denominador do mesmo recorte, nenhuma "
            "fatia de cada R$ 100 é calculada"
        )
    elif total <= 0:
        motivos.append(
            "receita exceto intra-orçamentárias não positiva no "
            "período: fatia de cada R$ 100 não tem leitura, recusada"
        )
    for chave, nome_fatia, classificacao in _FATIAS_CADA_REAL:
        if classificacao == "transf_correntes":
            valor = valores.get("TransferenciasCorrentes")
            ausentes = [] if valor is not None else ["Transferências correntes"]
            componentes = ["Transferências correntes"]
        elif classificacao == "transf_capital":
            valor = valores.get("TransferenciasDeCapital")
            ausentes = [] if valor is not None else ["Transferências de capital"]
            componentes = ["Transferências de capital"]
        else:
            valor, ausentes = soma_classificacao(classificacao)
            componentes = [
                nome
                for _conta, nome, grupo in anexos.GRUPOS_RECEITA
                if grupo == classificacao
            ]
        fatia: dict[str, Any] = {
            "fatia": chave,
            "nome": nome_fatia,
            "componentes": componentes,
            "valor": valor,
            "de_cada_100_reais": (
                _percentual(valor, total) if denominador_ok else None
            ),
            "percentual_do_total_exceto_intra": (
                _percentual(valor, total) if denominador_ok else None
            ),
            "por_habitante": _per_capita(valor, populacao),
            "disponivel": valor is not None and denominador_ok,
        }
        if ausentes:
            fatia["grupos_sem_registro"] = ausentes
            fatia["motivo_indisponivel"] = (
                "grupo(s) sem registro no Anexo 01 do período ("
                + ", ".join(ausentes)
                + "): fatia recusada, sem tratar ausência como zero"
            )
            motivos.append(fatia["motivo_indisponivel"])
        elif not denominador_ok:
            fatia["motivo_indisponivel"] = (
                "sem denominador positivo do mesmo recorte: valor "
                "absoluto mostrado, fatia de cada R$ 100 recusada"
            )
        fatias.append(fatia)

    soma_fatias = round(
        sum(f["de_cada_100_reais"] for f in fatias if f["de_cada_100_reais"] is not None),
        2,
    ) if any(f["de_cada_100_reais"] is not None for f in fatias) else None
    residuo = round(100.0 - soma_fatias, 2) if soma_fatias is not None else None
    soma_grupos_presentes = (
        round(sum(v for v in valores.values() if v is not None), 2)
        if any(v is not None for v in valores.values())
        else None
    )
    conferencia = None
    if total is not None and soma_grupos_presentes is not None:
        conferencia = {
            "conferencia": "soma dos grupos de receita × receita exceto intra (Anexo 01)",
            "soma_dos_grupos_presentes": soma_grupos_presentes,
            "receita_exceto_intra": total,
            "diferenca": round(soma_grupos_presentes - total, 2),
            "grupos_sem_registro": sem_registro,
            "confere": (
                not sem_registro
                and abs(soma_grupos_presentes - total) <= 0.01
            ),
        }
    return {
        "total": total,
        "denominador_ok": denominador_ok,
        "grupos": grupos,
        "grupos_sem_registro": sem_registro,
        "fatias": fatias,
        "soma_das_fatias_disponiveis": soma_fatias,
        "residuo_para_100": residuo,
        "conferencia": conferencia,
        "motivos_recusa": motivos,
    }


def _comparacao_cada_real(
    cliente: ClienteSiconfi,
    ente: dict[str, Any],
    ano: int,
    bimestre: int,
    abrangencia: str,
    limite_pares: int,
    hoje: dt.date,
    falhas: list[str],
) -> dict[str, Any]:
    """Mediana dos pares na dependência de transferências, sem ranking."""
    leitura = (
        "Mediana das cidades de porte parecido que entregaram o "
        "mesmo exercício e bimestre: metade dos pares ficou abaixo "
        "dela e metade acima. É retrato de comparação, não ranking "
        "de melhor ou pior gestão; população é o único critério de "
        "pareamento."
    )
    if ente["esfera"] != "M":
        return {
            "comparavel": False,
            "motivos_recusa": [
                "comparação com cidades do mesmo porte é de município; "
                f"o ente é {ente['esfera_nome']}, então a resposta sai "
                "sem pares"
            ],
            "leitura": leitura,
        }
    trilha_antes = list(cliente.trilha)
    try:
        pares = cidades_do_mesmo_porte(
            codigo_ibge=ente["codigo_ibge"],
            ano=ano,
            bimestre=bimestre,
            abrangencia=abrangencia,
            limite_pares=limite_pares,
            cliente=cliente,
            hoje=hoje,
        )
    except ErroFonte as exc:
        cliente.trilha = trilha_antes
        falhas.append(f"Comparação com cidades do mesmo porte indisponível: {exc}")
        return {
            "comparavel": False,
            "motivos_recusa": [
                f"falha na fonte ao coletar os pares ({exc}): resposta "
                "entregue sem a comparação, nenhum número estimado"
            ],
            "leitura": leitura,
        }
    cliente.trilha = trilha_antes + cliente.trilha
    if "erro" in pares:
        falhas.append(
            "Comparação com cidades do mesmo porte indisponível: "
            + str(pares["erro"])
        )
        return {
            "comparavel": False,
            "motivos_recusa": [str(pares["erro"])],
            "leitura": leitura,
        }
    denominador = pares.get("denominador") or {}
    selecao = pares.get("selecao") or {}
    indicadores = []
    for linha in pares.get("posicao_por_indicador") or []:
        if linha["indicador"] not in (
            "dependencia_transferencias_percentual",
            "receita_por_habitante",
        ):
            continue
        item: dict[str, Any] = {
            "indicador": linha["indicador"],
            "indicador_nome": linha["indicador_nome"],
            "unidade": linha["unidade"],
            "valor_cidade": linha.get("valor_cidade"),
            "pares_incluidos_no_indicador": linha.get(
                "pares_incluidos_no_indicador"
            ),
            "pares_excluidos_no_indicador": linha.get(
                "pares_excluidos_no_indicador"
            ),
        }
        if linha.get("posicao_recusada"):
            item["mediana_recusada"] = True
            item["motivos_recusa"] = linha.get("motivos_recusa") or []
        else:
            item["mediana_recusada"] = False
            item["mediana_pares"] = linha.get("mediana_pares")
            if linha["indicador"] == "dependencia_transferencias_percentual":
                item["diferenca_pontos_percentuais_vs_mediana"] = linha.get(
                    "diferenca_pontos_percentuais_vs_mediana"
                )
            else:
                item["diferenca_percentual_vs_mediana"] = linha.get(
                    "diferenca_percentual_vs_mediana"
                )
        indicadores.append(item)
    comparavel = bool(pares.get("entregue")) and any(
        not item["mediana_recusada"] for item in indicadores
    )
    motivos: list[str] = []
    if not pares.get("entregue"):
        motivos.append(
            "a cidade não consta entregue no recorte dos pares: "
            "nenhuma mediana é calculada"
        )
    elif not comparavel:
        motivos.append(
            "menos de três pares comparáveis nos indicadores: "
            "mediana recusada, com o denominador declarado"
        )
    return {
        "comparavel": comparavel,
        "motivos_recusa": motivos,
        "abrangencia": selecao.get("abrangencia"),
        "abrangencia_descricao": selecao.get("abrangencia_descricao"),
        "faixa_populacao": selecao.get("faixa_populacao"),
        "criterio_pareamento": selecao.get("criterio"),
        "denominador": {
            "candidatos_na_faixa": denominador.get("candidatos_na_faixa"),
            "pares_tentados": denominador.get("pares_tentados"),
            "pares_incluidos": denominador.get("pares_incluidos"),
            "pares_excluidos_na_coleta": denominador.get(
                "pares_excluidos_na_coleta"
            ),
            "leitura": denominador.get("leitura"),
        },
        "indicadores": indicadores,
        "pares_excluidos_nomeados": pares.get("excluidos") or [],
        "custo_consultas": pares.get("custo_consultas"),
        "leitura": leitura,
    }


def _textos_cada_real(
    resposta: dict[str, Any],
) -> tuple[list[str], str, str, str]:
    """Resumo em frases, cartão de até 700 caracteres, Markdown e CSV."""
    ente = resposta["ente"]
    onde = f"{ente['nome']}/{ente['uf']}" if ente.get("uf") else str(ente["nome"])
    periodo = _periodo_comum(resposta["exercicio"], resposta["bimestre"])
    titulo = f"De onde vem cada real de {onde}"
    frases: list[str] = []
    linhas: list[str] = [titulo, f"Período: {periodo}."]
    if not resposta.get("entregue"):
        frase = (
            f"{onde} ainda não tem os números deste período no "
            "SICONFI: sem entrega registrada no extrato, nenhuma "
            "composição é apresentada — ausência não é zero."
        )
        frases.append(frase)
        linhas.append(frase)
    else:
        fatias = {f["fatia"]: f for f in resposta["fatias_de_cada_100_reais"]}
        propria = fatias["receita_propria"]
        transf_corr = fatias["transferencias_correntes"]
        transf_cap = fatias["transferencias_de_capital"]
        demais = fatias["demais_receitas_de_capital"]
        partes = []
        for fatia, rotulo in (
            (propria, "receita própria e outras correntes"),
            (transf_corr, "transferências correntes"),
            (transf_cap, "transferências de capital"),
            (demais, "demais receitas de capital"),
        ):
            if fatia["de_cada_100_reais"] is not None:
                partes.append(
                    f"{_reais(fatia['de_cada_100_reais'])} de {rotulo}"
                )
            else:
                partes.append(f"{rotulo} indisponível")
        frase = (
            f"De cada R$ 100 de receita de {onde} no período "
            "(exceto intra-orçamentárias), vieram "
            + "; ".join(partes)
            + "."
        )
        if resposta.get("residuo_para_100") not in (None, 0, 0.0):
            frase += (
                f" O resíduo de {_reais(resposta['residuo_para_100'])} "
                "para fechar R$ 100 é de grupos sem registro e/ou "
                "divergência na fonte, declarado sem dono — não é "
                "atribuído a nenhuma origem."
            )
        frases.append(frase)
        linhas.append(frase)
        total_hab = (resposta.get("resumo") or {}).get("receita_por_habitante")
        if total_hab is not None:
            frase_hab = (
                f"No total, {_reais(total_hab)} por habitante "
                f"(população de {_inteiro_texto(resposta.get('populacao'))} "
                "declarada no relatório)."
            )
            frases.append(frase_hab)
            linhas.append(frase_hab)
        comparacao = resposta.get("comparacao_cidades_mesmo_porte") or {}
        mediana = next(
            (
                item
                for item in comparacao.get("indicadores") or []
                if item["indicador"] == "dependencia_transferencias_percentual"
                and not item["mediana_recusada"]
            ),
            None,
        )
        if mediana:
            denominador = comparacao.get("denominador") or {}
            frase_med = (
                "Entre cidades de porte parecido "
                f"({denominador.get('pares_incluidos')} pares incluídos "
                "no mesmo período), a mediana da dependência de "
                f"transferências foi {_percentual_texto(mediana['mediana_pares'])} "
                "da receita; mediana não é ranking de gestão."
            )
            frases.append(frase_med)
            linhas.append(frase_med)
        elif comparacao.get("motivos_recusa"):
            frase_med = (
                "Comparação com cidades parecidas indisponível: "
                + comparacao["motivos_recusa"][0]
                + "."
            )
            frases.append(frase_med)
            linhas.append(frase_med)
        leitura = (
            "Dependência de transferências é fato estrutural, "
            "sobretudo de município pequeno, não acusação de má "
            "gestão: FPM e cota-parte do ICMS são repartição "
            "constitucional e o FUNDEB é redistribuição vinculada "
            "à educação."
        )
        frases.append(leitura)
        linhas.append(leitura)
    ressalva = (
        "Fonte: SICONFI (Tesouro Nacional), RREO Anexos 01 e 03 do "
        f"{resposta['bimestre']}º bimestre de {resposta['exercicio']}, "
        "dados declarados pelo próprio ente; não é auditoria."
    )
    linhas.append(ressalva)
    linhas.append(f"Projeto aberto: {LINK_PROJETO}")
    compartilhável = "\n".join(linhas)
    # Cartão curto por contrato da issue: no máximo 700 caracteres.
    # Se estourar, saem primeiro a leitura e a mediana, nunca a
    # fonte nem as fatias.
    if len(compartilhável) > 700:
        enxutas = [
            linha
            for linha in linhas
            if not linha.startswith("Dependência de transferências é fato")
            and "mediana" not in linha
            and "Comparação com cidades" not in linha
        ]
        compartilhável = "\n".join(enxutas)
    if len(compartilhável) > 700:
        enxutas = [
            linha for linha in enxutas if "por habitante (população" not in linha
        ]
        compartilhável = "\n".join(enxutas)
    if len(compartilhável) > 700:
        # Último recurso: encurta a frase do resíduo e o período,
        # mantendo fatias, fonte e link.
        enxutas = [
            linha.replace(
                " O resíduo de ", " Resíduo de "
            ).replace(
                " para fechar R$ 100 é de grupos sem registro e/ou "
                "divergência na fonte, declarado sem dono — não é "
                "atribuído a nenhuma origem.",
                " para fechar R$ 100, declarado sem dono.",
            )
            for linha in enxutas
        ]
        compartilhável = "\n".join(enxutas)
    if len(compartilhável) > 700:
        enxutas = [
            linha
            for linha in enxutas
            if not linha.startswith("Período:")
        ]
        compartilhável = "\n".join(enxutas)
    markdown_linhas = [f"## {titulo}", "", f"**Período:** {periodo}.", ""]
    markdown_linhas += [f"- {linha}" for linha in linhas[2:-2]]
    markdown_linhas += ["", f"> {ressalva}", "", f"Projeto: <{LINK_PROJETO}>"]

    saida_csv = io.StringIO()
    escritor = csv.writer(saida_csv, lineterminator="\n")
    escritor.writerow([
        "fatia", "nome", "valor", "de_cada_100_reais",
        "por_habitante", "disponivel",
    ])
    for fatia in resposta.get("fatias_de_cada_100_reais") or []:
        escritor.writerow([
            fatia.get("fatia"), fatia.get("nome"), fatia.get("valor"),
            fatia.get("de_cada_100_reais"), fatia.get("por_habitante"),
            str(bool(fatia.get("disponivel"))).lower(),
        ])
    return frases, compartilhável, "\n".join(markdown_linhas) + "\n", saida_csv.getvalue()


def de_onde_vem_cada_real(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    anos_evolucao: int = 5,
    incluir_pares: bool = True,
    abrangencia: str = "uf",
    limite_pares: int = 10,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """De onde vem cada real: composição da receita de cada R$ 100.

    Fatias do Anexo 01 (receita própria e outras correntes,
    transferências correntes, transferências de capital e demais
    receitas de capital) sobre a receita exceto intra-orçamentárias
    do bimestre entregue, em reais de cada R$ 100, valor absoluto e
    por habitante, sem dupla contagem e com resíduo declarado.
    Detalhe IPTU/ISS/ITBI/IRRF e FPM/ICMS/IPVA/FUNDEB dos últimos
    12 meses (Anexo 03) em base separada; evolução no mesmo
    bimestre dos exercícios anteriores pedidos e mediana de
    cidades do mesmo porte sem ranking. Ausência nunca vira zero.
    """
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    if bimestre and not 1 <= bimestre <= 6:
        return {
            "erro": "Bimestre fora do intervalo: use de 1 a 6 (ou 0 para o último entregue).",
            "fonte": montar_fonte(),
        }
    if ano and ano > hoje.year:
        return {
            "erro": f"Exercício {ano} ainda não começou; o ano corrente é {hoje.year}.",
            "fonte": montar_fonte(),
        }
    if not 1 <= int(anos_evolucao) <= 6:
        return {
            "erro": "Anos de evolução fora do intervalo: use de 1 a 6 (padrão 5).",
            "fonte": montar_fonte(),
        }
    anos_evolucao = int(anos_evolucao)
    if incluir_pares and not 1 <= int(limite_pares) <= 20:
        return {
            "erro": "Limite de pares fora do intervalo: use de 1 a 20 (padrão 10).",
            "fonte": montar_fonte(),
        }
    if incluir_pares and _normalizar(abrangencia).replace(" ", "_") not in _ABRANGENCIAS_PORTE:
        return {
            "erro": (
                "Abrangência desconhecida: use 'uf' (mesma UF, padrão), "
                "'regiao' (mesma região) ou 'brasil' (faixa nacional)."
            ),
            "fonte": montar_fonte(),
        }
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    prep = _preparar_rreo(cliente, ente, ano, bimestre, hoje)
    metodo = (
        "Composição da receita do RREO Anexo 01 (acumulado até o "
        "bimestre, exceto receitas intra-orçamentárias) do período "
        "confirmado no extrato de entregas: as fatias de cada "
        "R$ 100 são os grupos do anexo somados por natureza "
        "(receita própria e outras correntes, transferências "
        "correntes, transferências de capital e demais receitas de "
        "capital) sobre a receita exceto intra do mesmo recorte, "
        "sem dupla contagem; grupo sem registro recusa a fatia "
        "afetada e o resíduo para fechar 100 é declarado sem dono. "
        "Por habitante com a população do próprio relatório. "
        "Detalhe IPTU/ISS/ITBI/IRRF e FPM/ICMS/IPVA/FUNDEB do "
        "Anexo 03, últimos 12 meses, base separada e declarada, "
        "com participação só entre as linhas detalhadas da mesma "
        "natureza. Evolução no mesmo bimestre dos exercícios "
        "anteriores, extrato decidindo ano a ano, valores nominais "
        "e variação em pontos percentuais. Mediana de cidades do "
        "mesmo porte no mesmo exercício e bimestre, sem ranking. "
        "Mínimos de educação/saúde não são citados aqui; quando "
        "citados, são só do Anexo 14."
    )
    roteiro = [
        {
            "ordem": 1,
            "pergunta": (
                "De cada R$ 100 de receita, quanto a cidade arrecada "
                "por conta própria e quanto vem de transferências — "
                "e o que explica essa composição?"
            ),
            "por_que_perguntar": (
                "A composição mostra de onde o dinheiro vem antes de "
                "discutir onde ele vai; dependência é fato "
                "estrutural, não acusação."
            ),
            "documento_a_pedir": "RREO Anexo 01 do bimestre e a LOA vigente.",
            "ponto_a_esclarecer": True,
        },
        {
            "ordem": 2,
            "pergunta": (
                "Como essa composição mudou nos últimos exercícios, "
                "no mesmo bimestre, e o que mudou na arrecadação "
                "própria (IPTU, ISS) e nas transferências (FPM, ICMS)?"
            ),
            "por_que_perguntar": (
                "Variação em pontos percentuais no mesmo bimestre "
                "separa tendência de sazonalidade do ano."
            ),
            "documento_a_pedir": (
                "RREO Anexos 01 e 03 dos exercícios comparados e "
                "demonstrativos de transferências recebidas."
            ),
            "ponto_a_esclarecer": True,
        },
        {
            "ordem": 3,
            "pergunta": (
                "Comparada a cidades de porte parecido, a dependência "
                "de transferências da cidade está perto da mediana — "
                "e que diferenças locais explicam a distância?"
            ),
            "por_que_perguntar": (
                "Mediana de pares é retrato de comparação com "
                "denominador declarado, não ranking de gestão."
            ),
            "documento_a_pedir": (
                "Nota técnica da Secretaria de Fazenda sobre a "
                "composição da receita e a base econômica local."
            ),
            "ponto_a_esclarecer": True,
        },
    ]
    if not prep["situacao"]["entregue"]:
        resposta = _resposta_nao_entregue(ente, prep, "RREO", cliente, metodo)
        resposta["titulo"] = f"De onde vem cada real de {ente['nome']}"
        resposta["periodo"] = _periodo_comum(prep["ano"], prep["bimestre"])
        resposta["fatias_de_cada_100_reais"] = []
        resposta["evolucao"] = []
        resposta["comparacao_cidades_mesmo_porte"] = {
            "comparavel": False,
            "motivos_recusa": [
                "período não entregue pelo ente: sem número da "
                "cidade, nenhuma comparação é calculada"
            ],
        }
        resposta["roteiro_audiencia_publica"] = [
            {
                "ordem": 1,
                "pergunta": (
                    "Quando o relatório deste bimestre será entregue "
                    "e publicado, para a população saber de onde vem "
                    "a receita da cidade?"
                ),
                "por_que_perguntar": (
                    "Sem a entrega, não há número oficial do "
                    "período; ausência não é zero."
                ),
                "documento_a_pedir": (
                    "Extrato de entregas atualizado e cronograma de "
                    "entrega/publicação do RREO."
                ),
                "ponto_a_esclarecer": True,
            }
        ]
        frases, compartilhável, markdown, csv_texto = _textos_cada_real(resposta)
        resposta["resumo_em_portugues_comum"] = frases
        resposta["cartao_compartilhavel"] = compartilhável
        resposta["composicao_markdown"] = markdown
        resposta["fatias_csv"] = csv_texto
        resposta["ressalvas"] = [
            "Sem entrega registrada no extrato, nenhum número fiscal "
            "é apresentado; ausência não é zero.",
            "Dado autodeclarado pelo ente ao SICONFI; não é auditoria.",
        ]
        return resposta

    codigo = int(ente["codigo_ibge"])
    falhas: list[str] = []
    try:
        balanco = cliente.rreo(
            codigo, prep["ano"], prep["bimestre"],
            prep["tipo_demonstrativo"], anexos.ANEXO_RREO_BALANCO,
        )
    except ErroFonte as exc:
        balanco = []
        falhas.append(f"Anexo 01 (composição da receita) indisponível: {exc}")
    try:
        rcl_linhas = cliente.rreo(
            codigo, prep["ano"], prep["bimestre"],
            prep["tipo_demonstrativo"], anexos.ANEXO_RREO_RCL,
        )
    except ErroFonte as exc:
        rcl_linhas = []
        falhas.append(
            f"Anexo 03 (detalhe FPM/ICMS/FUNDEB de 12 meses) indisponível: {exc}"
        )

    # Evolução: mesmo bimestre, exercícios anteriores, extrato ano a ano.
    evolucao: list[dict[str, Any]] = []
    for ano_evo in range(prep["ano"] - anos_evolucao + 1, prep["ano"] + 1):
        if ano_evo == prep["ano"]:
            prep_evo = prep
            linhas_evo = balanco
        else:
            try:
                prep_evo = _preparar_rreo(
                    cliente, ente, ano_evo, prep["bimestre"], hoje
                )
            except ErroFonte as exc:
                evolucao.append({
                    "exercicio": ano_evo,
                    "bimestre": prep["bimestre"],
                    "entregue": False,
                    "situacao": "extrato_indisponivel",
                    "motivo": f"extrato de entregas indisponível ({exc})",
                })
                falhas.append(
                    f"Evolução de {ano_evo}: extrato indisponível ({exc})."
                )
                continue
            if not prep_evo["situacao"]["entregue"]:
                evolucao.append({
                    "exercicio": ano_evo,
                    "bimestre": prep["bimestre"],
                    "entregue": False,
                    "situacao": prep_evo["situacao"]["situacao"],
                    "tipo_demonstrativo": prep_evo["tipo_demonstrativo"],
                    "motivo": (
                        "RREO deste bimestre não consta no extrato de "
                        "entregas: ausência não é zero e o ponto fica "
                        "fora da série"
                    ),
                })
                continue
            try:
                linhas_evo = cliente.rreo(
                    codigo, ano_evo, prep["bimestre"],
                    prep_evo["tipo_demonstrativo"], anexos.ANEXO_RREO_BALANCO,
                )
            except ErroFonte as exc:
                evolucao.append({
                    "exercicio": ano_evo,
                    "bimestre": prep["bimestre"],
                    "entregue": True,
                    "situacao": prep_evo["situacao"]["situacao"],
                    "motivo": f"Anexo 01 indisponível na fonte ({exc})",
                })
                falhas.append(f"Evolução de {ano_evo}: Anexo 01 indisponível ({exc}).")
                continue
        if not linhas_evo:
            evolucao.append({
                "exercicio": ano_evo,
                "bimestre": prep["bimestre"],
                "entregue": True,
                "situacao": prep_evo["situacao"]["situacao"],
                "tipo_demonstrativo": prep_evo["tipo_demonstrativo"],
                "motivo": (
                    "o extrato registra a entrega, mas o Anexo 01 "
                    "voltou vazio na API: ponto sem número, nunca zero"
                ),
            })
            continue
        alertas_pop: list[str] = []
        pop_evo, _origem_evo = _populacao_das_linhas(
            linhas_evo, ente, ano_evo, alertas_pop
        )
        composicao_evo = _composicao_cada_real(linhas_evo, pop_evo)
        fatias_evo = {
            f["fatia"]: f["de_cada_100_reais"]
            for f in composicao_evo["fatias"]
        }
        dependencia_evo = (
            round(
                fatias_evo["transferencias_correntes"]
                + fatias_evo["transferencias_de_capital"],
                2,
            )
            if fatias_evo["transferencias_correntes"] is not None
            and fatias_evo["transferencias_de_capital"] is not None
            else None
        )
        evolucao.append({
            "exercicio": ano_evo,
            "bimestre": prep["bimestre"],
            "entregue": True,
            "situacao": prep_evo["situacao"]["situacao"],
            "tipo_demonstrativo": prep_evo["tipo_demonstrativo"],
            "simplificado": prep_evo["simplificado"],
            "receita_exceto_intra_orcamentarias": composicao_evo["total"],
            "populacao": pop_evo,
            "de_cada_100_reais": fatias_evo,
            "dependencia_transferencias_percentual": dependencia_evo,
            "grupos_sem_registro": composicao_evo["grupos_sem_registro"],
        })
    # Variação em pontos percentuais contra o ponto entregue anterior
    # e quebra populacional suspeita entre pontos consecutivos.
    anterior: dict[str, Any] | None = None
    for ponto in evolucao:
        if not ponto.get("entregue") or "de_cada_100_reais" not in ponto:
            continue
        if anterior is not None:
            variacao = {}
            for chave in ponto["de_cada_100_reais"]:
                atual_v = ponto["de_cada_100_reais"][chave]
                anterior_v = anterior["de_cada_100_reais"][chave]
                variacao[chave] = (
                    round(atual_v - anterior_v, 2)
                    if atual_v is not None and anterior_v is not None
                    else None
                )
            ponto["variacao_pontos_percentuais_vs_anterior"] = variacao
            ponto["exercicio_anterior_comparado"] = anterior["exercicio"]
            pop_atual, pop_anterior = ponto.get("populacao"), anterior.get("populacao")
            if pop_atual and pop_anterior:
                mudanca = round(100.0 * (pop_atual - pop_anterior) / pop_anterior, 2)
                ponto["variacao_populacao_percentual_vs_anterior"] = mudanca
                if abs(mudanca) > 5:
                    ponto["quebra_populacional_suspeita"] = True
        anterior = ponto

    comparacao: dict[str, Any]
    if incluir_pares:
        comparacao = _comparacao_cada_real(
            cliente, ente, prep["ano"], prep["bimestre"], abrangencia,
            int(limite_pares), hoje, falhas,
        )
    else:
        comparacao = {
            "comparavel": False,
            "motivos_recusa": [
                "comparação com cidades parecidas não pedida "
                "(incluir_pares=False)"
            ],
        }

    periodo_nome = f"{prep['bimestre']}º bimestre de {prep['ano']}"
    resposta = _base_resposta(ente, prep, cliente, metodo, periodo_nome, falhas)
    alertas: list[str] = resposta["alertas"]
    resposta["bimestre"] = prep["bimestre"]
    resposta["periodo"] = _periodo_comum(prep["ano"], prep["bimestre"])
    resposta["tipo_demonstrativo"] = prep["tipo_demonstrativo"]
    resposta["titulo"] = f"De onde vem cada real de {ente['nome']}"
    resposta["execucao_em_andamento"] = (
        prep["ano"] == hoje.year and prep["bimestre"] < 6
    )
    if resposta["execucao_em_andamento"]:
        alertas.append(
            "Exercício em andamento: valores acumulados até o "
            "bimestre, não o resultado final do ano; a composição "
            "da receita muda ao longo do ano."
        )
    if not balanco:
        alertas.append(
            "O extrato registra a entrega, mas o Anexo 01 voltou "
            "vazio ou indisponível na API. Nenhuma fatia é "
            "apresentada; tente de novo mais tarde."
        )
        resposta["parcial"] = True
        resposta["fatias_de_cada_100_reais"] = []
        resposta["evolucao"] = evolucao
        resposta["comparacao_cidades_mesmo_porte"] = comparacao
        resposta["roteiro_audiencia_publica"] = roteiro
        if falhas:
            resposta["falhas_parciais"] = falhas
        frases, compartilhável, markdown, csv_texto = _textos_cada_real(resposta)
        resposta["resumo_em_portugues_comum"] = frases
        resposta["cartao_compartilhavel"] = compartilhável
        resposta["composicao_markdown"] = markdown
        resposta["fatias_csv"] = csv_texto
        return resposta

    populacao, populacao_origem = _populacao_das_linhas(
        balanco, ente, prep["ano"], alertas
    )
    resposta["populacao"] = populacao
    resposta["populacao_origem"] = populacao_origem
    composicao = _composicao_cada_real(balanco, populacao)
    total = composicao["total"]
    resposta["base"] = (
        f"acumulado até o {prep['bimestre']}º bimestre de "
        f"{prep['ano']}, exceto receitas intra-orçamentárias "
        "(RREO Anexo 01); cada R$ 100 é o percentual sobre essa base"
    )
    resposta["denominador"] = {
        "receita_exceto_intra_orcamentarias": total,
        "formula": (
            "de_cada_100_reais = 100 × valor da fatia ÷ receita "
            "exceto intra-orçamentárias do mesmo Anexo 01 e bimestre"
        ),
        "populacao": populacao,
        "populacao_origem": populacao_origem,
    }
    resposta["fatias_de_cada_100_reais"] = composicao["fatias"]
    resposta["grupos_de_receita"] = composicao["grupos"]
    if composicao["grupos_sem_registro"]:
        resposta["grupos_sem_registro"] = composicao["grupos_sem_registro"]
    resposta["soma_das_fatias_disponiveis"] = composicao[
        "soma_das_fatias_disponiveis"
    ]
    resposta["residuo_para_100"] = composicao["residuo_para_100"]
    if composicao["residuo_para_100"] not in (None, 0, 0.0):
        alertas.append(
            "As fatias disponíveis somam "
            f"{_reais(composicao['soma_das_fatias_disponiveis'])} de "
            f"cada R$ 100; o resíduo de "
            f"{_reais(composicao['residuo_para_100'])} é de grupos "
            "sem registro e/ou divergência na fonte, declarado sem "
            "dono e nunca atribuído a uma origem por chute."
        )
    if composicao["conferencia"]:
        resposta["conferencias"] = [composicao["conferencia"]]
        if (
            not composicao["grupos_sem_registro"]
            and not composicao["conferencia"]["confere"]
        ):
            alertas.append(
                "Soma dos grupos de receita diverge da receita "
                "exceto intra em "
                f"R$ {composicao['conferencia']['diferenca']:,.2f} "
                "no mesmo anexo. Mostrado como está na fonte."
            )
    fatias = {f["fatia"]: f for f in composicao["fatias"]}
    dependencia = (
        round(
            fatias["transferencias_correntes"]["de_cada_100_reais"]
            + fatias["transferencias_de_capital"]["de_cada_100_reais"],
            2,
        )
        if fatias["transferencias_correntes"]["de_cada_100_reais"] is not None
        and fatias["transferencias_de_capital"]["de_cada_100_reais"] is not None
        else None
    )
    resposta["resumo"] = {
        "receita_exceto_intra_orcamentarias": total,
        "receita_por_habitante": _per_capita(total, populacao),
        "dependencia_transferencias_percentual": dependencia,
        "receita_propria_de_cada_100_reais": fatias["receita_propria"][
            "de_cada_100_reais"
        ],
        "leitura": (
            "De cada R$ 100 de receita (exceto intra-orçamentárias) "
            "no período, a fatia de transferências é quanto veio "
            "de outros entes e a da receita própria é quanto o "
            "próprio ente arrecadou. Dependência de transferências "
            "é fato estrutural, sobretudo de município pequeno, "
            "não acusação de má gestão: FPM e cota-parte do ICMS "
            "são repartição constitucional de receita e o FUNDEB "
            "é redistribuição vinculada à educação — não são favor "
            "discricionário de outro governo."
        ),
    }
    if dependencia is not None and dependencia > 100:
        alertas.append(
            "Transferências acima da receita exceto intra do "
            f"período ({dependencia}%): possível quando outros "
            "componentes da receita são negativos (deduções). "
            "Mostrado como está na fonte, com os absolutos ao lado."
        )

    # Origem das transferências correntes, no mesmo recorte.
    transf_correntes = fatias["transferencias_correntes"]["valor"]
    origens: list[dict[str, Any]] = []
    soma_origens = 0.0
    for conta, nome_origem in anexos.DETALHE_TRANSFERENCIAS:
        valor = _valor(balanco, conta, anexos.COL_RECEITA_ATE_BIMESTRE)
        if valor is None:
            continue
        soma_origens += valor
        origens.append({
            "origem": nome_origem,
            "valor": valor,
            "de_cada_100_reais": (
                _percentual(valor, total) if composicao["denominador_ok"] else None
            ),
            "percentual_das_transferencias_correntes": (
                _percentual(valor, transf_correntes)
                if transf_correntes is not None and transf_correntes > 0
                else None
            ),
            "por_habitante": _per_capita(valor, populacao),
        })
    if origens and transf_correntes is not None:
        residuo_origens = round(transf_correntes - soma_origens, 2)
        tolerancia = max(0.01, abs(transf_correntes) * 0.001)
        if residuo_origens > tolerancia:
            origens.append({
                "origem": "Origens não detalhadas nas linhas retornadas",
                "valor": residuo_origens,
                "de_cada_100_reais": (
                    _percentual(residuo_origens, total)
                    if composicao["denominador_ok"]
                    else None
                ),
                "percentual_das_transferencias_correntes": (
                    _percentual(residuo_origens, transf_correntes)
                    if transf_correntes > 0
                    else None
                ),
                "por_habitante": _per_capita(residuo_origens, populacao),
            })
        elif residuo_origens < -tolerancia:
            alertas.append(
                "A soma das origens detalhadas supera as "
                "transferências correntes em "
                f"R$ {-residuo_origens:,.2f} no mesmo recorte. "
                "Mostrado como está na fonte; divergência não é, "
                "por si só, prova de irregularidade."
            )
            for origem in origens:
                origem["percentual_das_transferencias_correntes"] = None
    if origens:
        resposta["transferencias_correntes_por_origem"] = origens
    elif transf_correntes is not None:
        alertas.append(
            "Detalhe de origem das transferências correntes não "
            "consta nas linhas retornadas do Anexo 01; só o total "
            "é mostrado, sem estimar a origem."
        )

    # Detalhe de 12 meses (Anexo 03): base separada, declarada.
    if rcl_linhas:
        detalhe: list[dict[str, Any]] = []
        sem_registro_12: list[str] = []
        for natureza, itens in (
            ("imposto_proprio", DETALHE_12_MESES_IMPOSTOS_PROPRIOS),
            ("transferencia", DETALHE_12_MESES_TRANSFERENCIAS),
        ):
            lidos: list[tuple[str, float]] = []
            for conta, nome_item in itens:
                valor = _valor(rcl_linhas, conta, anexos.COL_RCL_12_MESES)
                if valor is None:
                    sem_registro_12.append(nome_item)
                else:
                    lidos.append((nome_item, valor))
            soma = round(sum(v for _n, v in lidos), 2) if lidos else None
            for nome_item, valor in lidos:
                detalhe.append({
                    "item": nome_item,
                    "natureza": natureza,
                    "valor_12_meses": valor,
                    "por_habitante": _per_capita(valor, populacao),
                    "participacao_entre_as_linhas_detalhadas_da_natureza": (
                        _percentual(valor, soma)
                        if soma is not None and soma > 0
                        else None
                    ),
                })
        if detalhe:
            resposta["detalhe_ultimos_12_meses"] = detalhe
        if sem_registro_12:
            resposta["itens_sem_registro_12_meses"] = sem_registro_12
        resposta["base_detalhe_12_meses"] = (
            "últimos 12 meses até o bimestre (RREO Anexo 03), "
            "linhas detalhadas do demonstrativo; não é a receita "
            "total nem se mistura com o acumulado do Anexo 01. O "
            "FUNDEB é redistribuição vinculada à educação, de "
            "origem mista; transferência de saúde não é detalhada "
            "nas linhas provadas dos Anexos 01 e 03 e não é "
            "atribuída por estimativa."
        )
    elif not any("Anexo 03" in falha for falha in falhas):
        alertas.append(
            "Anexo 03 voltou vazio: detalhe IPTU/ISS/FPM/ICMS/"
            "FUNDEB de 12 meses indisponível neste período, sem "
            "substituir por estimativa."
        )
        falhas.append("Anexo 03 vazio na API para o período entregue.")

    resposta["evolucao"] = evolucao
    resposta["evolucao_leitura"] = (
        f"Mesmo {prep['bimestre']}º bimestre de cada exercício "
        f"({prep['ano'] - anos_evolucao + 1} a {prep['ano']}), "
        "acumulado de janeiro até o bimestre, valores nominais; "
        "variação das fatias em pontos percentuais contra o ponto "
        "entregue anterior. Ano sem entrega fica fora da série, "
        "nomeado, nunca zero. População de cada ponto é a do "
        "próprio relatório; mudança de patamar acima de 5% é "
        "sinalizada como quebra populacional suspeita."
    )
    if any(p.get("quebra_populacional_suspeita") for p in evolucao):
        alertas.append(
            "População mudou de patamar entre exercícios da "
            "evolução (acima de 5%): valores por habitante da série "
            "não são diretamente comparáveis sem essa ressalva."
        )
    if any(not p.get("entregue") for p in evolucao):
        alertas.append(
            "Algum exercício da evolução não consta entregue no "
            "mesmo bimestre e ficou fora da série, nomeado em "
            "evolucao; ausência não é zero."
        )
    resposta["comparacao_cidades_mesmo_porte"] = comparacao
    resposta["comparabilidade"] = {
        "comparavel": dependencia is not None,
        "motivos_recusa": composicao["motivos_recusa"],
        "criterio": (
            "Fatia só com numerador e denominador do mesmo recorte: "
            "mesmo anexo (RREO Anexo 01), mesmo período entregue "
            "confirmado no extrato e mesma base exceto "
            "intra-orçamentárias, com os grupos da fatia presentes "
            "e denominador positivo. Mediana só com pelo menos "
            "três pares comparáveis no mesmo exercício e bimestre."
        ),
    }
    resposta["roteiro_audiencia_publica"] = roteiro
    resposta["ressalvas"] = [
        "Dado autodeclarado pelo ente ao SICONFI; não é auditoria "
        "e divergência não é prova de irregularidade.",
        "Valores acumulados até o bimestre, não tempo real; "
        "exercício em andamento não é o fechamento do ano.",
        "O detalhe de 12 meses (Anexo 03) é base diferente do "
        "acumulado do Anexo 01 e as duas não se somam.",
        "Mediana de cidades parecidas não é ranking de gestão; "
        "porte parecido não significa realidade parecida.",
    ]
    motivos_parcial: list[str] = list(falhas)
    if composicao["motivos_recusa"]:
        motivos_parcial.append(
            "fatia(s) recusada(s): " + "; ".join(composicao["motivos_recusa"])
        )
    if incluir_pares and ente["esfera"] == "M" and not comparacao["comparavel"]:
        motivos_parcial.append(
            "comparação com cidades do mesmo porte recusada ou indisponível"
        )
    if any(not p.get("entregue") or "motivo" in p for p in evolucao):
        motivos_parcial.append("evolução com exercício ausente ou indisponível")
    motivos_parcial = list(dict.fromkeys(motivos_parcial))
    if motivos_parcial:
        resposta["parcial"] = True
        resposta["parcial_motivos"] = motivos_parcial
    if falhas:
        resposta["falhas_parciais"] = falhas
    frases, compartilhável, markdown, csv_texto = _textos_cada_real(resposta)
    resposta["resumo_em_portugues_comum"] = frases
    resposta["cartao_compartilhavel"] = compartilhável
    resposta["composicao_markdown"] = markdown
    resposta["fatias_csv"] = csv_texto
    return resposta


# ------------------------------------------------- quanto custa a Câmara
#
# Despesa da função Legislativa (issue #16): quanto custa a Câmara da
# cidade por habitante e que fatia ela ocupa da despesa liquidada
# exceto intra-orçamentárias, no RREO Anexo 02 do bimestre confirmado
# no extrato de entregas. Função é classificação do gasto, não órgão
# isolado nem salário individual: o valor liquidado da função não é o
# repasse (duodécimo) do período, não separa vereador, gabinete ou
# servidor e não é comparado com o teto constitucional da Câmara,
# cuja base (receita tributária e transferências do exercício
# anterior) não é o recorte provado aqui. Sem ranking de Câmaras e
# sem juízo de gasto excessivo: mediana de cidades do mesmo porte,
# evolução nominal declarada e perguntas para a audiência.


def _nome_poder_legislativo(ente: dict[str, Any]) -> str:
    if ente.get("esfera") == "E":
        return "Assembleia Legislativa"
    if ente.get("esfera") == "D":
        return "Câmara Legislativa"
    return "Câmara Municipal"


def _extrair_legislativa(
    linhas: list[dict[str, Any]], populacao: int | None
) -> dict[str, Any]:
    """Função Legislativa do Anexo 02, sem somar subfunção com função."""
    base: dict[str, Any] = {
        "funcao": "Legislativa",
        "codigo_funcao": anexos.CODIGO_FUNCAO["Legislativa"],
        "fonte_anexo": "RREO Anexo 02 (despesa por função)",
        "etapa": (
            "despesa liquidada: gasto reconhecido depois da entrega "
            "do bem ou serviço (ou da etapa cumprida); empenhado é "
            "reserva de dotação e não é chamado de pago"
        ),
        "o_que_e": (
            "Despesa classificada na função Legislativa do ente "
            "consolidado, como declarada no relatório. Não separa "
            "salário de vereador, gabinete ou servidor, não é o "
            "repasse (duodécimo) do período e não mede qualidade "
            "do trabalho legislativo."
        ),
    }
    if not linhas:
        return {
            **base,
            "disponivel": False,
            "liquidada": None,
            "por_habitante": None,
            "percentual_do_total_liquidada_exceto_intra": None,
            "motivo_indisponivel": (
                "o extrato registra a entrega, mas o Anexo 02 "
                "voltou vazio ou indisponível na API: nenhum custo "
                "é apresentado e ausência nunca vira zero"
            ),
            "motivo_curto": "anexo de funções indisponível",
            "subfuncoes": [],
        }
    funcoes, total, _sem_registro = _funcoes_do_anexo02(linhas)
    legislativa = funcoes.get("Legislativa")
    if legislativa is None or legislativa.get("liquidada") is None:
        return {
            **base,
            "disponivel": False,
            "liquidada": None,
            "empenhada": (
                legislativa.get("empenhada") if legislativa else None
            ),
            "por_habitante": None,
            "percentual_do_total_liquidada_exceto_intra": None,
            "total_liquidada_exceto_intra": total,
            "motivo_indisponivel": (
                "função Legislativa sem valor liquidado no Anexo 02 "
                "entregue: ausência nunca vira zero nem custo "
                "estimado"
            ),
            "motivo_curto": "sem valor no relatório entregue",
            "subfuncoes": [],
        }
    liquidada = legislativa["liquidada"]
    percentual = (
        _percentual(liquidada, total)
        if total is not None and total > 0
        else None
    )
    por_habitante = _per_capita(liquidada, populacao)
    custo: dict[str, Any] = {
        **base,
        "disponivel": True,
        "liquidada": liquidada,
        "empenhada": legislativa.get("empenhada"),
        "dotacao_inicial": legislativa.get("dotacao_inicial"),
        "dotacao_atualizada": legislativa.get("dotacao_atualizada"),
        "por_habitante": por_habitante,
        "percentual_do_total_liquidada_exceto_intra": percentual,
        "denominador_percentual": (
            "despesa liquidada total exceto intra-orçamentárias "
            "do mesmo Anexo 02 e bimestre"
        ),
        "total_liquidada_exceto_intra": total,
        "total_liquidada_por_habitante": _per_capita(total, populacao),
        "subfuncoes": [
            {
                "subfuncao": sub["subfuncao"],
                "liquidada": sub.get("liquidada"),
                "empenhada": sub.get("empenhada"),
                "por_habitante": _per_capita(
                    sub.get("liquidada"), populacao
                ),
                "percentual_da_funcao_legislativa": (
                    _percentual(sub.get("liquidada"), liquidada)
                    if liquidada
                    else None
                ),
            }
            for sub in legislativa.get("subfuncoes") or []
        ],
        "leitura_subfuncoes": (
            "Subfunções detalham a função Legislativa e já estão "
            "dentro dela: somar função e subfunções conta o mesmo "
            "gasto duas vezes."
        ),
    }
    if percentual is None:
        custo["motivo_percentual_indisponivel"] = (
            "total liquidado exceto intra-orçamentárias ausente "
            "ou não positivo no Anexo 02: participação recusada, "
            "sem denominador inventado"
        )
    if por_habitante is None:
        custo["motivo_por_habitante_indisponivel"] = (
            "sem população confiável do exercício na fonte: "
            "valor por habitante recusado, nunca estimado"
        )
    return custo


def _comparacao_camara(
    cliente: ClienteSiconfi,
    ente: dict[str, Any],
    ano: int,
    bimestre: int,
    abrangencia: str,
    limite_pares: int,
    hoje: dt.date,
    falhas: list[str],
) -> dict[str, Any]:
    """Mediana dos pares na função Legislativa, sem ranking."""
    leitura = (
        "Mediana das cidades de porte parecido que entregaram o "
        "mesmo exercício e bimestre: metade dos pares ficou abaixo "
        "dela e metade acima. É retrato de comparação, não ranking "
        "de Câmaras nem juízo de gasto excessivo; população é o "
        "único critério de pareamento e custo fixo de estrutura "
        "pesa mais em cidade pequena."
    )
    if ente["esfera"] != "M":
        return {
            "comparavel": False,
            "motivos_recusa": [
                "comparação com cidades do mesmo porte é de "
                f"município; o ente é {ente['esfera_nome']}, "
                "então a resposta sai sem pares"
            ],
            "leitura": leitura,
        }
    trilha_antes = list(cliente.trilha)
    try:
        pares = cidades_do_mesmo_porte(
            codigo_ibge=ente["codigo_ibge"],
            ano=ano,
            bimestre=bimestre,
            abrangencia=abrangencia,
            limite_pares=limite_pares,
            cliente=cliente,
            hoje=hoje,
        )
    except ErroFonte as exc:
        cliente.trilha = trilha_antes
        falhas.append(
            f"Comparação com cidades do mesmo porte indisponível: {exc}"
        )
        return {
            "comparavel": False,
            "motivos_recusa": [
                f"falha na fonte ao coletar os pares ({exc}): "
                "resposta entregue sem a comparação, nenhum "
                "número estimado"
            ],
            "leitura": leitura,
        }
    cliente.trilha = trilha_antes + cliente.trilha
    if "erro" in pares:
        falhas.append(
            "Comparação com cidades do mesmo porte indisponível: "
            + str(pares["erro"])
        )
        return {
            "comparavel": False,
            "motivos_recusa": [str(pares["erro"])],
            "leitura": leitura,
        }
    denominador = pares.get("denominador") or {}
    selecao = pares.get("selecao") or {}
    indicadores = []
    for linha in pares.get("posicao_por_indicador") or []:
        if linha["indicador"] not in (
            "legislativa_por_habitante",
            "legislativa_percentual_despesa",
        ):
            continue
        item: dict[str, Any] = {
            "indicador": linha["indicador"],
            "indicador_nome": linha["indicador_nome"],
            "unidade": linha["unidade"],
            "valor_cidade": linha.get("valor_cidade"),
            "pares_incluidos_no_indicador": linha.get(
                "pares_incluidos_no_indicador"
            ),
            "pares_excluidos_no_indicador": linha.get(
                "pares_excluidos_no_indicador"
            ),
        }
        if linha.get("posicao_recusada"):
            item["mediana_recusada"] = True
            item["motivos_recusa"] = linha.get("motivos_recusa") or []
        else:
            item["mediana_recusada"] = False
            item["mediana_pares"] = linha.get("mediana_pares")
            if linha["indicador"] == "legislativa_percentual_despesa":
                item["diferenca_pontos_percentuais_vs_mediana"] = (
                    linha.get(
                        "diferenca_pontos_percentuais_vs_mediana"
                    )
                )
            else:
                item["diferenca_percentual_vs_mediana"] = linha.get(
                    "diferenca_percentual_vs_mediana"
                )
        indicadores.append(item)
    comparavel = bool(pares.get("entregue")) and any(
        not item["mediana_recusada"] for item in indicadores
    )
    motivos: list[str] = []
    if not pares.get("entregue"):
        motivos.append(
            "a cidade não consta entregue no recorte dos pares: "
            "nenhuma mediana é calculada"
        )
    elif not comparavel:
        motivos.append(
            "menos de três pares comparáveis nos indicadores da "
            "função Legislativa: mediana recusada, com o "
            "denominador declarado"
        )
    return {
        "comparavel": comparavel,
        "motivos_recusa": motivos,
        "abrangencia": selecao.get("abrangencia"),
        "abrangencia_descricao": selecao.get("abrangencia_descricao"),
        "faixa_populacao": selecao.get("faixa_populacao"),
        "criterio_pareamento": selecao.get("criterio"),
        "denominador": {
            "candidatos_na_faixa": denominador.get(
                "candidatos_na_faixa"
            ),
            "pares_tentados": denominador.get("pares_tentados"),
            "pares_incluidos": denominador.get("pares_incluidos"),
            "pares_excluidos_na_coleta": denominador.get(
                "pares_excluidos_na_coleta"
            ),
            "leitura": denominador.get("leitura"),
        },
        "indicadores": indicadores,
        "pares_excluidos_nomeados": pares.get("excluidos") or [],
        "custo_consultas": pares.get("custo_consultas"),
        "leitura": leitura,
    }


def _textos_camara(
    resposta: dict[str, Any],
) -> tuple[list[str], str, str, str]:
    """Resumo em frases, cartão de até 700 caracteres, Markdown e CSV."""
    ente = resposta["ente"]
    onde = (
        f"{ente['nome']}/{ente['uf']}" if ente.get("uf") else str(ente["nome"])
    )
    poder = resposta.get("poder_legislativo") or "Câmara Municipal"
    periodo = _periodo_comum(resposta["exercicio"], resposta["bimestre"])
    titulo = f"Quanto custa a {poder} de {onde}"
    frases: list[str] = []
    linhas: list[str] = [titulo, f"Período: {periodo}."]
    if not resposta.get("entregue"):
        frase = (
            f"{onde} ainda não tem os números deste período no "
            "SICONFI: sem entrega registrada no extrato, nenhum "
            "custo da função Legislativa é apresentado — ausência "
            "não é zero."
        )
        frases.append(frase)
        linhas.append(frase)
    else:
        custo = resposta["custo_legislativa"]
        if custo["disponivel"]:
            partes = [
                f"a função Legislativa liquidou "
                f"{_reais(custo['liquidada'])} no período"
            ]
            if custo.get("por_habitante") is not None:
                partes.append(
                    f"{_reais(custo['por_habitante'])} por habitante "
                    f"(população de "
                    f"{_inteiro_texto(resposta.get('populacao'))} "
                    "declarada no relatório)"
                )
            if (
                custo.get(
                    "percentual_do_total_liquidada_exceto_intra"
                )
                is not None
            ):
                partes.append(
                    _percentual_texto(
                        custo[
                            "percentual_do_total_liquidada_exceto_intra"
                        ]
                    )
                    + " da despesa liquidada exceto "
                    "intra-orçamentárias"
                )
            frase = f"Em {onde}, " + "; ".join(partes) + "."
            frases.append(frase)
            # Linha do cartão mais curta que a frase completa,
            # para mediana, leitura e fonte caberem no teto.
            linha_cartao = (
                f"{poder}: {_reais(custo['liquidada'])} liquidados"
            )
            if custo.get("por_habitante") is not None:
                linha_cartao += (
                    f", {_reais(custo['por_habitante'])} por habitante"
                )
            if (
                custo.get(
                    "percentual_do_total_liquidada_exceto_intra"
                )
                is not None
            ):
                linha_cartao += (
                    " ("
                    + _percentual_texto(
                        custo[
                            "percentual_do_total_liquidada_exceto_intra"
                        ]
                    )
                    + " da despesa liquidada)"
                )
            linhas.append(linha_cartao + ".")
            if custo.get("por_habitante") is None:
                frase_pop = (
                    "Sem população confiável do exercício, o valor "
                    "por habitante não é calculado."
                )
                frases.append(frase_pop)
                linhas.append(frase_pop)
        else:
            frase = (
                "Custo da função Legislativa indisponível neste "
                f"recorte ({custo['motivo_curto']}); ausência não "
                "é zero."
            )
            frases.append(frase)
            linhas.append(frase)
        comparacao = resposta.get("comparacao_cidades_mesmo_porte") or {}
        mediana = next(
            (
                item
                for item in comparacao.get("indicadores") or []
                if item["indicador"] == "legislativa_por_habitante"
                and not item["mediana_recusada"]
            ),
            None,
        )
        if mediana:
            denominador = comparacao.get("denominador") or {}
            frase_med = (
                "Entre cidades de porte parecido "
                f"({denominador.get('pares_incluidos')} pares "
                "incluídos no mesmo período), a mediana da função "
                f"Legislativa foi {_reais(mediana['mediana_pares'])} "
                "por habitante; mediana não é ranking de Câmaras."
            )
            frases.append(frase_med)
            linhas.append(frase_med)
        elif comparacao.get("motivos_recusa") and (
            "não pedida" not in comparacao["motivos_recusa"][0]
        ):
            frase_med = (
                "Comparação com cidades parecidas indisponível: "
                + comparacao["motivos_recusa"][0]
                + "."
            )
            frases.append(frase_med)
            linhas.append(frase_med)
        leitura = (
            "Função Legislativa não é salário individual de "
            "vereador nem o repasse do período: é o gasto "
            "classificado nessa função, declarado pelo ente."
        )
        frases.append(leitura)
        linhas.append(leitura)
    ressalva = (
        "Fonte: SICONFI (Tesouro Nacional), RREO Anexo 02 do "
        f"{resposta['bimestre']}º bimestre de {resposta['exercicio']}, "
        "dados declarados pelo próprio ente; não é auditoria."
    )
    linhas.append(ressalva)
    linhas.append(f"Projeto aberto: {LINK_PROJETO}")
    compartilhável = "\n".join(linhas)
    # Cartão curto, no mesmo teto das ferramentas irmãs: se
    # estourar, saem primeiro a leitura e a mediana, nunca a
    # fonte nem o custo.
    if len(compartilhável) > 700:
        enxutas = [
            linha
            for linha in linhas
            if not linha.startswith("Função Legislativa não é salário")
            and "mediana" not in linha
            and "Comparação com cidades" not in linha
        ]
        compartilhável = "\n".join(enxutas)
    if len(compartilhável) > 700:
        enxutas = [
            linha
            for linha in enxutas
            if not linha.startswith("Período:")
        ]
        compartilhável = "\n".join(enxutas)
    markdown_linhas = [f"## {titulo}", "", f"**Período:** {periodo}.", ""]
    markdown_linhas += [f"- {linha}" for linha in linhas[2:-2]]
    markdown_linhas += ["", f"> {ressalva}", "", f"Projeto: <{LINK_PROJETO}>"]

    saida_csv = io.StringIO()
    escritor = csv.writer(saida_csv, lineterminator="\n")
    escritor.writerow([
        "exercicio", "bimestre", "entregue", "situacao",
        "liquidada", "por_habitante",
        "percentual_do_total_liquidada_exceto_intra", "populacao",
    ])
    for ponto in resposta.get("evolucao") or []:
        escritor.writerow([
            ponto.get("exercicio"), ponto.get("bimestre"),
            str(bool(ponto.get("entregue"))).lower(),
            ponto.get("situacao"), ponto.get("liquidada"),
            ponto.get("por_habitante"),
            ponto.get("percentual_do_total_liquidada_exceto_intra"),
            ponto.get("populacao"),
        ])
    return (
        frases,
        compartilhável,
        "\n".join(markdown_linhas) + "\n",
        saida_csv.getvalue(),
    )


def custo_da_camara_cidade(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    anos_evolucao: int = 5,
    incluir_pares: bool = True,
    abrangencia: str = "uf",
    limite_pares: int = 10,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Quanto custa a Câmara: função Legislativa por habitante.

    Despesa liquidada da função Legislativa do RREO Anexo 02 do
    bimestre entregue (extrato decidindo), em valor absoluto, por
    habitante com a população do próprio relatório e participação
    na despesa liquidada exceto intra-orçamentárias do mesmo
    recorte, com subfunções sem dupla contagem, evolução nos
    bimestres do exercício e no mesmo bimestre dos exercícios
    anteriores (valores nominais declarados) e mediana de cidades
    do mesmo porte sem ranking. Ausência nunca vira zero; sem
    salário individual, sem juízo de gasto excessivo e sem
    comparação com limite que a fonte não sustente.
    """
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    if bimestre and not 1 <= bimestre <= 6:
        return {
            "erro": "Bimestre fora do intervalo: use de 1 a 6 (ou 0 para o último entregue).",
            "fonte": montar_fonte(),
        }
    if ano and ano > hoje.year:
        return {
            "erro": f"Exercício {ano} ainda não começou; o ano corrente é {hoje.year}.",
            "fonte": montar_fonte(),
        }
    if not 1 <= int(anos_evolucao) <= 6:
        return {
            "erro": "Anos de evolução fora do intervalo: use de 1 a 6 (padrão 5).",
            "fonte": montar_fonte(),
        }
    anos_evolucao = int(anos_evolucao)
    if incluir_pares and not 1 <= int(limite_pares) <= 20:
        return {
            "erro": "Limite de pares fora do intervalo: use de 1 a 20 (padrão 10).",
            "fonte": montar_fonte(),
        }
    if incluir_pares and _normalizar(abrangencia).replace(" ", "_") not in _ABRANGENCIAS_PORTE:
        return {
            "erro": (
                "Abrangência desconhecida: use 'uf' (mesma UF, padrão), "
                "'regiao' (mesma região) ou 'brasil' (faixa nacional)."
            ),
            "fonte": montar_fonte(),
        }
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    poder = _nome_poder_legislativo(ente)
    prep = _preparar_rreo(cliente, ente, ano, bimestre, hoje)
    metodo = (
        "Despesa da função Legislativa do RREO Anexo 02 "
        "(acumulado até o bimestre, exceto intra-orçamentárias) "
        "do período confirmado no extrato de entregas: liquidada "
        "em valor absoluto, por habitante com a população do "
        "próprio relatório e participação sobre a despesa "
        "liquidada total exceto intra-orçamentárias do mesmo "
        "anexo e bimestre, sem somar subfunções à função. "
        "Evolução nos bimestres entregues do exercício "
        "(acumulados, com incremento dos dois meses só entre "
        "bimestres consecutivos entregues) e no mesmo bimestre "
        "dos exercícios anteriores, extrato decidindo ano a ano, "
        "valores nominais e quebra populacional sinalizada. "
        "Mediana de cidades do mesmo porte no mesmo exercício e "
        "bimestre, sem ranking. Função Legislativa não é salário "
        "individual nem o repasse (duodécimo) do período, e não "
        "é comparada com o teto constitucional da Câmara, cuja "
        "base não é este recorte. Mínimos de educação/saúde não "
        "são citados aqui; quando citados, são só do Anexo 14."
    )
    roteiro = [
        {
            "ordem": 1,
            "pergunta": (
                f"Quanto a função Legislativa liquidou no período, "
                "por habitante e como fatia da despesa total — e "
                "o que compõe esse gasto por subfunção?"
            ),
            "por_que_perguntar": (
                "Custo por habitante e participação dão a escala "
                "antes de qualquer juízo; subfunção mostra onde o "
                "gasto está classificado, sem dupla contagem."
            ),
            "documento_a_pedir": (
                "RREO Anexo 02 do bimestre e demonstrativo de "
                "execução da Câmara por natureza de despesa."
            ),
            "ponto_a_esclarecer": True,
        },
        {
            "ordem": 2,
            "pergunta": (
                "Como esse custo evoluiu nos bimestres do "
                "exercício e no mesmo bimestre dos anos "
                "anteriores, em valores nominais — e o que explica "
                "a variação?"
            ),
            "por_que_perguntar": (
                "Mesmo bimestre separa tendência de sazonalidade; "
                "valor nominal não desconta inflação e população "
                "que muda de patamar distorce o por habitante."
            ),
            "documento_a_pedir": (
                "RREO Anexo 02 dos períodos comparados e LOA "
                "vigente com a dotação da Câmara."
            ),
            "ponto_a_esclarecer": True,
        },
        {
            "ordem": 3,
            "pergunta": (
                "Comparada a cidades de porte parecido, a função "
                "Legislativa da cidade está perto da mediana por "
                "habitante — e que diferenças locais (número de "
                "vereadores, estrutura, controle externo) explicam "
                "a distância?"
            ),
            "por_que_perguntar": (
                "Mediana de pares é retrato de comparação com "
                "denominador declarado, não ranking de Câmaras "
                "nem prova de gasto excessivo."
            ),
            "documento_a_pedir": (
                "Nota da Câmara sobre estrutura, quadro de pessoal "
                "e repasses recebidos no período."
            ),
            "ponto_a_esclarecer": True,
        },
    ]
    if not prep["situacao"]["entregue"]:
        resposta = _resposta_nao_entregue(
            ente, prep, "RREO", cliente, metodo
        )
        resposta["titulo"] = f"Quanto custa a {poder} de {ente['nome']}"
        resposta["poder_legislativo"] = poder
        resposta["periodo"] = _periodo_comum(prep["ano"], prep["bimestre"])
        resposta["evolucao"] = []
        resposta["evolucao_bimestres_do_exercicio"] = []
        resposta["comparacao_cidades_mesmo_porte"] = {
            "comparavel": False,
            "motivos_recusa": [
                "período não entregue pelo ente: sem número da "
                "cidade, nenhuma comparação é calculada"
            ],
        }
        resposta["roteiro_audiencia_publica"] = [
            {
                "ordem": 1,
                "pergunta": (
                    "Quando o relatório deste bimestre será "
                    "entregue e publicado, para a população saber "
                    "quanto custa a função Legislativa?"
                ),
                "por_que_perguntar": (
                    "Sem a entrega, não há número oficial do "
                    "período; ausência não é zero."
                ),
                "documento_a_pedir": (
                    "Extrato de entregas atualizado e cronograma "
                    "de entrega/publicação do RREO."
                ),
                "ponto_a_esclarecer": True,
            }
        ]
        frases, compartilhável, markdown, csv_texto = _textos_camara(
            resposta
        )
        resposta["resumo_em_portugues_comum"] = frases
        resposta["cartao_compartilhavel"] = compartilhável
        resposta["custo_markdown"] = markdown
        resposta["evolucao_csv"] = csv_texto
        resposta["ressalvas"] = [
            "Sem entrega registrada no extrato, nenhum número "
            "fiscal é apresentado; ausência não é zero.",
            "Dado autodeclarado pelo ente ao SICONFI; não é auditoria.",
        ]
        return resposta

    codigo = int(ente["codigo_ibge"])
    falhas: list[str] = []
    try:
        linhas_atual = cliente.rreo(
            codigo, prep["ano"], prep["bimestre"],
            prep["tipo_demonstrativo"], anexos.ANEXO_RREO_FUNCAO,
        )
    except ErroFonte as exc:
        linhas_atual = []
        falhas.append(f"Anexo 02 (função Legislativa) indisponível: {exc}")

    # Evolução anual: mesmo bimestre, exercícios anteriores,
    # extrato decidindo ano a ano.
    evolucao: list[dict[str, Any]] = []
    for ano_evo in range(prep["ano"] - anos_evolucao + 1, prep["ano"] + 1):
        if ano_evo == prep["ano"]:
            prep_evo = prep
            linhas_evo = linhas_atual
        else:
            try:
                prep_evo = _preparar_rreo(
                    cliente, ente, ano_evo, prep["bimestre"], hoje
                )
            except ErroFonte as exc:
                evolucao.append({
                    "exercicio": ano_evo,
                    "bimestre": prep["bimestre"],
                    "entregue": False,
                    "situacao": "extrato_indisponivel",
                    "motivo": f"extrato de entregas indisponível ({exc})",
                })
                falhas.append(
                    f"Evolução de {ano_evo}: extrato indisponível ({exc})."
                )
                continue
            if not prep_evo["situacao"]["entregue"]:
                evolucao.append({
                    "exercicio": ano_evo,
                    "bimestre": prep["bimestre"],
                    "entregue": False,
                    "situacao": prep_evo["situacao"]["situacao"],
                    "tipo_demonstrativo": prep_evo["tipo_demonstrativo"],
                    "motivo": (
                        "RREO deste bimestre não consta no extrato "
                        "de entregas: ausência não é zero e o ponto "
                        "fica fora da série"
                    ),
                })
                continue
            try:
                linhas_evo = cliente.rreo(
                    codigo, ano_evo, prep["bimestre"],
                    prep_evo["tipo_demonstrativo"],
                    anexos.ANEXO_RREO_FUNCAO,
                )
            except ErroFonte as exc:
                evolucao.append({
                    "exercicio": ano_evo,
                    "bimestre": prep["bimestre"],
                    "entregue": True,
                    "situacao": prep_evo["situacao"]["situacao"],
                    "motivo": f"Anexo 02 indisponível na fonte ({exc})",
                })
                falhas.append(
                    f"Evolução de {ano_evo}: Anexo 02 indisponível ({exc})."
                )
                continue
        alertas_pop: list[str] = []
        pop_evo, _origem_evo = _populacao_das_linhas(
            linhas_evo, ente, ano_evo, alertas_pop
        )
        custo_evo = _extrair_legislativa(linhas_evo, pop_evo)
        ponto: dict[str, Any] = {
            "exercicio": ano_evo,
            "bimestre": prep["bimestre"],
            "entregue": True,
            "situacao": prep_evo["situacao"]["situacao"],
            "tipo_demonstrativo": prep_evo["tipo_demonstrativo"],
            "simplificado": prep_evo["simplificado"],
            "populacao": pop_evo,
            "disponivel": custo_evo["disponivel"],
            "liquidada": custo_evo.get("liquidada"),
            "por_habitante": custo_evo.get("por_habitante"),
            "percentual_do_total_liquidada_exceto_intra": custo_evo.get(
                "percentual_do_total_liquidada_exceto_intra"
            ),
            "total_liquidada_exceto_intra": custo_evo.get(
                "total_liquidada_exceto_intra"
            ),
        }
        if not custo_evo["disponivel"]:
            ponto["motivo"] = custo_evo["motivo_indisponivel"]
        evolucao.append(ponto)
    anterior: dict[str, Any] | None = None
    for ponto in evolucao:
        if not ponto.get("entregue") or not ponto.get("disponivel"):
            continue
        if anterior is not None:
            ponto["exercicio_anterior_comparado"] = anterior["exercicio"]
            ponto["variacao_liquidada_percentual_nominal_vs_anterior"] = (
                _diferenca_percentual(
                    ponto.get("liquidada"), anterior.get("liquidada")
                )
            )
            ponto["variacao_por_habitante_percentual_vs_anterior"] = (
                _diferenca_percentual(
                    ponto.get("por_habitante"),
                    anterior.get("por_habitante"),
                )
            )
            atual_pct = ponto.get(
                "percentual_do_total_liquidada_exceto_intra"
            )
            anterior_pct = anterior.get(
                "percentual_do_total_liquidada_exceto_intra"
            )
            ponto["variacao_participacao_pontos_percentuais_vs_anterior"] = (
                round(atual_pct - anterior_pct, 2)
                if atual_pct is not None and anterior_pct is not None
                else None
            )
            pop_atual, pop_anterior = (
                ponto.get("populacao"),
                anterior.get("populacao"),
            )
            if pop_atual and pop_anterior:
                mudanca = round(
                    100.0 * (pop_atual - pop_anterior) / pop_anterior, 2
                )
                ponto["variacao_populacao_percentual_vs_anterior"] = mudanca
                if abs(mudanca) > 5:
                    ponto["quebra_populacional_suspeita"] = True
        anterior = ponto

    # Evolução dentro do exercício: acumulados até cada bimestre
    # entregue, incremento só entre consecutivos entregues.
    bimestres: list[dict[str, Any]] = []
    for bimestre_b in range(1, prep["bimestre"] + 1):
        if bimestre_b == prep["bimestre"]:
            linhas_b = linhas_atual
            entregue_b = True
            situacao_b = prep["situacao"]["situacao"]
        elif bimestre_b in prep["periodos_entregues"]:
            entregue_b = True
            situacao_b = "entregue"
            try:
                linhas_b = cliente.rreo(
                    codigo, prep["ano"], bimestre_b,
                    prep["tipo_demonstrativo"],
                    anexos.ANEXO_RREO_FUNCAO,
                )
            except ErroFonte as exc:
                linhas_b = []
                falhas.append(
                    f"Bimestre {bimestre_b} do exercício: Anexo 02 "
                    f"indisponível ({exc})."
                )
        else:
            bimestres.append({
                "exercicio": prep["ano"],
                "bimestre": bimestre_b,
                "entregue": False,
                "situacao": _situacao_periodo(
                    None, prep["ano"], "B", bimestre_b, "RREO", hoje
                )["situacao"],
                "motivo": (
                    "RREO deste bimestre não consta no extrato de "
                    "entregas: ausência não é zero e nenhum "
                    "incremento é calculado sobre ele"
                ),
            })
            continue
        alertas_pop_b: list[str] = []
        pop_b, _origem_b = _populacao_das_linhas(
            linhas_b, ente, prep["ano"], alertas_pop_b
        )
        custo_b = _extrair_legislativa(linhas_b, pop_b)
        ponto_b: dict[str, Any] = {
            "exercicio": prep["ano"],
            "bimestre": bimestre_b,
            "entregue": entregue_b,
            "situacao": situacao_b,
            "acumulado": (
                "acumulado de janeiro até este bimestre, não o "
                "gasto isolado dos dois meses"
            ),
            "populacao": pop_b,
            "disponivel": custo_b["disponivel"],
            "liquidada_acumulada": custo_b.get("liquidada"),
            "por_habitante_acumulado": custo_b.get("por_habitante"),
            "percentual_do_total_liquidada_exceto_intra": custo_b.get(
                "percentual_do_total_liquidada_exceto_intra"
            ),
        }
        if not custo_b["disponivel"]:
            ponto_b["motivo"] = custo_b["motivo_indisponivel"]
        bimestres.append(ponto_b)
    for indice, ponto_b in enumerate(bimestres):
        if indice == 0:
            ponto_b["incremento_liquidada_no_bimestre"] = None
            ponto_b["motivo_incremento_indisponivel"] = (
                "no 1º bimestre o acumulado já é o fluxo de "
                "janeiro a fevereiro"
            )
            continue
        anterior_b = bimestres[indice - 1]
        if (
            ponto_b.get("entregue")
            and ponto_b.get("disponivel")
            and anterior_b.get("entregue")
            and anterior_b.get("disponivel")
            and anterior_b.get("bimestre") == ponto_b["bimestre"] - 1
        ):
            ponto_b["incremento_liquidada_no_bimestre"] = round(
                ponto_b["liquidada_acumulada"]
                - anterior_b["liquidada_acumulada"],
                2,
            )
            ponto_b["leitura_incremento"] = (
                "Acumulado até este bimestre menos acumulado até "
                "o anterior, no mesmo exercício: fluxo dos dois "
                "meses segundo os relatórios vigentes; "
                "retificação de qualquer um dos dois muda este "
                "número e incremento negativo pode ser ajuste, "
                "não devolução."
            )
        else:
            ponto_b["incremento_liquidada_no_bimestre"] = None
            ponto_b["motivo_incremento_indisponivel"] = (
                "incremento exige os dois bimestres consecutivos "
                "entregues e com a função presente; ausência "
                "nunca vira zero"
            )

    comparacao: dict[str, Any]
    if incluir_pares:
        comparacao = _comparacao_camara(
            cliente, ente, prep["ano"], prep["bimestre"],
            abrangencia, int(limite_pares), hoje, falhas,
        )
    else:
        comparacao = {
            "comparavel": False,
            "motivos_recusa": [
                "comparação com cidades parecidas não pedida "
                "(incluir_pares=False)"
            ],
        }

    periodo_nome = f"{prep['bimestre']}º bimestre de {prep['ano']}"
    resposta = _base_resposta(
        ente, prep, cliente, metodo, periodo_nome, falhas
    )
    alertas: list[str] = resposta["alertas"]
    resposta["bimestre"] = prep["bimestre"]
    resposta["periodo"] = _periodo_comum(prep["ano"], prep["bimestre"])
    resposta["tipo_demonstrativo"] = prep["tipo_demonstrativo"]
    resposta["titulo"] = f"Quanto custa a {poder} de {ente['nome']}"
    resposta["poder_legislativo"] = poder
    resposta["execucao_em_andamento"] = (
        prep["ano"] == hoje.year and prep["bimestre"] < 6
    )
    if resposta["execucao_em_andamento"]:
        alertas.append(
            "Exercício em andamento: valores acumulados até o "
            "bimestre, não o custo final do ano."
        )
    populacao, populacao_origem = _populacao_das_linhas(
        linhas_atual, ente, prep["ano"], alertas
    )
    resposta["populacao"] = populacao
    resposta["populacao_origem"] = populacao_origem
    custo = _extrair_legislativa(linhas_atual, populacao)
    resposta["custo_legislativa"] = custo
    resposta["base"] = (
        f"acumulado até o {prep['bimestre']}º bimestre de "
        f"{prep['ano']}, exceto despesas intra-orçamentárias "
        "(RREO Anexo 02)"
    )
    resposta["denominador"] = {
        "populacao": populacao,
        "populacao_origem": populacao_origem,
        "total_liquidada_exceto_intra": custo.get(
            "total_liquidada_exceto_intra"
        ),
        "formula": (
            "por_habitante = liquidada da função Legislativa ÷ "
            "população do próprio relatório; percentual = 100 × "
            "liquidada da função ÷ despesa liquidada total "
            "exceto intra-orçamentárias do mesmo Anexo 02"
        ),
    }
    resposta["resumo"] = {
        "liquidada": custo.get("liquidada"),
        "por_habitante": custo.get("por_habitante"),
        "percentual_do_total_liquidada_exceto_intra": custo.get(
            "percentual_do_total_liquidada_exceto_intra"
        ),
        "total_liquidada_exceto_intra": custo.get(
            "total_liquidada_exceto_intra"
        ),
        "total_liquidada_por_habitante": custo.get(
            "total_liquidada_por_habitante"
        ),
    }
    resposta["evolucao"] = evolucao
    resposta["evolucao_bimestres_do_exercicio"] = bimestres
    resposta["comparacao_cidades_mesmo_porte"] = comparacao
    resposta["roteiro_audiencia_publica"] = roteiro
    resposta["ressalvas"] = [
        "Dado autodeclarado pelo ente ao SICONFI; não é "
        "auditoria e divergência não é prova de irregularidade.",
        "Função Legislativa é classificação do gasto do ente "
        "consolidado: não é salário individual de vereador, não "
        "separa gabinete e não é o repasse (duodécimo) do "
        "período.",
        "Não há comparação com o teto constitucional da Câmara "
        "aqui: a base desse limite não é o recorte do Anexo 02 "
        "e nenhum percentual de teto é inventado.",
        "Valores acumulados até o bimestre e evolução em "
        "valores nominais, sem correção monetária; custo por "
        "habitante maior ou menor não mede qualidade do "
        "trabalho legislativo e cidade pequena carrega custo "
        "fixo de estrutura sobre menos habitantes.",
        "Mediana de pares pareia só por população, no mesmo "
        "exercício e bimestre; não é ranking de Câmaras.",
    ]
    if any(p.get("quebra_populacional_suspeita") for p in evolucao):
        alertas.append(
            "A população declarada muda de patamar entre "
            "exercícios da série (efeito censo ou revisão): o "
            "por habitante salta mesmo sem o gasto mudar; "
            "compare com essa quebra declarada."
        )
    if not custo["disponivel"]:
        alertas.append(
            "Função Legislativa indisponível neste recorte: "
            + custo["motivo_indisponivel"]
            + "."
        )
    motivos_parcial: list[str] = list(falhas)
    if not custo["disponivel"]:
        motivos_parcial.append(
            "custo da função Legislativa indisponível no recorte"
        )
    else:
        if custo.get("por_habitante") is None:
            motivos_parcial.append(
                "custo por habitante recusado sem população confiável"
            )
        if (
            custo.get("percentual_do_total_liquidada_exceto_intra")
            is None
        ):
            motivos_parcial.append(
                "participação na despesa total recusada sem "
                "denominador comparável"
            )
    if any(
        not p.get("entregue") or not p.get("disponivel")
        for p in evolucao
    ):
        motivos_parcial.append(
            "evolução com exercício ausente ou indisponível"
        )
    if any(
        not p.get("entregue") or not p.get("disponivel")
        for p in bimestres
    ):
        motivos_parcial.append(
            "evolução do exercício com bimestre ausente ou "
            "função indisponível"
        )
    if incluir_pares and ente["esfera"] == "M" and not comparacao["comparavel"]:
        motivos_parcial.append(
            "comparação com cidades do mesmo porte recusada ou "
            "indisponível"
        )
    motivos_parcial = list(dict.fromkeys(motivos_parcial))
    if motivos_parcial:
        resposta["parcial"] = True
        resposta["parcial_motivos"] = motivos_parcial
    if falhas:
        resposta["falhas_parciais"] = falhas
    frases, compartilhável, markdown, csv_texto = _textos_camara(resposta)
    resposta["resumo_em_portugues_comum"] = frases
    resposta["cartao_compartilhavel"] = compartilhável
    resposta["custo_markdown"] = markdown
    resposta["evolucao_csv"] = csv_texto
    return resposta


# ------------------------------------------------------- cobertura/método


# ------------------------------------------------------- cartão do cidadão
#
# Retrato único em português comum (issue #11): arrecadação, saúde e
# educação por habitante, mínimos do Anexo 14 e mediana de cidades do
# mesmo porte no mesmo exercício e bimestre, com cartão curto pronto
# para compartilhar. Composição, não conta nova: Anexo 01 (receita),
# Anexo 02 (funções) e Anexo 14 (mínimos) do período confirmado no
# extrato, e a mediana reaproveita cidades_do_mesmo_porte sem a
# posição — o cartão não ordena cidades nem julga gestão. Número
# ausente é indisponível declarado com motivo, nunca zero; mínimo é
# do exercício inteiro, então bimestre intermediário abaixo do mínimo
# não é descumprimento fechado.

LINK_PROJETO = "https://github.com/gersonfreire/siconfi-mcp"
_MESES_FIM_BIMESTRE = {
    1: "fevereiro", 2: "abril", 3: "junho",
    4: "agosto", 5: "outubro", 6: "dezembro",
}
# Nome em linguagem comum de cada mínimo do Anexo 14, na ordem de
# anexos.MINIMOS: (chave, nome curto, o que é).
_MINIMOS_CARTAO = [
    (
        "educacao",
        "Educação",
        "parte mínima das receitas de impostos que deve ir para a "
        "manutenção e o desenvolvimento do ensino",
    ),
    (
        "fundeb",
        "FUNDEB (fundo da educação básica)",
        "parte mínima do FUNDEB que deve ir para a remuneração dos "
        "profissionais da educação básica",
    ),
    (
        "saude",
        "Saúde",
        "parte mínima das receitas de impostos que deve ir para ações "
        "e serviços públicos de saúde",
    ),
]
_INDICADORES_CARTAO = (
    "receita_por_habitante",
    "saude_por_habitante",
    "educacao_por_habitante",
)


def _reais(valor: float | None) -> str:
    if valor is None:
        return "indisponível"
    sinal = "-" if valor < 0 else ""
    texto = f"{abs(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{sinal}R$ {texto}"


def _percentual_texto(valor: float | None) -> str:
    if valor is None:
        return "indisponível"
    return f"{valor:.2f}".replace(".", ",") + "%"


def _inteiro_texto(valor: int | None) -> str:
    if valor is None:
        return "indisponível"
    return f"{valor:,}".replace(",", ".")


def _periodo_comum(ano: int, bimestre: int) -> str:
    if bimestre == 6:
        return f"ano de {ano} inteiro (6º bimestre)"
    return (
        f"{bimestre}º bimestre de {ano} "
        f"(acumulado de janeiro a {_MESES_FIM_BIMESTRE[bimestre]})"
    )


def _area_cartao(
    nome: str,
    funcao: dict[str, Any] | None,
    total_liquidada: float | None,
    populacao: int | None,
    motivo_anexo: str | None,
) -> dict[str, Any]:
    """Saúde/educação do cartão: liquidada, por habitante e participação."""
    base: dict[str, Any] = {
        "area": nome,
        "etapa": (
            "despesa liquidada: gasto reconhecido depois da entrega do "
            "bem ou serviço (ou da etapa cumprida); não é só promessa "
            "de gasto nem significa que já foi pago"
        ),
        "fonte_anexo": "RREO Anexo 02 (despesa por função)",
    }
    if motivo_anexo:
        return {
            **base,
            "disponivel": False,
            "liquidada": None,
            "por_habitante": None,
            "motivo_indisponivel": motivo_anexo,
            "motivo_curto": "anexo de funções indisponível",
        }
    if funcao is None or funcao.get("liquidada") is None:
        return {
            **base,
            "disponivel": False,
            "liquidada": None,
            "por_habitante": None,
            "motivo_indisponivel": (
                f"função {nome} sem valor liquidado no Anexo 02 "
                "entregue: ausência nunca vira zero"
            ),
            "motivo_curto": "sem valor no relatório entregue",
        }
    liquidada = funcao["liquidada"]
    por_habitante = _per_capita(liquidada, populacao)
    area = {
        **base,
        "disponivel": True,
        "liquidada": liquidada,
        "por_habitante": por_habitante,
        "percentual_do_total_liquidada_exceto_intra": _percentual(
            liquidada, total_liquidada
        ),
        "denominador_percentual": (
            "despesa liquidada total exceto intra-orçamentárias do "
            "mesmo Anexo 02 e bimestre"
        ),
    }
    if por_habitante is None:
        area["motivo_por_habitante_indisponivel"] = (
            "sem população confiável do exercício na fonte: valor por "
            "habitante recusado, nunca estimado"
        )
    return area


def _minimos_cartao(
    resumo: list[dict[str, Any]], bimestre: int, motivo_anexo: str | None
) -> list[dict[str, Any]]:
    """Mínimos de educação/FUNDEB/saúde do Anexo 14, em linguagem comum."""
    minimos = []
    for (conta, nome_fonte), (chave, nome_curto, o_que_e) in zip(
        anexos.MINIMOS, _MINIMOS_CARTAO
    ):
        item: dict[str, Any] = {
            "chave": chave,
            "minimo": nome_curto,
            "o_que_e": o_que_e,
            "nome_na_fonte": nome_fonte,
            "fonte_anexo": "RREO Anexo 14 (resumo e mínimos)",
            "denominador": (
                "percentual calculado e declarado pela própria fonte "
                "no Anexo 14 sobre a base de cada mínimo (receitas de "
                "impostos ou FUNDEB); não recalculado aqui"
            ),
        }
        if motivo_anexo:
            item.update(
                disponivel=False,
                valor_apurado=None,
                percentual_minimo_exercicio=None,
                percentual_aplicado_ate_bimestre=None,
                situacao="indisponivel",
                leitura=f"{nome_curto}: mínimo indisponível neste recorte.",
                motivo_indisponivel=motivo_anexo,
                motivo_curto="anexo de mínimos indisponível",
            )
            minimos.append(item)
            continue
        valor = _valor(resumo, conta, anexos.COL_MINIMO_VALOR)
        minimo = _valor(resumo, conta, anexos.COL_MINIMO_PERCENTUAL)
        aplicado = _valor(resumo, conta, anexos.COL_MINIMO_APLICADO)
        if valor is None and minimo is None and aplicado is None:
            item.update(
                disponivel=False,
                valor_apurado=None,
                percentual_minimo_exercicio=None,
                percentual_aplicado_ate_bimestre=None,
                situacao="indisponivel",
                leitura=f"{nome_curto}: mínimo indisponível neste recorte.",
                motivo_indisponivel=(
                    "conta do mínimo ausente ou vazia no Anexo 14 "
                    "entregue (no demonstrativo simplificado o anexo "
                    "pode voltar vazio): ausência nunca vira zero"
                ),
                motivo_curto="sem valor no Anexo 14 entregue",
            )
            minimos.append(item)
            continue
        item.update(
            disponivel=True,
            valor_apurado=valor,
            percentual_minimo_exercicio=minimo,
            percentual_aplicado_ate_bimestre=aplicado,
        )
        if aplicado is None or minimo is None:
            item["situacao"] = "indisponivel"
            item["leitura"] = (
                f"{nome_curto}: valor apurado declarado, mas sem "
                "percentual aplicado ou mínimo no Anexo 14 para "
                "comparar — nenhuma conclusão é tirada."
            )
        elif bimestre == 6:
            cumpriu = aplicado >= minimo
            item["situacao"] = (
                "cumpriu_o_minimo_no_exercicio"
                if cumpriu
                else "abaixo_do_minimo_no_exercicio"
            )
            item["leitura"] = (
                f"{nome_curto}: aplicou {_percentual_texto(aplicado)} "
                f"no exercício, {'acima' if cumpriu else 'abaixo'} do "
                f"mínimo de {_percentual_texto(minimo)} do ano, "
                "segundo o Anexo 14."
            )
        else:
            acima = aplicado >= minimo
            item["situacao"] = (
                "acima_do_minimo_ate_o_bimestre"
                if acima
                else "abaixo_do_minimo_ate_o_bimestre"
            )
            item["leitura"] = (
                f"{nome_curto}: aplicou {_percentual_texto(aplicado)} "
                f"até este bimestre; o mínimo de "
                f"{_percentual_texto(minimo)} é do exercício inteiro, "
                "então o número do bimestre é acompanhamento, não o "
                "fechamento do ano."
            )
        minimos.append(item)
    return minimos


def _comparacao_cartao(
    cliente: ClienteSiconfi,
    ente: dict[str, Any],
    ano: int,
    bimestre: int,
    abrangencia: str,
    limite_pares: int,
    hoje: dt.date,
    falhas: list[str],
) -> dict[str, Any]:
    """Mediana dos pares do mesmo porte, sem posição nem ranking."""
    leitura_base = (
        "Mediana das cidades de porte parecido que entregaram o mesmo "
        "exercício e bimestre: metade dos pares ficou abaixo dela e "
        "metade acima. É retrato de comparação, não ranking de melhor "
        "ou pior gestão; população é o único critério de pareamento."
    )
    if ente["esfera"] != "M":
        return {
            "comparavel": False,
            "motivos_recusa": [
                "comparação com cidades do mesmo porte é de município; "
                f"o ente é {ente['esfera_nome']}, então o cartão sai "
                "sem pares"
            ],
            "leitura": leitura_base,
        }
    trilha_antes = list(cliente.trilha)
    try:
        pares = cidades_do_mesmo_porte(
            codigo_ibge=ente["codigo_ibge"],
            ano=ano,
            bimestre=bimestre,
            abrangencia=abrangencia,
            limite_pares=limite_pares,
            cliente=cliente,
            hoje=hoje,
        )
    except ErroFonte as exc:
        cliente.trilha = trilha_antes
        falhas.append(f"Comparação com cidades do mesmo porte indisponível: {exc}")
        return {
            "comparavel": False,
            "motivos_recusa": [
                f"falha na fonte ao coletar os pares ({exc}): cartão "
                "entregue sem a comparação, nenhum número estimado"
            ],
            "leitura": leitura_base,
        }
    cliente.trilha = trilha_antes + cliente.trilha
    if "erro" in pares:
        falhas.append(
            "Comparação com cidades do mesmo porte indisponível: "
            + str(pares["erro"])
        )
        return {
            "comparavel": False,
            "motivos_recusa": [str(pares["erro"])],
            "leitura": leitura_base,
        }
    denominador = pares.get("denominador") or {}
    selecao = pares.get("selecao") or {}
    indicadores = []
    for linha in pares.get("posicao_por_indicador") or []:
        if linha["indicador"] not in _INDICADORES_CARTAO:
            continue
        item: dict[str, Any] = {
            "indicador": linha["indicador"],
            "indicador_nome": linha["indicador_nome"],
            "unidade": linha["unidade"],
            "valor_cidade": linha.get("valor_cidade"),
            "pares_incluidos_no_indicador": linha.get(
                "pares_incluidos_no_indicador"
            ),
            "pares_excluidos_no_indicador": linha.get(
                "pares_excluidos_no_indicador"
            ),
        }
        if linha.get("posicao_recusada"):
            item["mediana_recusada"] = True
            item["motivos_recusa"] = linha.get("motivos_recusa") or []
        else:
            item["mediana_recusada"] = False
            item["mediana_pares"] = linha.get("mediana_pares")
            item["diferenca_percentual_vs_mediana"] = linha.get(
                "diferenca_percentual_vs_mediana"
            )
        indicadores.append(item)
    comparavel = bool(pares.get("entregue")) and any(
        not item["mediana_recusada"] for item in indicadores
    )
    motivos: list[str] = []
    if not pares.get("entregue"):
        motivos.append(
            "a cidade não consta entregue no recorte dos pares: "
            "nenhuma mediana é calculada"
        )
    elif not comparavel:
        motivos.append(
            "menos de três pares comparáveis nos indicadores do "
            "cartão: mediana recusada, com o denominador declarado"
        )
    return {
        "comparavel": comparavel,
        "motivos_recusa": motivos,
        "abrangencia": selecao.get("abrangencia"),
        "abrangencia_descricao": selecao.get("abrangencia_descricao"),
        "faixa_populacao": selecao.get("faixa_populacao"),
        "criterio_pareamento": selecao.get("criterio"),
        "denominador": {
            "candidatos_na_faixa": denominador.get("candidatos_na_faixa"),
            "pares_tentados": denominador.get("pares_tentados"),
            "pares_incluidos": denominador.get("pares_incluidos"),
            "pares_excluidos_na_coleta": denominador.get(
                "pares_excluidos_na_coleta"
            ),
            "leitura": denominador.get("leitura"),
        },
        "indicadores": indicadores,
        "leitura": leitura_base,
    }


def _textos_cartao(resposta: dict[str, Any]) -> tuple[list[str], str, str]:
    """Resumo em frases, cartão curto compartilhável e versão Markdown."""
    ente = resposta["ente"]
    onde = f"{ente['nome']}/{ente['uf']}" if ente.get("uf") else str(ente["nome"])
    periodo = _periodo_comum(resposta["exercicio"], resposta["bimestre"])
    titulo = f"O orçamento de {onde} em linguagem simples"
    frases: list[str] = []
    linhas: list[str] = [titulo, f"Período: {periodo}."]

    if not resposta.get("entregue"):
        situacao = resposta.get("situacao")
        texto_situacao = {
            "ainda_nao_venceu": "o período ainda não terminou",
            "dentro_do_prazo": "o período terminou, mas ainda está dentro do prazo de entrega",
            "nao_entregue": "o prazo de referência já passou e não há entrega registrada",
        }.get(situacao, str(situacao))
        frase = (
            f"{onde} ainda não tem os números deste período no "
            f"SICONFI: {texto_situacao}. Sem entrega, nenhum número é "
            "apresentado — ausência não é zero."
        )
        frases.append(frase)
        linhas.append(frase)
        entregues = resposta.get("periodos_entregues") or []
        if entregues:
            linhas.append(
                "Bimestres entregues neste exercício: "
                + ", ".join(f"{p}º" for p in entregues)
                + "."
            )
    else:
        arrecadacao = resposta["arrecadacao"]
        if arrecadacao["disponivel"]:
            frase = (
                f"{onde} arrecadou {_reais(arrecadacao['valor'])} no "
                f"período"
            )
            if arrecadacao.get("por_habitante") is not None:
                frase += (
                    f" ({_reais(arrecadacao['por_habitante'])} por "
                    f"habitante, para uma população de "
                    f"{_inteiro_texto(resposta.get('populacao'))} "
                    "declarada no relatório)"
                )
            frase += "."
            frases.append(frase)
            linhas.append(f"Arrecadou: {_reais(arrecadacao['valor'])}"
                          + (f" ({_reais(arrecadacao['por_habitante'])} por habitante)"
                             if arrecadacao.get("por_habitante") is not None else "")
                          + ".")
        else:
            frase = (
                "Arrecadação indisponível neste recorte "
                f"({arrecadacao['motivo_curto']}); ausência não é zero."
            )
            frases.append(frase)
            linhas.append(frase)

        for chave in ("saude", "educacao"):
            area = resposta["saude_e_educacao"][chave]
            nome = area["area"]
            if area["disponivel"] and area.get("por_habitante") is not None:
                frase = (
                    f"Com {nome.lower()}, o gasto reconhecido "
                    f"(liquidado) foi de {_reais(area['liquidada'])}, "
                    f"ou {_reais(area['por_habitante'])} por habitante."
                )
                frases.append(frase)
                linhas.append(
                    f"{nome}: {_reais(area['por_habitante'])} por "
                    f"habitante ({_reais(area['liquidada'])} no total, "
                    "gasto reconhecido/liquidado)."
                )
            elif area["disponivel"]:
                frase = (
                    f"Com {nome.lower()}, o gasto reconhecido "
                    f"(liquidado) foi de {_reais(area['liquidada'])}; "
                    "sem população confiável, o valor por habitante "
                    "não é calculado."
                )
                frases.append(frase)
                linhas.append(frase)
            else:
                frase = (
                    f"{nome}: número indisponível neste recorte "
                    f"({area['motivo_curto']}); ausência não é zero."
                )
                frases.append(frase)
                linhas.append(frase)

        for minimo in resposta["minimos_educacao_saude"]:
            frases.append(minimo["leitura"])
            if minimo["disponivel"] and minimo.get(
                "percentual_aplicado_ate_bimestre"
            ) is not None:
                linhas.append(
                    f"Mínimo de {minimo['minimo']}: "
                    f"{_percentual_texto(minimo['percentual_aplicado_ate_bimestre'])} "
                    f"aplicado (mínimo do ano: "
                    f"{_percentual_texto(minimo['percentual_minimo_exercicio'])}; "
                    "número do Anexo 14)."
                )
            else:
                linhas.append(
                    f"Mínimo de {minimo['minimo']}: indisponível "
                    f"neste recorte ({minimo.get('motivo_curto', 'sem percentual no Anexo 14')}); "
                    "ausência não é zero."
                )

        comparacao = resposta["comparacao_cidades_mesmo_porte"]
        if comparacao.get("comparavel"):
            denominador = comparacao["denominador"]
            medianas = {
                item["indicador"]: item
                for item in comparacao["indicadores"]
                if not item["mediana_recusada"]
            }
            rotulos = {
                "receita_por_habitante": "arrecadação por habitante",
                "saude_por_habitante": "saúde por habitante",
                "educacao_por_habitante": "educação por habitante",
            }
            partes = [
                f"{rotulos[chave]} {_reais(item['mediana_pares'])}"
                for chave, item in medianas.items()
            ]
            frase = (
                "Entre cidades de porte parecido "
                f"({comparacao.get('abrangencia_descricao')}; "
                f"{denominador.get('pares_incluidos')} pares incluídos "
                f"de {denominador.get('pares_tentados')} tentados e "
                f"{denominador.get('candidatos_na_faixa')} candidatos "
                "na faixa de população, no mesmo período), a mediana "
                "foi: " + "; ".join(partes) + ". Mediana não é "
                "ranking de gestão."
            )
            frases.append(frase)
            linhas.append(f"Cidades parecidas (mediana): {'; '.join(partes)} "
                          f"— {denominador.get('pares_incluidos')} pares "
                          "incluídos no mesmo período; não é ranking.")
        elif comparacao.get("motivos_recusa"):
            frase = (
                "Comparação com cidades parecidas indisponível: "
                + comparacao["motivos_recusa"][0]
                + "."
            )
            frases.append(frase)
            linhas.append(frase)

    ressalva = (
        "Fonte: SICONFI (Secretaria do Tesouro Nacional), dados "
        "declarados pelo próprio ente no relatório de execução "
        f"orçamentária do {resposta['bimestre']}º bimestre de "
        f"{resposta['exercicio']}; não é auditoria nem tempo real."
    )
    linhas.append(ressalva)
    linhas.append(f"Cartão gerado com o projeto aberto: {LINK_PROJETO}")
    compartilhável = "\n".join(linhas)
    markdown_linhas = [f"## {titulo}", "", f"**Período:** {periodo}.", ""]
    markdown_linhas += [f"- {linha}" for linha in linhas[2:-2]]
    markdown_linhas += ["", f"> {ressalva}", "", f"Projeto: <{LINK_PROJETO}>"]
    return frases, compartilhável, "\n".join(markdown_linhas) + "\n"


def cartao_do_cidadao(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    incluir_pares: bool = True,
    abrangencia: str = "uf",
    limite_pares: int = 10,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Cartão do cidadão: orçamento em linguagem simples numa resposta só.

    Arrecadação, saúde e educação por habitante, mínimos do Anexo 14
    e mediana de cidades do mesmo porte no mesmo exercício e
    bimestre (só município; ``incluir_pares=False`` pula a coleta dos
    pares), com resumo em português comum e cartão curto pronto para
    compartilhar. Sem ranking de gestão nem linguagem acusatória;
    período não entregue e número ausente nunca viram zero.
    """
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    if bimestre and not 1 <= bimestre <= 6:
        return {
            "erro": "Bimestre fora do intervalo: use de 1 a 6 (ou 0 para o último entregue).",
            "fonte": montar_fonte(),
        }
    if ano and ano > hoje.year:
        return {
            "erro": f"Exercício {ano} ainda não começou; o ano corrente é {hoje.year}.",
            "fonte": montar_fonte(),
        }
    if incluir_pares and not 1 <= int(limite_pares) <= 20:
        return {
            "erro": "Limite de pares fora do intervalo: use de 1 a 20 (padrão 10).",
            "fonte": montar_fonte(),
        }
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    prep = _preparar_rreo(cliente, ente, ano, bimestre, hoje)
    metodo = (
        "Cartão em linguagem simples composto do RREO do período "
        "confirmado no extrato de entregas: arrecadação do Anexo 01, "
        "saúde e educação liquidadas por habitante do Anexo 02 "
        "(população do próprio relatório) e mínimos de educação, "
        "FUNDEB e saúde do Anexo 14, com a mediana de cidades do "
        "mesmo porte no mesmo exercício e bimestre quando o ente é "
        "município e os pares são pedidos. Sem posição nem ranking: "
        "mediana com denominador declarado. Ausência nunca vira zero."
    )
    if not prep["situacao"]["entregue"]:
        resposta = _resposta_nao_entregue(ente, prep, "RREO", cliente, metodo)
        resposta["titulo"] = (
            f"O orçamento de {ente['nome']} em linguagem simples"
        )
        resposta["periodo"] = _periodo_comum(prep["ano"], prep["bimestre"])
        resposta["comparacao_cidades_mesmo_porte"] = {
            "comparavel": False,
            "motivos_recusa": [
                "período não entregue pelo ente: sem número da "
                "cidade, nenhuma comparação é calculada"
            ],
        }
        frases, compartilhável, markdown = _textos_cartao(resposta)
        resposta["resumo_em_portugues_comum"] = frases
        resposta["cartao_compartilhavel"] = compartilhável
        resposta["cartao_markdown"] = markdown
        resposta["ressalvas"] = [
            "Sem entrega registrada no extrato, nenhum número fiscal "
            "é apresentado; ausência não é zero.",
            "Dado autodeclarado pelo ente ao SICONFI; não é auditoria.",
        ]
        return resposta

    codigo = int(ente["codigo_ibge"])
    falhas: list[str] = []
    anexos_lidos: dict[str, list[dict[str, Any]]] = {}
    motivos_anexo: dict[str, str | None] = {}
    for chave, anexo, rotulo in (
        ("balanco", anexos.ANEXO_RREO_BALANCO, "Anexo 01 (arrecadação)"),
        ("funcoes", anexos.ANEXO_RREO_FUNCAO, "Anexo 02 (saúde e educação)"),
        ("resumo", anexos.ANEXO_RREO_RESUMO, "Anexo 14 (mínimos)"),
    ):
        try:
            anexos_lidos[chave] = cliente.rreo(
                codigo, prep["ano"], prep["bimestre"],
                prep["tipo_demonstrativo"], anexo,
            )
            motivos_anexo[chave] = None
            if not anexos_lidos[chave]:
                motivos_anexo[chave] = (
                    f"o extrato registra a entrega, mas o {rotulo} "
                    "voltou vazio na API: número indisponível, nunca zero"
                )
                falhas.append(f"{rotulo} vazio na API para o período entregue.")
        except ErroFonte as exc:
            anexos_lidos[chave] = []
            motivos_anexo[chave] = f"{rotulo} indisponível na fonte ({exc})"
            falhas.append(f"{rotulo} indisponível: {exc}")
    balanco = anexos_lidos["balanco"]
    funcao_linhas = anexos_lidos["funcoes"]
    resumo = anexos_lidos["resumo"]

    comparacao: dict[str, Any]
    if incluir_pares:
        comparacao = _comparacao_cartao(
            cliente, ente, prep["ano"], prep["bimestre"], abrangencia,
            int(limite_pares), hoje, falhas,
        )
    else:
        comparacao = {
            "comparavel": False,
            "motivos_recusa": [
                "comparação com cidades parecidas não pedida "
                "(incluir_pares=False)"
            ],
        }

    periodo_nome = f"{prep['bimestre']}º bimestre de {prep['ano']}"
    resposta = _base_resposta(ente, prep, cliente, metodo, periodo_nome, falhas)
    alertas: list[str] = resposta["alertas"]
    resposta["bimestre"] = prep["bimestre"]
    resposta["periodo"] = _periodo_comum(prep["ano"], prep["bimestre"])
    resposta["tipo_demonstrativo"] = prep["tipo_demonstrativo"]
    resposta["titulo"] = f"O orçamento de {ente['nome']} em linguagem simples"

    populacao, populacao_origem = _populacao_das_linhas(
        balanco + funcao_linhas + resumo, ente, prep["ano"], alertas
    )
    resposta["populacao"] = populacao
    resposta["populacao_origem"] = populacao_origem
    resposta["denominadores"] = {
        "populacao": {
            "valor": populacao,
            "origem": populacao_origem,
            "exercicio": prep["ano"],
            "uso": "denominador de todos os valores por habitante do cartão",
        },
        "pares": (comparacao.get("denominador") or None),
    }

    receita = _valor(
        balanco, anexos.CONTA_RECEITA_TOTAL, anexos.COL_RECEITA_ATE_BIMESTRE
    )
    if motivos_anexo["balanco"] or receita is None:
        arrecadacao: dict[str, Any] = {
            "disponivel": False,
            "valor": None,
            "por_habitante": None,
            "fonte_anexo": "RREO Anexo 01 (balanço orçamentário)",
            "motivo_indisponivel": motivos_anexo["balanco"] or (
                "conta de receita total ausente no Anexo 01 "
                "entregue: ausência nunca vira zero"
            ),
            "motivo_curto": "sem valor no relatório entregue",
        }
    else:
        arrecadacao = {
            "disponivel": True,
            "valor": receita,
            "por_habitante": _per_capita(receita, populacao),
            "leitura": (
                "Tudo que entrou no caixa do ente no acumulado do "
                "período (impostos, transferências e demais receitas "
                "realizadas), antes de qualquer gasto."
            ),
            "fonte_anexo": "RREO Anexo 01 (balanço orçamentário)",
        }
        if arrecadacao["por_habitante"] is None:
            arrecadacao["motivo_por_habitante_indisponivel"] = (
                "sem população confiável do exercício na fonte: "
                "valor por habitante recusado, nunca estimado"
            )
    resposta["arrecadacao"] = arrecadacao

    funcoes, total_funcao, _sem = _funcoes_do_anexo02(funcao_linhas)
    resposta["saude_e_educacao"] = {
        "saude": _area_cartao(
            "Saúde", funcoes.get("Saúde"), total_funcao, populacao,
            motivos_anexo["funcoes"],
        ),
        "educacao": _area_cartao(
            "Educação", funcoes.get("Educação"), total_funcao,
            populacao, motivos_anexo["funcoes"],
        ),
    }
    resposta["minimos_educacao_saude"] = _minimos_cartao(
        resumo, prep["bimestre"], motivos_anexo["resumo"]
    )
    resposta["comparacao_cidades_mesmo_porte"] = comparacao
    resposta["ressalvas"] = [
        "Dado autodeclarado pelo ente ao SICONFI; não é auditoria e "
        "divergência não é prova de irregularidade.",
        "Valores acumulados até o bimestre, não tempo real; "
        "exercício em andamento não é o fechamento do ano.",
        "Gasto por habitante maior ou menor não mede qualidade do "
        "serviço; porte parecido não significa realidade parecida.",
        "Mínimo constitucional é do exercício inteiro: o percentual "
        "do bimestre é acompanhamento até o fechamento.",
    ]
    if prep["ano"] == hoje.year and prep["bimestre"] < 6:
        alertas.append(
            "Exercício em andamento: os valores são acumulados até o "
            "bimestre, não o resultado final do ano."
        )

    motivos_parcial: list[str] = list(falhas)
    if not arrecadacao["disponivel"]:
        motivos_parcial.append("arrecadação indisponível no recorte")
    for area in resposta["saude_e_educacao"].values():
        if not area["disponivel"]:
            motivos_parcial.append(f"{area['area'].lower()} indisponível no recorte")
        elif area.get("por_habitante") is None:
            motivos_parcial.append(
                f"{area['area'].lower()} por habitante recusado sem população confiável"
            )
    for minimo in resposta["minimos_educacao_saude"]:
        if not minimo["disponivel"]:
            motivos_parcial.append(
                f"mínimo de {minimo['minimo']} indisponível no recorte"
            )
    if incluir_pares and ente["esfera"] == "M" and not comparacao["comparavel"]:
        motivos_parcial.append(
            "comparação com cidades do mesmo porte recusada ou indisponível"
        )
    # Sem duplicar a mesma falha de anexo em vários motivos.
    motivos_parcial = list(dict.fromkeys(motivos_parcial))
    if motivos_parcial:
        resposta["parcial"] = True
        resposta["parcial_motivos"] = motivos_parcial
    if falhas:
        resposta["falhas_parciais"] = falhas

    frases, compartilhável, markdown = _textos_cartao(resposta)
    resposta["resumo_em_portugues_comum"] = frases
    resposta["cartao_compartilhavel"] = compartilhável
    resposta["cartao_markdown"] = markdown
    return resposta


# ------------------------------------------------- para onde foi meu IPTU
# Estimativa declarada, nunca rastreio: o IPTU entra no caixa geral do
# município e não tem carimbo por área. A calculadora reparte um valor
# (informado ou a média per capita declarada) na mesma proporção da
# despesa liquidada do período, em duas leituras que somam 100% cada
# uma e não se somam entre si: por área (função, Anexo 02) e por tipo
# (natureza, Anexo 01). Pessoal já está dentro de saúde/educação na
# leitura por área; somar as duas leituras contaria o mesmo real duas
# vezes, e a resposta diz isso em português comum.


def _fatia_iptu(
    chave: str,
    nome: str,
    o_que_e: str,
    valor_base: float | None,
    total_base: float | None,
    valor_iptu: float | None,
    motivo_ausencia: str,
) -> dict[str, Any]:
    fatia: dict[str, Any] = {
        "chave": chave,
        "categoria": nome,
        "o_que_e": o_que_e,
        "despesa_liquidada_da_categoria": valor_base,
    }
    if valor_base is None:
        fatia.update(
            disponivel=False,
            percentual_da_despesa_liquidada=None,
            valor_estimado_do_iptu=None,
            motivo_indisponivel=motivo_ausencia,
        )
        return fatia
    percentual = _percentual(valor_base, total_base)
    fatia["disponivel"] = percentual is not None
    fatia["percentual_da_despesa_liquidada"] = percentual
    if percentual is None:
        fatia["valor_estimado_do_iptu"] = None
        fatia["motivo_indisponivel"] = (
            "total da despesa liquidada ausente ou não positivo no "
            "anexo entregue: participação recusada, nunca zero"
        )
    elif valor_iptu is None:
        fatia["valor_estimado_do_iptu"] = None
        fatia["motivo_valor_estimado_indisponivel"] = (
            "sem valor de IPTU informado e sem média per capita "
            "calculável neste recorte: sai só o percentual"
        )
    else:
        fatia["valor_estimado_do_iptu"] = round(
            valor_iptu * valor_base / total_base, 2
        )
    return fatia


def _reparticao_iptu(
    titulo: str,
    fonte_anexo: str,
    denominador: str,
    total_base: float | None,
    fatias: list[dict[str, Any]],
) -> dict[str, Any]:
    disponiveis = [f for f in fatias if f["disponivel"]]
    return {
        "titulo": titulo,
        "fonte_anexo": fonte_anexo,
        "denominador": denominador,
        "despesa_liquidada_total_da_base": total_base,
        "categorias": fatias,
        "soma_dos_percentuais_disponiveis": (
            round(
                sum(f["percentual_da_despesa_liquidada"] for f in disponiveis),
                2,
            )
            if disponiveis
            else None
        ),
        "completa": len(disponiveis) == len(fatias),
        "leitura": (
            "Cada categoria recebe do valor do IPTU a mesma fatia que "
            "tem na despesa liquidada do período. É repartição "
            "proporcional estimada, com arredondamento de centavos; "
            "não é o caminho real de nenhum carnê."
        ),
    }


def para_onde_foi_meu_iptu(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    valor_iptu: float | None = None,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Calculadora estimada: para onde iria o IPTU, na proporção do gasto.

    Valor informado por quem consulta ou, sem ele, a média per capita
    declarada (IPTU líquido de 12 meses do Anexo 03 dividido pela
    população do próprio relatório — média por habitante, não por
    imóvel nem por contribuinte). A repartição é proporcional à
    despesa liquidada exceto intra-orçamentárias do exercício e
    bimestre confirmados no extrato, em duas leituras declaradas:
    por área (Anexo 02: saúde, educação, encargos especiais — que
    incluem o serviço da dívida — e outras áreas) e por tipo
    (Anexo 01: pessoal e encargos sociais, dívida como juros mais
    amortização, e outras despesas). As leituras se sobrepõem e
    nunca se somam. Estimativa declarada: IPTU não tem destinação
    carimbada por área. Ausência nunca vira zero.
    """
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    if bimestre and not 1 <= bimestre <= 6:
        return {
            "erro": "Bimestre fora do intervalo: use de 1 a 6 (ou 0 para o último entregue).",
            "fonte": montar_fonte(),
        }
    if ano and ano > hoje.year:
        return {
            "erro": f"Exercício {ano} ainda não começou; o ano corrente é {hoje.year}.",
            "fonte": montar_fonte(),
        }
    if valor_iptu is not None and (
        isinstance(valor_iptu, bool)
        or not isinstance(valor_iptu, (int, float))
        or not math.isfinite(valor_iptu)
        or valor_iptu <= 0
    ):
        return {
            "erro": (
                "Valor do IPTU inválido: informe um valor maior que "
                "zero, ou deixe sem valor para usar a média per "
                "capita declarada da cidade."
            ),
            "fonte": montar_fonte(),
        }
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    if ente["esfera"] not in ("M", "D"):
        return {
            "erro": (
                "IPTU é imposto de município (e do Distrito Federal, "
                f"que acumula a competência municipal); o ente é "
                f"{ente['esfera_nome']}, que não cobra IPTU. Informe "
                "a cidade pelo código IBGE."
            ),
            "ente": ente,
            "fonte": montar_fonte(consultas=list(cliente.trilha)),
        }
    prep = _preparar_rreo(cliente, ente, ano, bimestre, hoje)
    metodo = (
        "Estimativa proporcional declarada, não rastreio do imposto: "
        "o valor do IPTU (informado por quem consulta ou a média per "
        "capita do IPTU líquido de 12 meses do RREO Anexo 03 sobre a "
        "população do próprio relatório) é repartido na mesma "
        "proporção da despesa liquidada exceto intra-orçamentárias "
        "do exercício e bimestre confirmados no extrato de entregas, "
        "em duas leituras que somam 100% cada uma e não se somam "
        "entre si: por área (Anexo 02) e por tipo (Anexo 01)."
    )
    valor_informado = round(float(valor_iptu), 2) if valor_iptu is not None else None
    if not prep["situacao"]["entregue"]:
        resposta = _resposta_nao_entregue(ente, prep, "RREO", cliente, metodo)
        resposta["estimativa_declarada"] = True
        resposta["periodo"] = _periodo_comum(prep["ano"], prep["bimestre"])
        resposta["valor_iptu"] = {
            "valor": valor_informado,
            "origem": (
                "informado_por_quem_consulta"
                if valor_informado is not None
                else "indisponivel"
            ),
            "leitura": (
                "Período não entregue: nenhuma repartição é calculada "
                "e nenhum número fiscal é apresentado — ausência não "
                "é zero. O valor informado, se houve, fica registrado "
                "como informado, sem conferência."
            ),
        }
        resposta["ressalvas"] = [
            "Estimativa proporcional declarada; IPTU entra no caixa "
            "geral e não tem destinação carimbada por área.",
            "Sem entrega registrada no extrato, nenhum número fiscal "
            "é apresentado; ausência não é zero.",
        ]
        return resposta

    codigo = int(ente["codigo_ibge"])
    falhas: list[str] = []
    anexos_lidos: dict[str, list[dict[str, Any]]] = {}
    motivos_anexo: dict[str, str | None] = {}
    for chave, anexo, rotulo in (
        ("balanco", anexos.ANEXO_RREO_BALANCO, "Anexo 01 (despesa por tipo)"),
        ("funcoes", anexos.ANEXO_RREO_FUNCAO, "Anexo 02 (despesa por área)"),
        ("rcl", anexos.ANEXO_RREO_RCL, "Anexo 03 (IPTU de 12 meses)"),
    ):
        try:
            anexos_lidos[chave] = cliente.rreo(
                codigo, prep["ano"], prep["bimestre"],
                prep["tipo_demonstrativo"], anexo,
            )
            motivos_anexo[chave] = None
            if not anexos_lidos[chave]:
                motivos_anexo[chave] = (
                    f"o extrato registra a entrega, mas o {rotulo} "
                    "voltou vazio na API: número indisponível, nunca zero"
                )
                falhas.append(f"{rotulo} vazio na API para o período entregue.")
        except ErroFonte as exc:
            anexos_lidos[chave] = []
            motivos_anexo[chave] = f"{rotulo} indisponível na fonte ({exc})"
            falhas.append(f"{rotulo} indisponível: {exc}")
    balanco = anexos_lidos["balanco"]
    funcao_linhas = anexos_lidos["funcoes"]
    rcl_linhas = anexos_lidos["rcl"]

    periodo_nome = f"{prep['bimestre']}º bimestre de {prep['ano']}"
    resposta = _base_resposta(ente, prep, cliente, metodo, periodo_nome, falhas)
    alertas: list[str] = resposta["alertas"]
    resposta["bimestre"] = prep["bimestre"]
    resposta["periodo"] = _periodo_comum(prep["ano"], prep["bimestre"])
    resposta["tipo_demonstrativo"] = prep["tipo_demonstrativo"]
    resposta["titulo"] = f"Para onde foi meu IPTU em {ente['nome']}"
    resposta["estimativa_declarada"] = True

    populacao, populacao_origem = _populacao_das_linhas(
        balanco + funcao_linhas + rcl_linhas, ente, prep["ano"], alertas
    )
    resposta["populacao"] = populacao
    resposta["populacao_origem"] = populacao_origem

    # Valor do IPTU: informado ou média per capita declarada.
    iptu_12_meses = _valor(
        rcl_linhas, anexos.CONTA_IPTU_12_MESES, anexos.COL_RCL_12_MESES
    )
    media_per_capita = _per_capita(iptu_12_meses, populacao)
    contexto: dict[str, Any] = {
        "iptu_liquido_12_meses": iptu_12_meses,
        "media_por_habitante": media_per_capita,
        "populacao": populacao,
        "populacao_origem": populacao_origem,
        "fonte_anexo": "RREO Anexo 03 (últimos 12 meses até o bimestre)",
        "leitura": (
            "Média por habitante: o IPTU líquido que a cidade "
            "arrecadou em 12 meses dividido pela população declarada "
            "no relatório. Não é média por imóvel nem por "
            "contribuinte — quem não tem imóvel também entra no "
            "denominador."
        ),
    }
    if iptu_12_meses is None:
        contexto["motivo_indisponivel"] = motivos_anexo["rcl"] or (
            "conta do IPTU ausente no Anexo 03 entregue: ausência "
            "nunca vira zero"
        )
    elif media_per_capita is None:
        contexto["motivo_media_indisponivel"] = (
            "sem população confiável do exercício na fonte: média "
            "por habitante recusada, nunca estimada"
        )
    resposta["contexto_iptu_da_cidade"] = contexto

    if valor_informado is not None:
        valor_usado: float | None = valor_informado
        resposta["valor_iptu"] = {
            "valor": valor_usado,
            "origem": "informado_por_quem_consulta",
            "leitura": (
                "Valor informado por quem consulta (por exemplo, o "
                "carnê do ano), sem conferência com a fonte. A "
                "repartição usa as proporções do gasto do período "
                "declarado abaixo."
            ),
        }
    elif media_per_capita is not None:
        valor_usado = media_per_capita
        resposta["valor_iptu"] = {
            "valor": valor_usado,
            "origem": "media_per_capita_declarada",
            "leitura": (
                "Sem valor informado, a calculadora usa a média por "
                "habitante declarada no contexto acima. Informe o "
                "valor do seu carnê para repartir o seu IPTU."
            ),
        }
    else:
        valor_usado = None
        resposta["valor_iptu"] = {
            "valor": None,
            "origem": "indisponivel",
            "motivo_indisponivel": contexto.get("motivo_indisponivel")
            or contexto.get("motivo_media_indisponivel"),
            "leitura": (
                "Sem valor informado e sem média calculável, saem só "
                "os percentuais de cada categoria; nenhum valor em "
                "reais é estimado e ausência não vira zero."
            ),
        }

    # Leitura por área (função, Anexo 02).
    funcoes, total_funcao, _sem = _funcoes_do_anexo02(funcao_linhas)

    def liquidada_funcao(nome_funcao: str) -> float | None:
        funcao = funcoes.get(nome_funcao)
        return funcao.get("liquidada") if funcao else None

    saude = liquidada_funcao("Saúde")
    educacao = liquidada_funcao("Educação")
    encargos = liquidada_funcao("Encargos Especiais")
    if (
        total_funcao is not None
        and saude is not None
        and educacao is not None
        and encargos is not None
    ):
        outras_areas: float | None = round(
            total_funcao - saude - educacao - encargos, 2
        )
        motivo_outras_areas = ""
    else:
        outras_areas = None
        motivo_outras_areas = (
            "resíduo não calculável sem o total e as três áreas do "
            "Anexo 02 entregue: ausência nunca vira zero"
        )
    motivo_area = motivos_anexo["funcoes"] or (
        "função sem valor liquidado no Anexo 02 entregue: ausência "
        "nunca vira zero"
    )
    reparticao_area = _reparticao_iptu(
        "Repartição estimada por área (função de governo)",
        "RREO Anexo 02 (despesa por função)",
        (
            "despesa liquidada total exceto intra-orçamentárias do "
            f"Anexo 02, acumulado até o {prep['bimestre']}º bimestre "
            f"de {prep['ano']}"
        ),
        total_funcao,
        [
            _fatia_iptu(
                "saude", "Saúde",
                "postos, hospitais, medicamentos e o pessoal da saúde",
                saude, total_funcao, valor_usado, motivo_area,
            ),
            _fatia_iptu(
                "educacao", "Educação",
                "escolas, creches, merenda, transporte escolar e o "
                "pessoal da educação",
                educacao, total_funcao, valor_usado, motivo_area,
            ),
            _fatia_iptu(
                "encargos_especiais", "Encargos especiais (inclui a dívida)",
                "juros, amortização da dívida e demais encargos que "
                "não são serviço direto à população; é a função 28, "
                "não só dívida",
                encargos, total_funcao, valor_usado, motivo_area,
            ),
            _fatia_iptu(
                "outras_areas", "Outras áreas",
                "tudo o mais: urbanismo, transporte, assistência "
                "social, administração, legislativo e as demais "
                "funções (resíduo do total)",
                outras_areas, total_funcao, valor_usado,
                motivos_anexo["funcoes"] or motivo_outras_areas,
            ),
        ],
    )

    # Leitura por tipo (natureza, Anexo 01).
    total_natureza = _valor(
        balanco, anexos.CONTA_DESPESA_EXCETO_INTRA,
        anexos.COL_LIQUIDADA_ATE_BIMESTRE,
    )
    pessoal = _valor(
        balanco, anexos.CONTA_PESSOAL_NATUREZA,
        anexos.COL_LIQUIDADA_ATE_BIMESTRE,
    )
    juros = _valor(
        balanco, anexos.CONTA_JUROS_DIVIDA, anexos.COL_LIQUIDADA_ATE_BIMESTRE
    )
    amortizacao = _valor(
        balanco, anexos.CONTA_AMORTIZACAO_DIVIDA,
        anexos.COL_LIQUIDADA_ATE_BIMESTRE,
    )
    divida = (
        round(juros + amortizacao, 2)
        if juros is not None and amortizacao is not None
        else None
    )
    if total_natureza is not None and pessoal is not None and divida is not None:
        outras_naturezas: float | None = round(
            total_natureza - pessoal - divida, 2
        )
        motivo_outras_naturezas = ""
    else:
        outras_naturezas = None
        motivo_outras_naturezas = (
            "resíduo não calculável sem o total, pessoal e dívida do "
            "Anexo 01 entregue: ausência nunca vira zero"
        )
    motivo_natureza = motivos_anexo["balanco"] or (
        "conta de natureza ausente no Anexo 01 entregue: ausência "
        "nunca vira zero"
    )
    motivo_divida = motivos_anexo["balanco"] or (
        "juros ou amortização ausente no Anexo 01 entregue: a "
        "dívida não é somada pela metade e ausência nunca vira zero"
    )
    reparticao_tipo = _reparticao_iptu(
        "Repartição estimada por tipo de despesa (natureza)",
        "RREO Anexo 01 (balanço orçamentário, despesa por natureza)",
        (
            "despesa liquidada total exceto intra-orçamentárias do "
            f"Anexo 01, acumulado até o {prep['bimestre']}º bimestre "
            f"de {prep['ano']}"
        ),
        total_natureza,
        [
            _fatia_iptu(
                "pessoal", "Pessoal e encargos sociais",
                "salários e encargos de servidores de todas as áreas, "
                "incluindo saúde e educação",
                pessoal, total_natureza, valor_usado, motivo_natureza,
            ),
            _fatia_iptu(
                "divida", "Dívida (juros + amortização)",
                "juros e encargos da dívida mais a amortização do "
                "principal, no período",
                divida, total_natureza, valor_usado, motivo_divida,
            ),
            _fatia_iptu(
                "outras_despesas", "Outras despesas",
                "custeio, obras e investimentos e demais naturezas "
                "(resíduo do total)",
                outras_naturezas, total_natureza, valor_usado,
                motivos_anexo["balanco"] or motivo_outras_naturezas,
            ),
        ],
    )
    # Detalhe da dívida ao lado, sem virar fatia própria.
    reparticao_tipo["detalhe_divida"] = {
        "juros_e_encargos": juros,
        "amortizacao": amortizacao,
        "fonte_anexo": "RREO Anexo 01 (despesa por natureza)",
    }

    resposta["reparticao_estimada"] = {
        "por_area": reparticao_area,
        "por_tipo": reparticao_tipo,
        "nao_somar_as_duas_leituras": (
            "As duas leituras repartem o mesmo valor de dois jeitos "
            "diferentes e se sobrepõem: o pessoal da saúde está em "
            "Saúde na leitura por área e em Pessoal na leitura por "
            "tipo, e a dívida aparece como encargos especiais numa "
            "e como juros mais amortização na outra. Somar as duas "
            "contaria o mesmo real duas vezes."
        ),
    }

    conferencia = _conferencia(
        "despesa liquidada total exceto intra-orçamentárias",
        total_funcao, "anexo_02_por_area",
        total_natureza, "anexo_01_por_tipo",
    )
    if conferencia:
        resposta["conferencias"] = [conferencia]
        _alertas_conferencias([conferencia], alertas)

    resposta["metodo"] = {
        "formula": (
            "valor estimado da categoria = valor do IPTU × despesa "
            "liquidada da categoria ÷ despesa liquidada total da "
            "mesma leitura, no mesmo exercício e bimestre"
        ),
        "etapa": (
            "despesa liquidada: gasto reconhecido depois da entrega "
            "do bem ou serviço; não é só promessa (empenhado) nem "
            "significa já pago"
        ),
        "exercicio": prep["ano"],
        "bimestre": prep["bimestre"],
        "periodo": resposta["periodo"],
        "fontes": [
            "RREO Anexo 02 (área), Anexo 01 (tipo) e Anexo 03 "
            "(IPTU de 12 meses), período confirmado no extrato de "
            "entregas do SICONFI"
        ],
    }
    resposta["ressalvas"] = [
        "Estimativa proporcional declarada, não rastreio: o IPTU "
        "entra no caixa geral do município, junto com FPM, ICMS e "
        "demais receitas, e não tem destinação carimbada por área. "
        "A repartição mostra como o gasto total se divide, aplicada "
        "ao valor do IPTU.",
        "As duas leituras (por área e por tipo) se sobrepõem e "
        "nunca se somam: pessoal já está dentro de saúde e educação.",
        "Média por habitante não é média por imóvel nem por "
        "contribuinte; valor informado não é conferido com a fonte.",
        "Valores acumulados até o bimestre, não tempo real; "
        "exercício em andamento não é o fechamento do ano e a "
        "proporção pode mudar até dezembro.",
        "Dado autodeclarado pelo ente ao SICONFI; não é auditoria e "
        "divergência não é prova de irregularidade.",
    ]
    if prep["ano"] == hoje.year and prep["bimestre"] < 6:
        alertas.append(
            "Exercício em andamento: a repartição usa o acumulado "
            "até o bimestre e pode mudar até o fechamento do ano."
        )

    motivos_parcial: list[str] = list(falhas)
    if valor_usado is None:
        motivos_parcial.append(
            "valor do IPTU indisponível: só percentuais, sem reais estimados"
        )
    for leitura in (reparticao_area, reparticao_tipo):
        for fatia in leitura["categorias"]:
            if not fatia["disponivel"]:
                motivos_parcial.append(
                    f"{fatia['categoria'].lower()} indisponível no recorte"
                )
    if iptu_12_meses is None and valor_informado is not None:
        motivos_parcial.append(
            "contexto do IPTU da cidade indisponível no recorte"
        )
    motivos_parcial = list(dict.fromkeys(motivos_parcial))
    if motivos_parcial:
        resposta["parcial"] = True
        resposta["parcial_motivos"] = motivos_parcial
    if falhas:
        resposta["falhas_parciais"] = falhas

    frases, compartilhável = _textos_iptu(resposta)
    resposta["resumo_em_portugues_comum"] = frases
    resposta["texto_compartilhavel"] = compartilhável
    return resposta


def _textos_iptu(resposta: dict[str, Any]) -> tuple[list[str], str]:
    """Resumo em frases e texto curto compartilhável da calculadora."""
    ente = resposta["ente"]
    onde = f"{ente['nome']}/{ente['uf']}" if ente.get("uf") else str(ente["nome"])
    periodo = resposta["periodo"]
    valor = resposta["valor_iptu"]["valor"]
    frases: list[str] = []
    linhas: list[str] = [
        f"Para onde foi meu IPTU em {onde} (estimativa)",
        f"Período do gasto usado: {periodo}.",
    ]
    if valor is None:
        frase = (
            "Sem valor de IPTU informado e sem média calculável, a "
            "repartição sai só em percentuais; ausência não é zero."
        )
        frases.append(frase)
        linhas.append(frase)
    else:
        origem = (
            "valor informado por quem consulta"
            if resposta["valor_iptu"]["origem"]
            == "informado_por_quem_consulta"
            else "média por habitante declarada da cidade"
        )
        frase = (
            f"Repartindo {_reais(valor)} de IPTU ({origem}) na mesma "
            "proporção do gasto liquidado da cidade no período — "
            "estimativa declarada, não rastreio do carnê."
        )
        frases.append(frase)
        linhas.append(frase)
    for chave_leitura, rotulo in (
        ("por_area", "Por área"),
        ("por_tipo", "Por tipo de despesa"),
    ):
        leitura = resposta["reparticao_estimada"][chave_leitura]
        partes = []
        for fatia in leitura["categorias"]:
            if fatia["disponivel"] and fatia["valor_estimado_do_iptu"] is not None:
                partes.append(
                    f"{fatia['categoria']}: "
                    f"{_reais(fatia['valor_estimado_do_iptu'])} "
                    f"({_percentual_texto(fatia['percentual_da_despesa_liquidada'])})"
                )
            elif fatia["disponivel"]:
                partes.append(
                    f"{fatia['categoria']}: "
                    f"{_percentual_texto(fatia['percentual_da_despesa_liquidada'])} "
                    "do gasto"
                )
            else:
                partes.append(
                    f"{fatia['categoria']}: indisponível neste "
                    "recorte (ausência não é zero)"
                )
        frase = f"{rotulo}: " + "; ".join(partes) + "."
        frases.append(frase)
        linhas.append(frase)
    frase = (
        "Não some as duas leituras: o pessoal da saúde e da "
        "educação já está dentro dessas áreas numa leitura e em "
        "Pessoal na outra."
    )
    frases.append(frase)
    linhas.append(frase)
    contexto = resposta["contexto_iptu_da_cidade"]
    if contexto["media_por_habitante"] is not None:
        frase = (
            f"Contexto: a cidade arrecadou "
            f"{_reais(contexto['iptu_liquido_12_meses'])} de IPTU "
            f"líquido em 12 meses, média de "
            f"{_reais(contexto['media_por_habitante'])} por "
            f"habitante (população de "
            f"{_inteiro_texto(contexto['populacao'])} declarada no "
            "relatório; média por habitante, não por imóvel)."
        )
        frases.append(frase)
        linhas.append(frase)
    ressalva = (
        "Fonte: SICONFI (Secretaria do Tesouro Nacional), dados "
        "declarados pelo próprio ente; estimativa proporcional, "
        "não é auditoria nem tempo real."
    )
    linhas.append(ressalva)
    linhas.append(f"Calculadora do projeto aberto: {LINK_PROJETO}")
    return frases, "\n".join(linhas)



# --------------------------------------- pauta de audiência pública
#
# Instrumento de controle social (issue #13): até cinco perguntas para
# ler em audiência pública, sessão da Câmara ou reunião de conselho,
# cada uma com evidência numérica, comparação justa quando comparável,
# fonte, exercício/período, limite do dado autodeclarado e documento a
# pedir. Composição dos sinais já calculáveis (entregas, mínimos do
# Anexo 14, limites da LRF, dependência de transferências, saúde e
# educação por habitante contra a mediana de pares, projeção de
# fechamento e credibilidade da LOA), sem conta fiscal nova e sem
# acusação: sinal é ponto a esclarecer, ausência nunca vira zero e
# diferença percentual só sai com recorte comparável declarado.


def _comparacao_pauta(
    pares: dict[str, Any] | None,
    indicador: str,
    ano: int,
    bimestre: int,
    motivo_sem_mediana: str,
) -> dict[str, Any]:
    """Mediana de pares do mesmo porte, ou recusa sem campo de diferença."""
    if not pares or "erro" in pares:
        return {
            "comparavel": False,
            "motivos_recusa": [
                (pares or {}).get("erro")
                or "comparação com cidades do mesmo porte não coletada "
                "nesta pauta"
            ],
            "leitura": (
                "Sem comparabilidade declarada, nenhuma diferença "
                "percentual é apresentada."
            ),
        }
    linha = next(
        (
            item
            for item in pares.get("posicao_por_indicador") or []
            if item.get("indicador") == indicador
        ),
        None,
    )
    if linha is None or linha.get("posicao_recusada"):
        return {
            "comparavel": False,
            "motivos_recusa": (linha or {}).get("motivos_recusa")
            or [motivo_sem_mediana],
            "leitura": (
                "Sem comparabilidade declarada, nenhuma diferença "
                "percentual é apresentada."
            ),
        }
    selecao = pares.get("selecao") or {}
    denominador = pares.get("denominador") or {}
    comparacao: dict[str, Any] = {
        "comparavel": True,
        "criterio_pareamento": selecao.get("criterio"),
        "abrangencia": selecao.get("abrangencia"),
        "abrangencia_descricao": selecao.get("abrangencia_descricao"),
        "faixa_populacao": selecao.get("faixa_populacao"),
        "exercicio": ano,
        "bimestre": bimestre,
        "periodo": _periodo_comum(ano, bimestre),
        "denominador": {
            "candidatos_na_faixa": denominador.get("candidatos_na_faixa"),
            "pares_tentados": denominador.get("pares_tentados"),
            "pares_incluidos": denominador.get("pares_incluidos"),
            "pares_incluidos_no_indicador": linha.get(
                "pares_incluidos_no_indicador"
            ),
            "pares_excluidos_no_indicador": linha.get(
                "pares_excluidos_no_indicador"
            ),
        },
        "valor_cidade": linha.get("valor_cidade"),
        "mediana_pares": linha.get("mediana_pares"),
        "unidade": linha.get("unidade"),
        "leitura": (
            "Mediana de municípios de população próxima que entregaram "
            "o mesmo exercício e bimestre; população é o único critério "
            "de pareamento. Mediana não é ranking de gestão."
        ),
    }
    # Percentual só quando a coleta o calculou sobre recorte comparável;
    # indicador em percentual usa pontos percentuais, nunca os dois.
    if linha.get("diferenca_percentual_vs_mediana") is not None:
        comparacao["diferenca_percentual_vs_mediana"] = linha[
            "diferenca_percentual_vs_mediana"
        ]
    if linha.get("diferenca_pontos_percentuais_vs_mediana") is not None:
        comparacao["diferenca_pontos_percentuais_vs_mediana"] = linha[
            "diferenca_pontos_percentuais_vs_mediana"
        ]
    return comparacao


def _textos_pauta(resposta: dict[str, Any]) -> tuple[str, str, str]:
    """Pauta completa em Markdown, cartão compartilhável e CSV de evidências."""
    ente = resposta["ente"]
    onde = f"{ente['nome']}/{ente['uf']}" if ente.get("uf") else str(ente["nome"])
    periodo = resposta["periodo"]
    titulo = f"Pauta de audiência pública — {onde}"
    perguntas = resposta["perguntas"]
    linhas = [
        f"## {titulo}",
        "",
        f"**Período dos dados:** {periodo}.",
        "",
        "Perguntas para esclarecer, sem acusação: cada sinal abaixo é um "
        "ponto a perguntar à gestão, com a evidência, a fonte e o "
        "documento que ajuda a responder. Dado declarado pelo próprio "
        "ente ao SICONFI; não é auditoria.",
        "",
    ]
    if not perguntas:
        linhas += [
            "Nenhum sinal relevante foi selecionado neste recorte pelos "
            "critérios declarados da pauta. Isso não prova que está tudo "
            "certo: significa só que mínimos, limites, dependência, "
            "entregas, comparação com pares, projeção e credibilidade "
            "não cruzaram os limiares de pergunta neste período.",
            "",
        ]
    for pergunta in perguntas:
        linhas += [
            f"### {pergunta['ordem']}. {pergunta['pergunta_para_ler']}",
            "",
            f"- **Por que perguntar:** {pergunta['por_que_perguntar']}",
            f"- **Evidência:** {pergunta['evidencia']['resumo']}",
        ]
        comparacao = pergunta["comparacao_justa"]
        if comparacao.get("comparavel"):
            denominador = comparacao["denominador"]
            linhas.append(
                "- **Comparação justa:** mediana de "
                f"{denominador.get('pares_incluidos_no_indicador')} pares "
                "do mesmo porte incluídos no indicador "
                f"({comparacao.get('abrangencia_descricao')}; faixa "
                f"{comparacao.get('faixa_populacao')}), mesmo exercício "
                f"e bimestre: mediana {comparacao.get('mediana_pares')} "
                f"{comparacao.get('unidade') or ''}. Mediana não é "
                "ranking de gestão."
            )
        else:
            linhas.append(
                "- **Comparação justa:** sem mediana comparável neste "
                "recorte ("
                + "; ".join(comparacao.get("motivos_recusa") or [])
                + "); nenhuma diferença percentual é apresentada."
            )
        linhas += [
            f"- **Fonte e período:** {pergunta['fonte']} — "
            f"{pergunta['periodo']}.",
            f"- **Limite do dado:** {pergunta['limite_do_dado']}",
            f"- **Documento a pedir:** {pergunta['documento_a_pedir']}",
            "",
        ]
    if resposta.get("sinais_indisponiveis"):
        linhas += ["**Sinais indisponíveis neste recorte** (ausência nunca vira zero):", ""]
        linhas += [f"- {sinal}" for sinal in resposta["sinais_indisponiveis"]]
        linhas.append("")
    linhas += [
        "> Fonte: SICONFI (Secretaria do Tesouro Nacional), dados "
        "declarados pelo próprio ente; não é auditoria nem tempo real. "
        "Ausência de entrega ou de dado nunca é zero.",
        "",
        f"Projeto: <{LINK_PROJETO}>",
    ]
    markdown = "\n".join(linhas) + "\n"

    cartao_linhas = [titulo, f"Período: {periodo}."]
    if perguntas:
        cartao_linhas += [
            f"{p['ordem']}. {p['pergunta_para_ler']}" for p in perguntas
        ]
    else:
        cartao_linhas.append(
            "Nenhum sinal relevante selecionado neste recorte pelos "
            "critérios da pauta; isso não prova que está tudo certo."
        )
    cartao_linhas += [
        "Fonte: SICONFI (Tesouro Nacional), dado declarado pelo ente; "
        "não é auditoria. Perguntas para esclarecer, sem acusação.",
        f"Pauta gerada com o projeto aberto: {LINK_PROJETO}",
    ]
    cartao = "\n".join(cartao_linhas)

    saida = io.StringIO()
    escritor = csv.writer(saida, lineterminator="\n")
    escritor.writerow(
        [
            "ordem", "tema", "pergunta_para_ler", "indicador", "valor",
            "unidade", "mediana_pares", "diferenca_percentual_vs_mediana",
            "diferenca_pontos_percentuais_vs_mediana", "fonte",
            "exercicio", "periodo", "documento_a_pedir",
        ]
    )
    for pergunta in perguntas:
        evidencia = pergunta["evidencia"]
        comparacao = pergunta["comparacao_justa"]
        escritor.writerow(
            [
                pergunta["ordem"],
                pergunta["tema"],
                pergunta["pergunta_para_ler"],
                evidencia.get("indicador") or "",
                "" if evidencia.get("valor") is None else evidencia["valor"],
                evidencia.get("unidade") or "",
                comparacao.get("mediana_pares", "")
                if comparacao.get("comparavel")
                else "",
                comparacao.get("diferenca_percentual_vs_mediana", "")
                if comparacao.get("comparavel")
                else "",
                comparacao.get(
                    "diferenca_pontos_percentuais_vs_mediana", ""
                )
                if comparacao.get("comparavel")
                else "",
                pergunta["fonte"],
                pergunta["exercicio"],
                pergunta["periodo"],
                pergunta["documento_a_pedir"],
            ]
        )
    return markdown, cartao, saida.getvalue()


def pauta_audiencia_publica(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    incluir_pares: bool = True,
    abrangencia: str = "uf",
    limite_pares: int = 10,
    incluir_projecao_e_credibilidade: bool = True,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Até cinco perguntas com evidência para audiência pública.

    Sinais selecionados por limiares declarados na resposta; pergunta
    nenhuma afirma irregularidade. Período não entregue vira pergunta
    de transparência/prazo, sem número fiscal. Sem sinal relevante, a
    pauta vem vazia e declarada — nunca preenchida com chute.
    """
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cartao = cartao_do_cidadao(
        codigo_ibge=codigo_ibge, nome=nome, uf=uf, ano=ano,
        bimestre=bimestre, incluir_pares=False, cliente=cliente, hoje=hoje,
    )
    if "erro" in cartao:
        return cartao
    ente = cartao["ente"]
    ano_resolvido = int(cartao["exercicio"])
    bimestre_resolvido = int(cartao["bimestre"])
    periodo = _periodo_comum(ano_resolvido, bimestre_resolvido)
    orgao = "a prefeitura" if ente["esfera"] == "M" else "o governo"
    falhas: list[str] = list(cartao.get("falhas_parciais") or [])
    sinais_indisponiveis: list[str] = []
    notas: list[str] = []
    consultas_fonte: list[Any] = list(
        (cartao.get("fonte") or {}).get("consultas") or []
    )

    def coletar(rotulo: str, funcao: Any) -> dict[str, Any] | None:
        try:
            resultado = funcao()
        except ErroFonte as exc:
            falhas.append(f"{rotulo} indisponível: {exc}")
            sinais_indisponiveis.append(
                f"{rotulo}: falha na fonte ({exc}); nenhum número "
                "estimado no lugar"
            )
            return None
        consultas_fonte.extend(
            (resultado.get("fonte") or {}).get("consultas") or []
        )
        if "erro" in resultado:
            sinais_indisponiveis.append(f"{rotulo}: {resultado['erro']}")
            return None
        return resultado

    entregas = coletar(
        "Entregas e prazos",
        lambda: entregas_e_prazos(
            codigo_ibge=ente["codigo_ibge"], ano=ano_resolvido,
            cliente=cliente, hoje=hoje,
        ),
    )
    entregue = bool(cartao.get("entregue"))
    dependencia = limites = pares = projecao = credibilidade = None
    if entregue:
        dependencia = coletar(
            "Dependência de transferências",
            lambda: dependencia_transferencias(
                codigo_ibge=ente["codigo_ibge"], ano=ano_resolvido,
                bimestre=bimestre_resolvido, cliente=cliente, hoje=hoje,
            ),
        )
        limites = coletar(
            "Limites da LRF",
            lambda: limites_lrf(
                codigo_ibge=ente["codigo_ibge"], ano=ano_resolvido,
                cliente=cliente, hoje=hoje,
            ),
        )
        if incluir_pares and ente["esfera"] == "M":
            pares = coletar(
                "Cidades do mesmo porte",
                lambda: cidades_do_mesmo_porte(
                    codigo_ibge=ente["codigo_ibge"], ano=ano_resolvido,
                    bimestre=bimestre_resolvido, abrangencia=abrangencia,
                    limite_pares=limite_pares, cliente=cliente, hoje=hoje,
                ),
            )
        elif incluir_pares:
            notas.append(
                "Cidades do mesmo porte: comparação de pares é de "
                f"município; o ente é {ente['esfera_nome']}, então a "
                "pauta sai sem mediana de pares"
            )
        else:
            notas.append(
                "Cidades do mesmo porte: comparação não pedida "
                "(incluir_pares=false); nenhuma mediana é apresentada"
            )
        if incluir_projecao_e_credibilidade:
            if bimestre_resolvido < 6:
                projecao = coletar(
                    "Projeção de fechamento",
                    lambda: projecao_fechamento_exercicio(
                        codigo_ibge=ente["codigo_ibge"], ano=ano_resolvido,
                        bimestre=bimestre_resolvido, cliente=cliente,
                        hoje=hoje,
                    ),
                )
            else:
                notas.append(
                    "Projeção de fechamento: o exercício já fechou no "
                    "6º bimestre entregue; projeção não se aplica"
                )
            ano_credibilidade = (
                ano_resolvido if bimestre_resolvido == 6
                else ano_resolvido - 1
            )
            credibilidade = coletar(
                "Credibilidade do orçamento",
                lambda: credibilidade_do_orcamento(
                    codigo_ibge=ente["codigo_ibge"], anos=3,
                    ano_final=ano_credibilidade, limite_pares=0,
                    cliente=cliente, hoje=hoje,
                ),
            )
        else:
            notas.append(
                "Projeção de fechamento e credibilidade do orçamento: "
                "não pedidos (incluir_projecao_e_credibilidade=false)"
            )

    candidatas: list[dict[str, Any]] = []

    def pergunta(
        pontos: int,
        tema: str,
        texto: str,
        por_que: str,
        evidencia: dict[str, Any],
        comparacao: dict[str, Any],
        fonte: str,
        periodo_pergunta: str,
        limite: str,
        documento: str,
    ) -> None:
        candidatas.append(
            {
                "_pontos": pontos,
                "tema": tema,
                "prioridade_sugerida": (
                    "alta" if pontos >= 80 else "media" if pontos >= 50
                    else "acompanhamento"
                ),
                "pergunta_para_ler": texto,
                "por_que_perguntar": por_que,
                "evidencia": evidencia,
                "comparacao_justa": comparacao,
                "fonte": fonte,
                "exercicio": ano_resolvido,
                "periodo": periodo_pergunta,
                "limite_do_dado": limite,
                "documento_a_pedir": documento,
                "ponto_a_esclarecer": True,
            }
        )

    sem_mediana = {
        "comparavel": False,
        "motivos_recusa": [
            "mediana de pares não calculada para este sinal nesta "
            "pauta; a referência da pergunta é a declarada na evidência"
        ],
        "leitura": (
            "Sem comparabilidade declarada, nenhuma diferença "
            "percentual é apresentada."
        ),
    }
    limite_autodeclarado = (
        "Dado declarado pelo próprio ente ao SICONFI, não auditoria; "
        "retificação posterior pode mudar o número."
    )

    # ---- entregas: ausência, atraso e retificação do período mais recente
    if entregas:
        for relatorio in entregas.get("relatorios") or []:
            periodos = relatorio.get("periodos") or []
            faltantes = [
                p for p in periodos if p.get("situacao") == "nao_entregue"
            ]
            if faltantes:
                nomes = ", ".join(
                    f"período {p['periodo']}" for p in faltantes
                )
                pergunta(
                    100,
                    "entregas_e_transparencia",
                    f"Quando {orgao} vai entregar e publicar o "
                    f"{relatorio['relatorio']} de {nomes} de "
                    f"{ano_resolvido}, e qual é o cronograma até lá?",
                    "Sem a entrega, a população não tem o número oficial "
                    "do período para acompanhar; ausência não é zero.",
                    {
                        "indicador": f"{relatorio['relatorio']}_nao_entregue",
                        "valor": None,
                        "unidade": "períodos sem entrega registrada",
                        "periodos_sem_entrega": [
                            p["periodo"] for p in faltantes
                        ],
                        "prazos_referencia": [
                            p.get("prazo_referencia") for p in faltantes
                        ],
                        "resumo": (
                            f"{relatorio['relatorio']} ({nomes} de "
                            f"{ano_resolvido}) não consta no extrato de "
                            "entregas após o prazo de referência "
                            "declarado; nenhum número fiscal é "
                            "apresentado no lugar."
                        ),
                    },
                    dict(sem_mediana),
                    "SICONFI, extrato de entregas do Executivo",
                    f"exercício de {ano_resolvido}",
                    "O prazo é referência declarada (RREO/RGF até 30 "
                    "dias após o período; DCA até 30 de abril do ano "
                    "seguinte); exceções por poder/porte podem existir "
                    "e são justamente o esclarecimento a pedir. "
                    + limite_autodeclarado,
                    "Extrato de entregas atualizado, cronograma de "
                    "entrega/publicação e justificativa do atraso, se "
                    "houver.",
                )
                continue
            recentes = [
                p for p in periodos if p.get("entregue")
            ]
            if recentes:
                recente = max(recentes, key=lambda p: p["periodo"])
                atraso = recente.get("atraso_dias")
                if recente.get("situacao") == "retificado":
                    pergunta(
                        60,
                        "entregas_e_transparencia",
                        f"O que mudou na retificação do "
                        f"{relatorio['relatorio']} do período "
                        f"{recente['periodo']} de {ano_resolvido}, e "
                        "quais números a população deve usar agora?",
                        "Retificação muda o número vigente; quem "
                        "acompanhou a versão anterior precisa saber o "
                        "que foi corrigido.",
                        {
                            "indicador": f"{relatorio['relatorio']}_retificado",
                            "valor": None,
                            "unidade": "retificação registrada",
                            "data_retificacao": recente.get("data_entrega"),
                            "resumo": (
                                f"{relatorio['relatorio']} do período "
                                f"{recente['periodo']} de "
                                f"{ano_resolvido} consta retificado em "
                                f"{recente.get('data_entrega')}; a data "
                                "da entrega original não fica no extrato."
                            ),
                        },
                        dict(sem_mediana),
                        "SICONFI, extrato de entregas do Executivo",
                        f"período {recente['periodo']} de {ano_resolvido}",
                        limite_autodeclarado,
                        "Nota explicativa da retificação com os itens "
                        "alterados e os valores antes/depois.",
                    )
                elif isinstance(atraso, (int, float)) and atraso > 0:
                    pergunta(
                        55,
                        "entregas_e_transparencia",
                        f"O {relatorio['relatorio']} do período "
                        f"{recente['periodo']} de {ano_resolvido} foi "
                        f"entregue {int(atraso)} dias após o prazo de "
                        "referência: o que causou o atraso e como ele "
                        "não se repete no próximo período?",
                        "Entrega atrasada atrasa o acompanhamento "
                        "público do orçamento.",
                        {
                            "indicador": f"{relatorio['relatorio']}_atraso_dias",
                            "valor": atraso,
                            "unidade": "dias após o prazo de referência",
                            "data_entrega": recente.get("data_entrega"),
                            "prazo_referencia": recente.get(
                                "prazo_referencia"
                            ),
                            "resumo": (
                                f"{relatorio['relatorio']} do período "
                                f"{recente['periodo']} de "
                                f"{ano_resolvido} entregue em "
                                f"{recente.get('data_entrega')}, "
                                f"{int(atraso)} dias após o prazo de "
                                "referência declarado."
                            ),
                        },
                        dict(sem_mediana),
                        "SICONFI, extrato de entregas do Executivo",
                        f"período {recente['periodo']} de {ano_resolvido}",
                        "Prazo de referência declarado, sem exceções "
                        "por poder/porte provadas. "
                        + limite_autodeclarado,
                        "Cronograma de fechamento e entrega dos "
                        "próximos relatórios, com responsável e data.",
                    )

    if not entregue:
        # Sem RREO entregue, nenhum número fiscal entra: só transparência.
        if not candidatas:
            situacao = cartao.get("situacao")
            texto_situacao = {
                "ainda_nao_venceu": "o período ainda não terminou",
                "dentro_do_prazo": "o período terminou, mas ainda está "
                "dentro do prazo de entrega",
            }.get(situacao, str(situacao))
            pergunta(
                90,
                "entregas_e_transparencia",
                f"Qual é a data prevista para {orgao} entregar e "
                f"publicar os números do {periodo}?",
                "A pauta deste período depende da entrega; sem ela, "
                "nenhum número fiscal é apresentado.",
                {
                    "indicador": "rreo_situacao",
                    "valor": None,
                    "unidade": "situação no extrato de entregas",
                    "situacao": situacao,
                    "periodos_entregues": cartao.get("periodos_entregues"),
                    "resumo": (
                        f"RREO do {periodo} sem entrega registrada: "
                        f"{texto_situacao}. Ausência não é zero."
                    ),
                },
                dict(sem_mediana),
                "SICONFI, extrato de entregas do Executivo",
                periodo,
                limite_autodeclarado,
                "Cronograma de entrega e publicação do relatório.",
            )
    else:
        # ---- mínimos de educação/FUNDEB/saúde (só Anexo 14)
        for minimo in cartao.get("minimos_educacao_saude") or []:
            aplicado = minimo.get("percentual_aplicado_ate_bimestre")
            minimo_pct = minimo.get("percentual_minimo_exercicio")
            if not minimo.get("disponivel") or aplicado is None:
                sinais_indisponiveis.append(
                    f"Mínimo de {minimo['minimo']}: "
                    + str(
                        minimo.get("motivo_indisponivel")
                        or "percentual ausente no Anexo 14"
                    )
                )
                pergunta(
                    85,
                    "minimos_educacao_saude",
                    f"Onde a população confere o percentual aplicado "
                    f"no mínimo de {minimo['minimo'].lower()} no "
                    f"{periodo}, já que ele não consta no Anexo 14 "
                    "entregue?",
                    "Sem o percentual do Anexo 14, o mínimo não pode "
                    "ser acompanhado pela fonte oficial; ausência não "
                    "é zero nem descumprimento apurado.",
                    {
                        "indicador": f"minimo_{minimo['chave']}_percentual",
                        "valor": None,
                        "unidade": "% aplicado até o bimestre",
                        "resumo": (
                            f"Mínimo de {minimo['minimo']}: percentual "
                            "indisponível no Anexo 14 entregue "
                            f"({minimo.get('motivo_curto') or 'sem valor'}); "
                            "nenhum percentual é estimado."
                        ),
                    },
                    dict(sem_mediana),
                    "SICONFI, RREO Anexo 14 (resumo e mínimos)",
                    periodo,
                    "Mínimos de educação e saúde só constam no Anexo "
                    "14; no demonstrativo simplificado ele pode voltar "
                    "vazio. " + limite_autodeclarado,
                    "Demonstrativo do mínimo (educação/FUNDEB/saúde) "
                    "do período, com base de cálculo e percentual "
                    "aplicado.",
                )
                continue
            if minimo_pct is None:
                continue
            margem = round(aplicado - minimo_pct, 2)
            abaixo = aplicado < minimo_pct
            if abaixo or margem < 2:
                fechamento = bimestre_resolvido == 6
                pergunta(
                    95 if abaixo and fechamento else 80 if abaixo else 50,
                    "minimos_educacao_saude",
                    (
                        f"No fechamento de {ano_resolvido}, o mínimo "
                        f"de {minimo['minimo'].lower()} ficou em "
                        f"{_percentual_texto(aplicado)}, abaixo dos "
                        f"{_percentual_texto(minimo_pct)} do ano: qual "
                        "é a explicação e o plano de recomposição?"
                        if abaixo and fechamento
                        else f"Até o {periodo}, o mínimo de "
                        f"{minimo['minimo'].lower()} está em "
                        f"{_percentual_texto(aplicado)} contra "
                        f"{_percentual_texto(minimo_pct)} do ano "
                        "inteiro: qual é o plano para fechar o "
                        "exercício cumprindo o mínimo?"
                        if abaixo
                        else f"O mínimo de {minimo['minimo'].lower()} "
                        f"está em {_percentual_texto(aplicado)}, só "
                        f"{_percentual_texto(margem).replace('%', ' pontos percentuais')} "
                        f"acima dos {_percentual_texto(minimo_pct)} do "
                        "ano: que margem de segurança existe até o "
                        "fechamento?"
                    ),
                    "Mínimo é do exercício inteiro; bimestre "
                    "intermediário abaixo dele é acompanhamento, não "
                    "fechamento, e a pergunta é sobre o plano.",
                    {
                        "indicador": f"minimo_{minimo['chave']}_percentual",
                        "valor": aplicado,
                        "unidade": "% aplicado até o bimestre",
                        "percentual_minimo_exercicio": minimo_pct,
                        "margem_pontos_percentuais": margem,
                        "valor_apurado": minimo.get("valor_apurado"),
                        "resumo": minimo["leitura"],
                    },
                    dict(sem_mediana),
                    "SICONFI, RREO Anexo 14 (resumo e mínimos)",
                    periodo,
                    "Percentual calculado pela fonte sobre a base de "
                    "cada mínimo; " + limite_autodeclarado,
                    "Plano de aplicação até o fechamento e "
                    "demonstrativo do mínimo com a base de cálculo.",
                )

        # ---- limites da LRF (RGF Anexo 06)
        if limites is None:
            pass
        elif not limites.get("entregue"):
            sinais_indisponiveis.append(
                "Limites da LRF: RGF do exercício sem entrega no "
                "recorte consultado; nenhum percentual é apresentado"
            )
        else:
            periodo_rgf = (
                f"{limites.get('periodo')}º "
                + (
                    "semestre"
                    if limites.get("periodicidade") == "S"
                    else "quadrimestre"
                )
                + f" de {ano_resolvido} "
                f"({limites.get('tipo_demonstrativo')})"
            )
            pessoal = limites.get("despesa_com_pessoal") or {}
            pct_pessoal = pessoal.get("percentual_sobre_rcl_ajustada")
            alerta_pct = (pessoal.get("limite_de_alerta") or {}).get(
                "percentual"
            )
            situacao_pessoal = pessoal.get("situacao")
            perto_alerta = (
                pct_pessoal is not None
                and alerta_pct is not None
                and situacao_pessoal == "abaixo_da_faixa_de_alerta"
                and alerta_pct - pct_pessoal <= 3
            )
            if pct_pessoal is not None and (
                situacao_pessoal
                in (
                    "acima_do_limite_maximo",
                    "acima_do_limite_prudencial",
                    "na_faixa_de_alerta",
                )
                or perto_alerta
            ):
                rotulo_situacao = {
                    "acima_do_limite_maximo": "acima do limite máximo",
                    "acima_do_limite_prudencial": "acima do limite "
                    "prudencial",
                    "na_faixa_de_alerta": "na faixa de alerta",
                }.get(
                    situacao_pessoal,
                    "perto da faixa de alerta",
                )
                pergunta(
                    95
                    if situacao_pessoal == "acima_do_limite_maximo"
                    else 85
                    if situacao_pessoal == "acima_do_limite_prudencial"
                    else 70,
                    "limites_lrf",
                    f"A despesa com pessoal está em "
                    f"{_percentual_texto(pct_pessoal)} da receita "
                    f"corrente líquida ajustada, {rotulo_situacao} da "
                    f"LRF: quais medidas {orgao} vai adotar e em que "
                    "prazo?",
                    "Pessoal é a maior despesa rígida; a faixa em que "
                    "o percentual está muda o que a LRF permite fazer.",
                    {
                        "indicador": "pessoal_percentual_rcl_ajustada",
                        "valor": pct_pessoal,
                        "unidade": "% sobre a RCL ajustada",
                        "situacao": situacao_pessoal,
                        "limite_maximo_percentual": (
                            pessoal.get("limite_maximo") or {}
                        ).get("percentual"),
                        "limite_prudencial_percentual": (
                            pessoal.get("limite_prudencial") or {}
                        ).get("percentual"),
                        "limite_de_alerta_percentual": alerta_pct,
                        "resumo": (
                            f"Pessoal em {_percentual_texto(pct_pessoal)} "
                            "da RCL ajustada "
                            f"({rotulo_situacao}); limite máximo de "
                            f"{_percentual_texto((pessoal.get('limite_maximo') or {}).get('percentual'))} "
                            "no mesmo RGF."
                        ),
                    },
                    _comparacao_pauta(
                        pares, "pessoal_percentual_rcl",
                        ano_resolvido, bimestre_resolvido,
                        "mediana de pessoal dos pares indisponível "
                        "neste recorte",
                    ),
                    "SICONFI, RGF Anexo 06 (limites da LRF)",
                    periodo_rgf,
                    "Percentual da fonte sobre a RCL ajustada do "
                    "mesmo período do RGF, que pode fechar em data "
                    "diferente do bimestre do RREO. "
                    + limite_autodeclarado,
                    "Relatório de Gestão Fiscal do período e plano "
                    "de adequação com medidas e prazos, se houver.",
                )
            divida = limites.get("divida_consolidada_liquida") or {}
            if divida.get("situacao") == "acima_do_limite_maximo":
                pergunta(
                    90,
                    "limites_lrf",
                    "A dívida consolidada líquida está em "
                    f"{_percentual_texto(divida.get('percentual_sobre_rcl_ajustada'))} "
                    "da RCL ajustada, acima do limite do Senado "
                    f"de {_percentual_texto((divida.get('limite_senado') or {}).get('percentual'))}: "
                    "qual é o plano de redução?",
                    "Dívida acima do limite restringe operações de "
                    "crédito e compromete orçamentos futuros.",
                    {
                        "indicador": "divida_percentual_rcl_ajustada",
                        "valor": divida.get(
                            "percentual_sobre_rcl_ajustada"
                        ),
                        "unidade": "% sobre a RCL ajustada",
                        "limite_senado_percentual": (
                            divida.get("limite_senado") or {}
                        ).get("percentual"),
                        "resumo": (
                            "Dívida consolidada líquida acima do "
                            "limite do Senado no RGF entregue."
                        ),
                    },
                    _comparacao_pauta(
                        pares, "divida_percentual_rcl",
                        ano_resolvido, bimestre_resolvido,
                        "mediana de dívida dos pares indisponível "
                        "neste recorte",
                    ),
                    "SICONFI, RGF Anexo 06 (limites da LRF)",
                    periodo_rgf,
                    limite_autodeclarado,
                    "Demonstrativo da dívida consolidada e plano de "
                    "redução com prazos.",
                )

        # ---- dependência de transferências
        if dependencia is not None:
            resumo_dep = dependencia.get("resumo") or {}
            pct_dep = resumo_dep.get(
                "percentual_dependencia_transferencias"
            )
            if pct_dep is None:
                motivos = (
                    dependencia.get("comparabilidade") or {}
                ).get("motivos_recusa_percentual") or []
                sinais_indisponiveis.append(
                    "Dependência de transferências: percentual "
                    "recusado (" + "; ".join(motivos) + ")"
                )
                pergunta(
                    65,
                    "dependencia_transferencias",
                    "Quanto da receita vem de transferências e quanto "
                    "é receita própria neste período, já que o "
                    "percentual não pôde ser calculado do Anexo 01 "
                    "entregue?",
                    "Sem o percentual no recorte comparável, a "
                    "dependência não pode ser acompanhada; ausência "
                    "não é zero.",
                    {
                        "indicador": "dependencia_transferencias_percentual",
                        "valor": None,
                        "unidade": "% da receita exceto intra",
                        "motivos_recusa": motivos,
                        "resumo": (
                            "Percentual de dependência recusado: "
                            + "; ".join(motivos)
                            + "."
                        ),
                    },
                    _comparacao_pauta(
                        pares, "dependencia_transferencias_percentual",
                        ano_resolvido, bimestre_resolvido,
                        "mediana de dependência dos pares "
                        "indisponível neste recorte",
                    ),
                    "SICONFI, RREO Anexo 01 (receita por origem)",
                    periodo,
                    limite_autodeclarado,
                    "Demonstrativo da receita por origem do período "
                    "(própria contra transferências).",
                )
            elif pct_dep >= 50:
                pergunta(
                    75 if pct_dep >= 70 else 55,
                    "dependencia_transferencias",
                    f"De cada R$ 100 de receita, cerca de "
                    f"R$ {pct_dep:.0f} vêm de transferências de outros "
                    "entes: o que está sendo feito para fortalecer a "
                    "receita própria e reduzir esse risco?",
                    "Dependência alta é fato estrutural, não "
                    "acusação: quando a transferência cai, o serviço "
                    "local sente primeiro.",
                    {
                        "indicador": "dependencia_transferencias_percentual",
                        "valor": pct_dep,
                        "unidade": "% da receita exceto intra",
                        "percentual_receita_propria": resumo_dep.get(
                            "percentual_receita_propria"
                        ),
                        "resumo": (
                            f"Transferências são "
                            f"{_percentual_texto(pct_dep)} da receita "
                            "exceto intra-orçamentárias acumulada até "
                            "o bimestre; receita própria, "
                            f"{_percentual_texto(resumo_dep.get('percentual_receita_propria'))}."
                        ),
                    },
                    _comparacao_pauta(
                        pares, "dependencia_transferencias_percentual",
                        ano_resolvido, bimestre_resolvido,
                        "mediana de dependência dos pares "
                        "indisponível neste recorte",
                    ),
                    "SICONFI, RREO Anexo 01 (receita por origem)",
                    periodo,
                    "Percentual só com numerador e denominador do "
                    "mesmo Anexo 01 e bimestre. "
                    + limite_autodeclarado,
                    "Plano de fortalecimento da receita própria "
                    "(cadastro, cobrança, base tributária) com metas.",
                )

        # ---- saúde/educação por habitante contra a mediana de pares
        if pares and "erro" not in pares:
            for indicador, rotulo, tema_area in (
                ("saude_por_habitante", "saúde", "saude_por_habitante"),
                ("educacao_por_habitante", "educação",
                 "educacao_por_habitante"),
            ):
                comparacao = _comparacao_pauta(
                    pares, indicador, ano_resolvido, bimestre_resolvido,
                    f"mediana de {rotulo} dos pares indisponível",
                )
                diferenca = comparacao.get(
                    "diferenca_percentual_vs_mediana"
                )
                if not comparacao.get("comparavel") or diferenca is None:
                    continue
                if diferenca <= -20 or diferenca >= 30:
                    abaixo_mediana = diferenca < 0
                    pergunta(
                        60,
                        tema_area,
                        (
                            f"O gasto liquidado com {rotulo} por "
                            f"habitante está "
                            f"{_percentual_texto(abs(diferenca))} abaixo "
                            "da mediana de cidades do mesmo porte: "
                            "isso é eficiência, falta de oferta ou "
                            "diferença de estrutura, e como a "
                            "população confere?"
                            if abaixo_mediana
                            else f"O gasto liquidado com {rotulo} por "
                            f"habitante está "
                            f"{_percentual_texto(diferenca)} acima da "
                            "mediana de cidades do mesmo porte: o que "
                            "explica a diferença e o que ela entrega "
                            "em serviço?"
                        ),
                        "Comparação com pares do mesmo porte no mesmo "
                        "período ajuda a separar custo de estrutura de "
                        "escolha de gestão; mediana não é ranking.",
                        {
                            "indicador": indicador,
                            "valor": comparacao.get("valor_cidade"),
                            "unidade": "R$ liquidados por habitante",
                            "populacao": cartao.get("populacao"),
                            "populacao_origem": cartao.get(
                                "populacao_origem"
                            ),
                            "resumo": (
                                f"{rotulo.capitalize()} liquidada de "
                                f"{_reais(comparacao.get('valor_cidade'))} "
                                "por habitante (população de "
                                f"{_inteiro_texto(cartao.get('populacao'))} "
                                "declarada no relatório), contra "
                                "mediana de "
                                f"{_reais(comparacao.get('mediana_pares'))} "
                                "dos pares do mesmo porte."
                            ),
                        },
                        comparacao,
                        "SICONFI, RREO Anexo 02 (despesa por função) "
                        "e pares do mesmo porte",
                        periodo,
                        "Per capita com a população do próprio "
                        "relatório; pareamento só por população, sem "
                        "controlar função regional ou base econômica. "
                        + limite_autodeclarado,
                        f"Demonstrativo da despesa com {rotulo} por "
                        "subfunção e indicadores de oferta do serviço "
                        "no período.",
                    )

        # ---- projeção de fechamento (trajetória, não descumprimento)
        if projecao is not None:
            cenarios = {
                c.get("cenario"): c
                for c in projecao.get("cenarios") or []
            }
            central = cenarios.get("central") or {}
            resultado_central = central.get(
                "resultado_orcamentario_projetado"
            )
            if resultado_central is not None and resultado_central < 0:
                pergunta(
                    80,
                    "projecao_fechamento",
                    "Na trajetória atual, a projeção estatística "
                    "aponta fechamento do ano com resultado "
                    f"orçamentário de {_reais(resultado_central)} "
                    "(receita menos despesa empenhada): que ajustes "
                    "estão previstos antes do fechamento?",
                    "Projeção é alerta preventivo de trajetória, não "
                    "descumprimento apurado; perguntar cedo permite "
                    "corrigir o rumo.",
                    {
                        "indicador": "resultado_orcamentario_projetado_central",
                        "valor": resultado_central,
                        "unidade": "R$ projetados no cenário central",
                        "cenarios": {
                            nome: c.get(
                                "resultado_orcamentario_projetado"
                            )
                            for nome, c in cenarios.items()
                        },
                        "resumo": (
                            "Cenário central projeta resultado "
                            f"orçamentário de {_reais(resultado_central)}; "
                            "conservador e otimista acompanham na "
                            "evidência. Projeção não oficial, com "
                            "premissas declaradas na ferramenta de "
                            "projeção."
                        ),
                    },
                    dict(sem_mediana),
                    "SICONFI, RREO do bimestre e projeção estatística "
                    "de fechamento (não oficial)",
                    periodo,
                    "Projeção estatística em três cenários a partir "
                    "do bimestre entregue; receita, decretos e "
                    "decisões mudam o fechamento. "
                    + limite_autodeclarado,
                    "Relatório de acompanhamento da execução com "
                    "previsão de fechamento da própria gestão e "
                    "medidas de contingenciamento, se houver.",
                )

        # ---- credibilidade da LOA
        if credibilidade is not None:
            funcoes_cronicas = credibilidade.get("funcoes_cronicas") or []
            receita_cronica = (
                credibilidade.get("resumo") or {}
            ).get("receita_cronica") or {}
            if funcoes_cronicas:
                funcao = funcoes_cronicas[0]
                pergunta(
                    55,
                    "credibilidade_orcamento",
                    f"A função {funcao.get('funcao')} liquidou, em "
                    "média, "
                    f"{_percentual_texto(funcao.get('erro_medio_percentual'))} "
                    "em relação à dotação inicial da LOA nos "
                    "exercícios fechados analisados: a próxima LOA "
                    "vai corrigir essa estimativa?",
                    "Erro repetido na mesma função indica orçamento "
                    "que nasce desalinhado da entrega; erro de "
                    "previsão, por si, não é má gestão.",
                    {
                        "indicador": "erro_medio_funcao_vs_loa_inicial",
                        "valor": funcao.get("erro_medio_percentual"),
                        "unidade": "% contra a dotação inicial (LOA)",
                        "funcao": funcao.get("funcao"),
                        "classificacao": funcao.get("classificacao"),
                        "exercicios_comparaveis": funcao.get(
                            "exercicios_comparaveis"
                        ),
                        "resumo": (
                            f"{funcao.get('funcao')}: erro médio de "
                            f"{_percentual_texto(funcao.get('erro_medio_percentual'))} "
                            "contra a dotação inicial, padrão "
                            f"{funcao.get('classificacao')} pelo "
                            "critério declarado (base inicial, nunca "
                            "misturada com a atualizada)."
                        ),
                    },
                    dict(sem_mediana),
                    "SICONFI, RREO Anexo 01/02 dos exercícios "
                    "fechados (6º bimestre)",
                    "exercícios fechados analisados na "
                    "credibilidade do orçamento",
                    "Base inicial e atualizada nunca se misturam; "
                    "choques e créditos ao longo do ano alteram o "
                    "quadro. " + limite_autodeclarado,
                    "Memória de cálculo da dotação da função na "
                    "próxima LOA e justificativa da estimativa.",
                )
            elif receita_cronica.get("classificacao") not in (
                None,
                "sem_padrao_cronico",
            ):
                pergunta(
                    55,
                    "credibilidade_orcamento",
                    "A receita realizada ficou, em média, "
                    f"{_percentual_texto(receita_cronica.get('erro_medio_percentual'))} "
                    "em relação à previsão inicial da LOA nos "
                    "exercícios fechados: o que muda na previsão do "
                    "próximo orçamento?",
                    "Previsão que erra sempre para o mesmo lado "
                    "distorce o debate da LOA; o sinal do erro diz se "
                    "ela nasce otimista ou conservadora.",
                    {
                        "indicador": "erro_medio_receita_vs_loa_inicial",
                        "valor": receita_cronica.get(
                            "erro_medio_percentual"
                        ),
                        "unidade": "% contra a previsão inicial (LOA)",
                        "classificacao": receita_cronica.get(
                            "classificacao"
                        ),
                        "resumo": (
                            "Erro médio da receita contra a previsão "
                            "inicial de "
                            f"{_percentual_texto(receita_cronica.get('erro_medio_percentual'))}, "
                            f"padrão {receita_cronica.get('classificacao')} "
                            "pelo critério declarado."
                        ),
                    },
                    dict(sem_mediana),
                    "SICONFI, RREO Anexo 01 dos exercícios fechados "
                    "(6º bimestre)",
                    "exercícios fechados analisados na "
                    "credibilidade do orçamento",
                    limite_autodeclarado,
                    "Memória de cálculo da previsão de receita da "
                    "próxima LOA.",
                )

    candidatas.sort(key=lambda item: -item["_pontos"])
    perguntas = candidatas[:5]
    for ordem, item in enumerate(perguntas, start=1):
        item.pop("_pontos")
        item["ordem"] = ordem
    # Reordena as chaves para leitura: ordem primeiro.
    perguntas = [
        {"ordem": item.pop("ordem"), **item} for item in perguntas
    ]

    demonstrativo = {
        "rreo_tipo": cartao.get("tipo_demonstrativo"),
        "rgf_tipo": (limites or {}).get("tipo_demonstrativo"),
        "rgf_periodicidade": (limites or {}).get("periodicidade"),
        "simplificado": bool(
            str(cartao.get("tipo_demonstrativo") or "").endswith(
                "Simplificado"
            )
            or str((limites or {}).get("tipo_demonstrativo") or "").endswith(
                "Simplificado"
            )
        ),
        "leitura": (
            "Tipo e periodicidade vêm do extrato de entregas; "
            "município pequeno entrega demonstrativo simplificado, "
            "com RGF semestral e menos anexos — comparação com ente "
            "de demonstrativo padrão precisa declarar a diferença."
        ),
    }
    resposta: dict[str, Any] = {
        "ente": ente,
        "exercicio": ano_resolvido,
        "bimestre": bimestre_resolvido,
        "periodo": periodo,
        "entregue": entregue,
        "titulo": f"Pauta de audiência pública — {ente['nome']}",
        "populacao": cartao.get("populacao"),
        "populacao_origem": cartao.get("populacao_origem"),
        "demonstrativo": demonstrativo,
        "perguntas": perguntas,
        "total_perguntas": len(perguntas),
        "sinais_avaliados": [
            "entregas e prazos (extrato)",
            "mínimos de educação/FUNDEB/saúde (RREO Anexo 14)",
            "limites da LRF (RGF Anexo 06)",
            "dependência de transferências (RREO Anexo 01)",
            "saúde e educação por habitante contra a mediana de "
            "cidades do mesmo porte (RREO Anexo 02)",
            "projeção estatística de fechamento do exercício",
            "credibilidade do orçamento (erro da LOA)",
        ],
        "criterios_de_selecao": (
            "Até cinco perguntas, ordenadas por prioridade sugerida: "
            "entrega ausente após o prazo de referência; mínimo abaixo "
            "do percentual do ano ou indisponível no Anexo 14 (margem "
            "menor que 2 pontos percentuais também pergunta); pessoal "
            "na faixa de alerta ou acima, ou a até 3 pontos dela; "
            "dívida acima do limite do Senado; dependência de "
            "transferências de 50% ou mais (70% ou mais sobe a "
            "prioridade); saúde/educação por habitante 20% ou mais "
            "abaixo ou 30% ou mais acima da mediana de pares "
            "comparáveis; resultado projetado negativo no cenário "
            "central; função ou receita com erro crônico contra a LOA "
            "inicial. Sem sinal nesses limiares, a pauta vem vazia e "
            "declarada."
        ),
        "sem_sinal_relevante": not perguntas,
        "sinais_indisponiveis": list(dict.fromkeys(sinais_indisponiveis)),
        "notas": notas,
        "alertas": [
            "Perguntas para esclarecer, sem acusação: nenhum sinal "
            "desta pauta afirma irregularidade.",
            "Ausência de entrega ou de dado nunca vira zero; "
            "diferença percentual só sai com comparação comparável "
            "declarada (porte, período e denominador).",
        ],
        "cruzamento_sugerido": cartao.get("cruzamento_sugerido"),
        "fonte": montar_fonte(
            exercicio=ano_resolvido,
            periodo=periodo,
            metodo=(
                "Composição dos sinais já calculáveis do SICONFI "
                "(extrato de entregas, RREO Anexos 01/02/14, RGF "
                "Anexo 06, mediana de cidades do mesmo porte, "
                "projeção de fechamento e credibilidade da LOA), "
                "sem conta fiscal nova: até cinco perguntas com "
                "evidência, comparação justa quando comparável, "
                "limite do dado autodeclarado e documento a pedir. "
                "Nenhum servidor irmão é chamado; o cruzamento com "
                "Portal, Escola e Preço na Bomba é sugerido pelo "
                "código IBGE."
            ),
            consultas=list(
                {
                    str(sorted(consulta.items()))
                    if isinstance(consulta, dict)
                    else str(consulta): consulta
                    for consulta in consultas_fonte
                }.values()
            ),
            falhas=falhas or None,
        ),
    }
    if not entregue:
        resposta["situacao"] = cartao.get("situacao")
        resposta["periodos_entregues"] = cartao.get("periodos_entregues")
    if falhas or resposta["sinais_indisponiveis"]:
        resposta["parcial"] = True
        resposta["parcial_motivos"] = (
            falhas + resposta["sinais_indisponiveis"]
        )
    if falhas:
        resposta["falhas_parciais"] = falhas
    markdown, cartao_texto, csv_evidencias = _textos_pauta(resposta)
    resposta["pauta_markdown"] = markdown
    resposta["cartao_compartilhavel"] = cartao_texto
    resposta["evidencias_csv"] = csv_evidencias
    resposta["ressalvas"] = [
        "Pauta de perguntas, não denúncia nem peça jurídica: sinal "
        "é ponto a esclarecer em audiência, Câmara ou conselho.",
        "Dado autodeclarado pelo ente ao SICONFI; não é auditoria "
        "nem tempo real, e retificação pode mudar o número.",
        "Mediana de pares pareia só por população, no mesmo "
        "exercício e bimestre; não é ranking de gestão.",
        "Mínimo em bimestre intermediário é acompanhamento; o "
        "mínimo é do exercício inteiro e só consta no Anexo 14.",
        "Prazo de entrega é referência declarada; a pauta não "
        "promete prazo legal exato além do que a fonte sustenta.",
    ]
    return resposta


# ------------------------------------------- o que mudou no bimestre
#
# Linha do tempo fiscal bimestral citável (issue #14): o bimestre mais
# recente entregue comparado com o bimestre anterior e com o mesmo
# bimestre do ano anterior, com os eventos do extrato de entregas
# (entrega, atraso frente ao prazo de referência declarado e
# retificação) decidindo o estado antes de qualquer número. Os valores
# do RREO são acumulados de janeiro até o bimestre: a comparação com o
# mesmo bimestre do ano anterior compara acumulados do mesmo tamanho
# (valores nominais, sem correção monetária), e a comparação com o
# bimestre anterior mostra a variação do acumulado e, quando os dois
# são do mesmo exercício, o incremento dos dois meses. No 1º bimestre,
# o anterior é o fechamento do ano passado: acumulado de dois meses
# contra ano inteiro não é comparável e o percentual é recusado com
# motivo, sem campo de diferença. Percentual também é omitido quando a
# base é zero ou negativa; indicador que já é percentual (mínimos do
# Anexo 14, limites da LRF) varia em pontos percentuais, nunca em
# percentual sobre percentual. Mínimos só do Anexo 14; limites do RGF
# Anexo 06 mais recente encerrado até o fim do bimestre, com o
# simplificado/semestral do município pequeno declarado. A mediana de
# cidades do mesmo porte reaproveita a base do cartão do cidadão, só
# no bimestre atual e sem ranking. Variação é fato a perguntar, nunca
# conclusão de irregularidade; ausência nunca vira zero nem "sem
# mudança".

LINK_VITRINE = "https://gersonfreire.github.io/"


def _rotulo_bimestre(ano: int, bimestre: int) -> str:
    return f"{bimestre}º bimestre de {ano}"


def _bimestre_anterior(ano: int, bimestre: int) -> tuple[int, int]:
    if bimestre > 1:
        return ano, bimestre - 1
    return ano - 1, 6


def _foto_bimestre(
    cliente: ClienteSiconfi,
    ente: dict[str, Any],
    ano: int,
    bimestre: int,
    entregas: list[dict[str, Any]],
    hoje: dt.date,
    falhas: list[str],
    *,
    coletar_numeros: bool,
) -> dict[str, Any]:
    """Foto de um bimestre do RREO, com o extrato decidindo o estado.

    Sem entrega registrada, nenhum anexo é consultado e nenhum número
    sai: ausência não é zero. Com entrega, lê Anexos 01, 02 e 14;
    anexo vazio ou indisponível vira motivo declarado, nunca número
    estimado.
    """
    tipo, _periodicidade, periodos = _tipo_e_periodos(entregas, "RREO")
    entrega = next(
        (
            e
            for e in entregas
            if e["relatorio"] == "RREO" and e.get("periodo") == bimestre
        ),
        None,
    )
    situacao = _situacao_periodo(entrega, ano, "B", bimestre, "RREO", hoje)
    foto: dict[str, Any] = {
        "exercicio": ano,
        "bimestre": bimestre,
        "rotulo": _rotulo_bimestre(ano, bimestre),
        "periodo": _periodo_comum(ano, bimestre),
        "entregue": situacao["entregue"],
        "situacao": situacao["situacao"],
        "data_entrega": situacao.get("data_entrega"),
        "prazo_referencia": situacao["prazo_referencia"],
        "atraso_dias": situacao.get("atraso_dias"),
        "tipo_demonstrativo": tipo if periodos else None,
        "simplificado": tipo.endswith("Simplificado") if periodos else None,
        "periodos_entregues_no_exercicio": periodos,
        "entrega": entrega,
        "populacao": None,
        "populacao_origem": "indisponível",
        "receita_arrecadada": None,
        "despesa_liquidada": None,
        "despesa_empenhada": None,
        "funcoes_liquidadas": {},
        "total_funcoes_liquidada_exceto_intra": None,
        "minimos": [],
        "motivos_indisponivel": {},
    }
    if not situacao["entregue"]:
        motivo = (
            f"RREO do {foto['rotulo']} sem entrega registrada no "
            "extrato: nenhum número é apresentado para este período "
            "e ausência não é zero nem 'sem mudança'"
        )
        foto["motivos_indisponivel"] = {
            "balanco": motivo,
            "funcoes": motivo,
            "resumo": motivo,
        }
        foto["minimos"] = _minimos_cartao([], bimestre, motivo)
        return foto
    if not coletar_numeros:
        motivo = (
            "números das bases não coletados porque o bimestre "
            "atual não consta entregue: a linha do tempo mostra o "
            "estado das entregas, sem número fiscal"
        )
        foto["motivos_indisponivel"] = {
            "balanco": motivo,
            "funcoes": motivo,
            "resumo": motivo,
        }
        foto["minimos"] = _minimos_cartao([], bimestre, motivo)
        return foto

    codigo = int(ente["codigo_ibge"])
    anexos_lidos: dict[str, list[dict[str, Any]]] = {}
    for chave, anexo, rotulo in (
        ("balanco", anexos.ANEXO_RREO_BALANCO, "Anexo 01 (receita e despesa)"),
        ("funcoes", anexos.ANEXO_RREO_FUNCAO, "Anexo 02 (despesa por função)"),
        ("resumo", anexos.ANEXO_RREO_RESUMO, "Anexo 14 (mínimos)"),
    ):
        try:
            anexos_lidos[chave] = cliente.rreo(
                codigo, ano, bimestre, tipo, anexo
            )
            if not anexos_lidos[chave]:
                foto["motivos_indisponivel"][chave] = (
                    f"o extrato registra a entrega do {foto['rotulo']}, "
                    f"mas o {rotulo} voltou vazio na API: número "
                    "indisponível, nunca zero"
                )
                falhas.append(
                    f"{rotulo} vazio na API para o {foto['rotulo']} entregue."
                )
        except ErroFonte as exc:
            anexos_lidos[chave] = []
            foto["motivos_indisponivel"][chave] = (
                f"{rotulo} indisponível na fonte para o "
                f"{foto['rotulo']} ({exc})"
            )
            falhas.append(f"{rotulo} indisponível no {foto['rotulo']}: {exc}")

    balanco = anexos_lidos["balanco"]
    funcao_linhas = anexos_lidos["funcoes"]
    resumo = anexos_lidos["resumo"]
    alertas_populacao: list[str] = []
    populacao, populacao_origem = _populacao_das_linhas(
        balanco + funcao_linhas + resumo, ente, ano, alertas_populacao
    )
    foto["populacao"] = populacao
    foto["populacao_origem"] = populacao_origem
    foto["receita_arrecadada"] = _valor(
        balanco, anexos.CONTA_RECEITA_TOTAL, anexos.COL_RECEITA_ATE_BIMESTRE
    )
    foto["despesa_liquidada"] = _valor(
        balanco, anexos.CONTA_DESPESA_TOTAL, anexos.COL_LIQUIDADA_ATE_BIMESTRE
    )
    foto["despesa_empenhada"] = _valor(
        balanco, anexos.CONTA_DESPESA_TOTAL, anexos.COL_EMPENHADA_ATE_BIMESTRE
    )
    funcoes, total_funcao, _sem = _funcoes_do_anexo02(funcao_linhas)
    foto["funcoes_liquidadas"] = {
        nome: dados.get("liquidada") for nome, dados in funcoes.items()
    }
    foto["total_funcoes_liquidada_exceto_intra"] = total_funcao
    foto["minimos"] = _minimos_cartao(
        resumo, bimestre, foto["motivos_indisponivel"].get("resumo")
    )
    return foto


def _variacao_bimestre(
    valor_atual: float | None,
    foto_atual: dict[str, Any],
    valor_base: float | None,
    foto_base: dict[str, Any],
    *,
    comparacao: str,
    em_pontos_percentuais: bool = False,
) -> dict[str, Any]:
    """Variação contra uma base, ou recusa sem campo de diferença.

    Percentual só com os dois valores presentes, recortes comparáveis
    e base positiva; base zero ou negativa mantém a diferença absoluta
    e omite o percentual com o motivo. Indicador que já é percentual
    varia em pontos percentuais.
    """
    motivos: list[str] = []
    if not foto_atual["entregue"]:
        motivos.append(
            f"bimestre atual ({foto_atual['rotulo']}) sem entrega "
            "registrada no extrato: nenhuma variação é calculada e "
            "ausência não é 'sem mudança'"
        )
    if not foto_base["entregue"]:
        motivos.append(
            f"base ({foto_base['rotulo']}) sem entrega registrada "
            "no extrato: ausência nunca vira zero nem base de "
            "comparação"
        )
    if foto_atual["entregue"] and valor_atual is None:
        motivos.append(
            f"valor atual ausente no relatório entregue do "
            f"{foto_atual['rotulo']}: ausência nunca vira zero"
        )
    if foto_base["entregue"] and valor_base is None:
        motivos.append(
            f"valor da base ausente no relatório entregue do "
            f"{foto_base['rotulo']}: ausência nunca vira zero"
        )
    if comparacao == "bimestre_anterior" and foto_atual["bimestre"] == 1:
        motivos.append(
            "o bimestre anterior ao 1º é o 6º do ano passado "
            "(fechamento): acumulado de janeiro a fevereiro contra "
            "ano inteiro não é recorte comparável"
        )
    item: dict[str, Any] = {
        "comparacao": comparacao,
        "valor_atual": valor_atual,
        "valor_base": valor_base,
        "base": {
            "exercicio": foto_base["exercicio"],
            "bimestre": foto_base["bimestre"],
            "rotulo": foto_base["rotulo"],
            "situacao": foto_base["situacao"],
        },
        "denominador": (
            f"valor_base do {foto_base['rotulo']} "
            f"({_reais(valor_base) if not em_pontos_percentuais else _percentual_texto(valor_base)}), "
            "acumulado de janeiro até aquele bimestre"
            if valor_base is not None
            else f"sem valor de base no {foto_base['rotulo']}: "
            "nenhum denominador é inventado"
        ),
        "comparavel": not motivos,
    }
    if motivos:
        item["motivos_recusa"] = motivos
        item["leitura"] = (
            "Sem comparabilidade declarada, nenhuma diferença "
            "percentual é apresentada; os valores de cada período "
            "ficam lado a lado, com o seu recorte."
        )
        return item
    diferenca = round(float(valor_atual) - float(valor_base), 2)
    item["diferenca_absoluta"] = diferenca
    if em_pontos_percentuais:
        item["diferenca_pontos_percentuais"] = diferenca
        item["leitura"] = (
            "Diferença em pontos percentuais entre percentuais "
            "declarados pela fonte; não é percentual sobre "
            "percentual."
        )
    elif float(valor_base) > 0:
        item["diferenca_percentual"] = round(
            100.0 * diferenca / float(valor_base), 2
        )
        if comparacao == "mesmo_bimestre_ano_anterior":
            item["leitura"] = (
                "Acumulados do mesmo tamanho (janeiro até o mesmo "
                "bimestre), em valores nominais, sem correção "
                "monetária: crescimento nominal superestima "
                "crescimento real. Variação é fato a perguntar, "
                "não conclusão."
            )
        else:
            item["leitura"] = (
                "Variação do acumulado de janeiro até o bimestre "
                "contra o acumulado até o bimestre anterior; o "
                "incremento dos dois meses vai em campo próprio. "
                "Variação é fato a perguntar, não conclusão."
            )
    else:
        item["percentual_omitido_motivo"] = (
            "base zero ou negativa: percentual omitido porque "
            "dividir por essa base engana; a diferença absoluta "
            "fica, com a base explícita"
        )
        item["leitura"] = (
            "Diferença absoluta com base explícita; percentual "
            "omitido por base zero ou negativa."
        )
    return item


def _incremento_no_bimestre(
    valor_atual: float | None,
    foto_atual: dict[str, Any],
    valor_anterior: float | None,
    foto_anterior: dict[str, Any],
) -> dict[str, Any]:
    """Fluxo dos dois meses: acumulado atual menos acumulado anterior.

    Só dentro do mesmo exercício e com os dois bimestres entregues;
    retificação de qualquer um dos dois muda o incremento, e a
    resposta declara isso.
    """
    if foto_atual["bimestre"] == 1:
        return {
            "valor": None,
            "motivo_indisponivel": (
                "no 1º bimestre o acumulado já é o fluxo de "
                "janeiro a fevereiro; não há bimestre anterior do "
                "mesmo exercício para subtrair"
            ),
        }
    if (
        not foto_atual["entregue"]
        or not foto_anterior["entregue"]
        or valor_atual is None
        or valor_anterior is None
    ):
        return {
            "valor": None,
            "motivo_indisponivel": (
                "incremento exige os dois acumulados entregues e "
                "presentes; ausência nunca vira zero"
            ),
        }
    return {
        "valor": round(float(valor_atual) - float(valor_anterior), 2),
        "leitura": (
            "Acumulado até este bimestre menos acumulado até o "
            "anterior, no mesmo exercício: é o fluxo dos dois "
            "meses segundo os relatórios vigentes; retificação "
            "de qualquer um dos dois muda este número."
        ),
    }


def _rotulo_rgf(ano: int, periodicidade: str, periodo: int) -> str:
    rotulo = "semestre" if periodicidade == "S" else "quadrimestre"
    return f"{periodo}º {rotulo} de {ano}"


def _foto_rgf(
    cliente: ClienteSiconfi,
    ente: dict[str, Any],
    ano: int,
    periodo: int,
    periodicidade: str,
    entregas: list[dict[str, Any]],
    hoje: dt.date,
    falhas: list[str],
    *,
    coletar_numeros: bool,
) -> dict[str, Any]:
    """Foto de um período do RGF (Anexo 06), extrato decidindo antes."""
    tipo, periodicidade_extrato, periodos = _tipo_e_periodos(entregas, "RGF")
    if periodos:
        periodicidade = periodicidade_extrato
    entrega = next(
        (
            e
            for e in entregas
            if e["relatorio"] == "RGF" and e.get("periodo") == periodo
        ),
        None,
    )
    situacao = _situacao_periodo(
        entrega, ano, periodicidade, periodo, "RGF", hoje
    )
    foto: dict[str, Any] = {
        "exercicio": ano,
        "periodo": periodo,
        "periodicidade": periodicidade,
        "rotulo": _rotulo_rgf(ano, periodicidade, periodo),
        "entregue": situacao["entregue"],
        "situacao": situacao["situacao"],
        "data_entrega": situacao.get("data_entrega"),
        "prazo_referencia": situacao["prazo_referencia"],
        "atraso_dias": situacao.get("atraso_dias"),
        "tipo_demonstrativo": tipo if periodos else None,
        "simplificado": tipo.endswith("Simplificado") if periodos else None,
        "entrega": entrega,
        "pessoal_percentual_rcl": None,
        "pessoal_limite_maximo_percentual": None,
        "pessoal_situacao": None,
        "divida_percentual_rcl": None,
        "divida_limite_percentual": None,
        "divida_situacao": None,
        "motivo_indisponivel": None,
    }
    if not situacao["entregue"]:
        foto["motivo_indisponivel"] = (
            f"RGF do {foto['rotulo']} sem entrega registrada no "
            "extrato: nenhum percentual de limite é apresentado e "
            "ausência não é zero"
        )
        return foto
    if not coletar_numeros:
        foto["motivo_indisponivel"] = (
            "percentuais do RGF não coletados porque o bimestre "
            "atual do RREO não consta entregue"
        )
        return foto
    try:
        linhas = cliente.rgf(
            int(ente["codigo_ibge"]), ano, periodo, periodicidade,
            tipo, ente["esfera"], "E",
        )
    except ErroFonte as exc:
        linhas = []
        foto["motivo_indisponivel"] = (
            f"RGF Anexo 06 indisponível na fonte para o "
            f"{foto['rotulo']} ({exc})"
        )
        falhas.append(f"RGF Anexo 06 indisponível no {foto['rotulo']}: {exc}")
    if not linhas:
        if not foto["motivo_indisponivel"]:
            foto["motivo_indisponivel"] = (
                f"o extrato registra a entrega do RGF do "
                f"{foto['rotulo']}, mas o Anexo 06 voltou vazio: "
                "percentual indisponível, nunca zero"
            )
            falhas.append(
                f"RGF Anexo 06 vazio na API para o {foto['rotulo']} entregue."
            )
        return foto
    _valor_pessoal, pessoal_pct = _valor_e_percentual(
        linhas, anexos.CONTA_PESSOAL
    )
    _valor_max, maximo_pct = _valor_e_percentual(
        linhas, anexos.CONTA_PESSOAL_MAXIMO
    )
    _valor_prud, prudencial_pct = _valor_e_percentual(
        linhas, anexos.CONTA_PESSOAL_PRUDENCIAL
    )
    _valor_alerta, alerta_pct = _valor_e_percentual(
        linhas, anexos.CONTA_PESSOAL_ALERTA
    )
    _valor_divida, divida_pct = _valor_e_percentual(
        linhas, anexos.CONTA_DIVIDA
    )
    _valor_limite, divida_limite_pct = _valor_e_percentual(
        linhas, anexos.CONTA_DIVIDA_LIMITE
    )
    foto["pessoal_percentual_rcl"] = pessoal_pct
    foto["pessoal_limite_maximo_percentual"] = maximo_pct
    foto["pessoal_limite_prudencial_percentual"] = prudencial_pct
    foto["pessoal_limite_alerta_percentual"] = alerta_pct
    foto["pessoal_situacao"] = _situacao_limite(
        pessoal_pct, alerta_pct, prudencial_pct, maximo_pct
    )
    foto["divida_percentual_rcl"] = divida_pct
    foto["divida_limite_percentual"] = divida_limite_pct
    foto["divida_situacao"] = _situacao_limite(
        divida_pct, None, None, divida_limite_pct
    )
    if pessoal_pct is None and divida_pct is None:
        foto["motivo_indisponivel"] = (
            f"percentuais de pessoal e dívida ausentes no Anexo 06 "
            f"entregue do {foto['rotulo']}: ausência nunca vira zero"
        )
    return foto


def _variacao_rgf(
    valor_atual: float | None,
    foto_atual: dict[str, Any] | None,
    valor_base: float | None,
    foto_base: dict[str, Any] | None,
    *,
    comparacao: str,
) -> dict[str, Any]:
    """Variação de percentual da LRF em pontos, ou recusa declarada."""
    motivos: list[str] = []
    if foto_atual is None or not foto_atual["entregue"]:
        motivos.append(
            "sem RGF entregue encerrado até o fim do bimestre: "
            "nenhum percentual de limite é apresentado"
        )
    if foto_base is None or not foto_base["entregue"]:
        motivos.append(
            "base do RGF sem entrega registrada no extrato: "
            "ausência nunca vira zero nem base de comparação"
        )
    if foto_atual is not None and foto_atual["entregue"] and valor_atual is None:
        motivos.append("percentual atual ausente no Anexo 06 entregue")
    if foto_base is not None and foto_base["entregue"] and valor_base is None:
        motivos.append("percentual da base ausente no Anexo 06 entregue")
    item: dict[str, Any] = {
        "comparacao": comparacao,
        "valor_atual": valor_atual,
        "valor_base": valor_base,
        "base": (
            {
                "exercicio": foto_base["exercicio"],
                "periodo": foto_base["periodo"],
                "periodicidade": foto_base["periodicidade"],
                "rotulo": foto_base["rotulo"],
                "situacao": foto_base["situacao"],
            }
            if foto_base is not None
            else None
        ),
        "denominador": (
            "percentual sobre a RCL ajustada do próprio período, "
            "calculado e declarado pela fonte no RGF Anexo 06; a "
            "variação é em pontos percentuais"
        ),
        "comparavel": not motivos,
    }
    if motivos:
        item["motivos_recusa"] = motivos
        item["leitura"] = (
            "Sem comparabilidade declarada, nenhuma diferença é "
            "apresentada."
        )
        return item
    item["diferenca_pontos_percentuais"] = round(
        float(valor_atual) - float(valor_base), 2
    )
    item["leitura"] = (
        "Diferença em pontos percentuais entre percentuais sobre "
        "a RCL ajustada de cada período (janela de 12 meses); "
        "faixa de alerta e prudencial são marcos de "
        "acompanhamento, não acusação."
    )
    return item


def _evento_entrega(
    relatorio: str,
    ano: int,
    periodo: int,
    periodicidade: str,
    entregas: list[dict[str, Any]],
    hoje: dt.date,
) -> dict[str, Any]:
    """Evento do extrato: entrega, retificação, atraso ou ausência."""
    entrega = next(
        (
            e
            for e in entregas
            if e["relatorio"] == relatorio and e.get("periodo") == periodo
        ),
        None,
    )
    situacao = _situacao_periodo(
        entrega, ano, periodicidade, periodo, relatorio, hoje
    )
    if relatorio == "RREO":
        rotulo = _rotulo_bimestre(ano, periodo)
    elif relatorio == "RGF":
        rotulo = _rotulo_rgf(ano, periodicidade, periodo)
    else:
        rotulo = f"exercício de {ano}"
    tipo_evento = {
        "entregue": "entrega",
        "retificado": "retificacao",
        "nao_entregue": "ausencia_apos_prazo_referencia",
        "dentro_do_prazo": "dentro_do_prazo_de_entrega",
        "ainda_nao_venceu": "periodo_ainda_nao_terminou",
    }[situacao["situacao"]]
    atraso = situacao.get("atraso_dias")
    if situacao["situacao"] == "retificado":
        leitura = (
            f"{relatorio} do {rotulo} consta retificado em "
            f"{situacao.get('data_entrega')}; a data é a da "
            "retificação e a da entrega original não fica no "
            "extrato, então o atraso não é calculável. Os números "
            "desta resposta são os da versão vigente."
        )
    elif situacao["situacao"] == "entregue" and atraso:
        leitura = (
            f"{relatorio} do {rotulo} entregue em "
            f"{situacao.get('data_entrega')}, {atraso} dia(s) após "
            "o prazo de referência declarado (30 dias após o "
            "período). Atraso é fato do extrato, não prova de "
            "irregularidade."
        )
    elif situacao["situacao"] == "entregue":
        leitura = (
            f"{relatorio} do {rotulo} entregue em "
            f"{situacao.get('data_entrega')}, dentro do prazo de "
            "referência declarado."
        )
    elif situacao["situacao"] == "nao_entregue":
        leitura = (
            f"{relatorio} do {rotulo} não consta no extrato após "
            f"o prazo de referência de {situacao['prazo_referencia']}: "
            "ausência nunca vira zero nem 'sem mudança'."
        )
    elif situacao["situacao"] == "dentro_do_prazo":
        leitura = (
            f"{relatorio} do {rotulo} ainda está dentro do prazo "
            f"de referência ({situacao['prazo_referencia']}) e não "
            "consta entregue: ausência, por ora, não é atraso."
        )
    else:
        leitura = (
            f"O período do {relatorio} ({rotulo}) ainda não "
            "terminou; não há entrega a cobrar."
        )
    return {
        "relatorio": relatorio,
        "exercicio": ano,
        "periodo": periodo,
        "periodicidade": periodicidade,
        "rotulo": rotulo,
        "fim_do_periodo": situacao["fim_do_periodo"],
        "tipo_evento": tipo_evento,
        "situacao": situacao["situacao"],
        "entregue": situacao["entregue"],
        "data_entrega": situacao.get("data_entrega"),
        "prazo_referencia": situacao["prazo_referencia"],
        "atraso_dias": atraso,
        "leitura": leitura,
    }


def _texto_variacao(item: dict[str, Any]) -> str:
    """Frase curta de uma variação, com base e denominador explícitos."""
    nome = item["indicador_nome"]
    base_rotulo = item["base"]["rotulo"]
    if "diferenca_pontos_percentuais" in item:
        return (
            f"{nome}: {_percentual_texto(item['valor_atual'])} agora, "
            f"contra {_percentual_texto(item['valor_base'])} no "
            f"{base_rotulo} ({item['diferenca_pontos_percentuais']:+.2f} "
            "pontos percentuais)".replace(".", ",")
        )
    if "diferenca_percentual" in item:
        percentual = f"{item['diferenca_percentual']:+.2f}%".replace(".", ",")
        return (
            f"{nome}: {_reais(item['valor_atual'])} agora, contra "
            f"{_reais(item['valor_base'])} no {base_rotulo} "
            f"({percentual}; base: {base_rotulo})"
        )
    if "diferenca_absoluta" in item:
        return (
            f"{nome}: {_reais(item['valor_atual'])} agora, contra "
            f"{_reais(item['valor_base'])} no {base_rotulo} "
            "(percentual omitido: base zero ou negativa)"
        )
    return f"{nome}: sem variação calculável contra o {base_rotulo}."


def _textos_bimestre(
    resposta: dict[str, Any],
) -> tuple[str, str, str]:
    """Linha do tempo em Markdown, cartão curto e CSV das variações."""
    ente = resposta["ente"]
    onde = f"{ente['nome']}/{ente['uf']}" if ente.get("uf") else str(ente["nome"])
    atual = resposta["periodos_comparados"]["atual"]
    anterior = resposta["periodos_comparados"]["bimestre_anterior"]
    ano_anterior = resposta["periodos_comparados"][
        "mesmo_bimestre_ano_anterior"
    ]
    titulo = f"O que mudou no bimestre — {onde}"
    comparados = (
        f"{atual['rotulo']} (atual), {anterior['rotulo']} "
        f"(anterior) e {ano_anterior['rotulo']} (mesmo bimestre do "
        "ano anterior)"
    )
    linhas = [
        f"## {titulo}",
        "",
        f"**Bimestres comparados:** {comparados}.",
        "",
        "Valores do RREO acumulados de janeiro até cada bimestre, "
        "declarados pelo próprio ente ao SICONFI (Tesouro "
        "Nacional); não é auditoria nem tempo real. Variação é "
        "fato a perguntar, não conclusão de irregularidade; "
        "ausência de entrega nunca é zero nem 'sem mudança'.",
        "",
        "### Linha do tempo das entregas (extrato do SICONFI)",
        "",
    ]
    for evento in resposta["eventos_do_periodo"]:
        linhas.append(f"- {evento['leitura']}")
    linhas.append("")

    if not resposta["entregue"]:
        linhas += [
            f"O RREO do {atual['rotulo']} não consta entregue no "
            "extrato, então nenhum número fiscal do bimestre é "
            "apresentado — e isso não significa 'sem mudança'.",
            "",
        ]
    else:
        linhas += ["### Maiores variações (com base explícita)", ""]
        if resposta["maiores_variacoes"]:
            for item in resposta["maiores_variacoes"]:
                linhas.append(f"- {_texto_variacao(item)}.")
        else:
            linhas.append(
                "- Nenhuma variação percentual calculável neste "
                "recorte (bases ausentes ou não comparáveis); "
                "ausência de variação calculável não é 'sem "
                "mudança'."
            )
        linhas += ["", "### Indicadores do bimestre", ""]
        for indicador in resposta["indicadores"]:
            linhas.append(f"- **{indicador['indicador_nome']}:** "
                          f"{_reais(indicador['valor_atual'])} "
                          f"({indicador['unidade']}).")
            for chave in (
                "vs_bimestre_anterior",
                "vs_mesmo_bimestre_ano_anterior",
            ):
                variacao = indicador[chave]
                if variacao["comparavel"]:
                    linhas.append(
                        "  - " + _texto_variacao(
                            {
                                **variacao,
                                "indicador_nome": indicador[
                                    "indicador_nome"
                                ],
                            }
                        )
                        + "."
                    )
                else:
                    linhas.append(
                        "  - Sem variação calculável contra o "
                        f"{variacao['base']['rotulo']}: "
                        + "; ".join(variacao["motivos_recusa"])
                        + "."
                    )
            incremento = indicador.get("incremento_no_bimestre") or {}
            if incremento.get("valor") is not None:
                linhas.append(
                    "  - Incremento dos dois meses (acumulado atual "
                    "menos acumulado anterior): "
                    f"{_reais(incremento['valor'])}."
                )
        linhas += ["", "### Mínimos de educação e saúde (só Anexo 14)", ""]
        for minimo in resposta["minimos_educacao_saude"]:
            atual_minimo = minimo["atual"]
            if atual_minimo["disponivel"]:
                linhas.append(f"- {atual_minimo['leitura']}")
            else:
                linhas.append(
                    f"- {atual_minimo['minimo']}: indisponível neste "
                    f"recorte ({atual_minimo.get('motivo_curto', 'sem valor no Anexo 14')}); "
                    "ausência não é zero."
                )
            for chave in (
                "vs_bimestre_anterior",
                "vs_mesmo_bimestre_ano_anterior",
            ):
                variacao = minimo[chave]
                if "diferenca_pontos_percentuais" in variacao:
                    linhas.append(
                        "  - "
                        + _texto_variacao(
                            {
                                **variacao,
                                "indicador_nome": (
                                    f"Mínimo de {atual_minimo['minimo']} "
                                    "(% aplicado)"
                                ),
                            }
                        )
                        + "."
                    )
        limites = resposta["limites_lrf"]
        linhas += ["", "### Limites da LRF (RGF Anexo 06)", ""]
        rgf_atual = limites.get("atual")
        if rgf_atual and rgf_atual["entregue"]:
            linhas.append(
                f"- RGF mais recente encerrado até o fim do "
                f"bimestre: {rgf_atual['rotulo']}"
                + (
                    " (demonstrativo simplificado, semestral)"
                    if rgf_atual.get("simplificado")
                    else ""
                )
                + f". Pessoal: "
                f"{_percentual_texto(rgf_atual['pessoal_percentual_rcl'])} "
                "da RCL ajustada (limite máximo de "
                f"{_percentual_texto(rgf_atual['pessoal_limite_maximo_percentual'])}); "
                f"dívida consolidada líquida: "
                f"{_percentual_texto(rgf_atual['divida_percentual_rcl'])} "
                "da RCL ajustada."
            )
            for nome_limite in ("pessoal", "divida"):
                for chave in ("vs_periodo_anterior", "vs_mesmo_periodo_ano_anterior"):
                    variacao = limites[nome_limite][chave]
                    if "diferenca_pontos_percentuais" in variacao:
                        linhas.append(
                            "  - "
                            + _texto_variacao(
                                {
                                    **variacao,
                                    "indicador_nome": (
                                        "Pessoal/RCL"
                                        if nome_limite == "pessoal"
                                        else "Dívida/RCL"
                                    ),
                                }
                            )
                            + "."
                        )
        else:
            linhas.append(
                "- Sem RGF entregue encerrado até o fim do "
                "bimestre no extrato: nenhum percentual de limite "
                "é apresentado; ausência não é zero."
            )
        comparacao = resposta["comparacao_cidades_mesmo_porte"]
        linhas += ["", "### Cidades do mesmo porte (mediana, sem ranking)", ""]
        if comparacao.get("comparavel"):
            denominador = comparacao["denominador"]
            partes = [
                f"{item['indicador_nome']}: mediana de "
                f"{_reais(item['mediana_pares'])}"
                for item in comparacao["indicadores"]
                if not item["mediana_recusada"]
            ]
            linhas.append(
                "- No mesmo exercício e bimestre, entre cidades de "
                f"porte parecido ({denominador.get('pares_incluidos')} "
                "pares incluídos de "
                f"{denominador.get('pares_tentados')} tentados), a "
                "mediana foi: " + "; ".join(partes)
                + ". Mediana não é ranking de gestão."
            )
        else:
            linhas.append(
                "- Mediana de pares indisponível ou recusada neste "
                "recorte: "
                + "; ".join(comparacao.get("motivos_recusa") or [])
                + "."
            )

    roteiro = resposta["roteiro_controle_social_bimestral"]
    linhas += ["", "### Roteiro bimestral de controle social", ""]
    for passo in roteiro["passos"]:
        linhas.append(f"- {passo}")
    if roteiro["perguntas_sugeridas"]:
        linhas += ["", "**Perguntas para levar à gestão** "
                   "(ponto a esclarecer, sem acusação):", ""]
        for pergunta in roteiro["perguntas_sugeridas"]:
            linhas.append(
                f"{pergunta['ordem']}. {pergunta['pergunta']} "
                f"Documento a pedir: {pergunta['documento_a_pedir']}"
            )
    linhas += [
        "",
        "> Fonte: SICONFI (Secretaria do Tesouro Nacional), dados "
        "autodeclarados pelo ente; não é auditoria. Percentual de "
        "mínimo em bimestre intermediário é acompanhamento, não "
        "fechamento do ano. Comparação com o ano anterior é em "
        "valores nominais, sem correção monetária.",
        "",
        f"Página dos projetos: <{LINK_VITRINE}>",
        f"Projeto: <{LINK_PROJETO}>",
    ]
    markdown = "\n".join(linhas) + "\n"

    cartao_linhas = [
        titulo,
        f"Bimestres: {atual['rotulo']} × {anterior['rotulo']} × "
        f"{ano_anterior['rotulo']}.",
    ]
    if not resposta["entregue"]:
        cartao_linhas.append(
            f"O RREO do {atual['rotulo']} ainda não consta "
            "entregue no extrato do SICONFI: sem número do "
            "bimestre, e ausência não é 'sem mudança'."
        )
    else:
        destaques = [
            item
            for item in resposta["maiores_variacoes"]
            if item["comparacao"] == "mesmo_bimestre_ano_anterior"
        ][:3] or resposta["maiores_variacoes"][:3]
        if destaques:
            cartao_linhas += [
                f"- {_texto_variacao(item)}." for item in destaques
            ]
        else:
            cartao_linhas.append(
                "Nenhuma variação percentual calculável neste "
                "recorte; isso não é 'sem mudança'."
            )
        eventos_destaque = [
            evento
            for evento in resposta["eventos_do_periodo"]
            if evento["tipo_evento"]
            in ("retificacao", "ausencia_apos_prazo_referencia")
            or (evento.get("atraso_dias") or 0) > 0
        ]
        if eventos_destaque:
            cartao_linhas.append(
                "Entregas: " + eventos_destaque[-1]["leitura"]
            )
    cartao_linhas += [
        "Fonte: SICONFI (Tesouro Nacional), dado autodeclarado "
        "pelo ente; não é auditoria. Variação é fato a perguntar, "
        "não conclusão.",
        f"Página dos projetos: {LINK_VITRINE}",
        f"Projeto aberto: {LINK_PROJETO}",
    ]
    cartao = "\n".join(cartao_linhas)

    saida = io.StringIO()
    escritor = csv.writer(saida, lineterminator="\n")
    escritor.writerow(
        [
            "indicador", "comparacao", "valor_atual", "valor_base",
            "base_exercicio", "base_bimestre_ou_periodo",
            "diferenca_absoluta", "diferenca_percentual",
            "diferenca_pontos_percentuais", "comparavel",
            "motivos_recusa_ou_omissao", "fonte",
        ]
    )

    def linha_csv(nome: str, variacao: dict[str, Any], fonte: str) -> None:
        base = variacao.get("base") or {}
        escritor.writerow(
            [
                nome,
                variacao["comparacao"],
                "" if variacao.get("valor_atual") is None else variacao["valor_atual"],
                "" if variacao.get("valor_base") is None else variacao["valor_base"],
                base.get("exercicio", ""),
                base.get("bimestre", base.get("periodo", "")),
                variacao.get("diferenca_absoluta", ""),
                variacao.get("diferenca_percentual", ""),
                variacao.get("diferenca_pontos_percentuais", ""),
                "true" if variacao["comparavel"] else "false",
                "; ".join(
                    variacao.get("motivos_recusa")
                    or (
                        [variacao["percentual_omitido_motivo"]]
                        if variacao.get("percentual_omitido_motivo")
                        else []
                    )
                ),
                fonte,
            ]
        )

    for indicador in resposta["indicadores"]:
        for chave in (
            "vs_bimestre_anterior",
            "vs_mesmo_bimestre_ano_anterior",
        ):
            linha_csv(
                indicador["indicador_nome"],
                indicador[chave],
                indicador["fonte_anexo"],
            )
    for funcao in resposta["despesa_por_funcao"]:
        for chave in (
            "vs_bimestre_anterior",
            "vs_mesmo_bimestre_ano_anterior",
        ):
            linha_csv(
                f"Despesa liquidada — {funcao['funcao']}",
                funcao[chave],
                "SICONFI, RREO Anexo 02",
            )
    for minimo in resposta["minimos_educacao_saude"]:
        for chave in (
            "vs_bimestre_anterior",
            "vs_mesmo_bimestre_ano_anterior",
        ):
            linha_csv(
                f"Mínimo de {minimo['atual']['minimo']} (% aplicado)",
                minimo[chave],
                "SICONFI, RREO Anexo 14",
            )
    for nome_limite, rotulo_limite in (
        ("pessoal", "Pessoal/RCL (%)"),
        ("divida", "Dívida/RCL (%)"),
    ):
        for chave in ("vs_periodo_anterior", "vs_mesmo_periodo_ano_anterior"):
            linha_csv(
                rotulo_limite,
                resposta["limites_lrf"][nome_limite][chave],
                "SICONFI, RGF Anexo 06",
            )
    return markdown, cartao, saida.getvalue()


def o_que_mudou_no_bimestre(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    incluir_pares: bool = True,
    abrangencia: str = "uf",
    limite_pares: int = 10,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """O que mudou no bimestre: linha do tempo fiscal citável.

    Compara o bimestre entregue (o mais recente, sem ano/bimestre)
    com o bimestre anterior e com o mesmo bimestre do ano anterior:
    receita e despesa acumuladas, despesa por função, saúde e
    educação por habitante, mínimos só do Anexo 14 e limites da LRF
    do RGF mais recente encerrado até o fim do bimestre, com os
    eventos de entrega/atraso/retificação do extrato, a mediana de
    cidades do mesmo porte no bimestre atual (``incluir_pares``,
    custo declarado), linha do tempo em Markdown, cartão
    compartilhável e roteiro bimestral de controle social ligado à
    pauta de audiência. Ausência nunca vira zero nem "sem mudança";
    percentual omitido com base zero, negativa ou não comparável;
    nenhuma afirmação de irregularidade.
    """
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    if bimestre and not 1 <= bimestre <= 6:
        return {
            "erro": "Bimestre fora do intervalo: use de 1 a 6 (ou 0 para o último entregue).",
            "fonte": montar_fonte(),
        }
    if ano and ano > hoje.year:
        return {
            "erro": f"Exercício {ano} ainda não começou; o ano corrente é {hoje.year}.",
            "fonte": montar_fonte(),
        }
    if incluir_pares and not 1 <= int(limite_pares) <= 20:
        return {
            "erro": "Limite de pares fora do intervalo: use de 1 a 20 (padrão 10).",
            "fonte": montar_fonte(),
        }
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    prep = _preparar_rreo(cliente, ente, ano, bimestre, hoje)
    ano_atual = prep["ano"]
    bimestre_atual = prep["bimestre"]
    ano_ant, bimestre_ant = _bimestre_anterior(ano_atual, bimestre_atual)
    entregue = bool(prep["situacao"]["entregue"])
    falhas: list[str] = []

    entregas_por_ano: dict[int, list[dict[str, Any]]] = {}
    for ano_extrato in (ano_atual, ano_atual - 1, ano_atual - 2):
        try:
            entregas_por_ano[ano_extrato] = _entregas_executivo(
                cliente, ente, ano_extrato
            )
        except ErroFonte as exc:
            entregas_por_ano[ano_extrato] = []
            falhas.append(
                f"Extrato de entregas de {ano_extrato} indisponível: {exc}"
            )

    foto_atual = _foto_bimestre(
        cliente, ente, ano_atual, bimestre_atual,
        entregas_por_ano[ano_atual], hoje, falhas,
        coletar_numeros=entregue,
    )
    foto_anterior = _foto_bimestre(
        cliente, ente, ano_ant, bimestre_ant,
        entregas_por_ano[ano_ant], hoje, falhas,
        coletar_numeros=entregue,
    )
    foto_ano_anterior = _foto_bimestre(
        cliente, ente, ano_atual - 1, bimestre_atual,
        entregas_por_ano[ano_atual - 1], hoje, falhas,
        coletar_numeros=entregue,
    )

    # ---- eventos: RREO do mesmo bimestre do ano anterior até o atual,
    # mais os períodos do RGF usados nos limites.
    eventos: list[dict[str, Any]] = []
    sequencia: list[tuple[int, int]] = []
    ano_seq, bim_seq = ano_atual - 1, bimestre_atual
    while (ano_seq, bim_seq) != (ano_atual, bimestre_atual):
        sequencia.append((ano_seq, bim_seq))
        ano_seq, bim_seq = (
            (ano_seq, bim_seq + 1) if bim_seq < 6 else (ano_seq + 1, 1)
        )
    sequencia.append((ano_atual, bimestre_atual))
    for ano_ev, bim_ev in sequencia:
        eventos.append(
            _evento_entrega(
                "RREO", ano_ev, bim_ev, "B",
                entregas_por_ano[ano_ev], hoje,
            )
        )

    # ---- limites da LRF: RGF mais recente encerrado até o fim do
    # bimestre, o período anterior a ele e o mesmo período do ano
    # anterior a ele. Simplificado/semestral vem do extrato.
    fim_bimestre = _fim_do_periodo(ano_atual, "B", bimestre_atual)
    candidatos_rgf: list[tuple[dt.date, int, int, str]] = []
    for ano_rgf in (ano_atual, ano_atual - 1):
        _tipo_rgf, periodicidade_rgf, periodos_rgf = _tipo_e_periodos(
            entregas_por_ano[ano_rgf], "RGF"
        )
        for periodo_rgf in periodos_rgf:
            fim_rgf = _fim_do_periodo(ano_rgf, periodicidade_rgf, periodo_rgf)
            if fim_rgf <= fim_bimestre:
                candidatos_rgf.append(
                    (fim_rgf, ano_rgf, periodo_rgf, periodicidade_rgf)
                )
    foto_rgf_atual = foto_rgf_anterior = foto_rgf_ano_anterior = None
    if candidatos_rgf:
        _fim, ano_rgf_atual, periodo_rgf_atual, periodicidade_atual = max(
            candidatos_rgf
        )
        foto_rgf_atual = _foto_rgf(
            cliente, ente, ano_rgf_atual, periodo_rgf_atual,
            periodicidade_atual, entregas_por_ano[ano_rgf_atual],
            hoje, falhas, coletar_numeros=entregue,
        )
        max_periodo = 2 if periodicidade_atual == "S" else 3
        if periodo_rgf_atual > 1:
            ano_prev, periodo_prev = ano_rgf_atual, periodo_rgf_atual - 1
        else:
            ano_prev, periodo_prev = ano_rgf_atual - 1, max_periodo
        foto_rgf_anterior = _foto_rgf(
            cliente, ente, ano_prev, periodo_prev,
            periodicidade_atual, entregas_por_ano[ano_prev],
            hoje, falhas, coletar_numeros=entregue,
        )
        foto_rgf_ano_anterior = _foto_rgf(
            cliente, ente, ano_rgf_atual - 1, periodo_rgf_atual,
            periodicidade_atual,
            entregas_por_ano[ano_rgf_atual - 1],
            hoje, falhas, coletar_numeros=entregue,
        )
        vistos_rgf: set[tuple[int, int]] = set()
        for foto_rgf in (
            foto_rgf_ano_anterior,
            foto_rgf_anterior,
            foto_rgf_atual,
        ):
            chave_rgf = (foto_rgf["exercicio"], foto_rgf["periodo"])
            if chave_rgf in vistos_rgf:
                continue
            vistos_rgf.add(chave_rgf)
            eventos.append(
                _evento_entrega(
                    "RGF", foto_rgf["exercicio"], foto_rgf["periodo"],
                    foto_rgf["periodicidade"],
                    entregas_por_ano[foto_rgf["exercicio"]], hoje,
                )
            )
    eventos.sort(
        key=lambda e: (e["fim_do_periodo"], 0 if e["relatorio"] == "RREO" else 1)
    )

    def foto_publica(foto: dict[str, Any]) -> dict[str, Any]:
        return {
            chave: foto[chave]
            for chave in (
                "exercicio", "bimestre", "rotulo", "periodo",
                "entregue", "situacao", "data_entrega",
                "prazo_referencia", "atraso_dias",
                "tipo_demonstrativo", "simplificado", "populacao",
                "populacao_origem",
            )
        }

    def foto_rgf_publica(
        foto: dict[str, Any] | None,
    ) -> dict[str, Any] | None:
        if foto is None:
            return None
        return {
            chave: foto.get(chave)
            for chave in (
                "exercicio", "periodo", "periodicidade", "rotulo",
                "entregue", "situacao", "data_entrega",
                "prazo_referencia", "atraso_dias",
                "tipo_demonstrativo", "simplificado",
                "pessoal_percentual_rcl",
                "pessoal_limite_maximo_percentual",
                "pessoal_limite_prudencial_percentual",
                "pessoal_limite_alerta_percentual",
                "pessoal_situacao", "divida_percentual_rcl",
                "divida_limite_percentual", "divida_situacao",
                "motivo_indisponivel",
            )
        }

    # ---- indicadores principais
    def por_habitante(
        foto: dict[str, Any], funcao: str
    ) -> float | None:
        return _per_capita(
            foto["funcoes_liquidadas"].get(funcao), foto["populacao"]
        )

    especificacoes = [
        (
            "receita_arrecadada",
            "Receita arrecadada acumulada",
            "R$ acumulados de janeiro até o bimestre",
            "SICONFI, RREO Anexo 01",
            lambda f: f["receita_arrecadada"],
            True,
        ),
        (
            "despesa_liquidada",
            "Despesa liquidada acumulada",
            "R$ acumulados de janeiro até o bimestre (gasto "
            "reconhecido; liquidado não é pago)",
            "SICONFI, RREO Anexo 01",
            lambda f: f["despesa_liquidada"],
            True,
        ),
        (
            "saude_por_habitante",
            "Saúde liquidada por habitante",
            "R$ por habitante acumulados de janeiro até o "
            "bimestre (população do próprio relatório)",
            "SICONFI, RREO Anexo 02",
            lambda f: por_habitante(f, "Saúde"),
            False,
        ),
        (
            "educacao_por_habitante",
            "Educação liquidada por habitante",
            "R$ por habitante acumulados de janeiro até o "
            "bimestre (população do próprio relatório)",
            "SICONFI, RREO Anexo 02",
            lambda f: por_habitante(f, "Educação"),
            False,
        ),
    ]
    indicadores: list[dict[str, Any]] = []
    for chave, nome_ind, unidade, fonte_anexo, extrair, com_incremento in (
        especificacoes
    ):
        valor_atual = extrair(foto_atual) if entregue else None
        indicador: dict[str, Any] = {
            "chave": chave,
            "indicador_nome": nome_ind,
            "unidade": unidade,
            "fonte_anexo": fonte_anexo,
            "valor_atual": valor_atual,
            "vs_bimestre_anterior": _variacao_bimestre(
                valor_atual, foto_atual,
                extrair(foto_anterior) if entregue else None,
                foto_anterior, comparacao="bimestre_anterior",
            ),
            "vs_mesmo_bimestre_ano_anterior": _variacao_bimestre(
                valor_atual, foto_atual,
                extrair(foto_ano_anterior) if entregue else None,
                foto_ano_anterior,
                comparacao="mesmo_bimestre_ano_anterior",
            ),
        }
        if chave.endswith("por_habitante"):
            indicador["populacao_atual"] = foto_atual["populacao"]
            indicador["populacao_origem"] = foto_atual["populacao_origem"]
            if entregue and valor_atual is None:
                indicador["motivo_indisponivel"] = (
                    foto_atual["motivos_indisponivel"].get("funcoes")
                    or "função sem valor liquidado ou sem população "
                    "confiável do exercício: por habitante recusado, "
                    "nunca estimado nem zero"
                )
        if com_incremento:
            indicador["incremento_no_bimestre"] = _incremento_no_bimestre(
                valor_atual, foto_atual,
                extrair(foto_anterior) if entregue else None,
                foto_anterior,
            )
        indicadores.append(indicador)

    # ---- despesa por função (todas as presentes em algum período)
    nomes_funcoes: list[str] = []
    for foto in (foto_atual, foto_anterior, foto_ano_anterior):
        for nome_funcao in foto["funcoes_liquidadas"]:
            if nome_funcao not in nomes_funcoes:
                nomes_funcoes.append(nome_funcao)
    despesa_por_funcao: list[dict[str, Any]] = []
    for nome_funcao in nomes_funcoes:
        valor_atual_f = (
            foto_atual["funcoes_liquidadas"].get(nome_funcao)
            if entregue
            else None
        )
        despesa_por_funcao.append(
            {
                "codigo": anexos.CODIGO_FUNCAO.get(nome_funcao),
                "funcao": nome_funcao,
                "liquidada_atual": valor_atual_f,
                "liquidada_por_habitante_atual": _per_capita(
                    valor_atual_f, foto_atual["populacao"]
                ),
                "vs_bimestre_anterior": _variacao_bimestre(
                    valor_atual_f, foto_atual,
                    foto_anterior["funcoes_liquidadas"].get(nome_funcao)
                    if entregue
                    else None,
                    foto_anterior, comparacao="bimestre_anterior",
                ),
                "vs_mesmo_bimestre_ano_anterior": _variacao_bimestre(
                    valor_atual_f, foto_atual,
                    foto_ano_anterior["funcoes_liquidadas"].get(nome_funcao)
                    if entregue
                    else None,
                    foto_ano_anterior,
                    comparacao="mesmo_bimestre_ano_anterior",
                ),
                "incremento_no_bimestre": _incremento_no_bimestre(
                    valor_atual_f, foto_atual,
                    foto_anterior["funcoes_liquidadas"].get(nome_funcao)
                    if entregue
                    else None,
                    foto_anterior,
                ),
            }
        )
    despesa_por_funcao.sort(
        key=lambda f: (
            f["liquidada_atual"] if f["liquidada_atual"] is not None else -1
        ),
        reverse=True,
    )
    funcoes_sem_registro = [
        nome
        for _codigo, nome in anexos.FUNCOES
        if nome not in nomes_funcoes
    ]

    # ---- maiores variações percentuais, base sempre explícita
    candidatas: list[dict[str, Any]] = []
    for indicador in indicadores:
        for chave_comp in (
            "vs_bimestre_anterior",
            "vs_mesmo_bimestre_ano_anterior",
        ):
            variacao = indicador[chave_comp]
            if "diferenca_percentual" in variacao:
                candidatas.append(
                    {
                        "indicador": indicador["chave"],
                        "indicador_nome": indicador["indicador_nome"],
                        "unidade": indicador["unidade"],
                        **variacao,
                    }
                )
    for funcao in despesa_por_funcao:
        for chave_comp in (
            "vs_bimestre_anterior",
            "vs_mesmo_bimestre_ano_anterior",
        ):
            variacao = funcao[chave_comp]
            if "diferenca_percentual" in variacao:
                candidatas.append(
                    {
                        "indicador": f"funcao_{_normalizar(funcao['funcao']).replace(' ', '_')}",
                        "indicador_nome": (
                            f"Despesa liquidada — {funcao['funcao']}"
                        ),
                        "unidade": "R$ acumulados de janeiro até o bimestre",
                        **variacao,
                    }
                )
    # Maiores variações preferem a comparação de acumulados do mesmo
    # tamanho (mesmo bimestre do ano anterior): contra o bimestre
    # anterior, o percentual do acumulado carrega o efeito mecânico
    # de dois meses a mais. Sem base do ano anterior comparável, vale
    # a comparação com o bimestre anterior, declarada em cada item.
    candidatas_ano_anterior = [
        v for v in candidatas
        if v["comparacao"] == "mesmo_bimestre_ano_anterior"
    ]
    candidatas = candidatas_ano_anterior or candidatas
    candidatas.sort(key=lambda v: -abs(v["diferenca_percentual"]))
    maiores_variacoes = candidatas[:5]
    for item in maiores_variacoes:
        item["leitura"] = (
            item["leitura"]
            + " Base pequena infla percentual: confira o valor "
            "da base e a diferença absoluta antes de citar."
        )

    # ---- mínimos só do Anexo 14, variação em pontos percentuais
    minimos_saida: list[dict[str, Any]] = []
    for indice, minimo_atual in enumerate(foto_atual["minimos"]):
        minimo_anterior = foto_anterior["minimos"][indice]
        minimo_ano_anterior = foto_ano_anterior["minimos"][indice]
        minimos_saida.append(
            {
                "chave": minimo_atual["chave"],
                "atual": minimo_atual,
                "vs_bimestre_anterior": _variacao_bimestre(
                    minimo_atual.get("percentual_aplicado_ate_bimestre")
                    if entregue
                    else None,
                    foto_atual,
                    minimo_anterior.get("percentual_aplicado_ate_bimestre")
                    if entregue
                    else None,
                    foto_anterior,
                    comparacao="bimestre_anterior",
                    em_pontos_percentuais=True,
                ),
                "vs_mesmo_bimestre_ano_anterior": _variacao_bimestre(
                    minimo_atual.get("percentual_aplicado_ate_bimestre")
                    if entregue
                    else None,
                    foto_atual,
                    minimo_ano_anterior.get(
                        "percentual_aplicado_ate_bimestre"
                    )
                    if entregue
                    else None,
                    foto_ano_anterior,
                    comparacao="mesmo_bimestre_ano_anterior",
                    em_pontos_percentuais=True,
                ),
                "leitura_fechamento": (
                    "Mínimo é do exercício inteiro e só consta no "
                    "RREO Anexo 14: percentual de bimestre "
                    "intermediário é acompanhamento, nunca "
                    "fechamento do ano."
                    if bimestre_atual < 6
                    else "No 6º bimestre o percentual do Anexo 14 "
                    "é o do exercício fechado, segundo o relatório "
                    "vigente."
                ),
            }
        )

    limites_saida: dict[str, Any] = {
        "atual": foto_rgf_publica(foto_rgf_atual),
        "periodo_anterior": foto_rgf_publica(foto_rgf_anterior),
        "mesmo_periodo_ano_anterior": foto_rgf_publica(
            foto_rgf_ano_anterior
        ),
        "pessoal": {
            "vs_periodo_anterior": _variacao_rgf(
                foto_rgf_atual["pessoal_percentual_rcl"]
                if foto_rgf_atual and entregue
                else None,
                foto_rgf_atual if entregue else None,
                foto_rgf_anterior["pessoal_percentual_rcl"]
                if foto_rgf_anterior and entregue
                else None,
                foto_rgf_anterior,
                comparacao="periodo_anterior",
            ),
            "vs_mesmo_periodo_ano_anterior": _variacao_rgf(
                foto_rgf_atual["pessoal_percentual_rcl"]
                if foto_rgf_atual and entregue
                else None,
                foto_rgf_atual if entregue else None,
                foto_rgf_ano_anterior["pessoal_percentual_rcl"]
                if foto_rgf_ano_anterior and entregue
                else None,
                foto_rgf_ano_anterior,
                comparacao="mesmo_periodo_ano_anterior",
            ),
        },
        "divida": {
            "vs_periodo_anterior": _variacao_rgf(
                foto_rgf_atual["divida_percentual_rcl"]
                if foto_rgf_atual and entregue
                else None,
                foto_rgf_atual if entregue else None,
                foto_rgf_anterior["divida_percentual_rcl"]
                if foto_rgf_anterior and entregue
                else None,
                foto_rgf_anterior,
                comparacao="periodo_anterior",
            ),
            "vs_mesmo_periodo_ano_anterior": _variacao_rgf(
                foto_rgf_atual["divida_percentual_rcl"]
                if foto_rgf_atual and entregue
                else None,
                foto_rgf_atual if entregue else None,
                foto_rgf_ano_anterior["divida_percentual_rcl"]
                if foto_rgf_ano_anterior and entregue
                else None,
                foto_rgf_ano_anterior,
                comparacao="mesmo_periodo_ano_anterior",
            ),
        },
        "leitura": (
            "Limites do RGF Anexo 06 mais recente encerrado até o "
            "fim do bimestre (quadrimestral; semestral no "
            "demonstrativo simplificado de município pequeno), "
            "percentuais sobre a RCL ajustada calculados pela "
            "fonte. Percentual no meio do exercício não é o "
            "resultado final do ano."
        ),
    }
    if foto_rgf_atual is None:
        limites_saida["motivo_indisponivel"] = (
            "nenhum RGF entregue encerrado até o fim do bimestre "
            "consta no extrato dos exercícios consultados: "
            "percentual de limite indisponível, nunca zero"
        )

    # ---- mediana de pares no bimestre atual (base do cartão)
    if not entregue:
        comparacao_pares: dict[str, Any] = {
            "comparavel": False,
            "motivos_recusa": [
                "bimestre atual não entregue pelo ente: sem número "
                "da cidade, nenhuma mediana é calculada"
            ],
        }
    elif incluir_pares:
        comparacao_pares = _comparacao_cartao(
            cliente, ente, ano_atual, bimestre_atual, abrangencia,
            int(limite_pares), hoje, falhas,
        )
    else:
        comparacao_pares = {
            "comparavel": False,
            "motivos_recusa": [
                "comparação com cidades parecidas não pedida "
                "(incluir_pares=false); nenhuma mediana é apresentada"
            ],
        }

    # ---- roteiro bimestral de controle social, ligado à pauta
    orgao = "a prefeitura" if ente["esfera"] == "M" else "o governo"
    perguntas: list[dict[str, Any]] = []

    def sugerir(tema: str, pergunta: str, por_que: str, documento: str) -> None:
        if len(perguntas) < 5:
            perguntas.append(
                {
                    "ordem": len(perguntas) + 1,
                    "tema": tema,
                    "pergunta": pergunta,
                    "por_que_perguntar": por_que,
                    "documento_a_pedir": documento,
                    "ligacao_pauta_audiencia": (
                        "Levar para a pauta_audiencia_publica do "
                        "mesmo ente e bimestre: lá a pergunta ganha "
                        "evidência, comparação justa e documento a "
                        "pedir no formato de audiência."
                    ),
                    "ponto_a_esclarecer": True,
                }
            )

    for evento in eventos:
        if evento["tipo_evento"] == "ausencia_apos_prazo_referencia":
            sugerir(
                "entregas_e_transparencia",
                f"Quando {orgao} vai entregar e publicar o "
                f"{evento['relatorio']} do {evento['rotulo']}, e "
                "qual é o cronograma até lá?",
                "Sem a entrega, não há número oficial do período "
                "para acompanhar; ausência não é zero.",
                "Extrato de entregas atualizado, cronograma de "
                "entrega/publicação e justificativa do atraso, se "
                "houver.",
            )
            break
    for evento in eventos:
        if evento["tipo_evento"] == "retificacao":
            sugerir(
                "entregas_e_transparencia",
                f"O que mudou na retificação do {evento['relatorio']} "
                f"do {evento['rotulo']}, e quais números a "
                "população deve usar agora?",
                "Retificação muda o número vigente; quem "
                "acompanhou a versão anterior precisa saber o que "
                "foi corrigido.",
                "Relatório retificado com o demonstrativo das "
                "contas alteradas e a justificativa da retificação.",
            )
            break
    for item in maiores_variacoes[:2]:
        sugerir(
            "maior_variacao",
            f"O que explica a variação de "
            f"{item['indicador_nome'].lower()} no "
            f"{foto_atual['rotulo']} contra o "
            f"{item['base']['rotulo']} "
            f"({_texto_variacao(item)})?",
            "Variação é fato a perguntar, não conclusão: pode "
            "ser calendário de repasses, obra concentrada, "
            "retificação ou mudança de política pública.",
            "Relatório de execução do bimestre com a memória de "
            "cálculo da conta e os empenhos/liquidações que "
            "compõem a variação.",
        )
    for minimo in minimos_saida:
        atual_minimo = minimo["atual"]
        aplicado = atual_minimo.get("percentual_aplicado_ate_bimestre")
        minimo_pct = atual_minimo.get("percentual_minimo_exercicio")
        if (
            atual_minimo["disponivel"]
            and aplicado is not None
            and minimo_pct is not None
            and aplicado < minimo_pct
        ):
            if bimestre_atual == 6:
                pergunta_minimo = (
                    f"Por que o mínimo de "
                    f"{atual_minimo['minimo'].lower()} fechou o "
                    f"exercício em {_percentual_texto(aplicado)} "
                    f"aplicado no Anexo 14, abaixo dos "
                    f"{_percentual_texto(minimo_pct)} do ano, e "
                    "qual é o plano de correção para o próximo "
                    "exercício?"
                )
                por_que_minimo = (
                    "No 6º bimestre o percentual do Anexo 14 é o "
                    "do exercício fechado, segundo o relatório "
                    "vigente; a pergunta pede a explicação e o "
                    "plano, sem concluir irregularidade."
                )
            else:
                pergunta_minimo = (
                    f"Como {orgao} pretende alcançar o mínimo de "
                    f"{atual_minimo['minimo'].lower()} do exercício "
                    f"({_percentual_texto(minimo_pct)}), se até o "
                    f"{foto_atual['rotulo']} o Anexo 14 registra "
                    f"{_percentual_texto(aplicado)} aplicado?"
                )
                por_que_minimo = (
                    "O mínimo é do exercício inteiro: o número do "
                    "bimestre é acompanhamento e pede o plano de "
                    "fechamento, sem concluir descumprimento."
                )
            sugerir(
                "minimos_educacao_saude",
                pergunta_minimo,
                por_que_minimo,
                "Demonstrativo do mínimo (Anexo 14) com a base de "
                "cálculo e o plano de aplicação até dezembro.",
            )
            break
    if (
        foto_rgf_atual
        and foto_rgf_atual["entregue"]
        and foto_rgf_atual.get("pessoal_situacao")
        in (
            "na_faixa_de_alerta",
            "acima_do_limite_prudencial",
            "acima_do_limite_maximo",
        )
    ):
        fechamento_rgf = (
            foto_rgf_atual["periodo"]
            == (2 if foto_rgf_atual["periodicidade"] == "S" else 3)
        )
        sugerir(
            "limites_lrf",
            "Qual é a trajetória prevista da despesa com pessoal "
            f"({_percentual_texto(foto_rgf_atual['pessoal_percentual_rcl'])} "
            "da RCL ajustada no "
            f"{foto_rgf_atual['rotulo']}) "
            + (
                "e quais medidas estão previstas para o próximo "
                "exercício?"
                if fechamento_rgf
                else "até o fechamento do exercício?"
            ),
            "Faixa de alerta e prudencial são marcos de "
            "acompanhamento da LRF, não acusação; a pergunta é "
            "pela trajetória e pelas medidas previstas.",
            "RGF Anexo 06 do período e relatório de medidas de "
            "adequação, se houver.",
        )
    if not entregue and not perguntas:
        sugerir(
            "entregas_e_transparencia",
            f"Quando {orgao} vai entregar o RREO do "
            f"{foto_atual['rotulo']} e publicar os números do "
            "bimestre?",
            "Sem entrega registrada no extrato, nenhum número "
            "do bimestre pode ser acompanhado.",
            "Extrato de entregas atualizado e cronograma de "
            "entrega/publicação.",
        )

    roteiro = {
        "passos": [
            "A cada bimestre, confira primeiro o extrato de "
            "entregas (eventos_do_periodo): entrega, atraso frente "
            "ao prazo de referência e retificação decidem se há "
            "número para acompanhar.",
            "Compare o acumulado do bimestre com o anterior "
            "(incremento dos dois meses) e com o mesmo bimestre "
            "do ano anterior (acumulados do mesmo tamanho, "
            "valores nominais), sempre com a base explícita.",
            "Escolha até duas maiores variações e transforme em "
            "pergunta com documento a pedir; variação é fato a "
            "perguntar, nunca conclusão de irregularidade.",
            "Leve as perguntas para a pauta_audiencia_publica do "
            "mesmo ente e bimestre antes da audiência, sessão da "
            "Câmara ou reunião de conselho, e guarde a "
            "linha_do_tempo_markdown como registro citável do "
            "bimestre.",
            "Repita no próximo bimestre e confira se a resposta "
            "da gestão se confirmou nos números seguintes; "
            "retificação muda o número vigente e deve ser "
            "registrada.",
        ],
        "perguntas_sugeridas": perguntas,
        "leitura": (
            "Roteiro de acompanhamento recorrente: as perguntas "
            "são pontos a esclarecer, sem acusação. Sem sinal "
            "relevante neste recorte, a lista de perguntas vem "
            "vazia e declarada — isso não prova que está tudo "
            "certo."
            if not perguntas
            else "Roteiro de acompanhamento recorrente: as "
            "perguntas são pontos a esclarecer, sem acusação, "
            "ligadas à pauta de audiência do mesmo bimestre."
        ),
    }

    demonstrativo = {
        "rreo_tipo": foto_atual["tipo_demonstrativo"],
        "rgf_tipo": (
            foto_rgf_atual["tipo_demonstrativo"] if foto_rgf_atual else None
        ),
        "rgf_periodicidade": (
            foto_rgf_atual["periodicidade"] if foto_rgf_atual else None
        ),
        "simplificado": bool(
            foto_atual["simplificado"]
            or (foto_rgf_atual and foto_rgf_atual["simplificado"])
        ),
        "leitura": (
            "Tipo e periodicidade vêm do extrato de entregas; "
            "município pequeno entrega demonstrativo "
            "simplificado, com RGF semestral e menos anexos — no "
            "simplificado o Anexo 14 pode voltar vazio e os "
            "mínimos ficam indisponíveis declarados, nunca zero."
        ),
    }

    alertas: list[str] = [
        "Valores acumulados de janeiro até cada bimestre, "
        "autodeclarados pelo ente ao SICONFI; não é auditoria "
        "nem tempo real.",
        "Variação é fato a perguntar, não conclusão de "
        "irregularidade; ausência de entrega ou de dado nunca "
        "vira zero nem 'sem mudança'.",
    ]
    if not entregue:
        alertas.append(
            f"RREO do {foto_atual['rotulo']} sem entrega "
            "registrada no extrato "
            f"({foto_atual['situacao']}): nenhum número fiscal "
            "do bimestre é apresentado."
        )
    if foto_atual["situacao"] == "retificado":
        alertas.append(
            "O RREO do bimestre atual foi retificado em "
            f"{foto_atual['data_entrega']}; os valores são os da "
            "versão vigente na fonte."
        )
    if demonstrativo["simplificado"]:
        alertas.append(
            "Demonstrativo simplificado (município pequeno): "
            "RGF semestral e Anexo 14 podendo voltar vazio; "
            "comparação com ente de demonstrativo padrão "
            "precisa declarar essa diferença."
        )
    if ano_atual == hoje.year and bimestre_atual < 6:
        alertas.append(
            "Exercício em andamento: percentuais de mínimo e de "
            "limite até este bimestre são acompanhamento, não o "
            "fechamento do ano."
        )

    metodo = (
        "Extrato de entregas decide o estado de cada período "
        "antes de qualquer número. RREO Anexos 01 (receita e "
        "despesa acumuladas), 02 (despesa por função e saúde/"
        "educação por habitante, população do próprio relatório) "
        "e 14 (mínimos de educação/FUNDEB/saúde, só dele) do "
        "bimestre atual, do anterior e do mesmo bimestre do ano "
        "anterior; RGF Anexo 06 mais recente encerrado até o fim "
        "do bimestre, o anterior a ele e o mesmo período do ano "
        "anterior. Percentual só com base positiva e recorte "
        "comparável; indicador percentual varia em pontos. "
        "Mediana de cidades do mesmo porte só no bimestre atual, "
        "quando pedida. Nenhum servidor irmão é chamado; o "
        "cruzamento com Portal, Escola e Preço na Bomba é "
        "sugerido pelo código IBGE."
    )
    resposta: dict[str, Any] = {
        "ente": ente,
        "exercicio": ano_atual,
        "bimestre": bimestre_atual,
        "periodo": _periodo_comum(ano_atual, bimestre_atual),
        "entregue": entregue,
        "titulo": f"O que mudou no bimestre — {ente['nome']}",
        "populacao": foto_atual["populacao"],
        "populacao_origem": foto_atual["populacao_origem"],
        "demonstrativo": demonstrativo,
        "periodos_comparados": {
            "atual": foto_publica(foto_atual),
            "bimestre_anterior": foto_publica(foto_anterior),
            "mesmo_bimestre_ano_anterior": foto_publica(foto_ano_anterior),
        },
        "eventos_do_periodo": eventos,
        "indicadores": indicadores,
        "despesa_por_funcao": despesa_por_funcao,
        "funcoes_sem_registro_nos_periodos": funcoes_sem_registro,
        "maiores_variacoes": maiores_variacoes,
        "criterio_maiores_variacoes": (
            "Cinco maiores variações percentuais em módulo contra "
            "o mesmo bimestre do ano anterior (acumulados do mesmo "
            "tamanho, valores nominais); sem essa base comparável, "
            "contra o bimestre anterior, com a comparação "
            "declarada em cada item. Base e denominador sempre "
            "explícitos; base pequena infla percentual."
        ),
        "minimos_educacao_saude": minimos_saida,
        "limites_lrf": limites_saida,
        "comparacao_cidades_mesmo_porte": comparacao_pares,
        "roteiro_controle_social_bimestral": roteiro,
        "custo_de_chamadas": {
            "sem_pares": (
                "Extrato de entregas de três exercícios e, com o "
                "bimestre atual entregue, até 9 leituras de anexo "
                "do RREO (3 bimestres × Anexos 01, 02 e 14) e até "
                "3 do RGF Anexo 06, com cache longo no processo; "
                "sem entrega do bimestre atual, nenhum anexo é "
                "consultado."
            ),
            "com_pares": (
                "incluir_pares=true soma a coleta de cidades do "
                "mesmo porte no bimestre atual: lista de entes "
                "(cache de 24 horas), a cidade e até "
                f"{int(limite_pares) + 10} pares tentados "
                f"(limite_pares={int(limite_pares)}, teto de 20 "
                "incluídos), cada um com até 4 consultas "
                "(extrato, Anexos 01 e 02 do RREO e RGF Anexo "
                "06), concorrência limitada e cache longo. "
                "incluir_pares=false pula essa coleta."
            ),
        },
        "alertas": alertas,
        "fonte": montar_fonte(
            exercicio=ano_atual,
            periodo=(
                f"{foto_atual['rotulo']} comparado com "
                f"{foto_anterior['rotulo']} e "
                f"{foto_ano_anterior['rotulo']}"
            ),
            metodo=metodo,
            consultas=list(
                {
                    str(sorted(consulta.items()))
                    if isinstance(consulta, dict)
                    else str(consulta): consulta
                    for consulta in cliente.trilha
                }.values()
            ),
            entrega=(
                {
                    "relatorio": foto_atual["entrega"].get("entregavel"),
                    "instituicao": foto_atual["entrega"].get("instituicao"),
                    "status": foto_atual["entrega"].get("status"),
                    "data_status": foto_atual["entrega"].get("data_status"),
                    "tipo_relatorio": foto_atual["entrega"].get(
                        "tipo_relatorio"
                    ),
                }
                if foto_atual.get("entrega")
                else None
            ),
            falhas=falhas or None,
        ),
    }
    if not entregue:
        resposta["situacao"] = foto_atual["situacao"]
        resposta["periodos_entregues"] = foto_atual[
            "periodos_entregues_no_exercicio"
        ]
    if len(ente["codigo_ibge"]) == 7:
        resposta["cruzamento_sugerido"] = cruzamento_sugerido(
            ente["codigo_ibge"]
        )

    motivos_parcial: list[str] = list(falhas)
    if entregue:
        if not foto_anterior["entregue"]:
            motivos_parcial.append(
                f"bimestre anterior ({foto_anterior['rotulo']}) "
                "sem entrega registrada: comparação recusada"
            )
        if not foto_ano_anterior["entregue"]:
            motivos_parcial.append(
                "mesmo bimestre do ano anterior "
                f"({foto_ano_anterior['rotulo']}) sem entrega "
                "registrada: comparação recusada"
            )
        for minimo in minimos_saida:
            if not minimo["atual"]["disponivel"]:
                motivos_parcial.append(
                    f"mínimo de {minimo['atual']['minimo']} "
                    "indisponível no Anexo 14 do bimestre atual"
                )
        if foto_rgf_atual is None or not foto_rgf_atual["entregue"]:
            motivos_parcial.append(
                "limites da LRF indisponíveis: sem RGF entregue "
                "encerrado até o fim do bimestre"
            )
        if (
            incluir_pares
            and ente["esfera"] == "M"
            and not comparacao_pares.get("comparavel")
        ):
            motivos_parcial.append(
                "comparação com cidades do mesmo porte recusada "
                "ou indisponível"
            )
    motivos_parcial = list(dict.fromkeys(motivos_parcial))
    if motivos_parcial:
        resposta["parcial"] = True
        resposta["parcial_motivos"] = motivos_parcial
    if falhas:
        resposta["falhas_parciais"] = falhas

    markdown, cartao, csv_variacoes = _textos_bimestre(resposta)
    resposta["linha_do_tempo_markdown"] = markdown
    resposta["cartao_compartilhavel"] = cartao
    resposta["variacoes_csv"] = csv_variacoes
    resposta["ressalvas"] = [
        "Linha do tempo descritiva para controle social, não "
        "denúncia nem peça jurídica: variação é fato a "
        "perguntar.",
        "Dado autodeclarado pelo ente ao SICONFI; não é "
        "auditoria nem tempo real, e retificação pode mudar o "
        "número.",
        "Valores acumulados até o bimestre; mínimo e limite em "
        "bimestre intermediário são acompanhamento, não "
        "fechamento do ano.",
        "Comparação com o ano anterior em valores nominais, sem "
        "correção monetária; base pequena infla percentual.",
        "Mediana de pares pareia só por população, no mesmo "
        "exercício e bimestre; não é ranking de gestão.",
        "Prazo de entrega é referência declarada (30 dias após "
        "o período); a linha do tempo não promete prazo legal "
        "exato além do que a fonte sustenta.",
    ]
    return resposta

# ------------------------------------------------- simulador do orçamento
#
# Orçamento participativo em linguagem simples (issue #15): a pessoa
# propõe mover pontos percentuais da participação de cada função na
# despesa liquidada exceto intra-orçamentárias do bimestre entregue
# (RREO Anexo 02) e recebe o envelope em reais e por habitante, com o
# total constante — simulação não cria dinheiro. Os mínimos de
# educação/saúde são só os do Anexo 14, cuja base (receitas de
# impostos, FUNDEB) não é o total da despesa por função: o efeito é
# estimado sobre a base implícita do próprio Anexo 14 (valor apurado
# dividido pelo percentual aplicado declarado), na premissa declarada
# de que cada real movido na função conta integralmente para o
# mínimo. Na redução essa premissa é conservadora (se parte do corte
# viesse de despesa que não conta, o percentual real ficaria acima do
# hipotético); no reforço ela é um teto otimista. Hipótese que fecha
# o exercício abaixo do mínimo é recusada com motivo, sem número
# maquiado; em bimestre intermediário o mínimo é do ano inteiro,
# então o resultado é acompanhamento com a compensação estimada, não
# recusa de fechamento. O FUNDEB (remuneração dos profissionais) não
# é verificável a partir da função Educação e isso é declarado.
# Limites da LRF vêm do RGF Anexo 06 mais recente encerrado até o fim
# do bimestre: mover entre funções não muda o total nem determina a
# natureza da despesa (pessoal é natureza, não função), então o
# efeito sobre pessoal/dívida é indeterminado e declarado — nunca um
# percentual inventado. Tudo rotulado como simulação hipotética sobre
# dado autodeclarado, sem prometer viabilidade administrativa nem
# recomendar gestão ou voto.

_FUNCOES_OBRIGATORIAS_SIMULADOR = {
    "Legislativa": (
        "é despesa de outro poder, com autonomia própria; reduzir "
        "essa função por hipótese não é decisão do Executivo sozinho"
    ),
    "Judiciária": (
        "é despesa de outro poder, com autonomia própria"
    ),
    "Previdência Social": (
        "inclui benefícios previdenciários obrigatórios, que não se "
        "cortam por simples remanejamento"
    ),
    "Encargos Especiais": (
        "inclui serviço da dívida e outras obrigações; reduzir o "
        "envelope não reduz a dívida nem os juros devidos"
    ),
}


def _parse_movimentos(
    movimentos: Any,
) -> tuple[dict[str, float], str | None]:
    """Movimentos 'Função:+2' em pontos percentuais, validados.

    Aceita lista de textos (``["Saúde:+2", "Urbanismo:-2"]``), texto
    único separado por ``;`` e vírgula decimal. A função precisa ser
    uma das 28 oficiais (acento é opcional); repetida, soma. O
    envelope precisa fechar: a soma das variações é zero, a menos de
    resíduo de arredondamento de 0,01 ponto percentual.
    """
    if movimentos is None:
        itens: list[Any] = []
    elif isinstance(movimentos, str):
        itens = [parte for parte in movimentos.replace("\n", ";").split(";")]
    elif isinstance(movimentos, (list, tuple)):
        itens = list(movimentos)
    else:
        itens = [movimentos]
    por_nome = {_normalizar(nome): nome for _codigo, nome in anexos.FUNCOES}
    agregados: dict[str, float] = {}
    for item in itens:
        if isinstance(item, dict):
            item = (
                f"{item.get('funcao', '')}:"
                f"{item.get('pontos_percentuais', item.get('variacao', ''))}"
            )
        texto = str(item or "").strip()
        if not texto:
            continue
        separador = ":" if ":" in texto else ("=" if "=" in texto else "")
        if not separador:
            return {}, (
                f"Movimento sem formato reconhecido: {texto!r}. Use "
                "'Função:+2' ou 'Função:-1,5' (pontos percentuais da "
                "participação na despesa liquidada do período)."
            )
        nome_bruto, valor_bruto = texto.split(separador, 1)
        nome = por_nome.get(_normalizar(nome_bruto))
        if nome is None:
            return {}, (
                f"Função desconhecida: {nome_bruto.strip()!r}. Use uma "
                "das 28 funções oficiais (ex.: Saúde, Educação, "
                "Urbanismo, Transporte, Administração, Encargos "
                "Especiais); subfunção não entra na simulação."
            )
        valor_texto = _normalizar(valor_bruto)
        for sufixo in ("pontos percentuais", "ponto percentual", "pp", "%"):
            if valor_texto.endswith(sufixo):
                valor_texto = valor_texto[: -len(sufixo)].strip()
                break
        try:
            pontos = float(valor_texto.replace(",", "."))
        except ValueError:
            return {}, (
                f"Variação não numérica em {texto!r}: informe pontos "
                "percentuais com sinal, como +2 ou -1,5."
            )
        if not math.isfinite(pontos) or abs(pontos) > 100:
            return {}, (
                f"Variação fora do intervalo em {texto!r}: use entre "
                "-100 e +100 pontos percentuais."
            )
        agregados[nome] = round(agregados.get(nome, 0.0) + pontos, 6)
    agregados = {nome: pp for nome, pp in agregados.items() if pp != 0}
    if not agregados:
        return {}, (
            "Informe os movimentos da simulação, como "
            "['Saúde:+2', 'Urbanismo:-2']: pontos percentuais da "
            "participação de cada função na despesa liquidada do "
            "bimestre, somando zero (o total não muda)."
        )
    soma = round(sum(agregados.values()), 6)
    if abs(soma) > 0.01:
        return {}, (
            "O envelope não fecha: as variações somam "
            f"{soma:+.2f} pontos percentuais e precisam somar zero — "
            "a simulação move dinheiro entre áreas, não cria nem "
            "apaga despesa. Ajuste os movimentos para reforço e "
            "redução se compensarem."
        )
    return agregados, None


def _textos_simulador(
    resposta: dict[str, Any],
) -> tuple[list[str], str, str, str]:
    """Resumo em frases, cartão compartilhável, Markdown e CSV."""
    ente = resposta["ente"]
    onde = f"{ente['nome']}/{ente['uf']}" if ente.get("uf") else str(ente["nome"])
    periodo = _periodo_comum(resposta["exercicio"], resposta["bimestre"])
    titulo = f"Simulação hipotética do orçamento de {onde}"
    frases: list[str] = []
    linhas: list[str] = [
        titulo,
        f"Período da base: {periodo}.",
        "SIMULAÇÃO HIPOTÉTICA sobre dado declarado pelo próprio "
        "ente ao SICONFI: não é proposta oficial, não promete "
        "viabilidade e não recomenda gestão nem voto.",
    ]
    if not resposta.get("entregue"):
        frase = (
            f"{onde} não tem o RREO deste período entregue no "
            "extrato, então nenhuma simulação é calculada — "
            "ausência não é zero."
        )
        frases.append(frase)
        linhas.append(frase)
    elif resposta.get("simulacao_recusada"):
        frase = (
            "Simulação RECUSADA: "
            + " ".join(resposta.get("motivos_recusa") or [])
        )
        frases.append(frase)
        linhas.append(frase)
        for area in resposta.get("areas") or []:
            if area.get("variacao_reais") is not None:
                linhas.append(
                    f"{area['funcao']}: pedido de "
                    f"{area['variacao_pontos_percentuais']:+.2f} "
                    "pontos percentuais "
                    f"({_reais(area['variacao_reais'])} no envelope), "
                    "não aplicado por causa da recusa acima."
                    .replace(".", ",", 1)
                )
    else:
        base = resposta["base_simulacao"]
        frase = (
            f"Base: despesa liquidada exceto intra-orçamentárias "
            f"de {_reais(base['total_liquidada_exceto_intra'])} no "
            f"período"
            + (
                f" ({_reais(base['total_por_habitante'])} por "
                f"habitante, população de "
                f"{_inteiro_texto(resposta.get('populacao'))} "
                "declarada no relatório)"
                if base.get("total_por_habitante") is not None
                else " (sem população confiável: por habitante "
                "recusado, nunca estimado)"
            )
            + ". O total não muda na hipótese; só a repartição "
            "entre áreas."
        )
        frases.append(frase)
        linhas.append(frase)
        for area in resposta.get("areas") or []:
            sinal = "+" if area["variacao_reais"] >= 0 else "-"
            frase = (
                f"{area['funcao']}: "
                f"{area['variacao_pontos_percentuais']:+.2f} pontos "
                "percentuais de participação, "
                f"{sinal}{_reais(abs(area['variacao_reais']))} no "
                "período"
                + (
                    f" ({sinal}"
                    f"{_reais(abs(area['variacao_por_habitante']))} "
                    "por habitante)"
                    if area.get("variacao_por_habitante") is not None
                    else ""
                )
                + f"; sairia de {_reais(area['liquidada_antes'])} "
                f"para {_reais(area['liquidada_depois_hipotetica'])} "
                "na hipótese."
            ).replace(".", ",", 1)
            frases.append(frase)
            linhas.append(frase)
        for minimo in resposta.get("minimos_educacao_saude") or []:
            if minimo.get("percentual_aplicado_hipotetico") is not None:
                linhas.append(
                    f"Mínimo de {minimo['minimo']}: de "
                    f"{_percentual_texto(minimo['percentual_aplicado_antes'])} "
                    "aplicado para "
                    f"{_percentual_texto(minimo['percentual_aplicado_hipotetico'])} "
                    "na hipótese (mínimo do exercício: "
                    f"{_percentual_texto(minimo['percentual_minimo_exercicio'])}; "
                    "base e percentual do Anexo 14, premissa "
                    "declarada na resposta completa)."
                )
            else:
                linhas.append(
                    f"Mínimo de {minimo['minimo']}: efeito não "
                    "verificável neste recorte "
                    f"({minimo.get('motivo_nao_verificavel', 'sem base no Anexo 14')}); "
                    "ausência não é zero."
                )
        limites = resposta.get("limites_lrf") or {}
        rgf = limites.get("rgf") or {}
        if limites.get("verificado"):
            linhas.append(
                f"Limites da LRF ({rgf.get('rotulo')}): pessoal em "
                f"{_percentual_texto(rgf.get('pessoal_percentual_rcl'))} "
                "da RCL ajustada (máximo "
                f"{_percentual_texto(rgf.get('pessoal_limite_maximo_percentual'))}); "
                "mover entre funções não determina a despesa com "
                "pessoal, então o efeito é indeterminado e "
                "declarado, não calculado."
            )
        else:
            linhas.append(
                "Limites da LRF: não verificados neste recorte "
                f"({limites.get('motivo_indisponivel', 'RGF indisponível')}); "
                "ausência não é zero."
            )
    ressalva = (
        "Fonte: SICONFI (Secretaria do Tesouro Nacional), RREO "
        f"Anexos 02 e 14 do {resposta['bimestre']}º bimestre de "
        f"{resposta['exercicio']} e RGF Anexo 06, dados declarados "
        "pelo próprio ente; não é auditoria nem tempo real. "
        "Mínimo constitucional é do exercício inteiro."
    )
    linhas.append(ressalva)
    linhas.append(f"Simulação gerada com o projeto aberto: {LINK_PROJETO}")
    compartilhável = "\n".join(linhas)
    markdown_linhas = [f"## {titulo}", "", f"**Período da base:** {periodo}.", ""]
    markdown_linhas += [f"- {linha}" for linha in linhas[2:-2]]
    markdown_linhas += ["", f"> {ressalva}", "", f"Projeto: <{LINK_PROJETO}>"]

    saida_csv = io.StringIO()
    escritor = csv.writer(saida_csv, lineterminator="\n")
    escritor.writerow([
        "funcao", "codigo", "variacao_pontos_percentuais",
        "liquidada_antes", "participacao_antes_percentual",
        "variacao_reais", "variacao_por_habitante",
        "liquidada_depois_hipotetica",
        "participacao_depois_percentual", "por_habitante_antes",
        "por_habitante_depois_hipotetico", "simulacao_recusada",
    ])
    for area in resposta.get("areas") or []:
        escritor.writerow([
            area.get("funcao"), area.get("codigo"),
            area.get("variacao_pontos_percentuais"),
            area.get("liquidada_antes"),
            area.get("participacao_antes_percentual"),
            area.get("variacao_reais"),
            area.get("variacao_por_habitante"),
            area.get("liquidada_depois_hipotetica"),
            area.get("participacao_depois_percentual"),
            area.get("por_habitante_antes"),
            area.get("por_habitante_depois_hipotetico"),
            str(bool(resposta.get("simulacao_recusada"))).lower(),
        ])
    return frases, compartilhável, "\n".join(markdown_linhas) + "\n", saida_csv.getvalue()


def simulador_orcamento_cidadao(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    movimentos: Any = None,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Simulador cidadão: mover pontos percentuais entre áreas.

    ``movimentos`` como ``["Saúde:+2", "Urbanismo:-2"]``: variação em
    pontos percentuais da participação de cada função na despesa
    liquidada exceto intra-orçamentárias do bimestre entregue
    (extrato decide), somando zero. Devolve envelope em reais e por
    habitante, efeito estimado sobre os mínimos de educação/saúde do
    Anexo 14 (premissa declarada; hipótese que fecha o exercício
    abaixo do mínimo é recusada com motivo), limites da LRF do RGF
    mais recente encerrado até o fim do bimestre com efeito
    indeterminado declarado, cartão compartilhável rotulado como
    simulação hipotética e roteiro para audiência pública. Sem
    proposta oficial, previsão de arrecadação ou recomendação.
    """
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    if bimestre and not 1 <= bimestre <= 6:
        return {
            "erro": "Bimestre fora do intervalo: use de 1 a 6 (ou 0 para o último entregue).",
            "fonte": montar_fonte(),
        }
    if ano and ano > hoje.year:
        return {
            "erro": f"Exercício {ano} ainda não começou; o ano corrente é {hoje.year}.",
            "fonte": montar_fonte(),
        }
    pedidos, erro_movimentos = _parse_movimentos(movimentos)
    if erro_movimentos:
        return {"erro": erro_movimentos, "fonte": montar_fonte()}
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    prep = _preparar_rreo(cliente, ente, ano, bimestre, hoje)
    metodo = (
        "Simulação hipotética sobre a despesa liquidada exceto "
        "intra-orçamentárias do RREO Anexo 02 do bimestre confirmado "
        "no extrato de entregas: cada movimento é variação em pontos "
        "percentuais da participação da função nesse total, somando "
        "zero, com população do próprio relatório para o por "
        "habitante. Mínimos de educação/saúde só do Anexo 14, com "
        "efeito estimado sobre a base implícita do anexo (valor "
        "apurado sobre o percentual aplicado declarado) na premissa "
        "de que cada real movido na função conta integralmente para "
        "o mínimo — conservadora na redução, teto otimista no "
        "reforço; FUNDEB não é verificável a partir da função. "
        "Limites da LRF do RGF Anexo 06 mais recente encerrado até "
        "o fim do bimestre, com efeito indeterminado declarado "
        "(função não determina natureza da despesa). Hipótese sobre "
        "dado autodeclarado: não é proposta oficial nem promete "
        "viabilidade administrativa."
    )
    movimentos_pedidos = [
        {"funcao": funcao, "variacao_pontos_percentuais": pp}
        for funcao, pp in pedidos.items()
    ]
    if not prep["situacao"]["entregue"]:
        resposta = _resposta_nao_entregue(ente, prep, "RREO", cliente, metodo)
        resposta["titulo"] = (
            f"Simulação hipotética do orçamento de {ente['nome']}"
        )
        resposta["periodo"] = _periodo_comum(prep["ano"], prep["bimestre"])
        resposta["hipotese"] = True
        resposta["movimentos_pedidos"] = movimentos_pedidos
        resposta["simulacao_recusada"] = True
        resposta["motivos_recusa"] = [
            "bimestre sem entrega registrada no extrato: sem base "
            "entregue, nenhuma simulação é calculada e ausência "
            "não é zero"
        ]
        resposta["areas"] = []
        resposta["roteiro_audiencia_publica"] = [{
            "ordem": 1,
            "pergunta": (
                "Quando o relatório deste bimestre será entregue e "
                "publicado, para a população poder simular e "
                "acompanhar as prioridades do orçamento?"
            ),
            "por_que_perguntar": (
                "Sem a entrega, não há número oficial do período; "
                "ausência não é zero."
            ),
            "documento_a_pedir": (
                "Extrato de entregas atualizado e cronograma de "
                "entrega/publicação do RREO."
            ),
            "ponto_a_esclarecer": True,
        }]
        frases, compartilhável, markdown, csv_texto = _textos_simulador(resposta)
        resposta["resumo_em_portugues_comum"] = frases
        resposta["cartao_compartilhavel"] = compartilhável
        resposta["simulacao_markdown"] = markdown
        resposta["movimentos_csv"] = csv_texto
        resposta["ressalvas"] = [
            "Simulação hipotética sobre dado autodeclarado; sem "
            "entrega registrada, nenhum número fiscal é apresentado.",
        ]
        return resposta

    codigo = int(ente["codigo_ibge"])
    falhas: list[str] = []
    anexos_lidos: dict[str, list[dict[str, Any]]] = {}
    motivos_anexo: dict[str, str | None] = {}
    for chave, anexo, rotulo in (
        ("funcoes", anexos.ANEXO_RREO_FUNCAO, "Anexo 02 (despesa por função)"),
        ("resumo", anexos.ANEXO_RREO_RESUMO, "Anexo 14 (mínimos)"),
    ):
        try:
            anexos_lidos[chave] = cliente.rreo(
                codigo, prep["ano"], prep["bimestre"],
                prep["tipo_demonstrativo"], anexo,
            )
            motivos_anexo[chave] = None
            if not anexos_lidos[chave]:
                motivos_anexo[chave] = (
                    f"o extrato registra a entrega, mas o {rotulo} "
                    "voltou vazio na API: número indisponível, nunca zero"
                )
                falhas.append(f"{rotulo} vazio na API para o período entregue.")
        except ErroFonte as exc:
            anexos_lidos[chave] = []
            motivos_anexo[chave] = f"{rotulo} indisponível na fonte ({exc})"
            falhas.append(f"{rotulo} indisponível: {exc}")
    funcao_linhas = anexos_lidos["funcoes"]
    resumo = anexos_lidos["resumo"]

    periodo_nome = f"{prep['bimestre']}º bimestre de {prep['ano']}"
    resposta = _base_resposta(ente, prep, cliente, metodo, periodo_nome, falhas)
    alertas: list[str] = resposta["alertas"]
    resposta["bimestre"] = prep["bimestre"]
    resposta["periodo"] = _periodo_comum(prep["ano"], prep["bimestre"])
    resposta["tipo_demonstrativo"] = prep["tipo_demonstrativo"]
    resposta["titulo"] = f"Simulação hipotética do orçamento de {ente['nome']}"
    resposta["hipotese"] = True
    resposta["rotulo"] = (
        "SIMULAÇÃO HIPOTÉTICA sobre dado autodeclarado pelo ente: "
        "não é proposta oficial de orçamento, não promete "
        "viabilidade administrativa e não recomenda gestão nem voto."
    )
    resposta["movimentos_pedidos"] = movimentos_pedidos

    populacao, populacao_origem = _populacao_das_linhas(
        funcao_linhas + resumo, ente, prep["ano"], alertas
    )
    resposta["populacao"] = populacao
    resposta["populacao_origem"] = populacao_origem

    funcoes, total, sem_registro = _funcoes_do_anexo02(funcao_linhas)
    motivos_recusa: list[str] = []
    verificacoes: list[dict[str, Any]] = []

    def verificar(nome_verificacao: str, resultado: str, detalhe: str) -> None:
        verificacoes.append({
            "verificacao": nome_verificacao,
            "resultado": resultado,
            "detalhe": detalhe,
        })

    soma_funcoes = (
        round(sum(
            f["liquidada"] for f in funcoes.values()
            if f["liquidada"] is not None
        ), 2)
        if funcoes and all(
            f["liquidada"] is not None for f in funcoes.values()
        )
        else None
    )
    diferenca_soma = (
        round(soma_funcoes - total, 2)
        if soma_funcoes is not None and total is not None
        else None
    )
    base_comparavel = True
    if motivos_anexo["funcoes"] or not funcoes:
        base_comparavel = False
        motivos_recusa.append(
            "base não comparável: "
            + (motivos_anexo["funcoes"] or "Anexo 02 sem funções no período entregue")
            + "; nenhuma simulação é calculada sobre ausência"
        )
    elif total is None or total <= 0:
        base_comparavel = False
        motivos_recusa.append(
            "base não comparável: total da despesa liquidada exceto "
            "intra-orçamentárias ausente ou não positivo no Anexo "
            "02 entregue; participação e envelope recusados, nunca "
            "zero"
        )
    elif diferenca_soma is not None and abs(diferenca_soma) > 1.0:
        base_comparavel = False
        motivos_recusa.append(
            "base não comparável: a soma das funções liquidadas do "
            f"Anexo 02 ({_reais(soma_funcoes)}) diverge do total "
            f"exceto intra-orçamentárias declarado ({_reais(total)}) "
            f"em {_reais(diferenca_soma)}; simulação recusada até a "
            "base conferir, sem correção silenciosa"
        )
    verificar(
        "base_do_bimestre_entregue",
        "ok" if base_comparavel else "recusada",
        (
            f"RREO Anexo 02 do {periodo_nome}, confirmado no extrato; "
            "total e soma das funções conferem dentro de R$ 1,00."
            if base_comparavel
            else motivos_recusa[-1]
        ),
    )
    resposta["base_simulacao"] = {
        "descricao": (
            "despesa liquidada exceto intra-orçamentárias, "
            "acumulada até o bimestre (gasto reconhecido; liquidado "
            "não é pago)"
        ),
        "fonte_anexo": "RREO Anexo 02 (despesa por função)",
        "exercicio": prep["ano"],
        "bimestre": prep["bimestre"],
        "periodo": resposta["periodo"],
        "total_liquidada_exceto_intra": total,
        "total_por_habitante": _per_capita(total, populacao),
        "populacao": populacao,
        "populacao_origem": populacao_origem,
        "soma_funcoes_liquidadas": soma_funcoes,
        "diferenca_soma_funcoes_total": diferenca_soma,
        "funcoes_sem_registro": sem_registro,
        "comparavel": base_comparavel,
    }

    areas: list[dict[str, Any]] = []
    delta_por_funcao: dict[str, float | None] = {}
    soma_pp = round(sum(pedidos.values()), 6)
    total_depois = None
    if base_comparavel:
        deltas: dict[str, float] = {}
        for funcao, pp in pedidos.items():
            registro = funcoes.get(funcao)
            if registro is None or registro["liquidada"] is None:
                motivos_recusa.append(
                    f"base não comparável: função {funcao} sem valor "
                    "liquidado no Anexo 02 entregue (ausência nunca "
                    "vira zero), então o movimento pedido para ela "
                    "não é calculável neste recorte"
                )
                delta_por_funcao[funcao] = None
                continue
            deltas[funcao] = round(pp / 100.0 * total, 2)
            delta_por_funcao[funcao] = deltas[funcao]
        if len(deltas) == len(pedidos):
            total_depois = round(total + sum(deltas.values()), 2)
            for funcao, pp in pedidos.items():
                antes = funcoes[funcao]["liquidada"]
                delta = deltas[funcao]
                depois = round(antes + delta, 2)
                if depois < -0.005:
                    motivos_recusa.append(
                        f"a redução pedida para {funcao} "
                        f"({pp:+.2f} pontos percentuais, "
                        f"{_reais(delta)}) supera o envelope atual "
                        f"da função ({_reais(antes)}): a área "
                        "ficaria negativa, o que não é envelope "
                        "possível nesta base".replace(".", ",", 1)
                    )
                areas.append({
                    "codigo": funcoes[funcao]["codigo"],
                    "funcao": funcao,
                    "variacao_pontos_percentuais": pp,
                    "liquidada_antes": antes,
                    "participacao_antes_percentual": _percentual(antes, total),
                    "variacao_reais": delta,
                    "variacao_por_habitante": _per_capita(delta, populacao),
                    "liquidada_depois_hipotetica": depois,
                    "participacao_depois_percentual": _percentual(
                        depois, total_depois
                    ),
                    "por_habitante_antes": _per_capita(antes, populacao),
                    "por_habitante_depois_hipotetico": _per_capita(
                        depois, populacao
                    ),
                })
            verificar(
                "envelope_fechado",
                "ok" if not motivos_recusa else "recusada",
                (
                    "Variações somam "
                    f"{soma_pp:+.2f} pontos percentuais (resíduo de "
                    "arredondamento declarado) e o total hipotético "
                    f"é {_reais(total_depois)} contra {_reais(total)} "
                    "da base: a simulação move, não cria despesa."
                    .replace(".", ",", 1)
                ),
            )
        else:
            verificar(
                "envelope_fechado", "recusada",
                "Função pedida sem valor na base entregue: envelope "
                "não calculado, nenhum número no lugar da ausência.",
            )
    resposta["areas"] = areas
    resposta["envelope"] = {
        "fechado": base_comparavel and len(areas) == len(pedidos),
        "soma_variacoes_pontos_percentuais": soma_pp,
        "residuo_arredondamento_pontos_percentuais": soma_pp,
        "total_antes": total,
        "total_depois_hipotetico": total_depois,
        "leitura": (
            "Pontos percentuais são da participação no total "
            "liquidado exceto intra-orçamentárias do período; "
            "valores em reais e por habitante arredondados ao "
            "centavo, com o resíduo declarado acima."
        ),
    }
    for funcao, pp in pedidos.items():
        if pp < 0 and funcao in _FUNCOES_OBRIGATORIAS_SIMULADOR:
            alertas.append(
                f"Reduzir {funcao} na hipótese esbarra num limite "
                "prático: "
                + _FUNCOES_OBRIGATORIAS_SIMULADOR[funcao]
                + ". A simulação mostra o envelope; não promete "
                "que o corte seja executável."
            )

    # ---- mínimos do Anexo 14 (só ele; base implícita declarada)
    funcao_do_minimo = {"educacao": "Educação", "saude": "Saúde"}
    minimos_saida: list[dict[str, Any]] = []
    for minimo in _minimos_cartao(resumo, prep["bimestre"], motivos_anexo["resumo"]):
        item = dict(minimo)
        chave = item["chave"]
        delta = (
            delta_por_funcao.get(funcao_do_minimo[chave])
            if chave in funcao_do_minimo
            else None
        )
        if delta is None and len(areas) == len(pedidos) and areas:
            # Função fora dos movimentos, com envelope calculado:
            # variação zero declarada, percentual hipotético é o
            # próprio percentual aplicado.
            delta = 0.0
        item["variacao_reais_na_funcao"] = delta
        item["premissa"] = (
            "cada real movido na função conta integralmente para o "
            "mínimo, sobre a base implícita do Anexo 14 (valor "
            "apurado dividido pelo percentual aplicado declarado); "
            "na prática nem toda despesa da função conta para o "
            "mínimo, então reforço é teto otimista e redução é "
            "estimativa conservadora"
        )
        if chave == "fundeb":
            item["verificavel"] = False
            item["percentual_aplicado_hipotetico"] = None
            item["motivo_nao_verificavel"] = (
                "o mínimo do FUNDEB é sobre a remuneração dos "
                "profissionais da educação básica, recorte que a "
                "função Educação do Anexo 02 não separa; efeito "
                "indeterminado, declarado e nunca estimado"
            )
            verificar(
                "minimo_fundeb", "indisponivel",
                item["motivo_nao_verificavel"] + ".",
            )
            minimos_saida.append(item)
            continue
        valor = item.get("valor_apurado")
        aplicado = item.get("percentual_aplicado_ate_bimestre")
        minimo_pct = item.get("percentual_minimo_exercicio")
        base_implicita = (
            round(valor / (aplicado / 100.0), 2)
            if valor is not None and aplicado is not None and aplicado > 0
            else None
        )
        item["base_implicita_anexo14"] = base_implicita
        item["base_descricao"] = (
            "receitas de impostos da base do mínimo, implícita no "
            "valor apurado e no percentual aplicado do Anexo 14; "
            "não é o total da despesa por função"
        )
        if (
            not item.get("disponivel")
            or valor is None
            or aplicado is None
            or minimo_pct is None
            or base_implicita is None
            or base_implicita <= 0
        ):
            item["verificavel"] = False
            item["percentual_aplicado_hipotetico"] = None
            item["motivo_nao_verificavel"] = (
                item.get("motivo_curto")
                or "valor, percentual aplicado ou mínimo ausente no "
                "Anexo 14 entregue: base do mínimo não comparável"
            )
            if delta is not None and delta < 0:
                motivos_recusa.append(
                    f"mínimo de {item['minimo']} não verificável "
                    f"neste recorte ({item['motivo_nao_verificavel']}) "
                    f"e a hipótese reduz {funcao_do_minimo[chave]}: "
                    "simulação recusada, porque não dá para "
                    "conferir o mínimo legal só com o Anexo 14 "
                    "indisponível — ausência nunca vira zero nem "
                    "aprovação"
                )
                verificar(
                    f"minimo_{chave}", "recusada", motivos_recusa[-1] + "."
                )
            else:
                verificar(
                    f"minimo_{chave}", "indisponivel",
                    item["motivo_nao_verificavel"]
                    + "; a hipótese não reduz essa área, então o "
                    "envelope sai com a verificação declarada "
                    "indisponível.",
                )
            minimos_saida.append(item)
            continue
        item["verificavel"] = True
        item["percentual_aplicado_antes"] = aplicado
        if delta is None:
            item["percentual_aplicado_hipotetico"] = None
            item["motivo_nao_verificavel"] = (
                "envelope da função não calculado nesta base; "
                "efeito sobre o mínimo não estimado"
            )
            verificar(
                f"minimo_{chave}", "indisponivel",
                item["motivo_nao_verificavel"] + ".",
            )
            minimos_saida.append(item)
            continue
        valor_hipotetico = round(valor + delta, 2)
        pct_hipotetico_bruto = 100.0 * valor_hipotetico / base_implicita
        item["valor_apurado_hipotetico"] = valor_hipotetico
        item["percentual_aplicado_hipotetico"] = round(pct_hipotetico_bruto, 2)
        item["variacao_pontos_percentuais_do_minimo"] = round(
            pct_hipotetico_bruto - aplicado, 2
        )
        if pct_hipotetico_bruto + 1e-9 >= minimo_pct:
            item["situacao_hipotetica"] = "acima_ou_no_minimo_na_hipotese"
            verificar(
                f"minimo_{chave}", "ok",
                f"{item['minimo']}: hipótese em "
                f"{_percentual_texto(item['percentual_aplicado_hipotetico'])} "
                f"contra mínimo de {_percentual_texto(minimo_pct)} "
                "do exercício (Anexo 14, premissa declarada).",
            )
        elif prep["bimestre"] == 6:
            item["situacao_hipotetica"] = "abaixo_do_minimo_no_exercicio_na_hipotese"
            ja_abaixo = aplicado < minimo_pct
            motivos_recusa.append(
                f"a hipótese fecha o exercício com "
                f"{_percentual_texto(item['percentual_aplicado_hipotetico'])} "
                f"aplicado em {item['minimo']}, abaixo do mínimo "
                f"de {_percentual_texto(minimo_pct)} do Anexo 14"
                + (
                    " (o percentual declarado já estava abaixo e a "
                    "hipótese não corrige)"
                    if ja_abaixo and delta >= 0
                    else " (o percentual declarado era "
                    f"{_percentual_texto(aplicado)})"
                )
                + ": simulação recusada, sem número maquiado; para "
                "viabilizar, o reforço precisaria ser maior ou a "
                "redução vir comprovadamente de despesa que não "
                "conta para o mínimo, o que esta base não separa"
            )
            verificar(
                f"minimo_{chave}", "recusada", motivos_recusa[-1] + "."
            )
        else:
            item["situacao_hipotetica"] = (
                "abaixo_do_minimo_ate_o_bimestre_na_hipotese"
            )
            item["compensacao_estimada_reais_sobre_base_atual"] = round(
                minimo_pct / 100.0 * base_implicita - valor_hipotetico, 2
            )
            alertas.append(
                f"Na hipótese, {item['minimo']} ficaria em "
                f"{_percentual_texto(item['percentual_aplicado_hipotetico'])} "
                "até este bimestre, abaixo do mínimo de "
                f"{_percentual_texto(minimo_pct)} do exercício "
                "inteiro (Anexo 14). Mínimo é do ano: fechar acima "
                "exigiria compensar cerca de "
                f"{_reais(item['compensacao_estimada_reais_sobre_base_atual'])} "
                "sobre a base atual até dezembro — base que ainda "
                "muda com a arrecadação, então é acompanhamento, "
                "não recusa de fechamento."
            )
            verificar(
                f"minimo_{chave}", "acompanhamento",
                alertas[-1],
            )
        minimos_saida.append(item)
    resposta["minimos_educacao_saude"] = minimos_saida

    # ---- limites da LRF: RGF mais recente encerrado até o bimestre
    entregas_por_ano: dict[int, list[dict[str, Any]]] = {}
    for ano_rgf in (prep["ano"], prep["ano"] - 1):
        try:
            entregas_por_ano[ano_rgf] = _entregas_executivo(
                cliente, ente, ano_rgf
            )
        except ErroFonte as exc:
            entregas_por_ano[ano_rgf] = []
            falhas.append(
                f"Extrato de entregas de {ano_rgf} (limites da LRF) "
                f"indisponível: {exc}"
            )
    fim_bimestre = _fim_do_periodo(prep["ano"], "B", prep["bimestre"])
    candidatos_rgf: list[tuple[dt.date, int, int, str]] = []
    for ano_rgf, entregas in entregas_por_ano.items():
        _tipo_rgf, periodicidade_rgf, periodos_rgf = _tipo_e_periodos(
            entregas, "RGF"
        )
        for periodo_rgf in periodos_rgf:
            fim_rgf = _fim_do_periodo(ano_rgf, periodicidade_rgf, periodo_rgf)
            if fim_rgf <= fim_bimestre:
                candidatos_rgf.append(
                    (fim_rgf, ano_rgf, periodo_rgf, periodicidade_rgf)
                )
    foto_rgf = None
    if candidatos_rgf:
        _fim, ano_rgf_atual, periodo_rgf_atual, periodicidade_atual = max(
            candidatos_rgf
        )
        foto_rgf = _foto_rgf(
            cliente, ente, ano_rgf_atual, periodo_rgf_atual,
            periodicidade_atual, entregas_por_ano[ano_rgf_atual],
            hoje, falhas, coletar_numeros=True,
        )
    rgf_publico = (
        {
            chave: foto_rgf.get(chave)
            for chave in (
                "exercicio", "periodo", "periodicidade", "rotulo",
                "entregue", "situacao", "data_entrega",
                "tipo_demonstrativo", "simplificado",
                "pessoal_percentual_rcl",
                "pessoal_limite_maximo_percentual",
                "pessoal_limite_prudencial_percentual",
                "pessoal_limite_alerta_percentual",
                "pessoal_situacao", "divida_percentual_rcl",
                "divida_limite_percentual", "divida_situacao",
                "motivo_indisponivel",
            )
        }
        if foto_rgf is not None
        else None
    )
    lrf_verificado = bool(
        foto_rgf
        and foto_rgf["entregue"]
        and foto_rgf.get("pessoal_percentual_rcl") is not None
    )
    limites_saida: dict[str, Any] = {
        "verificado": lrf_verificado,
        "rgf": rgf_publico,
        "fonte_anexo": "RGF Anexo 06 (limites já calculados pela fonte)",
        "efeito_da_simulacao": "indeterminado_declarado",
        "leitura": (
            "Mover pontos percentuais entre funções não muda a "
            "despesa total e não determina a natureza do gasto: "
            "despesa com pessoal é natureza (Anexo 01/RGF), não "
            "função, e dívida é estoque. Se o reforço virar "
            "contratação, o percentual de pessoal sobre a RCL "
            "ajustada pode subir; se virar custeio ou investimento, "
            "não. Por isso nenhum percentual hipotético de limite "
            "é calculado — o retrato vigente acima é a verificação, "
            "e a pergunta para a audiência é qual natureza o "
            "reforço teria."
        ),
    }
    if not lrf_verificado:
        limites_saida["motivo_indisponivel"] = (
            (foto_rgf or {}).get("motivo_indisponivel")
            or "nenhum RGF entregue encerrado até o fim do "
            "bimestre consta no extrato dos exercícios "
            "consultados: percentual de limite indisponível, "
            "nunca zero"
        )
        verificar(
            "limites_lrf", "indisponivel",
            limites_saida["motivo_indisponivel"] + ".",
        )
    else:
        verificar(
            "limites_lrf", "ok",
            f"RGF do {foto_rgf['rotulo']}: pessoal em "
            f"{_percentual_texto(foto_rgf['pessoal_percentual_rcl'])} "
            "da RCL ajustada, situação "
            f"{foto_rgf.get('pessoal_situacao')}; efeito da "
            "hipótese indeterminado e declarado.",
        )
        if foto_rgf.get("pessoal_situacao") in (
            "acima_do_limite_prudencial", "acima_do_limite_maximo",
        ):
            alertas.append(
                "Pessoal já está "
                + (
                    "acima do limite máximo"
                    if foto_rgf["pessoal_situacao"]
                    == "acima_do_limite_maximo"
                    else "acima do limite prudencial"
                )
                + f" da LRF no {foto_rgf['rotulo']} "
                f"({_percentual_texto(foto_rgf['pessoal_percentual_rcl'])} "
                "da RCL ajustada): reforço que virasse contratação "
                "esbarraria nas restrições da LRF, e a simulação "
                "não promete esse caminho."
            )
        elif foto_rgf.get("pessoal_situacao") == "na_faixa_de_alerta":
            alertas.append(
                "Pessoal está na faixa de alerta da LRF no "
                f"{foto_rgf['rotulo']} "
                f"({_percentual_texto(foto_rgf['pessoal_percentual_rcl'])} "
                "da RCL ajustada): reforço com contratação "
                "aproximaria o limite prudencial; a natureza do "
                "reforço é a pergunta a fazer."
            )
    resposta["limites_lrf"] = limites_saida
    resposta["verificacoes"] = verificacoes
    resposta["simulacao_recusada"] = bool(motivos_recusa)
    resposta["motivos_recusa"] = motivos_recusa
    for motivo in motivos_recusa:
        if motivo not in alertas:
            alertas.append("Simulação recusada: " + motivo + ".")
    if prep["ano"] == hoje.year and prep["bimestre"] < 6:
        alertas.append(
            "Exercício em andamento: a base é o acumulado até o "
            "bimestre, não o orçamento do ano inteiro; simular "
            "sobre ela é exercício de prioridade, não a LOA do "
            "próximo ano."
        )

    orgao = "a prefeitura" if ente["esfera"] == "M" else "o governo"
    roteiro: list[dict[str, Any]] = []

    def perguntar(pergunta: str, por_que: str, documento: str) -> None:
        roteiro.append({
            "ordem": len(roteiro) + 1,
            "pergunta": pergunta,
            "por_que_perguntar": por_que,
            "documento_a_pedir": documento,
            "ligacao_pauta_audiencia": (
                "Levar para a pauta_audiencia_publica do mesmo ente "
                "e bimestre, com a simulação anexada como hipótese "
                "da sociedade civil, não como proposta oficial."
            ),
            "ponto_a_esclarecer": True,
        })

    reforcos = [a for a in areas if a["variacao_reais"] > 0]
    reducoes = [a for a in areas if a["variacao_reais"] < 0]
    if motivos_recusa:
        perguntar(
            f"Esta hipótese foi recusada pelo mínimo legal ou pela "
            f"base ({motivos_recusa[0]}). Que desenho alternativo "
            f"{orgao} apresentaria para priorizar as mesmas áreas "
            "sem furar o mínimo?",
            "A recusa mostra o limite do desenho, não o fim da "
            "discussão de prioridades; a alternativa precisa vir "
            "com a memória de cálculo do mínimo.",
            "Demonstrativo do mínimo (Anexo 14) com a base de "
            "cálculo e estudo de remanejamento com fonte e destino.",
        )
    elif reforcos and reducoes:
        perguntar(
            "Se a prioridade fosse "
            + ", ".join(
                f"{a['funcao']} ({a['variacao_pontos_percentuais']:+.2f} "
                "pontos percentuais, "
                f"{_reais(a['variacao_reais'])} no período)"
                .replace(".", ",", 1)
                for a in reforcos
            )
            + ", financiado por "
            + ", ".join(
                f"{a['funcao']} ({_reais(a['variacao_reais'])})"
                for a in reducoes
            )
            + f", o que {orgao} conseguiria entregar a mais e o "
            "que deixaria de entregar, em serviço concreto?",
            "Envelope em reais não é serviço: a audiência precisa "
            "traduzir o remanejamento hipotético em entregas e "
            "perdas nomeadas, sem prometer viabilidade.",
            "Plano de aplicação por função/subfunção com metas "
            "físicas e o impacto declarado nas áreas reduzidas.",
        )
        perguntar(
            "O reforço hipotético seria despesa com pessoal, "
            "custeio ou investimento? Qual o efeito estimado no "
            "percentual de pessoal da LRF"
            + (
                f", hoje em "
                f"{_percentual_texto(foto_rgf['pessoal_percentual_rcl'])} "
                f"da RCL ajustada no {foto_rgf['rotulo']}?"
                if lrf_verificado
                else ", cujo RGF vigente não foi verificável neste "
                "recorte?"
            ),
            "Função não determina natureza: sem essa resposta, o "
            "efeito no limite de pessoal é indeterminado, como a "
            "simulação declara.",
            "Estimativa de impacto na despesa com pessoal e na "
            "RCL ajustada, com a natureza de cada reforço.",
        )
        for minimo in minimos_saida:
            if minimo.get("percentual_aplicado_hipotetico") is not None:
                perguntar(
                    f"Na hipótese, o mínimo de {minimo['minimo']} "
                    "ficaria em "
                    f"{_percentual_texto(minimo['percentual_aplicado_hipotetico'])} "
                    f"(mínimo de "
                    f"{_percentual_texto(minimo['percentual_minimo_exercicio'])} "
                    f"do exercício, Anexo 14). {orgao.capitalize()} "
                    "confirma essa memória de cálculo, incluindo o "
                    "que da função conta e o que não conta para o "
                    "mínimo?",
                    "A simulação usa a premissa declarada de que "
                    "cada real da função conta integralmente; a "
                    "conferência oficial separa o que conta.",
                    "Memória de cálculo do mínimo (Anexo 14) com a "
                    "base de receitas de impostos e as exclusões "
                    "aplicadas.",
                )
                break
    resposta["roteiro_audiencia_publica"] = roteiro
    resposta["ressalvas"] = [
        "Simulação hipotética sobre dado autodeclarado pelo ente "
        "ao SICONFI; não é proposta oficial de orçamento, previsão "
        "de arrecadação nem recomendação de gestão ou voto.",
        "Envelope sobre o acumulado liquidado até o bimestre "
        "entregue, não sobre a LOA do próximo exercício; crédito "
        "adicional, vinculação de receita e despesa obrigatória "
        "podem impedir o remanejamento desenhado.",
        "Mínimo constitucional é do exercício inteiro e só consta "
        "no Anexo 14; o efeito estimado usa premissa declarada e "
        "o FUNDEB não é verificável a partir da função.",
        "Limite da LRF é retrato do RGF vigente; o efeito da "
        "hipótese sobre pessoal e dívida é indeterminado sem a "
        "natureza do reforço.",
        "Valor por habitante maior ou menor não mede qualidade do "
        "serviço; prioridade é escolha pública, não conclusão do "
        "dado.",
    ]

    motivos_parcial: list[str] = list(falhas)
    if populacao is None:
        motivos_parcial.append(
            "valores por habitante recusados sem população confiável"
        )
    if not lrf_verificado:
        motivos_parcial.append("limites da LRF não verificados neste recorte")
    for minimo in minimos_saida:
        if not minimo.get("verificavel") and minimo["chave"] != "fundeb":
            motivos_parcial.append(
                f"mínimo de {minimo['minimo']} não verificável neste recorte"
            )
    motivos_parcial = list(dict.fromkeys(motivos_parcial))
    if motivos_parcial and not motivos_recusa:
        resposta["parcial"] = True
        resposta["parcial_motivos"] = motivos_parcial
    if falhas:
        resposta["falhas_parciais"] = falhas

    frases, compartilhável, markdown, csv_texto = _textos_simulador(resposta)
    resposta["resumo_em_portugues_comum"] = frases
    resposta["cartao_compartilhavel"] = compartilhável
    resposta["simulacao_markdown"] = markdown
    resposta["movimentos_csv"] = csv_texto
    return resposta


# ------------------------------------------- para onde foi cada real
#
# Despesa por natureza (issue #20): o par de de_onde_vem_cada_real.
# De cada R$ 100 de despesa liquidada exceto intra-orçamentárias do
# RREO Anexo 01, quanto foi para folha, custeio, investimento e
# dívida. Liquidada é a etapa em que o bem/serviço foi entregue e
# conferido; não é paga nem empenhada. Folha aqui é a natureza
# pessoal e encargos do Anexo 01, não a despesa com pessoal da LRF
# (RGF, 12 meses, com deduções e limite próprio, em limites_lrf):
# nenhum limite é calculado nesta ferramenta. Custeio não é
# desperdício e investimento liquidado no bimestre não é obra
# entregue. Inversões financeiras sem registro são declaradas e só
# entram quando declaradas; a conferência contra despesas de
# capital do mesmo anexo mostra se a ausência esconde valor.


def _composicao_para_onde_foi(
    balanco: list[dict[str, Any]], populacao: int | None
) -> dict[str, Any]:
    """Fatias de cada R$ 100 a partir da natureza da despesa (Anexo 01)."""
    coluna = anexos.COL_LIQUIDADA_ATE_BIMESTRE
    total = _valor(balanco, anexos.CONTA_DESPESA_EXCETO_INTRA, coluna)
    denominador_ok = total is not None and total > 0
    valores = {
        conta: _valor(balanco, conta, coluna)
        for _chave, _nome, contas, _exp in anexos.GRUPOS_DESPESA_NATUREZA
        for conta in contas
    }
    fatias: list[dict[str, Any]] = []
    motivos: list[str] = []
    if total is None:
        motivos.append(
            "despesa liquidada exceto intra-orçamentárias não consta "
            "no Anexo 01 deste período: sem denominador do mesmo "
            "recorte, nenhuma fatia de cada R$ 100 é calculada"
        )
    elif total <= 0:
        motivos.append(
            "despesa liquidada exceto intra-orçamentárias não "
            "positiva no período: fatia de cada R$ 100 não tem "
            "leitura, recusada"
        )
    for chave, nome, contas, explicacao in anexos.GRUPOS_DESPESA_NATUREZA:
        ausentes = [conta for conta in contas if valores[conta] is None]
        # Inversões financeiras são o componente opcional declarado:
        # sem registro, o investimento sai só com investimentos e a
        # ausência fica nomeada; qualquer outra conta ausente recusa
        # a fatia, sem tratar ausência como zero.
        opcionais_ausentes = [
            conta
            for conta in ausentes
            if conta == anexos.CONTA_INVERSOES_FINANCEIRAS
        ]
        recusadas = [conta for conta in ausentes if conta not in opcionais_ausentes]
        if recusadas:
            valor = None
        else:
            valor = round(
                sum(valores[conta] or 0.0 for conta in contas), 2
            )
        fatia: dict[str, Any] = {
            "fatia": chave,
            "nome": nome,
            "explicacao": explicacao,
            "componentes": contas,
            "valor": valor,
            "de_cada_100_reais": (
                _percentual(valor, total) if denominador_ok else None
            ),
            "percentual_do_total_exceto_intra": (
                _percentual(valor, total) if denominador_ok else None
            ),
            "por_habitante": _per_capita(valor, populacao),
            "disponivel": valor is not None and denominador_ok,
        }
        if opcionais_ausentes and valor is not None:
            fatia["componentes_sem_registro"] = opcionais_ausentes
            fatia["nota_componente_sem_registro"] = (
                "inversões financeiras sem registro no Anexo 01 do "
                "período: a fatia soma só investimentos declarados; "
                "a conferência contra despesas de capital mostra se "
                "a ausência esconde valor"
            )
        if recusadas:
            fatia["componentes_sem_registro"] = recusadas
            fatia["motivo_indisponivel"] = (
                "conta(s) sem registro no Anexo 01 do período ("
                + ", ".join(recusadas)
                + "): fatia recusada, sem tratar ausência como zero"
            )
            motivos.append(fatia["motivo_indisponivel"])
        elif not denominador_ok:
            fatia["motivo_indisponivel"] = (
                "sem denominador positivo do mesmo recorte: valor "
                "absoluto mostrado, fatia de cada R$ 100 recusada"
            )
        fatias.append(fatia)

    soma_fatias = round(
        sum(
            f["de_cada_100_reais"]
            for f in fatias
            if f["de_cada_100_reais"] is not None
        ),
        2,
    )
    residuo = round(100 - soma_fatias, 2) if denominador_ok else None

    correntes = _valor(balanco, anexos.CONTA_DESPESAS_CORRENTES, coluna)
    capital = _valor(balanco, anexos.CONTA_DESPESAS_CAPITAL, coluna)
    por_chave = {f["fatia"]: f["valor"] for f in fatias}
    juros = valores.get(anexos.CONTA_JUROS_DIVIDA)
    amortizacao = valores.get(anexos.CONTA_AMORTIZACAO_DIVIDA)
    soma_correntes = (
        round(por_chave["folha_de_pagamento"] + juros + por_chave["custeio"], 2)
        if por_chave["folha_de_pagamento"] is not None
        and juros is not None
        and por_chave["custeio"] is not None
        else None
    )
    soma_capital = (
        round(por_chave["investimento"] + amortizacao, 2)
        if por_chave["investimento"] is not None and amortizacao is not None
        else None
    )
    conferencias = [
        c
        for c in (
            _conferencia(
                "despesas correntes (folha + juros + custeio)",
                correntes,
                "despesas_correntes_anexo01",
                soma_correntes,
                "soma_dos_componentes",
            ),
            _conferencia(
                "despesas de capital (investimento + amortização)",
                capital,
                "despesas_de_capital_anexo01",
                soma_capital,
                "soma_dos_componentes",
            ),
            _conferencia(
                "despesa exceto intra (correntes + capital)",
                total,
                "despesa_exceto_intra_anexo01",
                round(correntes + capital, 2)
                if correntes is not None and capital is not None
                else None,
                "correntes_mais_capital",
            ),
        )
        if c is not None
    ]
    return {
        "total": total,
        "fatias": fatias,
        "soma_das_fatias_disponiveis": soma_fatias if denominador_ok else None,
        "residuo_para_100": residuo,
        "motivos_recusa": motivos,
        "despesas_correntes": correntes,
        "despesas_de_capital": capital,
        "correntes_de_cada_100_reais": (
            _percentual(correntes, total) if denominador_ok else None
        ),
        "capital_de_cada_100_reais": (
            _percentual(capital, total) if denominador_ok else None
        ),
        "conferencias": conferencias,
    }


def _comparacao_para_onde_foi(
    cliente: ClienteSiconfi,
    ente: dict[str, Any],
    ano: int,
    bimestre: int,
    abrangencia: str,
    limite_pares: int,
    hoje: dt.date,
    falhas: list[str],
) -> dict[str, Any]:
    """Mediana dos pares em folha e investimento, sem ranking."""
    leitura = (
        "Mediana das cidades de porte parecido que entregaram o "
        "mesmo exercício e bimestre: metade dos pares ficou abaixo "
        "dela e metade acima. É retrato de comparação, não ranking "
        "de melhor ou pior gestão; população é o único critério de "
        "pareamento e investimento de bimestre intermediário é "
        "sazonal (obra liquida quando entrega)."
    )
    if ente["esfera"] != "M":
        return {
            "comparavel": False,
            "motivos_recusa": [
                "comparação com cidades do mesmo porte é de município; "
                f"o ente é {ente['esfera_nome']}, então a resposta sai "
                "sem pares"
            ],
            "leitura": leitura,
        }
    trilha_antes = list(cliente.trilha)
    try:
        pares = cidades_do_mesmo_porte(
            codigo_ibge=ente["codigo_ibge"],
            ano=ano,
            bimestre=bimestre,
            abrangencia=abrangencia,
            limite_pares=limite_pares,
            cliente=cliente,
            hoje=hoje,
        )
    except ErroFonte as exc:
        cliente.trilha = trilha_antes
        falhas.append(f"Comparação com cidades do mesmo porte indisponível: {exc}")
        return {
            "comparavel": False,
            "motivos_recusa": [
                f"falha na fonte ao coletar os pares ({exc}): resposta "
                "entregue sem a comparação, nenhum número estimado"
            ],
            "leitura": leitura,
        }
    cliente.trilha = trilha_antes + cliente.trilha
    if "erro" in pares:
        falhas.append(
            "Comparação com cidades do mesmo porte indisponível: "
            + str(pares["erro"])
        )
        return {
            "comparavel": False,
            "motivos_recusa": [str(pares["erro"])],
            "leitura": leitura,
        }
    denominador = pares.get("denominador") or {}
    selecao = pares.get("selecao") or {}
    indicadores = []
    for linha in pares.get("posicao_por_indicador") or []:
        if linha["indicador"] not in (
            "folha_percentual_despesa",
            "investimento_percentual_despesa",
            "investimento_por_habitante",
        ):
            continue
        item: dict[str, Any] = {
            "indicador": linha["indicador"],
            "indicador_nome": linha["indicador_nome"],
            "unidade": linha["unidade"],
            "valor_cidade": linha.get("valor_cidade"),
            "pares_incluidos_no_indicador": linha.get(
                "pares_incluidos_no_indicador"
            ),
            "pares_excluidos_no_indicador": linha.get(
                "pares_excluidos_no_indicador"
            ),
        }
        if linha.get("posicao_recusada"):
            item["mediana_recusada"] = True
            item["motivos_recusa"] = linha.get("motivos_recusa") or []
        else:
            item["mediana_recusada"] = False
            item["mediana_pares"] = linha.get("mediana_pares")
            if linha["indicador"].endswith("percentual_despesa"):
                item["diferenca_pontos_percentuais_vs_mediana"] = linha.get(
                    "diferenca_pontos_percentuais_vs_mediana"
                )
            else:
                item["diferenca_percentual_vs_mediana"] = linha.get(
                    "diferenca_percentual_vs_mediana"
                )
        indicadores.append(item)
    comparavel = bool(pares.get("entregue")) and any(
        not item["mediana_recusada"] for item in indicadores
    )
    motivos: list[str] = []
    if not pares.get("entregue"):
        motivos.append(
            "a cidade não consta entregue no recorte dos pares: "
            "nenhuma mediana é calculada"
        )
    elif not comparavel:
        motivos.append(
            "menos de três pares comparáveis nos indicadores: "
            "mediana recusada, com o denominador declarado"
        )
    return {
        "comparavel": comparavel,
        "motivos_recusa": motivos,
        "abrangencia": selecao.get("abrangencia"),
        "abrangencia_descricao": selecao.get("abrangencia_descricao"),
        "faixa_populacao": selecao.get("faixa_populacao"),
        "criterio_pareamento": selecao.get("criterio"),
        "denominador": {
            "candidatos_na_faixa": denominador.get("candidatos_na_faixa"),
            "pares_tentados": denominador.get("pares_tentados"),
            "pares_incluidos": denominador.get("pares_incluidos"),
            "pares_excluidos_na_coleta": denominador.get(
                "pares_excluidos_na_coleta"
            ),
            "leitura": denominador.get("leitura"),
        },
        "indicadores": indicadores,
        "pares_excluidos_nomeados": pares.get("excluidos") or [],
        "custo_consultas": pares.get("custo_consultas"),
        "leitura": leitura,
    }


def _textos_para_onde_foi(
    resposta: dict[str, Any],
) -> tuple[list[str], str, str, str]:
    """Resumo em frases, cartão de até 700 caracteres, Markdown e CSV."""
    ente = resposta["ente"]
    onde = f"{ente['nome']}/{ente['uf']}" if ente.get("uf") else str(ente["nome"])
    periodo = _periodo_comum(resposta["exercicio"], resposta["bimestre"])
    titulo = f"Para onde foi cada real de {onde}"
    frases: list[str] = []
    linhas: list[str] = [titulo, f"Período: {periodo}."]
    if not resposta.get("entregue"):
        frase = (
            f"{onde} ainda não tem os números deste período no "
            "SICONFI: sem entrega registrada no extrato, nenhuma "
            "composição é apresentada — ausência não é zero."
        )
        frases.append(frase)
        linhas.append(frase)
    else:
        fatias = {f["fatia"]: f for f in resposta["fatias_de_cada_100_reais"]}
        partes = []
        for chave, rotulo in (
            ("folha_de_pagamento", "folha de pagamento"),
            ("custeio", "custeio"),
            ("investimento", "investimento"),
            ("divida", "dívida (juros e amortização)"),
        ):
            fatia = fatias[chave]
            if fatia["de_cada_100_reais"] is not None:
                partes.append(
                    f"{_reais(fatia['de_cada_100_reais'])} de {rotulo}"
                )
            else:
                partes.append(f"{rotulo} indisponível")
        frase = (
            f"De cada R$ 100 de despesa liquidada de {onde} no "
            "período (exceto intra-orçamentárias), foram "
            + "; ".join(partes)
            + "."
        )
        if resposta.get("residuo_para_100") not in (None, 0, 0.0):
            frase += (
                f" O resíduo de {_reais(resposta['residuo_para_100'])} "
                "para fechar R$ 100 é de contas sem registro e/ou "
                "divergência na fonte, declarado sem dono — não é "
                "atribuído a nenhuma natureza."
            )
        frases.append(frase)
        linhas.append(frase)
        investimento_hab = fatias["investimento"]["por_habitante"]
        if investimento_hab is not None:
            frase_inv = (
                f"Investimento liquidado de {_reais(investimento_hab)} "
                f"por habitante (população de "
                f"{_inteiro_texto(resposta.get('populacao'))} declarada "
                "no relatório); liquidado não é obra entregue."
            )
            frases.append(frase_inv)
            linhas.append(frase_inv)
        comparacao = resposta.get("comparacao_cidades_mesmo_porte") or {}
        mediana = next(
            (
                item
                for item in comparacao.get("indicadores") or []
                if item["indicador"] == "investimento_percentual_despesa"
                and not item["mediana_recusada"]
            ),
            None,
        )
        if mediana:
            denominador = comparacao.get("denominador") or {}
            frase_med = (
                "Entre cidades de porte parecido "
                f"({denominador.get('pares_incluidos')} pares incluídos "
                "no mesmo período), a mediana do investimento foi "
                f"{_percentual_texto(mediana['mediana_pares'])} da "
                "despesa liquidada; mediana não é ranking de gestão."
            )
            frases.append(frase_med)
            linhas.append(frase_med)
        elif comparacao.get("motivos_recusa"):
            frase_med = (
                "Comparação com cidades parecidas indisponível: "
                + comparacao["motivos_recusa"][0]
                + "."
            )
            frases.append(frase_med)
            linhas.append(frase_med)
        leitura = (
            "Folha alta ou investimento baixo num bimestre não é, "
            "por si, má gestão: folha é gente que presta o serviço, "
            "custeio inclui remédio e merenda, e obra liquida "
            "quando entrega, muitas vezes no fim do ano."
        )
        frases.append(leitura)
        linhas.append(leitura)
    ressalva = (
        "Fonte: SICONFI (Tesouro Nacional), RREO Anexo 01 do "
        f"{resposta['bimestre']}º bimestre de {resposta['exercicio']}, "
        "dados declarados pelo próprio ente; não é auditoria."
    )
    linhas.append(ressalva)
    linhas.append(f"Projeto aberto: {LINK_PROJETO}")
    compartilhável = "\n".join(linhas)
    # Cartão curto por contrato da issue: no máximo 700 caracteres.
    # Se estourar, saem primeiro a leitura e a mediana, nunca a
    # fonte nem as fatias.
    if len(compartilhável) > 700:
        enxutas = [
            linha
            for linha in linhas
            if not linha.startswith("Folha alta ou investimento")
            and "mediana" not in linha
            and "Comparação com cidades" not in linha
        ]
        compartilhável = "\n".join(enxutas)
    if len(compartilhável) > 700:
        enxutas = [
            linha
            for linha in enxutas
            if "por habitante (população" not in linha
        ]
        compartilhável = "\n".join(enxutas)
    if len(compartilhável) > 700:
        enxutas = [
            linha.replace(" O resíduo de ", " Resíduo de ").replace(
                " para fechar R$ 100 é de contas sem registro e/ou "
                "divergência na fonte, declarado sem dono — não é "
                "atribuído a nenhuma natureza.",
                " para fechar R$ 100, declarado sem dono.",
            )
            for linha in enxutas
        ]
        compartilhável = "\n".join(enxutas)
    if len(compartilhável) > 700:
        enxutas = [
            linha for linha in enxutas if not linha.startswith("Período:")
        ]
        compartilhável = "\n".join(enxutas)
    markdown_linhas = [f"## {titulo}", "", f"**Período:** {periodo}.", ""]
    markdown_linhas += [f"- {linha}" for linha in linhas[2:-2]]
    markdown_linhas += ["", f"> {ressalva}", "", f"Projeto: <{LINK_PROJETO}>"]

    saida_csv = io.StringIO()
    escritor = csv.writer(saida_csv, lineterminator="\n")
    escritor.writerow([
        "fatia", "nome", "valor", "de_cada_100_reais",
        "por_habitante", "disponivel",
    ])
    for fatia in resposta.get("fatias_de_cada_100_reais") or []:
        escritor.writerow([
            fatia.get("fatia"), fatia.get("nome"), fatia.get("valor"),
            fatia.get("de_cada_100_reais"), fatia.get("por_habitante"),
            str(bool(fatia.get("disponivel"))).lower(),
        ])
    return frases, compartilhável, "\n".join(markdown_linhas) + "\n", saida_csv.getvalue()


def para_onde_foi_cada_real(
    codigo_ibge: str = "",
    nome: str = "",
    uf: str = "",
    ano: int = 0,
    bimestre: int = 0,
    anos_evolucao: int = 5,
    incluir_pares: bool = True,
    abrangencia: str = "uf",
    limite_pares: int = 10,
    *,
    cliente: ClienteSiconfi | None = None,
    hoje: dt.date | None = None,
) -> dict[str, Any]:
    """Para onde foi cada real: despesa por natureza de cada R$ 100.

    Fatias do Anexo 01 (folha de pagamento, custeio, investimento e
    dívida) sobre a despesa liquidada exceto intra-orçamentárias do
    bimestre entregue, em reais de cada R$ 100, valor absoluto e por
    habitante, sem dupla contagem e com resíduo declarado.
    Conferências contra despesas correntes e de capital do mesmo
    anexo, evolução no mesmo bimestre dos exercícios anteriores
    pedidos e mediana de cidades do mesmo porte sem ranking.
    Ausência nunca vira zero; folha aqui não é a despesa com
    pessoal da LRF.
    """
    cliente = cliente or cliente_padrao()
    hoje = hoje or _hoje()
    cliente.limpar_trilha()
    if bimestre and not 1 <= bimestre <= 6:
        return {
            "erro": "Bimestre fora do intervalo: use de 1 a 6 (ou 0 para o último entregue).",
            "fonte": montar_fonte(),
        }
    if ano and ano > hoje.year:
        return {
            "erro": f"Exercício {ano} ainda não começou; o ano corrente é {hoje.year}.",
            "fonte": montar_fonte(),
        }
    if not 1 <= int(anos_evolucao) <= 6:
        return {
            "erro": "Anos de evolução fora do intervalo: use de 1 a 6 (padrão 5).",
            "fonte": montar_fonte(),
        }
    anos_evolucao = int(anos_evolucao)
    if incluir_pares and not 1 <= int(limite_pares) <= 20:
        return {
            "erro": "Limite de pares fora do intervalo: use de 1 a 20 (padrão 10).",
            "fonte": montar_fonte(),
        }
    if incluir_pares and _normalizar(abrangencia).replace(" ", "_") not in _ABRANGENCIAS_PORTE:
        return {
            "erro": (
                "Abrangência desconhecida: use 'uf' (mesma UF, padrão), "
                "'regiao' (mesma região) ou 'brasil' (faixa nacional)."
            ),
            "fonte": montar_fonte(),
        }
    ente, erro = _resolver_ente(cliente, codigo_ibge, nome, uf)
    if erro:
        return erro
    prep = _preparar_rreo(cliente, ente, ano, bimestre, hoje)
    metodo = (
        "Composição da despesa por natureza do RREO Anexo 01 "
        "(despesa liquidada acumulada até o bimestre, exceto "
        "intra-orçamentárias) do período confirmado no extrato de "
        "entregas: as fatias de cada R$ 100 são folha de pagamento "
        "(pessoal e encargos), custeio (outras despesas correntes), "
        "investimento (investimentos e inversões financeiras quando "
        "declaradas) e dívida (juros e amortização) sobre a despesa "
        "liquidada exceto intra do mesmo recorte, sem dupla "
        "contagem; conta sem registro recusa a fatia afetada, "
        "inversões sem registro são declaradas e o resíduo para "
        "fechar 100 é declarado sem dono. Por habitante com a "
        "população do próprio relatório. Conferências contra "
        "despesas correntes e de capital do mesmo anexo. Evolução "
        "no mesmo bimestre dos exercícios anteriores, extrato "
        "decidindo ano a ano, valores nominais e variação em pontos "
        "percentuais. Mediana de cidades do mesmo porte no mesmo "
        "exercício e bimestre, sem ranking. Folha do Anexo 01 não é "
        "a despesa com pessoal da LRF (RGF, 12 meses); nenhum limite "
        "da LRF nem mínimo de educação/saúde é calculado aqui "
        "(mínimos, quando citados no projeto, são só do Anexo 14)."
    )
    roteiro = [
        {
            "ordem": 1,
            "pergunta": (
                "De cada R$ 100 de despesa liquidada, quanto vai "
                "para folha, custeio, investimento e dívida — e o "
                "que explica essa composição neste bimestre?"
            ),
            "por_que_perguntar": (
                "A natureza do gasto mostra o espaço que sobra para "
                "investir depois de manter a cidade funcionando; "
                "composição é fato a esclarecer, não acusação."
            ),
            "documento_a_pedir": "RREO Anexo 01 do bimestre e a LOA vigente.",
            "ponto_a_esclarecer": True,
        },
        {
            "ordem": 2,
            "pergunta": (
                "Como o investimento liquidado por habitante evoluiu "
                "no mesmo bimestre dos últimos exercícios, e quais "
                "obras e equipamentos foram entregues com esse valor?"
            ),
            "por_que_perguntar": (
                "Investimento liquidado no papel não é obra entregue "
                "à população; a evolução no mesmo bimestre separa "
                "tendência de sazonalidade."
            ),
            "documento_a_pedir": (
                "Relação de obras e equipamentos liquidados no "
                "período, com estágio de entrega de cada um."
            ),
            "ponto_a_esclarecer": True,
        },
        {
            "ordem": 3,
            "pergunta": (
                "Comparada a cidades de porte parecido, a fatia de "
                "folha e de investimento da cidade está perto da "
                "mediana — e que diferenças locais explicam a distância?"
            ),
            "por_que_perguntar": (
                "Mediana de pares é retrato de comparação com "
                "denominador declarado, não ranking de gestão."
            ),
            "documento_a_pedir": (
                "Nota técnica da Secretaria de Fazenda sobre a "
                "composição da despesa e a estrutura de pessoal."
            ),
            "ponto_a_esclarecer": True,
        },
    ]
    if not prep["situacao"]["entregue"]:
        resposta = _resposta_nao_entregue(ente, prep, "RREO", cliente, metodo)
        resposta["titulo"] = f"Para onde foi cada real de {ente['nome']}"
        resposta["periodo"] = _periodo_comum(prep["ano"], prep["bimestre"])
        resposta["fatias_de_cada_100_reais"] = []
        resposta["evolucao"] = []
        resposta["comparacao_cidades_mesmo_porte"] = {
            "comparavel": False,
            "motivos_recusa": [
                "período não entregue pelo ente: sem número da "
                "cidade, nenhuma comparação é calculada"
            ],
        }
        resposta["roteiro_audiencia_publica"] = [
            {
                "ordem": 1,
                "pergunta": (
                    "Quando o relatório deste bimestre será entregue "
                    "e publicado, para a população saber para onde "
                    "foi a despesa da cidade?"
                ),
                "por_que_perguntar": (
                    "Sem a entrega, não há número oficial do "
                    "período; ausência não é zero."
                ),
                "documento_a_pedir": (
                    "Extrato de entregas atualizado e cronograma de "
                    "entrega/publicação do RREO."
                ),
                "ponto_a_esclarecer": True,
            }
        ]
        frases, compartilhável, markdown, csv_texto = _textos_para_onde_foi(resposta)
        resposta["resumo_em_portugues_comum"] = frases
        resposta["cartao_compartilhavel"] = compartilhável
        resposta["composicao_markdown"] = markdown
        resposta["fatias_csv"] = csv_texto
        resposta["ressalvas"] = [
            "Sem entrega registrada no extrato, nenhum número fiscal "
            "é apresentado; ausência não é zero.",
            "Dado autodeclarado pelo ente ao SICONFI; não é auditoria.",
        ]
        return resposta

    codigo = int(ente["codigo_ibge"])
    falhas: list[str] = []
    try:
        balanco = cliente.rreo(
            codigo, prep["ano"], prep["bimestre"],
            prep["tipo_demonstrativo"], anexos.ANEXO_RREO_BALANCO,
        )
    except ErroFonte as exc:
        balanco = []
        falhas.append(f"Anexo 01 (natureza da despesa) indisponível: {exc}")

    # Evolução: mesmo bimestre, exercícios anteriores, extrato ano a ano.
    evolucao: list[dict[str, Any]] = []
    for ano_evo in range(prep["ano"] - anos_evolucao + 1, prep["ano"] + 1):
        if ano_evo == prep["ano"]:
            prep_evo = prep
            linhas_evo = balanco
        else:
            try:
                prep_evo = _preparar_rreo(
                    cliente, ente, ano_evo, prep["bimestre"], hoje
                )
            except ErroFonte as exc:
                evolucao.append({
                    "exercicio": ano_evo,
                    "bimestre": prep["bimestre"],
                    "entregue": False,
                    "situacao": "extrato_indisponivel",
                    "motivo": f"extrato de entregas indisponível ({exc})",
                })
                falhas.append(
                    f"Evolução de {ano_evo}: extrato indisponível ({exc})."
                )
                continue
            if not prep_evo["situacao"]["entregue"]:
                evolucao.append({
                    "exercicio": ano_evo,
                    "bimestre": prep["bimestre"],
                    "entregue": False,
                    "situacao": prep_evo["situacao"]["situacao"],
                    "tipo_demonstrativo": prep_evo["tipo_demonstrativo"],
                    "motivo": (
                        "RREO deste bimestre não consta no extrato de "
                        "entregas: ausência não é zero e o ponto fica "
                        "fora da série"
                    ),
                })
                continue
            try:
                linhas_evo = cliente.rreo(
                    codigo, ano_evo, prep["bimestre"],
                    prep_evo["tipo_demonstrativo"], anexos.ANEXO_RREO_BALANCO,
                )
            except ErroFonte as exc:
                evolucao.append({
                    "exercicio": ano_evo,
                    "bimestre": prep["bimestre"],
                    "entregue": True,
                    "situacao": prep_evo["situacao"]["situacao"],
                    "motivo": f"Anexo 01 indisponível na fonte ({exc})",
                })
                falhas.append(f"Evolução de {ano_evo}: Anexo 01 indisponível ({exc}).")
                continue
        if not linhas_evo:
            evolucao.append({
                "exercicio": ano_evo,
                "bimestre": prep["bimestre"],
                "entregue": True,
                "situacao": prep_evo["situacao"]["situacao"],
                "tipo_demonstrativo": prep_evo["tipo_demonstrativo"],
                "motivo": (
                    "o extrato registra a entrega, mas o Anexo 01 "
                    "voltou vazio na API: ponto sem número, nunca zero"
                ),
            })
            continue
        alertas_pop: list[str] = []
        pop_evo, _origem_evo = _populacao_das_linhas(
            linhas_evo, ente, ano_evo, alertas_pop
        )
        composicao_evo = _composicao_para_onde_foi(linhas_evo, pop_evo)
        fatias_evo = {
            f["fatia"]: f["de_cada_100_reais"]
            for f in composicao_evo["fatias"]
        }
        investimento_hab_evo = next(
            f["por_habitante"]
            for f in composicao_evo["fatias"]
            if f["fatia"] == "investimento"
        )
        evolucao.append({
            "exercicio": ano_evo,
            "bimestre": prep["bimestre"],
            "entregue": True,
            "situacao": prep_evo["situacao"]["situacao"],
            "tipo_demonstrativo": prep_evo["tipo_demonstrativo"],
            "simplificado": prep_evo["simplificado"],
            "despesa_liquidada_exceto_intra_orcamentarias": composicao_evo["total"],
            "populacao": pop_evo,
            "de_cada_100_reais": fatias_evo,
            "investimento_por_habitante": investimento_hab_evo,
            "residuo_para_100": composicao_evo["residuo_para_100"],
        })
    anterior: dict[str, Any] | None = None
    for ponto in evolucao:
        if not ponto.get("entregue") or "de_cada_100_reais" not in ponto:
            continue
        if anterior is not None:
            variacao = {}
            for chave in ponto["de_cada_100_reais"]:
                atual_v = ponto["de_cada_100_reais"][chave]
                anterior_v = anterior["de_cada_100_reais"][chave]
                variacao[chave] = (
                    round(atual_v - anterior_v, 2)
                    if atual_v is not None and anterior_v is not None
                    else None
                )
            ponto["variacao_pontos_percentuais_vs_anterior"] = variacao
            ponto["exercicio_anterior_comparado"] = anterior["exercicio"]
            pop_atual, pop_anterior = ponto.get("populacao"), anterior.get("populacao")
            if pop_atual and pop_anterior:
                mudanca = round(100.0 * (pop_atual - pop_anterior) / pop_anterior, 2)
                ponto["variacao_populacao_percentual_vs_anterior"] = mudanca
                if abs(mudanca) > 5:
                    ponto["quebra_populacional_suspeita"] = True
        anterior = ponto

    if incluir_pares:
        comparacao = _comparacao_para_onde_foi(
            cliente, ente, prep["ano"], prep["bimestre"], abrangencia,
            int(limite_pares), hoje, falhas,
        )
    else:
        comparacao = {
            "comparavel": False,
            "motivos_recusa": [
                "comparação com cidades parecidas não pedida "
                "(incluir_pares=False)"
            ],
        }

    periodo_nome = f"{prep['bimestre']}º bimestre de {prep['ano']}"
    resposta = _base_resposta(ente, prep, cliente, metodo, periodo_nome, falhas)
    alertas: list[str] = resposta["alertas"]
    resposta["bimestre"] = prep["bimestre"]
    resposta["periodo"] = _periodo_comum(prep["ano"], prep["bimestre"])
    resposta["tipo_demonstrativo"] = prep["tipo_demonstrativo"]
    resposta["titulo"] = f"Para onde foi cada real de {ente['nome']}"
    resposta["execucao_em_andamento"] = (
        prep["ano"] == hoje.year and prep["bimestre"] < 6
    )
    if resposta["execucao_em_andamento"]:
        alertas.append(
            "Exercício em andamento: valores acumulados até o "
            "bimestre, não o resultado final do ano; investimento "
            "costuma liquidar mais no fim do ano, então a fatia do "
            "bimestre intermediário não é a do ano fechado."
        )
    if not balanco:
        alertas.append(
            "O extrato registra a entrega, mas o Anexo 01 voltou "
            "vazio ou indisponível na API. Nenhuma fatia é "
            "apresentada; tente de novo mais tarde."
        )
        resposta["parcial"] = True
        resposta["fatias_de_cada_100_reais"] = []
        resposta["evolucao"] = evolucao
        resposta["comparacao_cidades_mesmo_porte"] = comparacao
        resposta["roteiro_audiencia_publica"] = roteiro
        if falhas:
            resposta["falhas_parciais"] = falhas
        frases, compartilhável, markdown, csv_texto = _textos_para_onde_foi(resposta)
        resposta["resumo_em_portugues_comum"] = frases
        resposta["cartao_compartilhavel"] = compartilhável
        resposta["composicao_markdown"] = markdown
        resposta["fatias_csv"] = csv_texto
        return resposta

    populacao, populacao_origem = _populacao_das_linhas(
        balanco, ente, prep["ano"], alertas
    )
    resposta["populacao"] = populacao
    resposta["populacao_origem"] = populacao_origem
    composicao = _composicao_para_onde_foi(balanco, populacao)
    total = composicao["total"]
    resposta["base"] = (
        f"acumulado até o {prep['bimestre']}º bimestre de "
        f"{prep['ano']}, despesa liquidada exceto "
        "intra-orçamentárias (RREO Anexo 01); cada R$ 100 é o "
        "percentual sobre essa base"
    )
    resposta["denominador"] = {
        "despesa_liquidada_exceto_intra_orcamentarias": total,
        "formula": (
            "de_cada_100_reais = 100 × valor da fatia ÷ despesa "
            "liquidada exceto intra-orçamentárias do mesmo Anexo 01 "
            "e bimestre"
        ),
        "populacao": populacao,
        "populacao_origem": populacao_origem,
    }
    resposta["fatias_de_cada_100_reais"] = composicao["fatias"]
    resposta["soma_das_fatias_disponiveis"] = composicao[
        "soma_das_fatias_disponiveis"
    ]
    resposta["residuo_para_100"] = composicao["residuo_para_100"]
    if composicao["residuo_para_100"] not in (None, 0, 0.0):
        alertas.append(
            "As fatias disponíveis somam "
            f"{_reais(composicao['soma_das_fatias_disponiveis'])} de "
            f"cada R$ 100; o resíduo de "
            f"{_reais(composicao['residuo_para_100'])} é de contas "
            "sem registro e/ou divergência na fonte, declarado sem "
            "dono e nunca atribuído a uma natureza por chute."
        )
    investimento = next(
        f for f in composicao["fatias"] if f["fatia"] == "investimento"
    )
    if investimento.get("componentes_sem_registro") and investimento["disponivel"]:
        alertas.append(
            "Inversões financeiras sem registro no Anexo 01 do "
            "período: a fatia de investimento soma só investimentos "
            "declarados, e a conferência contra despesas de capital "
            "mostra se a ausência esconde valor."
        )
    resposta["resumo"] = {
        "despesa_liquidada_exceto_intra_orcamentarias": total,
        "despesa_liquidada_por_habitante": _per_capita(total, populacao),
        "despesas_correntes": composicao["despesas_correntes"],
        "despesas_de_capital": composicao["despesas_de_capital"],
        "correntes_de_cada_100_reais": composicao[
            "correntes_de_cada_100_reais"
        ],
        "capital_de_cada_100_reais": composicao[
            "capital_de_cada_100_reais"
        ],
    }
    resposta["conferencias"] = composicao["conferencias"]
    _alertas_conferencias(composicao["conferencias"], alertas)
    resposta["evolucao"] = evolucao
    resposta["comparacao_cidades_mesmo_porte"] = comparacao
    resposta["roteiro_audiencia_publica"] = roteiro
    resposta["ressalvas"] = [
        "Liquidada é a etapa em que o bem ou serviço foi entregue e "
        "conferido; não é despesa paga nem empenhada.",
        "Folha aqui é pessoal e encargos do Anexo 01 no acumulado "
        "do bimestre, não a despesa com pessoal da LRF (RGF, 12 "
        "meses, com deduções): para o limite, use limites_lrf.",
        "Custeio inclui remédio, merenda, contratos e serviços à "
        "população; fatia de custeio não é medida de desperdício.",
        "Investimento liquidado no bimestre não é obra entregue à "
        "população; entrega se comprova na relação de obras.",
        "Intra-orçamentárias (por exemplo, repasses ao regime "
        "próprio de previdência) ficam fora para não contar o mesmo "
        "real duas vezes.",
        "Dado autodeclarado pelo ente ao SICONFI; não é auditoria.",
    ]
    motivos_parcial: list[str] = list(falhas)
    if composicao["motivos_recusa"]:
        motivos_parcial.append(
            "fatia(s) recusada(s): " + "; ".join(composicao["motivos_recusa"])
        )
    if incluir_pares and ente["esfera"] == "M" and not comparacao["comparavel"]:
        motivos_parcial.append(
            "comparação com cidades do mesmo porte recusada ou indisponível"
        )
    if any(not p.get("entregue") or "motivo" in p for p in evolucao):
        motivos_parcial.append("evolução com exercício ausente ou indisponível")
    motivos_parcial = list(dict.fromkeys(motivos_parcial))
    if motivos_parcial:
        resposta["parcial"] = True
        resposta["parcial_motivos"] = motivos_parcial
    if falhas:
        resposta["falhas_parciais"] = falhas
    frases, compartilhável, markdown, csv_texto = _textos_para_onde_foi(resposta)
    resposta["resumo_em_portugues_comum"] = frases
    resposta["cartao_compartilhavel"] = compartilhável
    resposta["composicao_markdown"] = markdown
    resposta["fatias_csv"] = csv_texto
    return resposta


def cobertura_e_metodologia() -> dict[str, Any]:
    """O que a fonte cobre, o frescor de cada relatório e os limites honestos."""
    return {
        "estado_do_projeto": (
            "Versão 0.17.0 publicada (01/01/2027) com vinte e duas "
            "ferramentas; na main, ainda não publicada, "
            "para_onde_foi_cada_real (issue #20), vigésima terceira "
            "ferramenta, vinte e três no total, coberta por testes "
            "offline e conferida contra a API real em 02/01/2027 "
            "(Vitória/ES e Serra da Saudade/MG, 2025/6º bimestre). "
            "Publicadas: custo_da_camara_cidade "
            "(issue #16), vigésima segunda ferramenta, e o painel "
            "visual da cidade (MCP App, issue #18) para "
            "cartao_do_cidadao, o_que_mudou_no_bimestre e "
            "custo_da_camara_cidade, com fallback textual completo "
            "e limitação declarada de ainda não provado em cliente "
            "MCP Apps real. Somada a de_onde_vem_cada_real "
            "(issue #19), "
            "vigésima primeira ferramenta, coberta por testes "
            "offline e conferida contra a API real em 01/01/2027 "
            "(Vitória/ES e Serra da Saudade/MG, 2026/5º bimestre, "
            "sem pares), somada ao modo demonstração hospedado "
            "somente leitura (issue #17), da 0.15.0, código "
            "pronto e nada hospedado ainda, somado a "
            "simulador_orcamento_cidadao (issue #15), vigésima "
            "ferramenta, coberta por testes offline; conferência "
            "contra a API real ainda pendente, somada a "
            "o_que_mudou_no_bimestre (issue #14), coberta por testes "
            "offline, somada a "
            "pauta_audiencia_publica (issue #13), conferida contra a "
            "API real, somada a para_onde_foi_meu_iptu (issue #12), "
            "conferida contra a "
            "API real, somada a cartao_do_cidadao "
            "(issue #11), conferido contra a API real, somado a "
            "projecao_fechamento_exercicio "
            "(issue #9) e credibilidade_do_orcamento (issue #10), "
            "conferidas contra a API real, somadas a comparar_cidades "
            "(0.2.0), dependencia_transferencias (0.3.0), "
            "ranking_municipios_uf (0.4.0), "
            "dinheiro_federal_na_cidade (0.5.0) e "
            "cidades_do_mesmo_porte (0.7.0, pares automáticos por "
            "população, issue #6) somadas às oito "
            "iniciais do MVP (0.1.0). A cidades_do_mesmo_porte foi "
            "conferida contra a API real em cidade média e "
            "município pequeno. "
            "Spike de validação da fonte concluído em 25/12/2026. "
            "Clientes testados em 26/12/2026: Codex "
            "reconheceu a configuração publicada e Cursor listou as "
            "12 ferramentas; conversa completa e VS Code ainda não "
            "verificados. HTTP protegido publicado na 0.6.0: transporte "
            "streamable-http opcional com token por usuário, token "
            "compartilhado "
            "e/ou caminho secreto; stdio segue o padrão e a fonte "
            "continua sem chave nem cadastro. Apoio pelo Patreon "
            "(gersonamorim) publicado na 0.6.1, voluntário e sem "
            "nenhuma funcionalidade dependente dele. OAuth 2.1 no HTTP "
            "hospedado publicado na 0.8.0 (issue #8): resource server "
            "validando access tokens JWT de provedor externo, sem "
            "contas nem cobrança; nenhuma ferramenta é paga ou "
            "exclusiva e o stdio segue gratuito e completo. Ainda "
            "não testado contra provedor real nem cliente MCP no "
            "fluxo completo."
        ),
        "ferramentas": [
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
        ],
        "fonte": montar_fonte(
            metodo=(
                "Consulta ao vivo à API pública de dados abertos do SICONFI, "
                "sem chave nem cadastro, com cache longo e filtro por anexo. "
                "Toda consulta de período é confirmada no extrato de "
                "entregas antes de qualquer número ser apresentado."
            )
        ),
        "cobertura": {
            "entes": "5.570 municípios, 26 estados, Distrito Federal e União (5.598 registros no endpoint de entes, medido no spike). Este servidor consulta estados, DF e municípios; a União fica com o conector irmão do Portal da Transparência.",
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
                    "responde": "balanço patrimonial e receitas/despesas detalhadas do exercício encerrado (no MVP, entra pelo extrato de entregas)",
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
            "Percentual de limite vem calculado do RGF Anexo 06, com numerador e denominador do mesmo período, e é conferido contra a RCL ajustada.",
            "Conferências entre anexos (receita, despesa liquidada, resultado) rodam quando a resposta usa os dois lados; divergência vira alerta com os dois valores.",
            "Tipo de demonstrativo e periodicidade vêm do extrato de entregas; município pequeno entrega simplificado, com RGF semestral.",
            "Função e subfunção do Anexo 02 são separadas pela lista oficial das 28 funções, nunca somando a lista plana inteira.",
            "Valores em série histórica são nominais e declarados como nominais, sem correção monetária embutida.",
            "Comparação entre cidades usa o mesmo exercício e bimestre para todas, na ordem informada e sem ranking; diferença percentual só com recortes comparáveis (mesmo período entregue, mesma esfera), per capita só com população do exercício de todas e pontos percentuais da LRF só com RGF de mesmo fim de período — recorte diferente recusa o percentual e declara o motivo.",
            "Dependência de transferências usa o Anexo 01 no acumulado até o bimestre, exceto intra-orçamentárias, com a receita própria ao lado; percentual só com numerador e denominador do mesmo recorte (conta ausente ou total não positivo recusa com motivo). O detalhe FPM/ICMS/IPVA/FUNDEB e IPTU/ISS/ITBI/IRRF é dos últimos 12 meses (Anexo 03), base separada, com participação só entre as linhas detalhadas da mesma natureza.",
            "Ranking de municípios da UF usa o mesmo exercício e bimestre para todos, com denominador declarado (incluídos de quantos municípios da UF) e excluídos com motivo; per capita usa a população do próprio relatório e município sem recorte comparável é excluído, nunca estimado. A varredura consulta extrato e anexo por município com concorrência limitada e cache longo.",
            "Dinheiro federal na cidade é o que o ente declara ter recebido da União como transferência corrente (Anexo 01, acumulado até o bimestre); transferência de capital entra só como total, com origem não detalhada declarada, e FUNDEB (12 meses, Anexo 03) é origem mista, nunca contado como federal. O confronto com um valor do Portal da Transparência informado por quem consulta só calcula diferença com recortes comparáveis (mesma natureza, destino, etapa e período acumulado, fonte declarada); fora disso, comparavel false, motivos declarados e nenhum campo de diferença. Nenhum servidor chama o outro.",
            "Cidades do mesmo porte seleciona pares pela população da lista oficial de entes (exercício declarado; conferido em 27/12/2026: 5.570 municípios, todos com população válida do mesmo exercício), na abrangência declarada (mesma UF por padrão, região ou Brasil) e faixa declarada (padrão 0,5× a 2×), ordenados pela proximidade populacional, com teto de pares e de tentativas. Cidade e pares no mesmo exercício e bimestre confirmados no extrato; posição contra mediana e quartis dos pares por indicador, só com pelo menos três pares comparáveis no indicador, denominador declarado e excluídos nomeados com motivo. A população de pareamento pode ser de exercício diferente do fiscal; o per capita usa a população do próprio relatório. População é o único critério: função regional, capitalidade e base econômica não são controladas, e posição é por valor, sem ranking de mérito.",
            "Projeção do fechamento do exercício é estatística e não oficial: três estimadores declarados (sazonalidade do ano anterior, ritmo médio e ritmo do último bimestre) viram cenários conservador/central/otimista lado a lado, nenhum como certeza; pessoal/RCL projeta a janela de 12 meses mês a mês e mínimos projetam o percentual do Anexo 14. Sem bimestre anterior ou sem ano anterior comparável, o cenário é recusado com motivo e os valores já entregues ficam; distância a limite só com recorte comparável, sem campo de diferença fora disso.",
            "Credibilidade do orçamento mede o erro da LOA com sinal nos exercícios fechados (6º bimestre confirmado no extrato): base inicial e base atualizada declaradas e nunca misturadas, créditos adicionais como variação líquida da dotação, funções cronicamente sub/superestimadas por critério declarado e pares do mesmo porte com mediana, quartis e denominador, sem ranking. Erro de previsão não é má gestão por si.",
            "Cartão do cidadão compõe, numa resposta só e em português comum, arrecadação (Anexo 01), saúde e educação liquidadas por habitante (Anexo 02, população do próprio relatório), mínimos de educação/FUNDEB/saúde (Anexo 14) e mediana de cidades do mesmo porte no mesmo exercício e bimestre, com denominadores declarados e cartão curto compartilhável com link do projeto. Sem posição nem ranking de gestão; período não entregue e número ausente nunca viram zero, e mínimo em bimestre intermediário é acompanhamento, não fechamento do exercício.",
            "Para onde foi meu IPTU é estimativa proporcional declarada, nunca rastreio: valor informado ou média per capita declarada (IPTU líquido de 12 meses do Anexo 03 sobre a população do relatório, média por habitante e não por imóvel) repartido na proporção da despesa liquidada exceto intra-orçamentárias do exercício e bimestre, em duas leituras que somam 100% cada uma e não se somam entre si — por área (Anexo 02: saúde, educação, encargos especiais incluindo a dívida, outras áreas) e por tipo (Anexo 01: pessoal, dívida como juros mais amortização, outras despesas). Pessoal já está dentro de saúde/educação; categoria ausente nunca vira zero e resíduo só sai com total e componentes presentes.",
            "Pauta de audiência pública compõe os sinais já calculáveis (extrato de entregas, mínimos do Anexo 14, limites da LRF, dependência de transferências, saúde/educação por habitante contra a mediana de pares do mesmo porte, projeção de fechamento e credibilidade da LOA) em até cinco perguntas para ler em público, cada uma com evidência, comparação justa só quando comparável (porte, período e denominador declarados; sem comparabilidade, nenhum campo de diferença), fonte, exercício/período, limite do dado autodeclarado e documento a pedir, mais pauta em Markdown, cartão compartilhável e CSV das evidências. Nenhuma pergunta afirma irregularidade; ausência vira pergunta de transparência/prazo, nunca zero; sem sinal nos limiares declarados, a pauta vem vazia e declarada.",
            "O que mudou no bimestre compara o bimestre entregue com o anterior e com o mesmo bimestre do ano anterior (RREO Anexos 01, 02 e 14; RGF Anexo 06 mais recente encerrado até o fim do bimestre), com os eventos de entrega, atraso frente ao prazo de referência declarado e retificação do extrato decidindo o estado antes de qualquer número. Valores acumulados de janeiro até o bimestre; incremento dos dois meses só dentro do mesmo exercício; no 1º bimestre a comparação com o fechamento do ano anterior é recusada por recorte não comparável. Percentual omitido com base zero, negativa ou ausente; mínimos (só Anexo 14) e limites variam em pontos percentuais; comparação com o ano anterior em valores nominais. Mediana de cidades do mesmo porte só no bimestre atual, com custo de chamadas declarado e sem ranking. Linha do tempo em Markdown citável, cartão compartilhável com fonte autodeclarada e links da vitrine e do projeto, e roteiro bimestral de controle social ligado à pauta de audiência; variação é fato a perguntar, ausência nunca vira zero nem 'sem mudança'.",
            "Simulador cidadão do orçamento move pontos percentuais da participação de cada função na despesa liquidada exceto intra-orçamentárias do bimestre entregue (RREO Anexo 02, extrato decidindo), somando zero, e devolve envelope em reais e por habitante com população do próprio relatório. Mínimos de educação/saúde só do Anexo 14: efeito estimado sobre a base implícita do anexo (valor apurado sobre o percentual aplicado declarado) na premissa declarada de que cada real movido na função conta integralmente para o mínimo — conservadora na redução, teto otimista no reforço; hipótese que fecha o exercício (6º bimestre) abaixo do mínimo é recusada com motivo, sem número maquiado, e em bimestre intermediário sai como acompanhamento com compensação estimada sobre a base atual. FUNDEB não é verificável a partir da função Educação. Limites da LRF do RGF Anexo 06 mais recente encerrado até o fim do bimestre, com efeito indeterminado declarado (função não determina natureza da despesa). Base não comparável (Anexo 02 vazio, total ausente/não positivo, soma das funções divergindo do total, função pedida sem registro) recusa sem número no lugar; cartão compartilhável rotulado como simulação hipotética sobre dado autodeclarado, roteiro para audiência pública e exportação Markdown/CSV. Não é proposta oficial, previsão de arrecadação nem recomendação de gestão ou voto.",
            "De onde vem cada real compõe a receita do RREO Anexo 01 (acumulado até o bimestre, exceto intra-orçamentárias, extrato decidindo) em fatias de cada R$ 100 por natureza — receita própria e outras correntes, transferências correntes, transferências de capital e demais receitas de capital — sem dupla contagem, com denominador e fórmula declarados, resíduo para fechar 100 declarado sem dono quando há grupo sem registro ou divergência, e por habitante com a população do próprio relatório. Detalhe IPTU/ISS/ITBI/IRRF e FPM/ICMS/IPVA/FUNDEB dos últimos 12 meses (Anexo 03) em base separada; FUNDEB é origem mista vinculada à educação e transferência de saúde não é detalhada nas linhas provadas. Evolução no mesmo bimestre dos exercícios anteriores, extrato ano a ano, valores nominais, variação em pontos percentuais e quebra populacional sinalizada; mediana de cidades do mesmo porte no mesmo exercício e bimestre, sem ranking. Mínimos só do Anexo 14 quando citados.",
            "Quanto custa a Câmara usa a função Legislativa do RREO Anexo 02 (acumulado até o bimestre, exceto intra-orçamentárias, extrato decidindo): liquidada por habitante com a população do próprio relatório, participação na despesa liquidada total exceto intra do mesmo recorte, subfunções sem somar à função, evolução nos bimestres do exercício e no mesmo bimestre dos exercícios anteriores em valores nominais, e mediana de cidades do mesmo porte sem ranking. Não é salário individual de vereador, não é o repasse (duodécimo) do período e não é comparado com o teto constitucional da Câmara, cuja base não é este recorte; ausência nunca vira zero.",
            "Para onde foi cada real compõe a despesa liquidada por natureza do RREO Anexo 01 (acumulado até o bimestre, exceto intra-orçamentárias, extrato decidindo) em fatias de cada R$ 100 — folha de pagamento, custeio, investimento e dívida — sem dupla contagem, com denominador e fórmula declarados, resíduo para fechar 100 declarado sem dono, conferências contra despesas correntes e de capital do mesmo anexo e por habitante com a população do próprio relatório. Inversões financeiras sem registro são declaradas e só entram quando declaradas. Evolução no mesmo bimestre dos exercícios anteriores, extrato ano a ano, valores nominais e variação em pontos percentuais; mediana de cidades do mesmo porte (folha e investimento) no mesmo exercício e bimestre, sem ranking. Folha do Anexo 01 não é a despesa com pessoal da LRF e nenhum limite ou mínimo é calculado aqui (mínimos só do Anexo 14 quando citados).",
            "Painel visual da cidade (MCP App) é recurso ui:// autocontido ligado a cartao_do_cidadao, o_que_mudou_no_bimestre e custo_da_camara_cidade: exibe os mesmos campos da resposta textual, com fonte, período, denominadores, mínimos só do Anexo 14, parcialidade e estado vazio honesto, sem cálculo novo, sem recurso externo e sem rastreamento; sem suporte a MCP Apps, a resposta textual continua completa. Ainda não provado em cliente MCP Apps real.",
            "Cache longo por endpoint (dado bimestral), erro e vazio nunca cacheados; SICONFI_CACHE_SEGUNDOS=0 desliga.",
        ],
        "limitacoes": [
            "Dado autodeclarado pelo ente; não é auditoria e divergência não é prova de irregularidade.",
            "Atrasos, ausências e retificações existem: não entregue nunca vira zero, e a data da entrega usada é declarada.",
            "Comparação entre cidades de portes muito diferentes é frágil; porte, ano da população e período são declarados. Ranking sai só com denominador declarado e cobertura; per capita alto de município pequeno é efeito de repartição e custo fixo, não qualidade. Pares do mesmo porte pareiam só por população: realidade parecida não é garantida, e a posição entre pares não é ranking de mérito.",
            "Empenhado, liquidado e pago são etapas distintas; superávit de execução não é lucro; restos a pagar não é dívida escondida.",
            "Anexos 08 e 12 não existem na API: mínimos de educação (MDE/FUNDEB) e saúde (ASPS) só pelo Anexo 14 do RREO.",
            "População muda de patamar entre exercícios (efeito censo); série per capita longa avisa da quebra.",
            "Prazo de entrega usado para medir atraso é referência declarada (RREO/RGF 30 dias após o período; DCA 30 de abril); exceções por poder/porte não foram provadas.",
            "Projeção não é previsão oficial: receita, decretos, emendas e decisões de gestão mudam o fechamento; cenário recusado por base insuficiente não é zero nem sinal de problema.",
            "No demonstrativo simplificado o Anexo 14 pode voltar vazio (conferido em município pequeno): mínimos e saldo de restos anteriores ficam indisponíveis declarados, nunca estimados.",
        ],
        "alertas": [],
    }
