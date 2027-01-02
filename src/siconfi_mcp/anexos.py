"""Mapa anexo × pergunta, nascido do spike de validação da fonte.

Cada constante aqui foi conferida em consulta real (docs/validacao-fonte-
siconfi.md e reconferência na implementação do MVP): nomes de anexo, de
coluna e de ``cod_conta`` são os da API, não os do desenho. Se a fonte mudar
um nome, a ferramenta declara a conta como indisponível em vez de devolver
zero — conta ausente nunca vira número.
"""

from __future__ import annotations

# ------------------------------------------------------------------- RREO

ANEXO_RREO_BALANCO = "RREO-Anexo 01"
ANEXO_RREO_FUNCAO = "RREO-Anexo 02"
ANEXO_RREO_RCL = "RREO-Anexo 03"
ANEXO_RREO_RESUMO = "RREO-Anexo 14"
# Os Anexos 08 (MDE) e 12 (ASPS) não existem na API (provado no spike):
# mínimos de educação e saúde só pelo Anexo 14.

COL_RECEITA_ATE_BIMESTRE = "Até o Bimestre (c)"
# Previsão/dotação inicial (LOA) e atualizada são bases distintas: a
# inicial mede a credibilidade do orçamento aprovado, a atualizada mede
# a execução contra o orçamento vigente. Nunca se misturam num mesmo
# percentual. Nomes conferidos na API real em 29/12/2026 (Vitória/ES e
# Serra da Saudade/MG, demonstrativo padrão e simplificado).
COL_RECEITA_PREVISAO_INICIAL = "PREVISÃO INICIAL"
COL_RECEITA_PREVISAO_ATUALIZADA = "PREVISÃO ATUALIZADA (a)"
COL_DOTACAO_INICIAL = "DOTAÇÃO INICIAL (d)"
COL_DOTACAO_ATUALIZADA = "DOTAÇÃO ATUALIZADA (e)"
COL_EMPENHADA_ATE_BIMESTRE = "DESPESAS EMPENHADAS ATÉ O BIMESTRE (f)"
COL_LIQUIDADA_ATE_BIMESTRE = "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (h)"
COL_PAGA_ATE_BIMESTRE = "DESPESAS PAGAS ATÉ O BIMESTRE (j)"
COL_INSCRITA_RPNP = "INSCRITAS EM RESTOS A PAGAR NÃO PROCESSADOS (k)"

# Anexo 02 usa letras próprias nas colunas de função.
COL_FUNCAO_EMPENHADA = "DESPESAS EMPENHADAS ATÉ O BIMESTRE (b)"
COL_FUNCAO_LIQUIDADA = "DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)"
COL_FUNCAO_DOTACAO = "DOTAÇÃO ATUALIZADA (a)"
COL_FUNCAO_DOTACAO_INICIAL = "DOTAÇÃO INICIAL"
ROTULO_EXCETO_INTRA = "Total das Despesas Exceto Intra-Orçamentárias"
CONTA_TOTAL_FUNCAO = "DESPESAS (EXCETO INTRA-ORÇAMENTÁRIAS) (I)"

COL_RCL_12_MESES = "TOTAL (ÚLTIMOS 12 MESES)"
COL_RESUMO_ATE_BIMESTRE = "Até o Bimestre"

