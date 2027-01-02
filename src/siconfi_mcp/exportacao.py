"""Exportação das respostas em Markdown e CSV, com a fonte dentro do conteúdo.

Mesmo padrão dos projetos irmãos: ``formato="markdown"`` devolve um relatório
pronto para colar num documento (título, parâmetros, fonte, aviso de
parcialidade e tabelas por seção) e ``formato="csv"`` devolve uma planilha
só, com números crus (vírgula separadora, ponto decimal), fonte e aviso nas
linhas ``#`` do topo e a coluna ``secao`` identificando a parte de cada
registro nas respostas combinadas. Funções puras: recebem a resposta já
consultada e não guardam relatório nenhum no servidor.
"""

from __future__ import annotations

import csv
import io
import json
from typing import Any

FORMATOS = ("json", "markdown", "csv")

TITULOS = {
    "cobertura_e_metodologia": "SICONFI — cobertura e metodologia",
    "buscar_ente": "SICONFI — busca de ente",
    "panorama_fiscal": "SICONFI — panorama fiscal",
    "receitas_do_ente": "SICONFI — receitas do ente",
    "despesas_por_funcao": "SICONFI — despesas por função",
    "limites_lrf": "SICONFI — limites da LRF",
    "entregas_e_prazos": "SICONFI — entregas e prazos",
    "historico_fiscal": "SICONFI — histórico fiscal",
    "comparar_cidades": "SICONFI — comparar cidades",
    "dependencia_transferencias": "SICONFI — dependência de transferências",
    "ranking_municipios_uf": "SICONFI — ranking de municípios da UF",
    "dinheiro_federal_na_cidade": "SICONFI — dinheiro federal na cidade",
    "cidades_do_mesmo_porte": "SICONFI — cidades do mesmo porte",
    "projecao_fechamento_exercicio": "SICONFI — projeção do fechamento do exercício",
    "credibilidade_do_orcamento": "SICONFI — credibilidade do orçamento (LOA)",
    "cartao_do_cidadao": "SICONFI — cartão do cidadão (orçamento em linguagem simples)",
    "para_onde_foi_meu_iptu": "SICONFI — para onde foi meu IPTU (estimativa proporcional declarada)",
    "pauta_audiencia_publica": "SICONFI — pauta de audiência pública (perguntas com evidência)",
    "o_que_mudou_no_bimestre": "SICONFI — o que mudou no bimestre (linha do tempo fiscal)",
    "simulador_orcamento_cidadao": "SICONFI — simulador cidadão do orçamento (simulação hipotética)",
    "de_onde_vem_cada_real": "SICONFI — de onde vem cada real da minha cidade",
    "custo_da_camara_cidade": "SICONFI — quanto custa a Câmara da minha cidade",
    "para_onde_foi_cada_real": "SICONFI — para onde foi cada real da minha cidade",
}

# Chaves que nunca viram seção própria: a fonte vai no cabeçalho do conteúdo
# e o pedido de estrela é aviso da sessão, não dado do relatório.
_FORA_DAS_SECOES = {"fonte", "apoio_ao_projeto"}


def normalizar_formato(formato: str | None) -> str:
    """'json' (padrão), 'markdown' ou 'csv'; qualquer outro é erro claro."""
    texto = str(formato or "json").strip().lower()
    if texto not in FORMATOS:
        raise ValueError(
            f"Formato desconhecido: {formato!r}. Use 'json' (padrão), "
            "'markdown' ou 'csv'."
        )
    return texto


# ---------------------------------------------------------------- células


def achatar(item: Any, prefixo: str = "") -> dict[str, Any]:
    """Achata um registro: objetos aninhados viram colunas com ponto.

    Listas dentro do registro viram JSON compacto numa célula só, para não
    perder o conteúdo nem quebrar a tabela (o cruzamento sugerido, por
    exemplo, viaja inteiro na linha do ente).
    """
    if not isinstance(item, dict):
        return {prefixo or "valor": _celula(item)}
    plano: dict[str, Any] = {}
    for chave, valor in item.items():
        nome = f"{prefixo}.{chave}" if prefixo else str(chave)
        if isinstance(valor, dict) and valor:
            plano.update(achatar(valor, nome))
        else:
            plano[nome] = _celula(valor)
    return plano


def _celula(valor: Any) -> Any:
    if isinstance(valor, (list, dict)):
        return json.dumps(valor, ensure_ascii=False, separators=(",", ":"))
    return valor


def _colunas(planos: list[dict[str, Any]]) -> list[str]:
    colunas: list[str] = []
    for plano in planos:
        for nome in plano:
            if nome not in colunas:
                colunas.append(nome)
    return colunas


