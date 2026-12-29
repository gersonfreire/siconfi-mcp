# Validação da fonte — API de dados abertos do SICONFI

Spike executado em 25/12/2026, sem chave nem cadastro, com consultas reais à
API oficial. Entes de prova, de portes distintos: São Paulo/SP (3550308,
capital, ~12,2 milhões), Vitória/ES (3205309, capital, ~343 mil), Serra da
Saudade/MG (3166600, menor município do país, 856 habitantes) e o estado do
Espírito Santo (32). Exercícios de prova: 2025 fechado e 2026 em andamento.

> Projeto independente e não oficial. Fonte: Secretaria do Tesouro Nacional,
> SICONFI — https://apidatalake.tesouro.gov.br/docs/siconfi/

## Veredito

**Fonte aprovada para construir.** A API responde sem identificação, os
totais conferem entre anexos ao centavo nos casos provados, a população do
ente vem na própria resposta (viabiliza o per capita sem fonte externa), os
limites da LRF vêm calculados no RGF e o extrato de entregas distingue
entrega, retificação e ausência. Os cuidados são de desenho, não de
viabilidade: município pequeno usa demonstrativo **simplificado** (tipo e
periodicidade diferentes), ausência e erro de parâmetro devolvem o mesmo
vazio, e a população muda de patamar entre exercícios (efeito censo) —
detalhes abaixo.

## 1. Endpoints provados

Base: `https://apidatalake.tesouro.gov.br/ords/siconfi/tt`

| Endpoint | Parâmetros provados | Resposta |
|---|---|---|
| `GET /entes` | nenhum | 5.598 entes numa página (limite 6.000), ~867 KB, 0,9–1,8 s |
| `GET /rreo` | `an_exercicio`, `nr_periodo` (bimestre 1–6), `co_tipo_demonstrativo`, `id_ente`; opcionais `no_anexo`, `limit`, `offset` | 1.769–4.951 linhas conforme o porte, 1,2–3,2 s |
| `GET /rgf` | `an_exercicio`, `nr_periodo`, `in_periodicidade` (`Q`/`S`), `co_tipo_demonstrativo`, `co_esfera`, `co_poder`, `id_ente` | 212–620 linhas, 0,8–1,5 s |
| `GET /dca` | `an_exercicio`, `id_ente` | 814–2.092 linhas, 1,8–2,3 s |
| `GET /extrato_entregas` | `id_ente`, `an_referencia` | 26–103 linhas, 0,5–1,0 s |

Formato comum: JSON `{items, hasMore, limit, offset, count}`, paginação
padrão de 5.000 itens. `limit`/`offset` funcionam (provado com
`limit=10&offset=10`, `hasMore=true`). `no_anexo` filtra de verdade
(`RREO-Anexo 01` devolveu só as 495 linhas do anexo, contra 3.194 do
relatório inteiro) — é o filtro que mantém cada ferramenta leve: buscar só
os anexos da pergunta, nunca o relatório inteiro.

**Armadilha provada:** no `/rgf`, omitir `co_esfera`/`co_poder`/
`in_periodicidade` devolve **200 com zero linhas**, indistinguível de
"ente não entregou". O mesmo vazio aparece para período ainda não vencido
(RREO 2026, bimestre 6, em 25/12) e para ente inexistente (9999999). Logo:
vazio nunca é interpretado sozinho — a ferramenta confirma no
`/extrato_entregas` se houve entrega daquele período antes de declarar
"não entregou", e os parâmetros obrigatórios vão sempre completos.

**Limite de uso:** a página oficial diz que não há identificação nem
remuneração, JSON com 5.000 itens/página e que é preciso obedecer às
orientações de uso para evitar bloqueio. O spike respeitou ~1 requisição
por segundo e não encontrou bloqueio nem cabeçalho de limite nas respostas
provadas. Desenho: cache longo (dado bimestral), `no_anexo` sempre, e
nenhuma varredura de todos os entes por pergunta — ranking estadual é
exceção declarada, com cache.

## 2. Entes e população (per capita)