# Contas do Anexo 01 (balanço orçamentário).
CONTA_RECEITA_TOTAL = "TotalReceitas"
CONTA_RECEITA_EXCETO_INTRA = "ReceitasExcetoIntraOrcamentarias"
CONTA_RECEITA_INTRA = "ReceitasIntraOrcamentariasTotal"
CONTA_DESPESA_EXCETO_INTRA = "DespesasExcetoIntraOrcamentarias"
CONTA_DESPESA_TOTAL = "TotalDespesas"
# Despesa por natureza no Anexo 01 (coluna liquidada até o bimestre),
# conferida na API real em 29/12/2026 (Vitória/ES, 2025/6º bimestre):
# pessoal, juros e amortização são linhas próprias, exceto
# intra-orçamentárias; as variantes *Intra ficam fora da repartição.
CONTA_PESSOAL_NATUREZA = "PessoalEEncargosSociais"
CONTA_JUROS_DIVIDA = "JurosEEncargosDaDivida"
CONTA_AMORTIZACAO_DIVIDA = "AmortizacaoDaDivida"
# Despesa por natureza no Anexo 01 (coluna liquidada até o bimestre),
# conferida na API real em 02/01/2027 (Vitória/ES, demonstrativo
# padrão, e Serra da Saudade/MG, simplificado, 2025/6º bimestre):
# correntes = pessoal + juros + outras despesas correntes; capital =
# investimentos + inversões financeiras + amortização. Inversões
# financeiras não constavam em nenhum dos dois entes conferidos: conta
# ausente é declarada sem registro, nunca tratada como zero. As
# variantes *Intra ficam fora da repartição para não contar duas vezes.
CONTA_DESPESAS_CORRENTES = "DespesasCorrentes"
CONTA_DESPESAS_CAPITAL = "DespesasDeCapital"
CONTA_OUTRAS_DESPESAS_CORRENTES = "OutrasDespesasCorrentes"
CONTA_INVESTIMENTOS = "Investimentos"
CONTA_INVERSOES_FINANCEIRAS = "InversoesFinanceiras"

# Grupos de despesa por natureza do Anexo 01, na ordem de leitura do
# cidadão. (chave, nome cidadão, contas, explicação curta) — a fatia é
# calculada sobre a despesa liquidada exceto intra-orçamentárias,
# denominador declarado na resposta.
GRUPOS_DESPESA_NATUREZA = [
    (
        "folha_de_pagamento",
        "Folha de pagamento (pessoal e encargos)",
        [CONTA_PESSOAL_NATUREZA],
        "salários e encargos de quem trabalha para o ente",
    ),
    (
        "custeio",
        "Custeio (outras despesas correntes)",
        [CONTA_OUTRAS_DESPESAS_CORRENTES],
        "contratos, material e serviços que mantêm a cidade funcionando "
        "(remédio, merenda, limpeza, transporte)",
    ),
    (
        "investimento",
        "Investimento (investimentos e inversões financeiras)",
        [CONTA_INVESTIMENTOS, CONTA_INVERSOES_FINANCEIRAS],
        "obras, equipamentos e inversões financeiras liquidados no período",
    ),
    (
        "divida",
        "Dívida (juros e amortização)",
        [CONTA_JUROS_DIVIDA, CONTA_AMORTIZACAO_DIVIDA],
        "juros e pagamento do principal de dívidas",
    ),
]
# IPTU líquido dos últimos 12 meses no Anexo 03 (mesma conferência).
CONTA_IPTU_12_MESES = "IPTULiquidoExcetoTransferenciasEFUNDEB"

# Grupos de receita do Anexo 01, na ordem de leitura do cidadão.
# (cod_conta, nome, grupo) — participação calculada sobre a receita exceto
# intra-orçamentárias, denominador declarado na resposta.
GRUPOS_RECEITA = [
    ("ReceitaTributaria", "Impostos, taxas e contribuições de melhoria", "propria"),
    ("ReceitaDeContribuicoes", "Contribuições", "propria"),
    ("ReceitaPatrimonial", "Receita patrimonial", "propria"),
    ("ReceitaDeServicos", "Receita de serviços", "propria"),
    ("OutrasReceitasCorrentes", "Outras receitas correntes", "propria"),
    ("TransferenciasCorrentes", "Transferências correntes", "transferencias"),
    ("ReceitasDeOperacoesDeCredito", "Operações de crédito", "capital"),
    ("AlienacaoDeBens", "Alienação de bens", "capital"),
    ("AmortizacoesDeEmprestimos", "Amortizações de empréstimos", "capital"),
    ("TransferenciasDeCapital", "Transferências de capital", "transferencias"),
    ("OutrasReceitasDeCapital", "Outras receitas de capital", "capital"),
]

# Detalhe das transferências correntes no Anexo 01.
DETALHE_TRANSFERENCIAS = [
    ("TransferenciasCorrentesDaUniaoEDeSuasEntidades", "Da União e de suas entidades"),
    (
        "TransferenciasCorrentesDosEstadosEDoDistritoFederalEDeSuasEntidades",
        "Dos estados e do Distrito Federal e de suas entidades",
    ),
    ("TransferenciasCorrentesDeOutrasInstituicoesPublicas", "De outras instituições públicas"),
    ("TransferenciasCorrentesDeInstituicoesPrivadas", "De instituições privadas"),
    ("OutrasTransferenciasCorrentes", "Demais transferências correntes"),
]

