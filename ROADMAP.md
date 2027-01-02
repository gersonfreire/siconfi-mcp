# Roadmap

Itens priorizados por **valor para quem usa** e **complexidade**, de 1 a 5.
A ordem da tabela é a ordem de execução: primeiro provar a fonte, depois o
MVP cidadão completo; em seguida as comparações entre pares, que são a
diferenciação; o cruzamento com o irmão do portal vem depois de os recortes
estarem provados comparáveis ou honestamente recusados; adoção e sustentação
por último, com o modo local gratuito e completo.

## Fila

A fila de itens por implementar está vazia: os itens 11 (OAuth),
13 (projeção do fechamento), 14
(credibilidade do orçamento), 15 (cartão do cidadão, issue #11),
16 (para onde foi meu IPTU, issue #12), 17 (pauta de audiência
pública, issue #13), 18 (o que mudou no bimestre, issue #14), 19
(simulador cidadão do orçamento, issue #15), 20 (endpoint
hospedado de demonstração somente leitura, issue #17), 21 (de
onde vem cada real da minha cidade, issue #19), 22 (quanto custa
a Câmara da minha cidade, issue #16), 23 (painel visual da
cidade MCP App, issue #18) e 24 (para onde foi cada real da
minha cidade, issue #20) foram implementados — ver "Já feito"
(13 e 14 na 0.9.0, 15 na 0.10.0 e 16 na 0.11.0, 29/12/2026; 17 na
0.12.0 e 18 na 0.13.0, 30/12/2026; 19 na 0.14.0 e 20 na 0.15.0,
31/12/2026, este com código pronto e nada hospedado ainda; 21 na
0.16.0, 22 e 23 na 0.17.0, 01/01/2027, e 24 na 0.18.0,
02/01/2027). Recurso pago, se um dia
existir, é decisão nova e entra aqui como item próprio; o modo
local/stdio segue gratuito e completo.

## Já feito

- **1. Spike de validação da fonte** — concluído em 25/12/2026, com consultas
  reais sem chave. Relatório em
  [docs/validacao-fonte-siconfi.md](docs/validacao-fonte-siconfi.md): endpoints
  provados, mapa anexo × pergunta, população para o per capita vindo da
  própria fonte, limites da LRF calculados no RGF, retificação e ausência
  distinguíveis pelo extrato de entregas. Armadilhas registradas: município
  pequeno entrega demonstrativo simplificado; vazio com HTTP 200 é ambíguo e
  nunca se interpreta sem o extrato; Anexos 08 e 12 não existem na API.
- **2. MVP: 8 ferramentas iniciais** — implementado em 26/12/2026:
  `buscar_ente`, `panorama_fiscal`, `receitas_do_ente`,
  `despesas_por_funcao` (per capita com população do próprio relatório),
  `limites_lrf`, `entregas_e_prazos`, `historico_fiscal` e
  `cobertura_e_metodologia`, sobre o mapa anexo × pergunta do spike, com
  extrato de entregas decidindo entregue/retificado/ausente, demonstrativo
  simplificado semestral para município pequeno, conferências entre anexos
  e testes offline. Conferido contra a API real (Vitória/ES e Serra da
  Saudade/MG). Publicado na 0.1.0 (26/12/2026) no GitHub, no PyPI e no
  registro MCP.
- **3. Comparar cidades e pares do mesmo porte** — publicado na 0.2.0
  (26/12/2026) no GitHub, no PyPI e no registro MCP: `comparar_cidades` põe de duas a cinco
  cidades no mesmo exercício e bimestre do RREO, na ordem informada e sem
  ranking, com receita, despesa por função com per capita, limites da LRF
  e entregas de cada uma. Diferença percentual só com recortes comparáveis
  (mesmo período entregue, mesma esfera); per capita só com população do
  exercício de todas; pontos percentuais da LRF só com RGF de mesmo fim de
  período (quadrimestre e semestre que fecham em 31/12 comparáveis, tipo
  de demonstrativo e porte declarados). Recorte diferente recusa o
  percentual e declara o motivo, mantendo os valores de cada cidade.
- **4. Dependência de transferências** — publicado na 0.3.0
  (26/12/2026) no GitHub, no PyPI e no registro MCP:
  `dependencia_transferencias` põe
  transferências correntes e de capital sobre a receita exceto
  intra-orçamentárias do mesmo bimestre (RREO Anexo 01), com a receita
  própria ao lado, origem das correntes com resíduo não detalhado
  declarado, per capita e detalhe de 12 meses do Anexo 03 (FPM, ICMS,
  IPVA e FUNDEB contra IPTU, ISS, ITBI e IRRF) em base separada.
  Percentual só com recorte comparável; conta ausente ou denominador não
  positivo recusa com motivo, mantendo os absolutos.
- **5. Ranking de municípios da UF com denominador declarado** —
  publicado na 0.4.0 (26/12/2026) no GitHub, no PyPI e no registro MCP:
  `ranking_municipios_uf` põe os municípios da UF no mesmo exercício e
  bimestre num indicador (receita, despesa liquidada, saúde ou educação
  por habitante, ou dependência de transferências), com denominador
  declarado (incluídos de quantos municípios, cobertura e excluídos com
  motivo), per capita com população do próprio relatório, empate
  dividindo a posição, mediana e cidade destacada. É a exceção de
  varredura declarada no spike: extrato e anexo por município, com
  concorrência limitada e cache longo; UF grande custa centenas de
  consultas na primeira vez. Ranking recusado com menos de dois
  municípios comparáveis.
- **6. Dinheiro federal na cidade (cruzamento com o portal)** —
  publicado na 0.5.0 (26/12/2026) no GitHub, no PyPI e no registro MCP:
  `dinheiro_federal_na_cidade` mostra o que o ente declara ter recebido
  da União como transferência corrente (Anexo 01, acumulado até o
  bimestre), percentual da receita e por habitante, capital só como
  total com origem não detalhada declarada e detalhe de 12 meses do
  Anexo 03 em base separada (FPM federal; FUNDEB de origem mista, nunca
  contado como federal). O confronto com um valor do Portal da
  Transparência informado por quem consulta — nenhum servidor chama o
  outro — só calcula diferença com recortes comparáveis pelos critérios
  escritos (mesma natureza, destino, etapa e período acumulado, fonte
  declarada); convênio, emenda e constitucional são subconjuntos, gasto
  no território não entra no orçamento do ente e capital não tem origem
  detalhada provada: fora dos critérios, `comparavel: false`, motivos
  declarados e nenhum campo de diferença.
- **7. Imagem Docker no GHCR** — entrou já na 0.1.0: Dockerfile stdio,
  usuário não-root, sem base local, com workflow de publicação a cada
  release, junto dos workflows de testes, publicação no PyPI com
  atestações e SBOM, Scorecard e Dependabot, actions fixadas por SHA.
- **8. Testar clientes MCP de verdade, com versão e data** — concluído
  em 26/12/2026 e publicado na 0.6.0 (26/12/2026) no GitHub, no
  PyPI e no registro MCP, com limitação registrada: Codex
  (codex-cli 0.164.0-alpha.9) reconheceu a configuração `config.toml` publicada, com o servidor habilitado, e
  Cursor (CLI 2026.12.23-045d656) subiu o servidor publicado 0.5.0
  pela configuração `~/.cursor/mcp.json` e listou as 12 ferramentas,
  mesmo sem login. A consulta real foi conferida pelo protocolo MCP
  com o mesmo comando das configurações (`uvx siconfi-mcp`): 12
  ferramentas, 4 roteiros e `buscar_ente` de Vitória/ES devolvendo o
  código IBGE 3205309 com bloco `fonte`. Conversa completa com o
  modelo não foi verificada em nenhum cliente (sem sessão autenticada
  neste ambiente) e o VS Code segue sem teste, com configuração
  publicada como não testada nos READMEs, fora da tabela de
  compatibilidade.
- **9. HTTP protegido** — publicado na 0.6.0 (26/12/2026) no
  GitHub, no PyPI e no registro MCP, espelhando o projeto irmão Preço
  na Bomba:
  transporte `streamable-http` opcional (`MCP_TRANSPORT=http` ou
  `--transporte http`; stdio segue o padrão), token por usuário
  (`MCP_TOKENS_POR_USUARIO`, no máximo 100, contagem do pedido de
  estrela por pessoa e revogação individual), token compartilhado
  (`MCP_TOKEN`) e/ou caminho secreto (`MCP_SEGREDO_URL`), cumulativos;
  recusa de exposição sem proteção fora da máquina local, salvo
  dispensa explícita; comparação de token com `hmac.compare_digest`
  contra todos os tokens; validação de Host/Origin por
  `MCP_ALLOWED_HOSTS`; máscara de credenciais e sessão nos logs; rota
  `/health` aberta só com status e versão; limites declarados (1.000
  sessões, 30 minutos de ociosidade, corpo de 4 MiB). Sem limite de
  taxa; OAuth de provedor externo veio depois, no item 11. Declarado em
  [docs/seguranca-http.md](docs/seguranca-http.md), com o custo do
  ranking de UF grande contra a API do Tesouro. Não testado numa
  conversa completa dentro de um cliente HTTP de verdade.
- **10. Doações pelo Patreon ligadas ao GitHub** — publicado na
  0.6.1 (27/12/2026) no GitHub, no PyPI e no registro MCP: arquivo
  `.github/FUNDING.yml` com o campo `patreon: gersonamorim`, para o botão
  Sponsor aparecer no repositório, e seção de apoio nos READMEs PT/EN com o
  link <https://www.patreon.com/gersonamorim>. O apoio é voluntário e
  nenhuma funcionalidade depende dele; o modo local continua gratuito e
  completo. Conferência pendente: confirmar que o botão Sponsor aparece
  e leva à página do Patreon.
- **12. Cidades do mesmo porte: pares automáticos por população**
  ([#6](https://github.com/gersonfreire/siconfi-mcp/issues/6)) —
  publicado na 0.7.0 (27/12/2026) no GitHub, no PyPI e no registro
  MCP: `cidades_do_mesmo_porte`
  seleciona pares pela população da lista oficial de entes (exercício
  declarado; conferido contra a API real: 5.570 municípios, todos com
  população válida do mesmo exercício), mesma UF por padrão (região ou
  Brasil a pedido), faixa padrão de 0,5× a 2×, ordenados pela
  proximidade populacional, com teto de pares e de tentativas. Cidade
  e pares no mesmo exercício e bimestre confirmados no extrato;
  posição contra mediana e quartis dos pares em receita, despesa e
  saúde/educação por habitante, dependência de transferências e
  limites da LRF quando comparáveis, só com pelo menos três pares
  comparáveis por indicador, denominador declarado e excluídos
  nomeados com motivo. Demonstrativo simplificado com tipo declarado
  e, nos limites, só com o mesmo fim de período da cidade. Posição
  por valor, sem ranking de mérito, com a declaração de que população
  é o único critério de pareamento. Conferido contra a API real em
  Vitória/ES e Serra da Saudade/MG, com registro em
  [docs/validacao-fonte-siconfi.md](docs/validacao-fonte-siconfi.md);
  na mesma conferência, a paginação de `/entes` em páginas de 5.000
  perdeu os municípios do ES (ordem instável entre páginas) e o
  cliente passou a ler a lista numa página de 10.000.
- **11. Autenticação OAuth no HTTP hospedado** (issue #8) —
  publicado na 0.8.0 (28/12/2026) no GitHub, no PyPI e no registro
  MCP: este servidor como *resource
  server* OAuth 2.1, validando access tokens JWT de provedor externo
  (`MCP_OAUTH_ISSUER` + `MCP_OAUTH_AUDIENCE`, JWKS descoberto via OIDC
  ou `MCP_OAUTH_JWKS_URL`, escopos opcionais), descoberta RFC 9728 e
  desafio 401 apontando para ela, dependência opcional
  `siconfi-mcp[oauth]`, tokens estáticos e caminho secreto mantidos.
  A parte "recursos pagos" do item original **não** foi feita e não é
  prometida: nenhuma ferramenta é paga ou exclusiva, sem contas nem
  cobrança, e o modo local/stdio segue gratuito e completo. Testes sem
  internet com chaves geradas no teste (`tests/test_oauth.py`); não
  provado contra provedor real nem cliente MCP no fluxo completo.
- **13. Projeção do fechamento do exercício** (issue #9) — publicado na
  0.9.0 (29/12/2026) no GitHub, no PyPI e no registro MCP:
  `projecao_fechamento_exercicio` projeta o fechamento a partir do
  bimestre entregue em três cenários estatísticos (conservador, central
  e otimista) com premissas e fórmula declaradas, alerta preventivo de
  resultado, pessoal/RCL e mínimos, e recusa honesta sem bimestre
  anterior ou ano anterior comparável. Projeção não oficial; distância
  a limite só com recorte comparável. Conferido contra a API real em
  Vitória/ES e Serra da Saudade/MG.
- **14. Credibilidade do orçamento** (issue #10) — publicado na
  0.9.0 (29/12/2026) no GitHub, no PyPI e no registro MCP:
  `credibilidade_do_orcamento` mede o erro com sinal da LOA contra a
  realidade por exercício fechado e função, bases inicial e atualizada
  nunca misturadas, créditos adicionais líquidos em percentual,
  funções cronicamente sub/superestimadas e pares do mesmo porte com
  denominador declarado e sem ranking. Conferido contra a API real em
  Vitória/ES e Serra da Saudade/MG (2021–2025).
- **15. Cartão do cidadão: orçamento em linguagem simples**
  ([#11](https://github.com/gersonfreire/siconfi-mcp/issues/11)) —
  publicado na 0.10.0 (29/12/2026) no GitHub, no PyPI e no registro
  MCP: `cartao_do_cidadao` entrega numa resposta só arrecadação
  (Anexo 01), saúde e educação liquidadas por habitante (Anexo 02),
  mínimos de educação/FUNDEB/saúde (Anexo 14) e mediana de cidades
  do mesmo porte no mesmo exercício e bimestre, com denominadores
  declarados, resumo em português comum e cartão curto
  compartilhável com fonte, ressalvas e link do projeto, além de
  Markdown/CSV e do roteiro `orcamento_em_linguagem_simples`. Sem
  posição nem ranking de gestão; não entregue e número ausente são
  recusas com motivo, nunca zero. Conferido contra a API real em
  29/12/2026 (Vitória/ES e Serra da Saudade/MG, 2025/6º bimestre).
- **16. Para onde foi meu IPTU: calculadora estimada**
  ([#12](https://github.com/gersonfreire/siconfi-mcp/issues/12)) —
  publicado na 0.11.0 (29/12/2026) no GitHub, no PyPI e no registro
  MCP:
  `para_onde_foi_meu_iptu` reparte o valor informado do carnê ou a
  média per capita declarada (IPTU líquido de 12 meses do Anexo 03
  sobre a população do relatório; por habitante, não por imóvel)
  na proporção da despesa liquidada do exercício/bimestre, por
  área (Anexo 02: saúde, educação, encargos especiais incluindo a
  dívida, outras áreas) e por tipo (Anexo 01: pessoal, dívida como
  juros mais amortização, outras despesas), leituras sobrepostas
  que nunca se somam. Estimativa declarada com método, exercício e
  fonte explícitos; ausência nunca vira zero. Valor 4/5,
  complexidade 3/5.
- **17. Pauta de audiência pública: perguntas com evidência**
  ([#13](https://github.com/gersonfreire/siconfi-mcp/issues/13)) —
  publicado na 0.12.0 (30/12/2026) no GitHub, no PyPI e no registro
  MCP:
  `pauta_audiencia_publica` entrega até cinco perguntas para ler em
  audiência pública, Câmara ou conselho, selecionadas por limiares
  declarados de entregas, mínimos do Anexo 14, limites da LRF,
  dependência de transferências, saúde/educação por habitante contra
  a mediana de pares do mesmo porte, projeção de fechamento e
  credibilidade da LOA, cada uma com evidência, comparação justa só
  quando comparável, fonte, período, limite do dado e documento a
  pedir, mais pauta em Markdown, cartão compartilhável, CSV das
  evidências e roteiro próprio. Sem acusação de irregularidade;
  ausência nunca vira zero; sem sinal relevante, pauta vazia
  declarada. Conferido contra a API real em Vitória/ES (2025/6º
  bimestre). Valor 5/5, complexidade 3/5.
- **18. O que mudou no bimestre: linha do tempo fiscal da cidade**
  ([#14](https://github.com/gersonfreire/siconfi-mcp/issues/14)) —
  publicado na 0.13.0 (30/12/2026) no GitHub, no PyPI e no registro
  MCP:
  `o_que_mudou_no_bimestre` compara o bimestre entregue com o
  anterior e com o mesmo bimestre do ano anterior (receita e despesa
  acumuladas, despesa por função, saúde/educação por habitante,
  mínimos só do Anexo 14 e limites da LRF do RGF mais recente
  encerrado até o fim do bimestre), com os eventos de entrega, atraso
  frente ao prazo de referência declarado e retificação do extrato
  decidindo o estado antes de qualquer número. Maiores variações com
  base e denominador explícitos; percentual omitido com base zero,
  negativa ou não comparável (no 1º bimestre, acumulado de dois meses
  contra o fechamento do ano anterior é recusado); mínimos e limites
  em pontos percentuais; mediana de cidades do mesmo porte só no
  bimestre atual, com custo de chamadas declarado e sem ranking.
  Linha do tempo em Markdown citável, cartão compartilhável com
  cidade, bimestres, fonte autodeclarada e links da vitrine/projeto,
  CSV das variações, exportação Markdown/CSV e roteiro bimestral de
  controle social ligado à pauta de audiência. Ausência nunca vira
  zero nem "sem mudança"; nenhuma afirmação de irregularidade.
  Testes offline de mudança, retificação, ausência e base não
  comparável; conferência contra a API real ainda pendente.
  Valor 5/5, complexidade 4/5.
- **19. Simulador cidadão do orçamento: e se a cidade priorizasse
  outra área** ([#15](https://github.com/gersonfreire/siconfi-mcp/issues/15))
  — publicado na 0.14.0 (31/12/2026) no GitHub, no PyPI e no
  registro MCP: `simulador_orcamento_cidadao` move pontos percentuais
  da participação de cada função na despesa liquidada exceto
  intra-orçamentárias do bimestre entregue (RREO Anexo 02, extrato
  decidindo; base, período e população declarados), somando zero,
  e devolve o envelope em reais e por habitante. Mínimos de
  educação/saúde só do Anexo 14, com efeito estimado sobre a base
  implícita do anexo na premissa declarada de que cada real
  movido na função conta integralmente para o mínimo; hipótese que
  fecha o exercício abaixo do mínimo é recusada com motivo, sem
  número maquiado, e bimestre intermediário é acompanhamento com
  compensação estimada. FUNDEB não verificável a partir da
  função; limites da LRF do RGF Anexo 06 mais recente encerrado
  até o fim do bimestre, com efeito indeterminado declarado.
  Base não comparável recusa sem número no lugar; ausência nunca
  vira zero. Cartão compartilhável rotulado como simulação
  hipotética sobre dado autodeclarado, roteiro para audiência
  pública, CSV dos movimentos e exportação Markdown/CSV. Não é
  proposta oficial, previsão de arrecadação nem recomendação de
  gestão ou voto. Testes offline de recusa, base não comparável e
  arredondamento; conferência contra a API real ainda pendente.
  Valor 5/5, complexidade 4/5.
- **20. Endpoint hospedado de demonstração somente leitura**
  ([#17](https://github.com/gersonfreire/siconfi-mcp/issues/17)) —
  na 0.15.0 (31/12/2026), código pronto, **nada hospedado
  ainda**: modo demonstração opt-in no
  HTTP (`MCP_MODO_DEMONSTRACAO=1` ou `--demonstracao`), público e sem
  chave, só métodos e ferramentas de leitura (`ranking_municipios_uf`
  fora pelo custo da varredura; pares/anos com teto menor), limite de
  taxa por origem e global, tetos diário/mensal de requisições e de
  chamadas à API do Tesouro (cache não conta, extrato segue decidindo),
  teto de simultâneas, página de limites em `/demonstracao`, `/health`
  aberto e desligamento simples. Fora da máquina local, só sobe com
  domínio validado e teto mensal de custo declarado, imposto também no
  painel do provedor. Decisão, custo atual R$ 0 (nenhum provedor
  contratado), critérios de desligamento, medição honesta de 4 semanas
  (requisição não é pessoa), Portal fora por exigir chave do usuário e
  checklist de hospedagem em
  [docs/demonstracao-hospedada.md](docs/demonstracao-hospedada.md).
  Hospedar é decisão separada de quem opera; stdio local segue
  gratuito e completo. Testes offline em `tests/test_demonstracao.py`;
  endpoint no ar e cliente real ainda não provados.
  Valor 5/5, complexidade 4/5 (decisão e operação, não só código).
- **21. De onde vem cada real da minha cidade**
  ([#19](https://github.com/gersonfreire/siconfi-mcp/issues/19)) —
  na 0.16.0 (01/01/2027): `de_onde_vem_cada_real` reparte cada
  R$ 100 de receita exceto intra-orçamentárias do bimestre
  entregue (RREO Anexo 01, extrato decidindo; denominador e
  fórmula declarados) entre receita própria e outras correntes,
  transferências correntes, transferências de capital e demais
  receitas de capital, sem dupla contagem, em valor absoluto e
  por habitante; grupo sem registro recusa a fatia afetada e o
  resíduo para fechar 100 é declarado sem dono. Origem das
  transferências correntes e detalhe de 12 meses de IPTU, ISS,
  ITBI e IRRF contra FPM, ICMS, IPVA e FUNDEB (Anexo 03, base
  separada), evolução no mesmo bimestre dos exercícios
  anteriores e mediana de cidades do mesmo porte sem ranking,
  cartão compartilhável de até 700 caracteres, roteiro de
  perguntas para audiência pública, CSV das fatias e exportação
  Markdown/CSV; liberada também no modo demonstração somente
  leitura, com teto de anos de evolução. Ausência nunca vira
  zero e dependência de transferências é fato estrutural, não
  acusação. Testes offline de entrega ausente, receita parcial
  e sem denominador; conferida contra a API real em 01/01/2027
  (Vitória/ES e Serra da Saudade/MG, 2026/5º bimestre, sem
  pares). Valor 5/5, complexidade 3/5.
- **22. Quanto custa a Câmara da minha cidade**
  ([#16](https://github.com/gersonfreire/siconfi-mcp/issues/16)) —
  na 0.17.0 (01/01/2027):
  `custo_da_camara_cidade` põe a despesa liquidada da função
  Legislativa do bimestre entregue (RREO Anexo 02, extrato
  decidindo) por habitante e como fatia da despesa liquidada
  exceto intra-orçamentárias, com subfunções sem dupla contagem,
  evolução nos bimestres do exercício e no mesmo bimestre dos
  exercícios anteriores em valores nominais, e mediana de cidades
  do mesmo porte sem ranking (indicadores novos em
  `cidades_do_mesmo_porte`), cartão de até 700 caracteres,
  roteiro para audiência/Câmara e exportação Markdown/CSV.
  Ausência nunca vira zero; sem salário individual, sem ranking
  de Câmaras e sem comparação com teto constitucional que a
  fonte não sustenta. Testes offline e conferência contra a API
  real em 01/01/2027 (Vitória/ES e Serra da Saudade/MG,
  2026/5º bimestre). Valor 5/5, complexidade 3/5.
- **23. Painel visual da cidade (MCP App) com fallback textual**
  ([#18](https://github.com/gersonfreire/siconfi-mcp/issues/18)) —
  na 0.17.0 (01/01/2027): recurso `ui://`
  autocontido, sem recurso externo nem rastreamento, ligado a
  `cartao_do_cidadao`, `o_que_mudou_no_bimestre` e
  `custo_da_camara_cidade`, replicando o padrão do Preço na
  Bomba. Seletores de cidade/UF, ano e bimestre; mesmos números
  da resposta textual, com fonte, período, denominadores,
  mínimos só do Anexo 14, parcialidade, estado vazio honesto e
  copiar do cartão textual exato. Fallback textual completo e
  testado; ainda não provado em cliente MCP Apps real.
  Valor 4/5, complexidade 3/5.
- **24. Para onde foi cada real da minha cidade**
  ([#20](https://github.com/gersonfreire/siconfi-mcp/issues/20)) —
  na 0.18.0 (02/01/2027):
  `para_onde_foi_cada_real` reparte cada R$ 100 de despesa
  liquidada exceto intra-orçamentárias do bimestre entregue (RREO
  Anexo 01, extrato decidindo; denominador e fórmula declarados)
  entre folha de pagamento, custeio, investimento e dívida, sem
  dupla contagem, em valor absoluto e por habitante; conta sem
  registro recusa a fatia afetada, inversões financeiras sem
  registro são declaradas e o resíduo para fechar 100 é declarado
  sem dono. Conferências contra despesas correntes e de capital,
  evolução no mesmo bimestre dos exercícios anteriores e mediana
  de cidades do mesmo porte sem ranking (indicadores novos em
  `cidades_do_mesmo_porte`), cartão compartilhável de até 700
  caracteres, roteiro de perguntas para audiência pública, CSV
  das fatias e exportação Markdown/CSV; liberada também no modo
  demonstração somente leitura. Ausência nunca vira zero; folha
  do Anexo 01 não é a despesa com pessoal da LRF, custeio não é
  desperdício e investimento liquidado não é obra entregue.
  Testes offline e conferência contra a API real em 02/01/2027
  (Vitória/ES e Serra da Saudade/MG, 2025/6º bimestre).
  Valor 5/5, complexidade 3/5.
- **Estrutura inicial do repositório** — READMEs PT/EN com pedido de estrela e
  seção “Projetos irmãos” citando os quatro projetos, este roadmap, changelog,
  segurança, suporte, licença MIT, `pyproject.toml`, `server.json`, servidor
  mínimo com `cobertura_e_metodologia` e testes offline.

## Convenções

- Recurso visível novo = versão minor; correção/documentação = patch. O MVP
  nasce 0.1.0 e só se anuncia depois da instalação limpa conferida de ponta a
  ponta.
- Bloco `fonte` em toda resposta, inclusive erro; `formato` Markdown/CSV com a
  fonte dentro do conteúdo; falha parcial declarada; período e população
  declarados; descrições de ferramentas com teto testado.
- Nenhum servidor irmão chama o outro: respostas com ente trazem
  `cruzamento_sugerido` com o código IBGE, e quem cruza é o assistente.
- Publicação nos três lugares (GitHub, PyPI e registro MCP) a cada release,
  com conferência dos três. Actions pinadas por SHA de commit.