`/entes` devolveu 5.598 registros: 5.570 municípios, 26 estados, DF e
União. Campos: `cod_ibge`, `ente`, `capital` (`"1  "`/`"0  "`, com espaços),
`regiao`, `uf`, `esfera` (`M`/`E`/`D`/`U`), `exercicio`, `populacao`,
`cnpj`. Nenhuma população nula ou zerada, nenhum CNPJ ausente. Nome ambíguo
existe de verdade ("Santa Rita" em PB e MA) — `buscar_ente` devolve
candidatos, como desenhado. A lista inteira tem ~867 KB: cabe embutida com
atualização periódica, ou buscada uma vez e cacheada; decidir no MVP pelo
frescor (a lista já vem com `exercicio` do ano seguinte em dezembro).

**População:** vem em `/entes` e também em cada linha de RREO/RGF/DCA e do
extrato, sempre a do exercício consultado. Vitória: 369.534 (2023),
331.785 (2024 e 2025), 343.378 (2026; `/entes` já mostra 2027 com o mesmo
valor). Ou seja, há quebra de patamar entre 2023 e 2024 (efeito da
reestimativa pós-censo) — per capita de anos diferentes usa a população de
cada ano e declara isso; série per capita longa avisa da quebra. Sem
população confiável no período, per capita é recusado com motivo, nunca
estimado. Exemplo provado (Vitória, 2025, população 331.785 do próprio
relatório): saúde liquidada R$ 471,9 milhões = **R$ 1.422,18/habitante**;
educação R$ 810,9 milhões = **R$ 2.444,03/habitante**.

Ressalva: a população da União em `/entes` (8.569.324) não é a do país —
não usar per capita para a esfera federal a partir desse campo.

## 3. Mapa anexo × pergunta

### RREO (bimestral; simplificado para município pequeno)

Anexos presentes em Vitória/SP/ES 2025, bimestre 6: 01, 02, 03, 04, 06, 07,
09, 10-RPPS, 11, 13, 14. **Não existem Anexo 08 (MDE) nem Anexo 12 (ASPS)
na API** (consulta direta devolveu zero): educação e saúde mínimas aparecem
só resumidas no Anexo 14. No bimestre 5 de 2026 vêm menos anexos (01, 02,
03, 04, 06, 07, 14) — anexo de fechamento só no bimestre 6.

| Pergunta | Onde mora | Chaves provadas |
|---|---|---|
| Arrecadou quanto? | Anexo 01 | `TotalReceitas`, coluna `Até o Bimestre (c)`; detalhe por natureza (`ReceitaTributaria`, `TransferenciasCorrentes` e filhas União/Estados) |
| Empenhou, liquidou, pagou? | Anexo 01 | `DespesasExcetoIntraOrcamentarias` nas colunas `DESPESAS EMPENHADAS/LIQUIDADAS/PAGAS ATÉ O BIMESTRE`; natureza (`PessoalEEncargosSociais` etc.) |
| Saúde/educação por habitante? | Anexo 02 | função pelo **nome** em `conta` ("Saúde", "Educação"), coluna `DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)`, `rotulo` = total exceto intra |
| Receita própria × transferências? | Anexos 01 e 03 | Anexo 03 detalha IPTU, ISS, ITBI, FPM, ICMS, IPVA, FUNDEB nos últimos 12 meses |
| RCL? | Anexo 03 | `RREO3ReceitaCorrenteLiquida`, coluna `TOTAL (ÚLTIMOS 12 MESES)`, mais as duas RCL ajustadas (endividamento e pessoal) |
| Restos a pagar? | Anexos 07 e 14 | Anexo 14 resume processados/não processados por poder, com inscrição, cancelamento, pagamento e saldo |
| Mínimo de educação/saúde? | Anexo 14 | MDE 25% (Vitória aplicou 28,88%), FUNDEB magistério 70% (100%), ASPS 15% (17,68%) — valor, mínimo e % aplicado |
| Resultado do ano? | Anexo 14 | `SuperavitOrcamentario...` (Vitória 2025: +R$ 26,1 milhões) e metas primária/nominal |