# Anexo 03: detalhe dos últimos 12 meses (base diferente da do Anexo 01,
# declarada na resposta; percentuais não se misturam entre as duas bases).
DETALHE_12_MESES = [
    ("IPTULiquidoExcetoTransferenciasEFUNDEB", "IPTU"),
    ("ISSLiquidoExcetoTransferenciasEFUNDEB", "ISS"),
    ("ITBILiquidoExcetoTransferenciasEFUNDEB", "ITBI"),
    ("IRRFLiquidoExcetoTransferenciasEFUNDEB", "IRRF"),
    ("RREO3CotaParteDoFPM", "Cota-parte do FPM (União)"),
    ("RREO3CotaParteDoICMS", "Cota-parte do ICMS (estado)"),
    ("RREO3CotaParteDoIPVA", "Cota-parte do IPVA (estado)"),
    ("RREO3TransferenciasDoFUNDEB", "Transferências do FUNDEB"),
    ("RREO3OutrasTransferenciasCorrentes", "Outras transferências correntes"),
]
CONTA_RCL = "RREO3ReceitaCorrenteLiquida"
CONTA_RCL_AJUSTADA_ENDIVIDAMENTO = (
    "RREO3ReceitaCorrenteLiquidaAjustadaParaCalculoDosLimitesDeEndividamento"
)
CONTA_RCL_AJUSTADA_PESSOAL = (
    "RREO3ReceitaCorrenteLiquidaAjustadaParaCalculoDosLimitesDaDespesaComPessoal"
)

# Anexo 14 (demonstrativo simplificado do RREO): resumo, restos e mínimos.
CONTA_RESUMO_RECEITAS = "ReceitasRealizadasDemonstrativoSimplificadoBalancoOrcamentario"
CONTA_RESUMO_SUPERAVIT = "SuperavitOrcamentarioDemonstrativoSimplificadoBalancoOrcamentario"
CONTA_RESUMO_RCL = "ReceitaCorrenteLiquidaDemonstrativoSimplificado"
CONTA_RESTOS_TOTAL = "TotalRestosAPagarDemonstrativoSimplificado"
CONTA_RESTOS_PROCESSADOS = "RestosAPagarProcessadosDemonstrativoSimplificado"
CONTA_RESTOS_NAO_PROCESSADOS = "RestosAPagarNaoProcessadosDemonstrativoSimplificado"
MINIMOS = [
    (
        "MinimoAnualDasReceitasDeImpostosNaManutencaoEDesenvolvimentoDoEnsinoDemonstrativoSimplificado",
        "Educação (MDE): mínimo das receitas de impostos",
    ),
    (
        "MinimoAnualDoFUNDEBNaRemuneracaoDoMagisterioComEducacaoInfantilEnsinoFundamentalEMedioDemonstrativoSimplificado",
        "FUNDEB: mínimo na remuneração dos profissionais da educação básica",
    ),
    (
        "AplicacaoTotalDasDespesasComAcoesEServicosPublicosDeSaude",
        "Saúde (ASPS): mínimo das receitas de impostos",
    ),
]
COL_MINIMO_VALOR = "Valor Apurado Até o Bimestre"
COL_MINIMO_PERCENTUAL = "% Mínimo a Aplicar no Exercício"
COL_MINIMO_APLICADO = "% Aplicado Até o Bimestre"

# ------------------------------------------------------------------- RGF

ANEXO_RGF_RESUMO = "RGF-Anexo 06"
# Anexo 01 do RGF: despesa com pessoal mês a mês dos últimos 12 meses
# (colunas <MR-11>..<MR>), conferido na API real em 29/12/2026 nos
# demonstrativos padrão e simplificado. É o que permite projetar a
# janela de 12 meses até dezembro substituindo os meses que saem.
ANEXO_RGF_PESSOAL = "RGF-Anexo 01"
# A série mensal é a despesa líquida; o total do limite soma a ela as
# inscritas em restos a pagar não processados (coluna (b)), conferido
# na API real em 29/12/2026: total = líquida 12 meses + RPNP.
CONTA_PESSOAL_LIQUIDA_MENSAL = "DespesaComPessoalLiquida"
CONTA_PESSOAL_TOTAL = "DespesaComPessoalTotal"
COLUNAS_MENSAIS_12M = ["<MR-11>"] + [f"<MR-{i}>" for i in range(10, 0, -1)] + ["<MR>"]

