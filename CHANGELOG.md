# Changelog

Todas as mudanças relevantes deste projeto são registradas aqui. O formato
segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o
versionamento é o [SemVer](https://semver.org/lang/pt-BR/): recurso visível
novo sobe a minor, correção e documentação sobem a patch.

## [Não publicado]

## [0.18.0] - 2027-01-02

### Adicionado

- `para_onde_foi_cada_real` (issue #20): para onde foi cada real
  da minha cidade — de cada R$ 100 de despesa liquidada exceto
  intra-orçamentárias do bimestre entregue (RREO Anexo 01, extrato
  de entregas decidindo; denominador e fórmula declarados), quanto
  foi para folha de pagamento, custeio, investimento e dívida
  (juros e amortização), sem dupla contagem e com resíduo para
  fechar 100 declarado sem dono, em valor absoluto e por
  habitante (população do próprio relatório). Inversões
  financeiras sem registro são declaradas e só entram quando
  declaradas; conferências contra despesas correntes e de capital
  do mesmo anexo. Evolução no mesmo bimestre dos exercícios
  anteriores (padrão 5, até 6), extrato decidindo ano a ano,
  valores nominais, variação em pontos percentuais e quebra
  populacional sinalizada; mediana de cidades do mesmo porte sem
  ranking (novos indicadores `folha_percentual_despesa`,
  `investimento_percentual_despesa` e
  `investimento_por_habitante` em `cidades_do_mesmo_porte`, da
  coleta já existente, sem chamadas novas por par). Cartão
  compartilhável de até 700 caracteres, roteiro de perguntas para
  audiência pública, CSV das fatias, exportação Markdown/CSV e o
  roteiro `para_onde_foi_cada_real_da_minha_cidade`; liberada
  também no modo demonstração somente leitura, com teto de anos de
  evolução e de pares. Ausência nunca vira zero, simplificado e
  retificação declarados; folha do Anexo 01 não é a despesa com
  pessoal da LRF e nenhum limite ou mínimo é calculado aqui
  (mínimos só do Anexo 14 quando citados), custeio não é
  desperdício e investimento liquidado não é obra entregue.
  Testes offline de fatias, conta ausente, sem denominador,
  período não entregue, evolução e pares; conferida contra a API
  real em 02/01/2027 (Vitória/ES e Serra da Saudade/MG, 2025/6º
  bimestre, resíduo zero e conferências fechando, e Vitória com
  5 pares do mesmo porte).

## [0.17.0] - 2027-01-01

### Adicionado

- `custo_da_camara_cidade` (issue #16): quanto custa a Câmara da
  minha cidade — despesa liquidada da função Legislativa do
  bimestre entregue (RREO Anexo 02, extrato de entregas decidindo)
  por habitante (população do próprio relatório) e como fatia da
  despesa liquidada exceto intra-orçamentárias do mesmo recorte,
  com subfunções sem dupla contagem, evolução nos bimestres do
  exercício (acumulados, incremento só entre consecutivos
  entregues) e no mesmo bimestre dos exercícios anteriores
  (valores nominais, quebra populacional sinalizada) e mediana de
  cidades do mesmo porte sem ranking (novos indicadores
  `legislativa_por_habitante` e `legislativa_percentual_despesa`
  em `cidades_do_mesmo_porte`, com denominador declarado e
  excluídos nomeados). Cartão compartilhável de até 700
  caracteres, roteiro de perguntas para audiência/Câmara com
  documento a pedir, CSV da evolução, exportação Markdown/CSV e o
  roteiro `quanto_custa_a_camara_da_minha_cidade`; liberada também
  no modo demonstração somente leitura, com teto de anos de
  evolução e de pares. Ausência nunca vira zero, simplificado e
  retificação declarados, mínimos só do Anexo 14 quando citados;
  sem salário individual de vereador, sem ranking de Câmaras, sem
  juízo de gasto excessivo e sem comparação com o teto
  constitucional da Câmara, cuja base não é este recorte. Testes
  offline de entrega ausente, função ausente, sem denominador e
  sem população; conferida contra a API real em 01/01/2027
  (Vitória/ES e Serra da Saudade/MG no simplificado, 2026/5º
  bimestre, sem pares, e Vitória com 5 pares do mesmo porte).
- Painel visual da cidade (MCP App, issue #18): recurso `ui://`
  autocontido, sem recurso externo nem rastreamento, ligado a
  `cartao_do_cidadao`, `o_que_mudou_no_bimestre` e
  `custo_da_camara_cidade` por `_meta.ui.resourceUri`, replicando
  o padrão do Preço na Bomba. Seletores de cidade/UF, ano e
  bimestre chamam as próprias ferramentas; o painel exibe os
  mesmos campos da resposta textual (receita, saúde/educação por
  habitante, mínimos só do Anexo 14, mediana de pares com
  denominador, função Legislativa por habitante), com fonte,
  período, população, parcialidade, estado vazio honesto para
  período não entregue, acessível e com copiar do cartão textual
  exato. Fallback textual completo: sem suporte a MCP Apps, a
  resposta em texto continua íntegra e testada. Testes offline de
  registro, documento e renderização; ainda não provado em
  cliente MCP Apps real.

## [0.16.0] - 2027-01-01

### Adicionado

- `de_onde_vem_cada_real` (issue #19): de onde vem cada real da
  minha cidade — de cada R$ 100 de receita exceto
  intra-orçamentárias do bimestre entregue (RREO Anexo 01, extrato
  de entregas decidindo; denominador e fórmula declarados), quanto
  é receita própria e outras correntes, transferências correntes,
  transferências de capital e demais receitas de capital, sem
  dupla contagem, em valor absoluto e por habitante (população do
  próprio relatório); grupo sem registro recusa a fatia afetada e
  o resíduo para fechar 100 é declarado sem dono, nunca atribuído
  por chute. Origem das transferências correntes no mesmo recorte
  e detalhe de 12 meses de IPTU, ISS, ITBI e IRRF contra FPM,
  ICMS, IPVA e FUNDEB (Anexo 03, base separada e declarada;
  FUNDEB é origem mista vinculada à educação e transferência de
  saúde não é detalhada nas linhas provadas dos Anexos 01 e 03).
  Evolução no mesmo bimestre dos exercícios anteriores (padrão 5,
  até 6), extrato decidindo ano a ano, valores nominais, variação
  em pontos percentuais e quebra populacional acima de 5%
  sinalizada; mediana de cidades do mesmo porte no mesmo
  exercício e bimestre, com denominador declarado, excluídos
  nomeados e sem ranking. Cartão compartilhável de até 700
  caracteres, roteiro de perguntas para audiência pública, CSV
  das fatias, exportação Markdown/CSV e o roteiro
  `de_onde_vem_cada_real_da_minha_cidade`; liberada também no modo
  demonstração somente leitura, com teto de anos de evolução.
  Ausência nunca vira zero e dependência de transferências é fato
  estrutural, não acusação. Testes offline de entrega ausente,
  receita parcial e sem denominador; conferida contra a API real
  em 01/01/2027 (Vitória/ES, fatias fechando R$ 100, e Serra da
  Saudade/MG no simplificado, com fatias recusadas por grupos
  omitidos e resíduo declarado; 2026/5º bimestre, sem pares).

## [0.15.0] - 2026-12-31

### Adicionado

- Modo demonstração hospedado somente leitura (issue #17), código
  pronto e **nada hospedado ainda**: `MCP_MODO_DEMONSTRACAO=1` ou
  `siconfi-mcp --transporte http --demonstracao` sobe um endpoint MCP
  público sem chave nem conta, só com métodos e ferramentas de leitura
  (`ranking_municipios_uf` recusado pelo custo da varredura na fonte,
  com o caminho da instalação local; `limite_pares` e `anos` com teto
  5), limite de taxa por origem (endereço resumido em hash, só em
  memória, log de acesso desligado) e global por minuto, tetos
  diário/mensal de requisições e de chamadas à API do Tesouro por
  página buscada (acerto de cache não conta; extrato de entregas segue
  decidindo antes de qualquer número), teto de simultâneas, corpo até
  64 KiB, página de limites em `/` e `/demonstracao`, `/health` aberto
  só com status e versão e desligamento simples com
  `MCP_DEMONSTRACAO_DESLIGADA=1`. Não combina com token, caminho
  secreto nem OAuth; fora da máquina local, só sobe com
  `MCP_ALLOWED_HOSTS` e teto mensal de custo declarado em
  `MCP_DEMONSTRACAO_TETO_MENSAL_REAIS` (imposto também no painel do
  provedor; o código não controla fatura), e `MCP_PROXIES_CONFIAVEIS`
  define quais proxies podem informar a origem via
  `X-Forwarded-For`. Nenhum provedor foi contratado e nenhum custo foi
  assumido: decisão, critérios de desligamento, medição honesta de
  4 semanas (requisição não é pessoa), Portal fora por exigir chave do
  usuário e checklist de hospedagem em
  `docs/demonstracao-hospedada.md`. Stdio local segue gratuito e
  completo; testes offline em `tests/test_demonstracao.py`, sem
  endpoint no ar nem cliente real provados.

## [0.14.0] - 2026-12-31

### Adicionado

- `simulador_orcamento_cidadao` (issue #15): simulador cidadão do
  orçamento — a pessoa propõe mover pontos percentuais entre áreas
  (ex.: `["Saúde:+2", "Urbanismo:-2"]`, somando zero) sobre a
  despesa liquidada exceto intra-orçamentárias do bimestre entregue
  (RREO Anexo 02, extrato de entregas decidindo; base, período e
  população do relatório declarados) e recebe o envelope em reais e
  por habitante, com o total constante. Mínimos de educação/saúde
  só do Anexo 14, com efeito estimado sobre a base implícita do
  anexo (valor apurado sobre o percentual aplicado declarado) na
  premissa declarada de que cada real movido na função conta
  integralmente para o mínimo — conservadora na redução, teto
  otimista no reforço; hipótese que fecha o exercício abaixo do
  mínimo é recusada com motivo, sem número maquiado, e em bimestre
  intermediário sai como acompanhamento com compensação estimada
  sobre a base atual. FUNDEB não é verificável a partir da função
  Educação. Limites da LRF do RGF Anexo 06 mais recente encerrado
  até o fim do bimestre, com efeito indeterminado declarado
  (função não determina natureza da despesa). Base não comparável
  (Anexo 02 vazio, total ausente ou não positivo, soma das funções
  divergindo do total, função pedida sem registro, corte maior que
  o envelope da área) recusa sem número no lugar; ausência nunca
  vira zero. Traz cartão compartilhável rotulado como simulação
  hipotética sobre dado autodeclarado, com fonte e limites,
  roteiro para audiência pública, CSV dos movimentos, exportação
  Markdown/CSV e o roteiro
  `simulador_do_orcamento_da_minha_cidade`. Não é proposta oficial
  de orçamento, previsão de arrecadação nem recomendação de gestão
  ou voto. Testes offline de recusa, base não comparável e
  arredondamento; conferência contra a API real ainda pendente.

## [0.13.0] - 2026-12-30

### Adicionado

- `o_que_mudou_no_bimestre` (issue #14): linha do tempo fiscal
  bimestral citável — o bimestre entregue comparado com o anterior
  e com o mesmo bimestre do ano anterior (receita e despesa
  acumuladas de janeiro até o bimestre, despesa por função, saúde
  e educação por habitante com população do próprio relatório,
  mínimos de educação/FUNDEB/saúde só do RREO Anexo 14 e limites
  da LRF do RGF Anexo 06 mais recente encerrado até o fim do
  bimestre, com o simplificado/semestral de município pequeno
  declarado), com os eventos do extrato de entregas (entrega,
  atraso frente ao prazo de referência declarado e retificação)
  decidindo o estado antes de qualquer número. Maiores variações
  com base e denominador explícitos; percentual omitido quando a
  base é zero, negativa ou não comparável — no 1º bimestre, o
  acumulado de dois meses contra o fechamento do ano anterior é
  recusado sem campo de diferença — e indicador que já é
  percentual (mínimos e limites) variando em pontos percentuais.
  Incremento dos dois meses só dentro do mesmo exercício;
  comparação com o ano anterior em valores nominais declarados.
  Mediana de cidades do mesmo porte só no bimestre atual, sem
  ranking, com custo de chamadas declarado
  (`incluir_pares=false` pula a coleta). Traz
  `linha_do_tempo_markdown` citável, `cartao_compartilhavel` curto
  com cidade, bimestres comparados, fonte Tesouro/SICONFI
  autodeclarada e links da vitrine e do projeto, `variacoes_csv`,
  exportação Markdown/CSV com fonte e parcialidade e roteiro
  bimestral de controle social ligado à pauta de audiência
  (passos de acompanhamento e perguntas com documento a pedir),
  além do roteiro `o_que_mudou_no_bimestre_da_minha_cidade`.
  Ausência nunca vira zero nem "sem mudança"; percentual de
  mínimo em bimestre intermediário é acompanhamento, nunca
  fechamento do ano; nenhuma afirmação de irregularidade —
  variação é fato a perguntar. Testes offline de mudança,
  retificação, ausência e base não comparável; conferência contra
  a API real ainda pendente.

## [0.12.0] - 2026-12-30

### Adicionado

- `pauta_audiencia_publica` (issue #13): pauta pronta para audiência
  pública, sessão da Câmara ou reunião de conselho — até cinco
  perguntas em linguagem comum para ler em público, selecionadas por
  limiares declarados dos sinais já calculáveis (entregas e prazos do
  extrato; mínimos de educação/FUNDEB/saúde só do RREO Anexo 14;
  limites da LRF do RGF Anexo 06, com simplificado/semestral
  declarado; dependência de transferências do Anexo 01;
  saúde/educação por habitante contra a mediana de cidades do mesmo
  porte no mesmo exercício e bimestre; projeção estatística de
  fechamento; credibilidade da LOA), cada uma com evidência numérica,
  comparação justa só quando comparável (porte, período e
  denominador declarados; sem comparabilidade, nenhum campo de
  diferença percentual), fonte, exercício/período, limite do dado
  autodeclarado e documento a pedir à gestão. Traz pauta completa em
  Markdown, cartão textual compartilhável com fonte e período e CSV
  das evidências, além da exportação Markdown/CSV do pacote e do
  roteiro `pauta_de_audiencia_publica`. Nenhuma pergunta afirma
  irregularidade: sinal é ponto a esclarecer; ausência de entrega ou
  de dado nunca vira zero e pode virar pergunta de
  transparência/prazo; sem sinal relevante nos limiares, a pauta vem
  vazia e declarada. Cruzamento com Portal, Escola e Preço na Bomba
  sugerido pelo código IBGE, sem um servidor chamar o outro.
  Conferido contra a API real em 30/12/2026 (Vitória/ES, 2025/6º
  bimestre: quatro perguntas — retificação do RREO, saúde e educação
  por habitante acima da mediana de pares e função com erro crônico
  contra a LOA).

## [0.11.0] - 2026-12-29

### Adicionado

- `para_onde_foi_meu_iptu` (issue #12): calculadora estimada de
  para onde foi o IPTU — o valor informado do carnê ou, sem valor,
  a média per capita declarada (IPTU líquido de 12 meses do Anexo
  03 sobre a população do próprio relatório; média por habitante,
  não por imóvel nem por contribuinte), repartido na mesma
  proporção da despesa liquidada exceto intra-orçamentárias do
  exercício e bimestre confirmados no extrato, em duas leituras
  que somam 100% cada uma e nunca se somam entre si: por área
  (Anexo 02: saúde, educação, encargos especiais incluindo a
  dívida e outras áreas) e por tipo (Anexo 01: pessoal e encargos
  sociais, dívida como juros mais amortização e outras despesas),
  com a sobreposição declarada (pessoal já está dentro de saúde e
  educação), método e fórmula na resposta, exercício/fonte
  explícitos, resumo em português comum, texto compartilhável e
  exportação Markdown/CSV. Estimativa declarada, não rastreio: o
  IPTU entra no caixa geral e não tem destinação carimbada.
  Estado não cobra IPTU, valor inválido, período não entregue,
  anexo vazio/indisponível, função ou conta ausente e IPTU ausente
  são recusas declaradas com motivo — ausência nunca vira zero e
  resíduo só sai com total e componentes presentes. Roteiro
  `para_onde_foi_meu_iptu` acompanha a ferramenta. Conferido
  contra a API real em 29/12/2026 (Vitória/ES, valor informado de
  R$ 1.000, e Serra da Saudade/MG, demonstrativo simplificado e
  média per capita declarada, ambos 2025/6º bimestre, com os
  totais dos Anexos 01 e 02 conferindo).

## [0.10.0] - 2026-12-29

### Adicionado

- `cartao_do_cidadao` (issue #11): cartão do cidadão com o orçamento
  em linguagem simples numa resposta só — quanto o ente arrecadou no
  exercício/bimestre (Anexo 01), saúde e educação liquidadas por
  habitante (Anexo 02, população do próprio relatório declarada),
  mínimos de educação, FUNDEB e saúde com o percentual aplicado e o
  mínimo do exercício (Anexo 14, fonte declarada) e mediana de
  cidades do mesmo porte no mesmo exercício e bimestre, com
  denominador declarado (candidatos na faixa, tentados, incluídos e
  excluídos) e sem posição nem ranking de gestão. Traz resumo em
  português comum, cartão curto pronto para compartilhar
  (WhatsApp/redes) e versão Markdown, com fonte, período, ressalvas
  e link do projeto, além da exportação Markdown/CSV do pacote.
  Período não entregue, anexo vazio/indisponível, função ausente e
  comparação sem pares comparáveis são recusas declaradas com
  motivo — ausência nunca vira zero — e mínimo em bimestre
  intermediário é apresentado como acompanhamento, não como
  fechamento do exercício. Roteiro
  `orcamento_em_linguagem_simples` acompanha a ferramenta.
  Conferido contra a API real em 29/12/2026 (Vitória/ES, 2025/6º
  bimestre, com mediana de pares; Serra da Saudade/MG,
  demonstrativo simplificado com Anexo 14 vazio e mínimos
  indisponíveis declarados).

## [0.9.0] - 2026-12-29

### Adicionado

- `projecao_fechamento_exercicio` (issue #9): alerta preventivo de
  fechamento do exercício a partir do bimestre entregue e confirmado
  no extrato, em três cenários estatísticos lado a lado (conservador,
  central e otimista, nenhum como certeza) para receita, despesa por
  etapa, resultado orçamentário, restos a pagar, despesa com pessoal
  sobre a RCL contra o limite da LRF e mínimos de educação e saúde.
  Três estimadores declarados com fórmula na resposta e na exportação
  (sazonalidade do ano anterior, ritmo médio do exercício e ritmo do
  último bimestre); pessoal/RCL projeta a janela de 12 meses mês a mês
  (RGF Anexo 01 e RREO Anexo 03) e os mínimos projetam o percentual
  aplicado do Anexo 14. Projeção não oficial; sem bimestre anterior ou
  sem ano anterior comparável o cenário é recusado com motivo,
  preservando os valores já entregues, e distância a limite só sai com
  recorte comparável, sem campo de diferença fora disso. Conferida
  contra a API real em 29/12/2026 (Vitória/ES e Serra da Saudade/MG,
  demonstrativo simplificado com Anexo 14 vazio declarado).
- `credibilidade_do_orcamento` (issue #10): o quanto a LOA acerta a
  realidade nos exercícios fechados (6º bimestre confirmado no
  extrato) — erro com sinal da receita prevista e da despesa fixada
  contra o realizado, por ano e por função, com base inicial e base
  atualizada declaradas e nunca misturadas, créditos adicionais como
  variação líquida da dotação em percentual da inicial, funções
  cronicamente sub/superestimadas por critério declarado e comparação
  com cidades do mesmo porte (mesma UF, faixa de população declarada)
  por mediana e quartis, denominador declarado e sem ranking.
  Percentual só com corte comparável; base ausente ou não positiva
  recusa com motivo e nenhum campo de diferença. Conferida contra a
  API real em 29/12/2026 (Vitória/ES e Serra da Saudade/MG, 2021–2025).

## [0.8.0] - 2026-12-28

### Adicionado

- OAuth 2.1 no modo HTTP (issue #8): este servidor como *resource
  server*, validando access tokens JWT de um provedor externo
  (`MCP_OAUTH_ISSUER` + `MCP_OAUTH_AUDIENCE`; assinatura contra o JWKS
  do provedor, descoberto via OIDC ou por `MCP_OAUTH_JWKS_URL`,
  emissor, audiência, validade e escopos opcionais de
  `MCP_OAUTH_ESCOPOS`), com descoberta RFC 9728 em
  `/.well-known/oauth-protected-resource` apontada no desafio 401 e
  403 `insufficient_scope` para token válido sem escopo. Dependência
  opcional (`pip install "siconfi-mcp[oauth]"`); tokens estáticos e
  caminho secreto continuam valendo ao lado. Sem servidor de
  autorização, contas nem cobrança: nenhuma ferramenta é paga ou
  exclusiva, e o modo local/stdio segue gratuito e completo. Coberto
  por testes sem internet (`tests/test_oauth.py`); ainda não testado
  contra um provedor real nem num cliente MCP fazendo o fluxo
  completo.

### Documentado

- Badges no topo dos READMEs (PyPI, downloads, estrelas no GitHub e
  licença MIT) e seção "Onde o projeto aparece" / "Where this project
  is listed" nos dois READMEs, com o registro oficial de servidores
  MCP, a nota A no Glama e a listagem no LightNow, declarando que
  downloads e clones incluem automação e não são contagem de
  usuários.

## [0.7.0] - 2026-12-27

### Adicionado

- `cidades_do_mesmo_porte` (issue #6): pares automáticos de população
  próxima e a posição da cidade entre eles. Seleção pela população da
  lista oficial de entes (endpoint `/entes`, exercício declarado pela
  fonte; conferido contra a API real em 27/12/2026: 5.570 municípios,
  todos com população válida do mesmo exercício), na abrangência
  declarada — mesma UF por padrão, mesma região ou Brasil —, dentro da
  faixa declarada (padrão 0,5× a 2× a população da cidade), ordenados
  pela proximidade populacional, com teto de pares (padrão 10, máximo
  20) e teto de tentativas para repor excluídos. Cidade e pares no
  mesmo exercício e bimestre do RREO, confirmados no extrato de
  entregas de cada um (sem exercício informado, o anterior fechado,
  como no ranking): receita e despesa por etapa, despesa por função
  com per capita (população do próprio relatório, declarada separada
  da de pareamento), dependência de transferências e limites da LRF
  quando comparáveis. Posição da cidade contra mediana e quartis dos
  pares em cada indicador, só com pelo menos três pares comparáveis
  no indicador; denominador declarado (universo da abrangência, fora
  da faixa, candidatos, tentados, incluídos) e excluídos nomeados com
  motivo, na coleta e por indicador (não entregue, anexo vazio, sem
  população, RGF sem período encerrado ou com fim diferente).
  Demonstrativo simplificado entra com o tipo declarado; nos limites,
  só com o mesmo fim de período da cidade. Posição é por valor, maior
  primeiro e empate dividindo a posição, sem ranking de mérito;
  população é o único critério de pareamento e isso é declarado.
  Custo de consultas declarado na resposta (seleção custa uma leitura
  da lista de entes com cache de 24 horas; o custo fiscal é só das
  cidades tentadas, até 4 consultas cada, com concorrência limitada e
  cache longo), bloco `fonte`, `formato` Markdown/CSV e
  `cruzamento_sugerido` pelo código IBGE, como as demais. Conferida
  contra a API real em Vitória/ES (5 pares incluídos de 5 candidatos
  na UF) e Serra da Saudade/MG (9 de 9, simplificada), com o registro
  em `docs/validacao-fonte-siconfi.md`. É a décima terceira
  ferramenta do pacote.

### Corrigido

- Paginação do cliente: a API não garante ordem estável entre
  páginas, e ler `/entes` em páginas de 5.000 devolveu 597 registros
  duplicados e perdeu os 78 municípios do ES na conferência de
  27/12/2026. A página passou a 10.000, que traz a lista inteira
  (5.598 entes) numa leitura só.

## [0.6.1] - 2026-12-27

### Adicionado

- Apoio pelo Patreon ativado (item 10 do roadmap): arquivo
  `.github/FUNDING.yml` com o campo `patreon: gersonamorim`, para o botão
  Sponsor aparecer no repositório. Os READMEs (português e inglês) trazem a
  seção de apoio com o link <https://www.patreon.com/gersonamorim> e o
  registro de que o apoio é voluntário e nenhuma funcionalidade depende
  dele. A conferência do botão Sponsor segue pendente.

## [0.6.0] - 2026-12-26

### Adicionado

- HTTP protegido opcional, espelhando o projeto irmão Preço na Bomba:
  transporte `streamable-http` por `MCP_TRANSPORT=http` ou
  `--transporte http` (stdio segue o padrão e transporte desconhecido
  é erro claro), com token por usuário (`MCP_TOKENS_POR_USUARIO`, no
  máximo 100, contagem do pedido de estrela por pessoa e revogação
  individual ao tirar a entrada e reiniciar), token compartilhado
  (`MCP_TOKEN`) e/ou caminho secreto (`MCP_SEGREDO_URL`), cumulativos
  quando combinados. Fora da máquina local, o servidor se recusa a
  iniciar sem proteção, salvo dispensa explícita
  (`MCP_PERMITIR_SEM_AUTENTICACAO=1`); valores com menos de 16
  caracteres são recusados e os de 16 a 31 geram aviso. Comparação de
  token com `hmac.compare_digest` contra todos os tokens, resposta
  401 sem cache e sem detalhe, validação de Host/Origin por
  `MCP_ALLOWED_HOSTS`, máscara de credenciais e identificadores de
  sessão nos logs, log de acesso desligado com caminho secreto e rota
  `GET /health` aberta só com status e versão, sem consultar a fonte.
  Limites declarados: 1.000 sessões, 30 minutos de ociosidade, corpo
  de requisição de 4 MiB; sem limite de taxa nem OAuth próprio, com o
  proxy declarado como o lugar disso em
  [docs/seguranca-http.md](docs/seguranca-http.md). Imagem Docker segue
  stdio por padrão, com HTTP opt-in e porta 8000 exposta. Não testado
  numa conversa completa dentro de um cliente HTTP de verdade.

### Documentado

- Clientes MCP testados de verdade em 26/12/2026, com a versão
  publicada 0.5.0 via `uvx`: Codex (codex-cli 0.164.0-alpha.9)
  reconheceu a configuração `config.toml` publicada, com o servidor
  habilitado (`codex mcp list`/`get`), e Cursor (CLI
  2026.12.23-045d656) subiu o servidor pela configuração
  `~/.cursor/mcp.json` e listou as 12 ferramentas
  (`cursor-agent mcp list-tools`), mesmo sem login. Consulta real
  conferida pelo protocolo MCP com o mesmo comando das configurações:
  12 ferramentas, 4 roteiros e `buscar_ente` de Vitória/ES com código
  IBGE 3205309 e bloco `fonte`. Seção "Instalação e clientes" nos
  dois READMEs, com tabela de compatibilidade só de cliente testado,
  configurações de Codex e Cursor e a do VS Code publicada como não
  testada, com a limitação declarada: conversa completa com o modelo
  não verificada em nenhum cliente e VS Code sem teste. Itens 8 e 9
  do roadmap publicados nesta versão, com essa limitação registrada.

## [0.5.0] - 2026-12-26

### Adicionado

- `dinheiro_federal_na_cidade`: o dinheiro federal que o ente declara
  ter recebido — transferências correntes da União e de suas entidades
  no acumulado até o bimestre do RREO Anexo 01, percentual da receita
  exceto intra-orçamentárias e por habitante (população do próprio
  relatório), origem das demais transferências correntes ao lado,
  transferências de capital só como total com a origem não detalhada
  declarada e detalhe de 12 meses do Anexo 03 em base separada (FPM
  como repasse federal constitucional; FUNDEB como origem mista, nunca
  contado como federal). Confronto opcional com um valor do Portal da
  Transparência informado por quem consulta — este servidor não chama
  o irmão —, com critérios de comparabilidade escritos: diferença só
  com mesma natureza (transferências correntes ao ente), mesmo destino
  (orçamento do ente), mesma etapa (pago/repassado), mesmo período
  acumulado e fonte declarada. Convênio, emenda e transferência
  constitucional são subconjuntos, gasto federal no território e
  benefício direto não entram no orçamento do ente e capital não tem
  origem detalhada provada nesta fonte: fora dos critérios,
  `comparavel: false`, motivos declarados e nenhum campo de diferença,
  com os absolutos de cada lado no seu recorte. Roteiro
  `dinheiro_federal_na_minha_cidade`, exportação Markdown/CSV por
  seções, bloco `fonte` e `cruzamento_sugerido` pelo código IBGE.

## [0.4.0] - 2026-12-26

### Adicionado

- `ranking_municipios_uf`: posição dos municípios de uma UF num indicador
  fiscal — receita, despesa liquidada, saúde ou educação por habitante, ou
  dependência de transferências — no mesmo exercício e bimestre do RREO,
  com **denominador declarado**: incluídos de quantos municípios da UF,
  cobertura percentual e excluídos listados com motivo (não entregue,
  anexo vazio, conta ausente, sem população/denominador ou falha na
  fonte; ausência nunca vira zero nem último lugar). Per capita com a
  população do próprio relatório, empate dividindo a posição, mediana dos
  incluídos e cidade destacada por código IBGE mesmo fora do limite de
  posições devolvidas. Sem exercício informado vale o anterior fechado,
  com mais entregas. Ranking recusado com menos de dois municípios
  comparáveis; per capita alto de município pequeno é declarado como
  efeito de repartição e custo fixo, não qualidade. A varredura consulta
  extrato e anexo por município com concorrência limitada e cache longo,
  e o bloco `fonte` resume as chamadas por endpoint. Exportação
  Markdown/CSV por seções e `cruzamento_sugerido` pelo código IBGE.

## [0.3.0] - 2026-12-26

### Adicionado

- `dependencia_transferencias`: quanto da receita do ente vem de
  transferências e quanto é receita própria, no acumulado até o bimestre
  do RREO Anexo 01 (exceto intra-orçamentárias), com origem das
  transferências correntes (União, estados e resíduo não detalhado
  declarado), per capita com a população do próprio relatório e detalhe
  dos últimos 12 meses do Anexo 03 — FPM, ICMS, IPVA e FUNDEB contra
  IPTU, ISS, ITBI e IRRF, em base separada e declarada, com participação
  só entre as linhas detalhadas da mesma natureza. Percentual só com
  recorte comparável (mesmo anexo, mesmo período entregue, mesma base,
  contas presentes e denominador positivo); conta ausente ou total não
  positivo recusa o percentual afetado com motivo, mantendo os valores
  absolutos. Leitura cidadã declara que FPM/ICMS são repartição
  constitucional e FUNDEB é redistribuição vinculada — dependência é
  fato estrutural, não acusação. Exportação Markdown/CSV por seções,
  bloco `fonte` e `cruzamento_sugerido` pelo código IBGE.

## [0.2.0] - 2026-12-26

### Adicionado

- `comparar_cidades`: duas a cinco cidades no mesmo exercício e bimestre
  do RREO, lado a lado na ordem informada e sem ranking — receita, despesa
  por função com per capita (população do próprio relatório), limites da
  LRF e entregas de cada cidade, com `cruzamento_sugerido` por cidade e
  exportação Markdown/CSV por seções. Comparabilidade declarada:
  diferença percentual contra a primeira cidade só quando os recortes são
  comparáveis (mesmo período entregue por todas, mesma esfera, valores
  presentes); per capita comparativo só com população do exercício de
  todas; diferença de pontos percentuais da LRF só com RGF entregue de
  mesmo fim de período. Recorte diferente, ausência ou esfera distinta
  recusa o percentual e declara o motivo, mantendo os valores absolutos
  de cada cidade com o recorte declarado; tipo de demonstrativo
  (simplificado × padrão) e porte muito diferente são declarados.

## [0.1.0] - 2026-12-26

### Adicionado

- MVP com as oito ferramentas iniciais: `buscar_ente` (ambíguo devolve
  candidatos), `panorama_fiscal` (receita, despesa por etapa, resultado,
  restos a pagar, mínimos de educação/saúde e maiores funções),
  `receitas_do_ente` (própria × transferências e detalhe de 12 meses com
  RCL), `despesas_por_funcao` (28 funções oficiais, percentual e per capita
  com população do próprio relatório), `limites_lrf` (pessoal e dívida
  sobre a RCL ajustada, do RGF Anexo 06), `entregas_e_prazos` (entregue,
  retificado, atraso e ausência pelo extrato), `historico_fiscal` (série
  nominal declarada, com alerta de quebra populacional) e
  `cobertura_e_metodologia`. Cliente da API sem chave, com filtro por
  anexo, paginação e cache longo (erro e vazio nunca cacheados;
  `SICONFI_CACHE_SEGUNDOS=0` desliga). Vazio nunca se interpreta sem o
  extrato de entregas; município pequeno usa demonstrativo simplificado
  (RGF semestral); conferências entre anexos viram alerta com os dois
  valores quando divergem. Testes offline com linhas no formato real da
  API e conferência contra a fonte real.

- Estrutura inicial do repositório, espelhando os projetos irmãos: READMEs
  PT/EN com pedido de estrela explícito e seção “Projetos irmãos” citando os
  quatro projetos, roadmap priorizado por valor e complexidade, política de
  segurança, suporte, licença MIT, `pyproject.toml` e `server.json` com o
  marcador de propriedade do registro MCP.
- Spike de validação da fonte em `docs/validacao-fonte-siconfi.md`, executado
  em 25/12/2026 com consultas reais sem chave: endpoints, mapa anexo ×
  pergunta, população para o per capita, retificação, ausência e limites
  honestos medidos.
- Pacote genérico dos projetos irmãos ligado: exportação Markdown/CSV
  (`formato`, fonte dentro do conteúdo, parcialidade sinalizada, coluna
  `secao` no CSV), pedido de estrela na resposta (quinta resposta com
  sucesso, uma vez por sessão, `SICONFI_PEDIDO_ESTRELA=0` desliga;
  exportação e erro não contam nem carregam o pedido),
  `cruzamento_sugerido` estruturado pelo código IBGE para as respostas com
  município e três roteiros.
- Servidor mínimo via stdio com a ferramenta `cobertura_e_metodologia`, que
  declara cobertura, frescor e limites da fonte com bloco `fonte`.
- Publicação e infraestrutura da primeira release: workflows de testes,
  publicação no PyPI por trusted publishing com atestações de procedência
  (PEP 740) e SBOM anexado à release, OpenSSF Scorecard e imagem Docker
  no GHCR (stdio, usuário não-root, sem base local), com actions fixadas
  por SHA de commit e Dependabot semanal.

[0.18.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.18.0
[0.17.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.17.0
[0.16.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.16.0
[0.15.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.15.0
[0.14.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.14.0
[0.13.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.13.0
[0.12.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.12.0
[0.11.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.11.0
[0.10.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.10.0
[0.9.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.9.0
[0.8.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.8.0
[0.7.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.7.0
[0.6.1]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.6.1
[0.6.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.6.0
[0.5.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.5.0
[0.4.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.4.0
[0.3.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.3.0
[0.2.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.2.0
[0.1.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.1.0