def _texto(valor: Any) -> str:
    """Valor como texto da célula: número cru, sem formatação de moeda."""
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, (list, dict)):
        return json.dumps(valor, ensure_ascii=False, separators=(",", ":"))
    return str(valor)


def _celula_markdown(valor: Any) -> str:
    return (
        _texto(valor)
        .replace("|", "\\|")
        .replace("\r\n", "<br>")
        .replace("\n", "<br>")
    )


def _linhas_fonte(fonte: dict[str, Any] | None) -> list[str]:
    """Resumo da fonte em linhas de texto, a partir do bloco `fonte`."""
    if not fonte:
        return []
    linhas = [f"Fonte oficial: {fonte.get('fonte_oficial', 'SICONFI')}"]
    if fonte.get("url_fonte"):
        linhas.append(f"URL da fonte: {fonte['url_fonte']}")
    if fonte.get("exercicio") is not None:
        linhas.append(f"Exercício: {fonte['exercicio']}")
    if fonte.get("periodo"):
        linhas.append(f"Período: {fonte['periodo']}")
    if fonte.get("metodo"):
        linhas.append(f"Método: {fonte['metodo']}")
    for limitacao in fonte.get("limitacoes") or []:
        linhas.append(f"Limitação: {limitacao}")
    return linhas


# ---------------------------------------------------------------- tabelas


def _tabela(itens: list[Any]) -> list[str]:
    planos = [achatar(item) for item in itens]
    colunas = _colunas(planos)
    if not colunas:
        return ["Nenhum registro nesta seção."]
    linhas = [
        "| " + " | ".join(_celula_markdown(c) for c in colunas) + " |",
        "|" + "---|" * len(colunas),
    ]
    linhas += [
        "| " + " | ".join(_celula_markdown(plano.get(c)) for c in colunas) + " |"
        for plano in planos
    ]
    return linhas


def para_markdown_secoes(
    titulo: str,
    parametros: dict[str, Any] | None,
    secoes: list[tuple[str, list[Any]]],
    fonte: dict[str, Any] | None = None,
    aviso: str | None = None,
) -> str:
    """Relatório em Markdown: título, parâmetros, fonte, aviso e seções."""
    partes = [f"# {titulo}", ""]
    if parametros:
        partes += ["## Parâmetros da consulta", "", "| Parâmetro | Valor |", "|---|---|"]
        partes += [
            f"| {_celula_markdown(k)} | {_celula_markdown(v)} |"
            for k, v in parametros.items()
        ]
        partes.append("")
    linhas_fonte = _linhas_fonte(fonte)
    if linhas_fonte:
        partes += ["## Fonte", ""]
        partes += [f"- {linha}" for linha in linhas_fonte]
        partes.append("")
    if aviso:
        partes += [f"> **Aviso:** {aviso}", ""]
    for nome, itens in secoes:
        partes += [f"## {nome} ({len(itens)})", ""]
        partes += _tabela(itens)
        partes.append("")
    return "\n".join(partes) + "\n"


def para_csv_secoes(
    secoes: list[tuple[str, list[Any]]],
    fonte: dict[str, Any] | None = None,
    aviso: str | None = None,
) -> str:
    """CSV de uma tabela só, com a coluna ``secao`` e números crus.

    Separador vírgula e decimal em ponto, para abrir em planilha e em
    pandas sem conversão. Fonte e aviso vão nas linhas ``#`` do topo
    (``pandas.read_csv(..., comment='#')`` as ignora).
    """
    saida = io.StringIO()
    for linha in _linhas_fonte(fonte):
        saida.write(f"# {linha}\n")
    if aviso:
        saida.write(f"# Aviso: {aviso}\n")
    planos: list[dict[str, Any]] = []
    for nome, itens in secoes:
        for item in itens:
            planos.append({"secao": nome, **achatar(item)})
    colunas = _colunas(planos)
    if not colunas:
        saida.write("# Nenhum registro retornado nesta consulta.\n")
        return saida.getvalue()
    escritor = csv.writer(saida, lineterminator="\n")
    escritor.writerow(colunas)
    for plano in planos:
        escritor.writerow([_texto(plano.get(coluna)) for coluna in colunas])
    return saida.getvalue()


# ---------------------------------------------------------------- seções


def _linhas_texto(valores: Any, campo: str) -> list[dict[str, Any]]:
    if not valores:
        return []
    if isinstance(valores, str):
        valores = [valores]
    return [{campo: valor} for valor in valores]