Cuidados provados no Anexo 02: `cod_conta` é o mesmo para todas as linhas
(`RREO2TotalDespesas`) — função e subfunção se distinguem só pelo nome em
`conta`, numa lista plana que mistura os dois níveis e linhas "FUxx -
Administração Geral/Demais Subfunções". O mapa precisa da lista oficial das
28 funções para separar função de subfunção; somar a lista inteira conta em
dobro. O total do anexo confere com o Anexo 01 (abaixo).

### RGF (quadrimestral; semestral simplificado para município pequeno)

Anexos: 01 pessoal, 02 dívida, 03 garantias, 04 operações de crédito, 05
caixa/restos, 06 demonstrativo simplificado. Os limites vêm **calculados**:
Vitória, Executivo, 2025/Q3 — despesa total com pessoal R$ 1,331 bilhão =
41,17% da RCL ajustada, contra limite máximo de 54% (prudencial 51,3%,
alerta 48,6%, Anexo 06); dívida consolidada líquida **negativa** em
R$ −1,309 bilhão (−40,26% da RCL ajustada) — caixa maior que a dívida, fato
a traduzir, não erro. `limites_lrf` lê o Anexo 06 e confere com 01/02, sem
recalcular percentual por conta própria quando a fonte já o declara.

### DCA (anual)

Anexos I-AB (balanço patrimonial, contas PCASP hierárquicas por
`cod_conta`), I-C (receitas), I-D (despesas por categoria), I-E (despesas
por função), I-F/I-G (restos a pagar), I-HI (variações patrimoniais).
Vitória 2025 já entregue em 25/12/2026 (extrato: 30/04/2026). Serve ao
histórico anual e ao patrimônio; o MVP vive de RREO+RGF+extrato, DCA entra
como conferência anual.

### Extrato de entregas

Uma linha por instituição × entregável × período: `entregavel`,
`periodo`, `periodicidade`, `status_relatorio`, `data_status`,
`forma_envio`, `tipo_relatorio` (`P` padrão, `S` simplificado). Inclui
Câmara/Assembleia e demais poderes — filtrar pela instituição do Executivo
para a pergunta da prefeitura/governo. MSC aparece mensal e fica fora do
MVP, como desenhado.

## 4. Município pequeno: demonstrativo simplificado

Serra da Saudade (856 habitantes) não responde a `co_tipo_demonstrativo=
RREO`/`RGF`: entrega **"RREO Simplificado"** (bimestral, 1.769 linhas,
anexos 01, 02, 03, 04, 06, 07, 09, 11, 14 — sem 10-RPPS, 13) e **"RGF
Simplificado" semestral** (`in_periodicidade=S`, período 1–2; sem Anexo 05
no 1º semestre). A ferramenta decide o tipo pela população/esfera e, na
dúvida, confirma no extrato (`tipo_relatorio=S`) — nunca declara "não
entregou" por ter perguntado pelo tipo errado. Comparação entre cidades
precisa declarar quando um lado é simplificado (menos anexos, RGF
semestral contra quadrimestral).

## 5. Retificação e ausência

- **Retificação:** o extrato guarda **uma linha por período**, com
  `status_relatorio=RE` e `data_status` da retificação; a data original se
  perde. Provado: ES retificou o RREO 2025/bimestre 6 em 10/05/2026 e o RGF
  Q3 na mesma data; Serra da Saudade retificou o RGF simplificado 2025/S2
  em 30/01/2026. A API de dados devolve a versão vigente. Resposta declara
  "retificado em <data>" quando o extrato mostrar `RE`.
- **Homologado:** `status_relatorio=HO`, com data/hora da entrega — dá para
  medir atraso contra o prazo legal (RREO até 30 dias após o bimestre;
  Vitória entregou os bimestres de 2026 entre 28 e 30 dias, Serra da
  Saudade o bimestre 1 de 2025 em 09/04, com atraso). Prazo exato por
  relatório/poder entra no mapa do MVP, com a regra citada.
