"""Regras de negócio e tradução cidadã das consultas ao SICONFI.

Oito ferramentas do MVP sobre o mapa anexo × pergunta provado no spike
(docs/validacao-fonte-siconfi.md). Regras que atravessam todas:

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

import datetime as dt
import unicodedata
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
        percentual = _valor(linhas, conta, anexos.COL_PERCENTUAL_RCL)
        valor = None
        for linha in linhas:
            if linha.get("cod_conta") == conta and linha.get("coluna") != anexos.COL_PERCENTUAL_RCL:
                valor = _numero(linha.get("valor"))
                break
        return valor, percentual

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


# ------------------------------------------------------- cobertura/método


def cobertura_e_metodologia() -> dict[str, Any]:
    """O que a fonte cobre, o frescor de cada relatório e os limites honestos."""
    return {
        "estado_do_projeto": (
            "Versão 0.1.0 (26/12/2026): MVP com as oito ferramentas "
            "iniciais, publicado no PyPI e no registro MCP. Spike de "
            "validação da fonte concluído em 25/12/2026; comparar cidades "
            "e testes em clientes são os próximos passos do roadmap."
        ),
        "ferramentas": [
            "buscar_ente",
            "panorama_fiscal",
            "receitas_do_ente",
            "despesas_por_funcao",
            "limites_lrf",
            "entregas_e_prazos",
            "historico_fiscal",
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
            "fora_do_mvp": "MSC (Matriz de Saldos Contábeis), detalhe contábil mensal de valor cidadão baixo; comparação entre cidades e ranking são itens seguintes do roadmap.",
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
            "Cache longo por endpoint (dado bimestral), erro e vazio nunca cacheados; SICONFI_CACHE_SEGUNDOS=0 desliga.",
        ],
        "limitacoes": [
            "Dado autodeclarado pelo ente; não é auditoria e divergência não é prova de irregularidade.",
            "Atrasos, ausências e retificações existem: não entregue nunca vira zero, e a data da entrega usada é declarada.",
            "Comparação entre cidades de portes muito diferentes é frágil; porte, ano da população e período são declarados, e ranking sem denominador não sai.",
            "Empenhado, liquidado e pago são etapas distintas; superávit de execução não é lucro; restos a pagar não é dívida escondida.",
            "Anexos 08 e 12 não existem na API: mínimos de educação (MDE/FUNDEB) e saúde (ASPS) só pelo Anexo 14 do RREO.",
            "População muda de patamar entre exercícios (efeito censo); série per capita longa avisa da quebra.",
            "Prazo de entrega usado para medir atraso é referência declarada (RREO/RGF 30 dias após o período; DCA 30 de abril); exceções por poder/porte não foram provadas.",
        ],
        "alertas": [],
    }