# Contas do Anexo 06 do RGF: limites já calculados pela fonte.
# (cod_conta, nome) — valor e % sobre a RCL ajustada vêm em colunas próprias.
CONTA_RGF_RCL = "ReceitaCorrenteLiquida"
CONTA_RGF_RCL_AJUSTADA_ENDIVIDAMENTO = (
    "ReceitaCorrenteLiquidaAjustadaParaCalculoDosLimitesDeEndividamentoDemonstrativoSimplificado"
)
CONTA_RGF_RCL_AJUSTADA_PESSOAL = "ReceitaCorrenteLiquidaAjustada"
CONTA_PESSOAL = "DespesaTotalComPessoalDemonstrativoSimplificado"
CONTA_PESSOAL_MAXIMO = "LimiteMaximoDespesaComPessoalDemonstrativoSimplificado"
CONTA_PESSOAL_PRUDENCIAL = "LimitePrudencialDespesaComPessoalDemonstrativoSimplificado"
CONTA_PESSOAL_ALERTA = "LimiteDeAlertaDespesaComPessoalDemonstrativoSimplificado"
CONTA_DIVIDA = "DividaConsolidadaLiquidaDemonstrativoSimplificado"
CONTA_DIVIDA_LIMITE = (
    "LimiteDefinidoPorResolucaoDoSenadoFederalDividaConsolidadaDemonstrativoSimplificado"
)
CONTA_GARANTIAS = "TotalDasGarantiasConcedidasDemonstrativoSimplificado"
CONTA_GARANTIAS_LIMITE = (
    "LimiteDefinidoPorResolucaoDoSenadoFederalGarantiasDemonstrativoSimplificado"
)
CONTA_OPERACOES_CREDITO = "OperacoesDeCreditoInternasEExternasDemonstrativoSimplificado"
CONTA_OPERACOES_LIMITE = (
    "LimiteDefinidoPeloSenadoFederalParaOperacoesDeCreditoExternasEInternasDemonstrativoSimplificado"
)
COL_PERCENTUAL_RCL = "% SOBRE A RCL AJUSTADA"

# ------------------------------------------------- funções de governo (28)
# Lista oficial da classificação funcional (Portaria MOG 42/1999 e
# atualizações). No Anexo 02 o cod_conta é o mesmo para todas as linhas:
# função e subfunção se distinguem só pelo nome, e somar a lista inteira
# conta em dobro. Os nomes são os que a API devolve em `conta`.

FUNCOES = [
    ("01", "Legislativa"),
    ("02", "Judiciária"),
    ("03", "Essencial à Justiça"),
    ("04", "Administração"),
    ("05", "Defesa Nacional"),
    ("06", "Segurança Pública"),
    ("07", "Relações Exteriores"),
    ("08", "Assistência Social"),
    ("09", "Previdência Social"),
    ("10", "Saúde"),
    ("11", "Trabalho"),
    ("12", "Educação"),
    ("13", "Cultura"),
    ("14", "Direitos da Cidadania"),
    ("15", "Urbanismo"),
    ("16", "Habitação"),
    ("17", "Saneamento"),
    ("18", "Gestão Ambiental"),
    ("19", "Ciência e Tecnologia"),
    ("20", "Agricultura"),
    ("21", "Organização Agrária"),
    ("22", "Indústria"),
    ("23", "Comércio e Serviços"),
    ("24", "Comunicações"),
    ("25", "Energia"),
    ("26", "Transporte"),
    ("27", "Desporto e Lazer"),
    ("28", "Encargos Especiais"),
]
NOMES_FUNCOES = {nome for _codigo, nome in FUNCOES}
CODIGO_FUNCAO = {nome: codigo for codigo, nome in FUNCOES}