- **Ausência:** período não entregue simplesmente não aparece no extrato e
  a consulta de dados devolve vazio com 200. Distinguir "não entregou" de
  "ainda não venceu" é conta de calendário + extrato, nunca do vazio
  sozinho. Ente inexistente também devolve vazio com 200 nos dois
  endpoints — validar o código IBGE contra `/entes` antes.

## 6. Qualidade e conferências

Conferências entre anexos, Vitória 2025/bimestre 6 — todas batem ao
centavo: receita realizada Anexo 01 = Anexo 14 (R$ 3.786.072.168,87);
despesa liquidada exceto intra Anexo 01 = total (I) do Anexo 02
(R$ 3.303.986.871,85); RCL Anexo 03 = Anexo 14 (R$ 3.254.143.515,86) e =
RGF Anexo 02/03/04. Essas conferências viram teste e alerta: se um dia não
baterem, a resposta mostra os dois valores e declara a divergência.

Valores negativos são normais e numerosos (321 de 3.194 linhas em Vitória;
408 em ES): deduções, resultados, dívida líquida negativa, saldos. Zero é
raro (0 em Vitória/ES/Serra, 6 em SP) e nenhum `valor` nulo nas amostras.
Nada de tratar negativo como erro nem zero como ausência.

Latência típica medida: extrato 0,5–1,0 s; RGF 0,8–1,5 s; RREO 1,2–3,2 s
(cresce com o porte); DCA 1,8–2,3 s; `/entes` 0,9–1,8 s. Com `no_anexo` e
cache, cada ferramenta fica em 1–3 consultas curtas.

## 7. Termos de uso

Página oficial (Tesouro Transparente, lida em 25/12/2026): API de dados
abertos, sem identificação e sem remuneração, JSON, 5.000 itens/página,
obedecer às orientações de uso para evitar bloqueio. O desenho não
redistribui base: consulta ao vivo com crédito à fonte (STN/SICONFI, link
oficial e período em toda resposta). Licença de redistribuição de base
derivada segue não confirmada e fora do caminho.

## 8. O que continua não provado

- Prazo legal exato de cada relatório/poder para medir atraso (regra geral
  do RREO confirmada na página oficial; RGF/DCA e exceções, a fechar no
  mapa do MVP).
- Comportamento sob uso intenso (bloqueio): não testado, por respeito à
  fonte; desenho assume cache e `no_anexo`.
- Anos antigos (antes de 2023) e mudanças históricas de anexo/conta: o
  histórico longo precisa de prova própria antes de ser prometido.
- MSC: fora do MVP, não provada.
- Nome/pacote livres no PyPI e no registro MCP: conferir antes de
  anunciar (repositório público já criado).

## Decisões para o MVP, a partir do spike

1. Toda consulta de dados é precedida/confirmada pelo extrato quando o
   resultado vier vazio; "não entregou", "ainda não venceu" e "tipo
   simplificado" são estados distintos na resposta.
2. Tipo de demonstrativo e periodicidade derivam de esfera/população e são
   confirmados no extrato (`P`/`S`, `Q`/`S`).
3. `no_anexo` sempre; cache longo por ente/período/anexo; erro e vazio
   nunca cacheados como dado.
4. Per capita usa a população do próprio relatório/ano, declarada; quebra
   de patamar populacional vira alerta em série histórica.
5. Anexo 02 exige a lista oficial de funções para separar função de
   subfunção; Anexo 08/12 não existem na API — MDE/ASPS só pelo Anexo 14.
6. Limites da LRF lidos do RGF Anexo 06 e conferidos com Anexos 01/02;
   dívida líquida negativa é traduzida, não escondida.
7. Conferências entre anexos (receita, despesa liquidada, RCL) rodam em
   toda resposta que usar os dois lados; divergência vira alerta com os
   dois valores.

## 9. Conferência de `cidades_do_mesmo_porte` (27/12/2026)

População de pareamento conferida contra a API real: `/entes` traz
população válida para os 5.570 municípios, todos do mesmo exercício
declarado (2027 nesta conferência), com `uf` e `regiao` — selecionar
pares custa uma leitura da lista (cache de 24 h), e o per capita dos
indicadores continua com a população do próprio relatório e exercício
fiscal, declarada separada.