def _titulo_secao(chave: str) -> str:
    return chave.replace("_", " ").capitalize()


def _secoes_e_motivos(
    ferramenta: str, resposta: dict[str, Any]
) -> tuple[list[tuple[str, list[Any]]], list[str]]:
    """Seções exportáveis da resposta e motivos de parcialidade.

    Parcial é o que a própria resposta declara incompleto: erro, falha
    parcial declarada, período não entregue ou lista cortada. Alerta comum
    não torna a exportação parcial — ele viaja na seção Alertas e no aviso.
    A montagem é genérica (vale para as ferramentas do MVP sem regra nova):
    escalares viram Resumo, cada lista vira uma seção e cada objeto vira
    uma linha achatada.
    """
    secoes: list[tuple[str, list[Any]]] = []
    motivos: list[str] = []

    def secao(nome: str, itens: Any, *, sempre: bool = False) -> None:
        if itens is None:
            itens = []
        if isinstance(itens, dict):
            itens = [itens]
        if itens or sempre:
            secoes.append((nome, list(itens)))

    if "erro" in resposta:
        motivos.append("a consulta não retornou o resultado pedido")

    for chave in ("falhas_parciais", "parcial_motivos"):
        valores = resposta.get(chave) or []
        if valores:
            secao(_titulo_secao(chave), _linhas_texto(valores, "motivo"))
            motivos.extend(f"falha parcial: {valor}" for valor in valores)

    if resposta.get("parcial") is True and not motivos:
        motivos.append("a resposta declara resultado parcial")
    if resposta.get("entregue") is False:
        motivos.append("o período não foi entregue pelo ente")
    if resposta.get("pode_haver_mais") is True:
        motivos.append("pode haver mais registros além dos lidos")

    resumo = {
        chave: valor
        for chave, valor in resposta.items()
        if chave not in _FORA_DAS_SECOES
        and chave not in ("falhas_parciais", "parcial_motivos", "alertas")
        and not isinstance(valor, (list, dict))
    }
    secao("Resumo", [resumo] if resumo else [])

    for chave, valor in resposta.items():
        if chave in _FORA_DAS_SECOES or chave in (
            "falhas_parciais",
            "parcial_motivos",
            "alertas",
        ):
            continue
        if isinstance(valor, list):
            secao(_titulo_secao(chave), _linhas_texto(valor, "valor")
                  if valor and not isinstance(valor[0], dict) else valor)
        elif isinstance(valor, dict):
            secao(_titulo_secao(chave), [valor])

    secao("Alertas", _linhas_texto(resposta.get("alertas"), "alerta"))
    return secoes, motivos


def exportar(
    ferramenta: str,
    parametros: dict[str, Any] | None,
    resposta: dict[str, Any],
    formato: str,
) -> dict[str, Any]:
    """Resposta exportável: conteúdo pronto, parcialidade e fonte declaradas.

    O envelope segue o padrão dos irmãos: ``formato``, ``registros`` (linhas
    exportadas, somando as seções), ``parcial``, ``conteudo`` e, quando
    parcial, ``aviso`` — o mesmo aviso que vai dentro do conteúdo, para o
    relatório colado num documento não perder a ressalva. O pedido de
    estrela nunca entra na exportação.
    """
    formato_ok = normalizar_formato(formato)
    limpa = {k: v for k, v in resposta.items() if k != "apoio_ao_projeto"}
    secoes, motivos = _secoes_e_motivos(ferramenta, limpa)
    avisos = list(motivos)
    for alerta in limpa.get("alertas") or []:
        if alerta not in avisos:
            avisos.append(str(alerta))
    aviso = ". ".join(
        parte[:1].upper() + parte[1:] for parte in avisos if parte
    )
    if aviso and not aviso.endswith("."):
        aviso += "."
    fonte = limpa.get("fonte")
    parametros_limpos = {
        chave: valor
        for chave, valor in (parametros or {}).items()
        if valor is not None
    }
    if formato_ok == "csv":
        conteudo = para_csv_secoes(secoes, fonte, aviso or None)
    else:
        conteudo = para_markdown_secoes(
            TITULOS.get(ferramenta, "SICONFI — relatório da consulta"),
            parametros_limpos,
            secoes,
            fonte,
            aviso or None,
        )
    saida: dict[str, Any] = {
        "formato": formato_ok,
        "registros": sum(len(itens) for _, itens in secoes),
        "parcial": bool(motivos),
        "conteudo": conteudo,
    }
    if aviso:
        saida["aviso"] = aviso
    if fonte:
        saida["fonte"] = fonte
    return saida