Armadilha nova registrada: a API não garante ordem estável entre
páginas. Com páginas de 5.000, a leitura de `/entes` devolveu 597
registros duplicados e perdeu os 78 municípios do ES (5.598 linhas,
5.001 códigos únicos); com página de 10.000, a lista vem inteira numa
leitura só (5.598 códigos únicos). O cliente passou a pedir página de
10.000.

Conferência da ferramenta (mesma UF, faixa 0,5×–2×, 2025, 6º
bimestre):

- **Vitória/ES** (população de pareamento 343.378, exercício 2027):
  5 candidatos na faixa entre os 77 municípios do ES além da cidade,
  5 incluídos (Cariacica, Vila Velha, Serra, Cachoeiro de Itapemirim
  e Linhares), nenhum excluído. Receita por habitante de
  R$ 11.411,22 contra mediana dos pares de R$ 5.725,53 (posição 1 de
  6 por valor); dependência de transferências de 40,47% contra
  mediana de 65,79% (posição 6 de 6). 26 chamadas à API, a primeira
  leitura da lista de entes incluída; cerca de 30 segundos sem cache.
- **Serra da Saudade/MG** (856 habitantes, demonstrativo
  simplificado): 9 candidatos na faixa entre os 852 municípios de MG
  além da cidade, 9 incluídos, nenhum excluído na coleta; na dívida
  sobre a RCL, 7 pares comparáveis e 2 excluídos nomeados por conta
  ausente no RGF. Receita por habitante de R$ 34.644,60 contra
  mediana de R$ 19.338,98 (posição 1 de 10 por valor — per capita
  alto de município pequeno é efeito de repartição e custo fixo, não
  qualidade); dependência de 92,45% contra mediana de 92,20%. 42
  chamadas; cerca de 37 segundos sem cache.

Posição é por valor, maior primeiro, sem ranking de mérito, e
população é o único critério de pareamento: função regional,
capitalidade e base econômica não são controladas.

## 10. Conferência de projeção e credibilidade (29/12/2026)

Colunas novas conferidas na API real (Vitória/ES, demonstrativo
padrão, e Serra da Saudade/MG, simplificado): no RREO Anexo 01,
`PREVISÃO INICIAL` e `DOTAÇÃO INICIAL (d)` ao lado das atualizadas; no
Anexo 02, `DOTAÇÃO INICIAL` por função; no RGF Anexo 01, a série
mensal de pessoal é `DespesaComPessoalLiquida` nas colunas
`<MR-11>`..`<MR>` e o total do limite (`DespesaComPessoalTotal`,
coluna `Valor`) é a líquida de 12 meses mais as inscritas em restos a
pagar não processados; no RREO Anexo 03, a RCL ajustada para pessoal
traz as mesmas colunas mensais. No demonstrativo simplificado de
Serra da Saudade o Anexo 14 voltou vazio no 4º e no 5º bimestres de
2026: mínimos e saldo de restos anteriores ficam indisponíveis
declarados, nunca estimados.

Conferência das ferramentas:

- **`projecao_fechamento_exercicio`** (5º bimestre de 2026 entregue
  nos dois entes): Vitória projeta resultado orçamentário central de
  cerca de R$ 155 milhões e pessoal de 32,62% da RCL ajustada no
  cenário central (36,99% no RGF entregue), sem alerta preventivo;
  Serra da Saudade projeta resultado central de cerca de
  −R$ 0,2 milhão, com alerta preventivo de resultado e parcialidade
  declarada pelo Anexo 14 vazio. Projeção estatística, não oficial.
- **`credibilidade_do_orcamento`** (2021–2025, fechamentos entregues
  nos dois entes): Vitória arrecadou acima da previsão inicial nos
  cinco anos (erro médio de +14,64%, receita cronicamente
  subestimada pelo critério declarado) com créditos adicionais
  líquidos médios de 20,69% da dotação inicial; Serra da Saudade teve
  erro médio de receita de +2,75% sem padrão crônico. Pares do mesmo
  porte na mesma UF incluídos com denominador declarado nos dois
  casos. Erro de previsão não é má gestão por si.
