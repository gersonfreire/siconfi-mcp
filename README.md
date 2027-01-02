# SICONFI — minha cidade fiscal

<!-- mcp-name: io.github.gersonfreire/siconfi-mcp -->

[![PyPI](https://img.shields.io/pypi/v/siconfi-mcp)](https://pypi.org/project/siconfi-mcp/) [![Downloads](https://img.shields.io/pypi/dm/siconfi-mcp)](https://pypi.org/project/siconfi-mcp/) [![Estrelas no GitHub](https://img.shields.io/github/stars/gersonfreire/siconfi-mcp)](https://github.com/gersonfreire/siconfi-mcp) [![Licença MIT](https://img.shields.io/github/license/gersonfreire/siconfi-mcp)](LICENSE)

**Pergunte ao seu assistente quanto a sua prefeitura arrecadou, gastou com
saúde e educação e se está perto dos limites da Lei de Responsabilidade
Fiscal — com fonte, período e código IBGE do ente.**

Servidor MCP (Model Context Protocol) em Python para a API pública de dados
abertos do SICONFI (Sistema de Informações Contábeis e Fiscais do Setor
Público Brasileiro), da Secretaria do Tesouro Nacional. A proposta não é
embrulhar anexos: é a camada de interpretação cidadã — per capita, comparação
entre cidades do mesmo porte, tradução do jargão contábil (RREO, RGF, DCA,
restos a pagar, RCL) para linguagem comum e proveniência declarada em toda
resposta.

**Sem chave, sem cadastro e sem custo para quem usa:** a API de dados abertos
do SICONFI não exige identificação, e o servidor não pede credencial nenhuma.
No modo HTTP opcional, quem opera o servidor pode exigir um token de quem
chama — proteção do servidor, não cadastro na fonte.

> **Projeto independente e não oficial.** Sem vínculo com a Secretaria do
> Tesouro Nacional. Usa apenas a API pública de dados abertos do SICONFI.

## ⭐ Se você baixar ou usar, deixe uma estrela

Se este projeto for útil para você, **dê uma estrela no repositório no GitHub**:
<https://github.com/gersonfreire/siconfi-mcp>

É rápido, não custa nada e ajuda outras pessoas a encontrar o projeto — e quem
mantém a saber que ele está sendo usado.

## Apoie a manutenção pelo Patreon

Quem quiser apoiar a manutenção com um valor mensal pode fazê-lo pelo Patreon:
<https://www.patreon.com/gersonamorim>. O apoio é voluntário e nenhuma
funcionalidade depende dele: o servidor continua gratuito e completo para quem
não apoiar, e a estrela acima segue sendo a forma imediata de ajudar.

## Estado do projeto e validação

**Versão 0.17.0 publicada (01/01/2027)**, com vinte e duas ferramentas;
na `main`, ainda não publicada, `para_onde_foi_cada_real` (issue #20),
a vigésima terceira ferramenta (vinte e três no total), e o modo
demonstração hospedado somente leitura (issue #17), código pronto e
nada hospedado ainda: as oito iniciais do MVP (0.1.0),
`comparar_cidades` (0.2.0), `dependencia_transferencias` (0.3.0),
`ranking_municipios_uf` (0.4.0), `dinheiro_federal_na_cidade` (0.5.0),
`cidades_do_mesmo_porte` (0.7.0), `projecao_fechamento_exercicio`
(issue #9) e `credibilidade_do_orcamento` (issue #10), da 0.9.0, e
`cartao_do_cidadao` (issue #11), da 0.10.0, e
`para_onde_foi_meu_iptu` (issue #12), da 0.11.0, e
`pauta_audiencia_publica` (issue #13), da 0.12.0, e
`o_que_mudou_no_bimestre` (issue #14), da 0.13.0, e
`simulador_orcamento_cidadao` (issue #15), da 0.14.0, e
`de_onde_vem_cada_real` (issue #19), da 0.16.0, e
`custo_da_camara_cidade` (issue #16) e o painel visual da cidade
(MCP App, issue #18), da 0.17.0, com o HTTP protegido
e os testes de clientes da 0.6.0, o apoio pelo Patreon da 0.6.1 e a
autenticação OAuth 2.1 no HTTP hospedado da 0.8.0. O cartão foi
conferido contra a API real em 29/12/2026 (Vitória/ES, 2025/6º
bimestre, e Serra da Saudade/MG), assim como a calculadora do IPTU
(valor informado e média per capita declarada, mesmos entes e
período); a pauta de audiência pública foi conferida contra a API
real em 30/12/2026 (Vitória/ES, 2025/6º bimestre).
`o_que_mudou_no_bimestre` (issue #14), da 0.13.0, é a décima nona
ferramenta: linha do tempo fiscal bimestral citável, coberta por
testes offline; a conferência contra a API real ainda está
pendente. `simulador_orcamento_cidadao` (issue #15), da 0.14.0, é
a vigésima ferramenta — simulação hipotética de remanejamento
entre áreas em pontos percentuais, dentro dos mínimos do Anexo
14, coberta por testes offline; conferência contra a API real
ainda pendente. A 0.15.0 não trouxe ferramenta nova: trouxe o modo
demonstração somente leitura (issue #17) no HTTP, com limite de
taxa e tetos de requisições, chamadas à fonte e custo mensal
declarado — código pronto, nenhum endpoint hospedado ainda e
nenhum provedor contratado (detalhes em
[docs/demonstracao-hospedada.md](docs/demonstracao-hospedada.md)).
`de_onde_vem_cada_real` (issue #19), da 0.16.0, é
a vigésima primeira ferramenta: de cada R$ 100 de receita exceto
intra-orçamentárias do bimestre entregue, quanto é receita própria
e quanto é transferência, por habitante, com detalhe de 12 meses
em base separada, evolução no mesmo bimestre, mediana de cidades
do mesmo porte sem ranking e cartão de até 700 caracteres;
coberta por testes offline e conferida contra a API real em
01/01/2027 (Vitória/ES e Serra da Saudade/MG, 2026/5º bimestre,
sem pares; no simplificado, grupos omitidos recusam a fatia e o
resíduo é declarado). `custo_da_camara_cidade` (issue #16),
da 0.17.0, é a vigésima segunda
ferramenta — função Legislativa liquidada por habitante e como
fatia da despesa liquidada do bimestre entregue, com subfunções,
evolução por bimestre/ano e mediana de cidades do mesmo porte
sem ranking, conferida contra a API real em 01/01/2027
(Vitória/ES e Serra da Saudade/MG, 2026/5º bimestre) — e o
painel visual da cidade (MCP App, issue #18), da 0.17.0, para o
cartão do cidadão, o que mudou no bimestre e quanto custa a Câmara, com
fallback textual completo e ainda não provado em cliente MCP
Apps real. `para_onde_foi_cada_real` (issue #20), na `main` e ainda
não publicada, é a vigésima terceira ferramenta: de cada R$ 100 de
despesa liquidada exceto intra-orçamentárias do bimestre entregue,
quanto foi para folha de pagamento, custeio, investimento e dívida,
por habitante, com evolução no mesmo bimestre, mediana de cidades
do mesmo porte sem ranking e cartão de até 700 caracteres; coberta
por testes offline e conferida contra a API real em 02/01/2027
(Vitória/ES e Serra da Saudade/MG, 2025/6º bimestre, e Vitória com
5 pares do mesmo porte). O spike de validação da fonte foi concluído em 25/12/2026 com consultas reais sem chave: endpoints,
mapa anexo × pergunta, população para o per capita, retificação e ausência
provados em [docs/validacao-fonte-siconfi.md](docs/validacao-fonte-siconfi.md).
As ferramentas estão implementadas e as oito iniciais conferidas contra a API
real (Vitória/ES e Serra da Saudade/MG, o menor município do país, com
demonstrativo simplificado), com testes offline. O pacote genérico dos
projetos irmãos está ligado: `formato` Markdown/CSV com a fonte dentro do
conteúdo e parcialidade sinalizada, pedido de estrela na resposta (uma vez
por sessão, na quinta resposta com sucesso; `SICONFI_PEDIDO_ESTRELA=0`
desliga), `cruzamento_sugerido` estruturado pelo código IBGE e doze
roteiros (o quinto, do cartão do cidadão, da 0.10.0, o sexto, do IPTU, da 0.11.0, o sétimo, da pauta de audiência pública, da 0.12.0, o oitavo, do que mudou no bimestre, da 0.13.0, o nono, do simulador do orçamento, da 0.14.0, o décimo, de onde vem cada real, da 0.16.0, o décimo primeiro, de quanto custa a Câmara, da 0.17.0, e o décimo segundo, de para onde foi cada real, na `main`). O apoio pelo Patreon está ligado ao repositório pelo
`.github/FUNDING.yml` (`patreon: gersonamorim`), publicado na 0.6.1,
com o GitHub Sponsorships já ativado.
Autenticação OAuth no HTTP hospedado (resource server, issue #8),
publicada na 0.8.0: valida access tokens JWT de um provedor
externo, sem contas nem cobrança — nenhuma ferramenta é paga ou
exclusiva, e o modo local/stdio segue gratuito e completo
([ROADMAP.md](ROADMAP.md)). Ainda não foi testada contra um provedor
real nem num cliente MCP fazendo o fluxo completo.
- **HTTP protegido**, publicado na 0.6.0:
  transporte `streamable-http` opcional por `MCP_TRANSPORT=http` ou
  `--transporte http`, com token por usuário, token compartilhado e/ou
  caminho secreto, rota `/health` e limites declarados, coberto por
  testes sem internet (`tests/test_http.py`). Ainda não foi testado
  numa conversa completa dentro de um cliente HTTP de verdade; o stdio
  continua o padrão.
- **`cidades_do_mesmo_porte`, publicada na 0.7.0** (issue
  #6): pares automáticos de população próxima — mesma UF por padrão,
  região ou Brasil, faixa padrão de 0,5× a 2× a população da lista
  oficial de entes (exercício declarado) e teto de pares e de
  tentativas — no mesmo exercício e bimestre, com a posição da cidade
  contra mediana e quartis dos pares em receita, despesa e
  saúde/educação por habitante, dependência de transferências e
  limites da LRF quando comparáveis; denominador declarado, excluídos
  nomeados com motivo e nenhum ranking de mérito. Conferida contra a
  API real em 27/12/2026 (Vitória/ES e Serra da Saudade/MG; registro
  em [docs/validacao-fonte-siconfi.md](docs/validacao-fonte-siconfi.md)).
  É a décima terceira ferramenta do pacote.
- **Clientes testados em 26/12/2026** (detalhes em
  "Instalação e clientes" abaixo): o Codex reconheceu a configuração
  publicada e o Cursor subiu o servidor publicado e listou as 12
  ferramentas; a consulta real foi conferida pelo protocolo MCP com o
  mesmo comando da configuração. Conversa completa com o modelo, em
  qualquer cliente, ainda não foi verificada, e o VS Code segue sem
  teste.

- **Provado:** a API responde sem identificação; os totais conferem entre
  anexos ao centavo nos casos provados; a população do ente vem na própria
  resposta; os limites da LRF vêm calculados no RGF; o extrato de entregas
  distingue entrega, retificação e ausência.
- **Armadilhas registradas:** município pequeno entrega demonstrativo
  simplificado (RGF semestral); vazio com HTTP 200 é ambíguo e nunca se
  interpreta sem o extrato; os Anexos 08 e 12 não existem na API — mínimos de
  educação e saúde só pelo Anexo 14; a população muda de patamar entre
  exercícios (efeito censo) e série per capita longa avisa da quebra.
- **Ainda não provado:** prazo legal exato por relatório/poder, comportamento
  sob uso intenso, anos anteriores a 2023 e nome/pacote livres no PyPI e no
  registro MCP.

## Perguntas que o MVP responde

1. “Quanto minha prefeitura arrecadou e gastou este ano? Sobrou ou faltou?”
2. “Quanto a cidade gasta com saúde e com educação por habitante?”
3. “A prefeitura está perto do limite de gasto com pessoal da LRF?”
4. “Quanto da receita é própria (IPTU, ISS) e quanto vem de transferências
   (FPM, ICMS)? A cidade depende do governo federal?”
5. “A cidade entregou os relatórios fiscais em dia?”
6. “Minha cidade gasta mais ou menos que as vizinhas do mesmo tamanho?”
7. “A dívida da prefeitura está crescendo?”
8. “Quanto foi empenhado, liquidado e pago — e quanto ficou em restos a
   pagar?”
9. “Quanto dinheiro federal minha cidade declarou ter recebido — e isso
   confere com o que o Portal da Transparência mostra?”
10. “Me dá o orçamento da minha cidade em linguagem simples, num cartão
    pronto para compartilhar?”
11. “Para onde foi meu IPTU?” (calculadora estimada: o valor do carnê
    repartido na proporção do gasto da cidade, por área e por tipo)
12. “Que perguntas levo para a audiência pública da minha cidade?”
    (pauta com até cinco perguntas com evidência, comparação justa,
    fonte e documento a pedir, sem acusação)
13. “O que mudou nas contas da minha cidade neste bimestre?”
    (linha do tempo fiscal citável contra o bimestre anterior e o
    mesmo bimestre do ano anterior, com entregas, atrasos e
    retificações do extrato e roteiro de controle social)
14. “E se a cidade priorizasse outra área?” (simulador hipotético
    de remanejamento em pontos percentuais entre funções, dentro
    dos mínimos legais do Anexo 14, com recusa motivada quando a
    hipótese fura o mínimo)
15. “De onde vem cada real da minha cidade?” (de cada R$ 100 de
    receita, quanto é próprio e quanto é transferência, com
    evolução, mediana de cidades parecidas e cartão curto)
16. “Quanto custa a Câmara da minha cidade?” (função Legislativa
    por habitante e como fatia da despesa, com evolução, mediana
    de cidades parecidas e cartão curto)
17. “Para onde foi cada real da minha cidade?” (de cada R$ 100 de
    despesa liquidada, quanto é folha, custeio, investimento e
    dívida, com evolução, mediana de cidades parecidas e cartão
    curto)

## Ferramentas

Vinte e duas ferramentas publicadas na 0.17.0 e a vigésima
terceira, `para_onde_foi_cada_real` (issue #20), na `main` ainda
não publicada, somada à vigésima segunda,
`custo_da_camara_cidade` (issue #16), e o painel visual da
cidade (MCP App, issue #18), da 0.17.0, no cartão do
cidadão, no que mudou no bimestre e no custo da Câmara (o modo
demonstração somente leitura, issue #17, da 0.15.0, não é
ferramenta nova)
(as oito do MVP, `comparar_cidades`, da
0.2.0, `dependencia_transferencias`, da 0.3.0,
`ranking_municipios_uf`, da 0.4.0, `dinheiro_federal_na_cidade`, da
0.5.0, `cidades_do_mesmo_porte`, da 0.7.0,
`projecao_fechamento_exercicio` e `credibilidade_do_orcamento`, da
0.9.0, `cartao_do_cidadao`, issue #11, da 0.10.0, e
`para_onde_foi_meu_iptu`, issue #12, da 0.11.0, e
`pauta_audiencia_publica`, issue #13, da 0.12.0, e
`o_que_mudou_no_bimestre`, issue #14, da 0.13.0, e
`simulador_orcamento_cidadao`, issue #15, da 0.14.0, e
`de_onde_vem_cada_real`, issue #19, da 0.16.0, e
`custo_da_camara_cidade`, issue #16, da 0.17.0, e
`para_onde_foi_cada_real`, issue #20, na `main`),
no padrão dos projetos
irmãos:
bloco `fonte` em toda resposta (inclusive erro), `formato` Markdown/CSV, falha parcial declarada,
período e população declarados, descrições ricas com teto testado.

| Ferramenta | Responde | Estado |
|---|---|---|
| `buscar_ente` | Nome de município/UF → código IBGE, esfera, população; ambíguo devolve candidatos | disponível |
| `panorama_fiscal` | Receita, despesa por etapa, resultado, restos a pagar e maiores funções | disponível |
| `receitas_do_ente` | Receita própria × transferências, com participação de cada grupo | disponível |
| `despesas_por_funcao` | Saúde, educação e demais funções em valor, percentual e por habitante | disponível |
| `limites_lrf` | Pessoal e dívida sobre a RCL contra os limites da LRF, com faixa de alerta | disponível |
| `entregas_e_prazos` | RREO, RGF e DCA entregues, atraso e retificação | disponível |
| `historico_fiscal` | Série por exercício/período, valores nominais declarados como nominais | disponível |
| `comparar_cidades` | Duas a cinco cidades no mesmo exercício e bimestre: receita, função com per capita, limites e entregas, sem ranking; diferença percentual só com recortes comparáveis | disponível |
| `dependencia_transferencias` | Quanto da receita vem de transferências (correntes e de capital) e quanto é receita própria, com origem (União, estados) e detalhe de 12 meses de FPM, ICMS, IPVA e FUNDEB contra IPTU, ISS, ITBI e IRRF; percentual só com recorte comparável, recusado com motivo fora disso | disponível |
| `ranking_municipios_uf` | Posição dos municípios da UF num indicador (receita, despesa liquidada, saúde ou educação por habitante, ou dependência de transferências), mesmo exercício e bimestre, com denominador declarado — incluídos de quantos municípios da UF —, excluídos com motivo e cidade destacada | disponível |
| `dinheiro_federal_na_cidade` | Dinheiro federal declarado pelo ente (transferências correntes da União), percentual da receita e por habitante, FPM de 12 meses em base separada e confronto opcional com valor do Portal da Transparência informado por quem consulta; diferença só com recortes comparáveis, recusada com motivos e nenhum campo de diferença fora disso | disponível |
| `cidades_do_mesmo_porte` | Pares automáticos de população próxima (mesma UF por padrão, região ou Brasil; faixa e teto declarados) no mesmo exercício e bimestre, e a posição da cidade contra mediana e quartis dos pares em per capita, dependência de transferências e limites da LRF comparáveis; denominador declarado, excluídos com motivo, sem ranking de mérito | disponível |
| `projecao_fechamento_exercicio` | Alerta preventivo: três cenários estatísticos (conservador, central, otimista) de fechamento do exercício a partir do bimestre entregue — receita, despesa por etapa, resultado, restos a pagar, pessoal/RCL contra o limite da LRF e mínimos de educação/saúde, com premissas e fórmula declaradas; projeção não oficial, base insuficiente recusa o cenário com motivo | disponível |
| `credibilidade_do_orcamento` | A LOA acerta a realidade? Erro com sinal da receita prevista e da despesa fixada contra o realizado, por exercício fechado e por função, base inicial e atualizada sempre separadas, créditos adicionais líquidos, funções cronicamente sub/superestimadas e pares do mesmo porte sem ranking | disponível |
| `cartao_do_cidadao` | Cartão do cidadão: orçamento em linguagem simples numa resposta só — arrecadação, saúde e educação por habitante, mínimos de educação/FUNDEB/saúde do Anexo 14 e mediana de cidades do mesmo porte no mesmo bimestre, com fonte, denominadores e cartão curto compartilhável (WhatsApp/redes), além de Markdown/CSV; sem ranking de gestão, ausência nunca vira zero | disponível |
| `para_onde_foi_meu_iptu` | Para onde foi meu IPTU: calculadora estimada que reparte o valor informado do carnê — ou, sem valor, a média por habitante declarada do IPTU líquido de 12 meses (Anexo 03; média por habitante, não por imóvel) — na proporção da despesa liquidada do exercício/bimestre, em duas leituras que não se somam: por área (saúde, educação, encargos especiais incluindo a dívida, outras áreas; Anexo 02) e por tipo (pessoal, dívida como juros mais amortização, outras despesas; Anexo 01), com método, exercício/fonte explícitos e texto compartilhável, além de Markdown/CSV; estimativa declarada, não rastreio, ausência nunca vira zero | disponível |
| `pauta_audiencia_publica` | Pauta de audiência pública: até cinco perguntas para ler em audiência, sessão da Câmara ou reunião de conselho, selecionadas por limiares declarados de entregas/prazos, mínimos de educação/FUNDEB/saúde do Anexo 14, limites da LRF, dependência de transferências, saúde/educação por habitante contra a mediana de cidades do mesmo porte, projeção de fechamento e credibilidade da LOA — cada uma com evidência numérica, comparação justa só quando comparável (porte, período e denominador; sem comparabilidade, nenhum campo de diferença), fonte, exercício/período, limite do dado autodeclarado e documento a pedir, mais pauta completa em Markdown, cartão compartilhável e CSV das evidências; nenhuma pergunta afirma irregularidade, ausência vira pergunta de transparência/prazo e nunca zero, e sem sinal relevante a pauta vem vazia e declarada | disponível |
| `o_que_mudou_no_bimestre` | O que mudou no bimestre: linha do tempo fiscal citável do bimestre entregue contra o anterior e o mesmo bimestre do ano anterior — receita e despesa acumuladas, despesa por função, saúde/educação por habitante, mínimos só do Anexo 14, limites da LRF do RGF mais recente encerrado até o fim do bimestre e eventos de entrega/atraso (prazo de referência declarado)/retificação do extrato, com maiores variações de base e denominador explícitos (percentual omitido com base zero, negativa ou não comparável; no 1º bimestre, acumulado de dois meses contra o fechamento do ano anterior é recusado), mediana de cidades do mesmo porte só no bimestre atual (custo de chamadas declarado; `incluir_pares=false` pula a coleta), linha do tempo em Markdown, cartão compartilhável com fonte autodeclarada e links da vitrine/projeto, CSV das variações e roteiro bimestral de controle social ligado à pauta de audiência; ausência nunca vira zero nem “sem mudança”, mínimo intermediário não é fechamento do ano e variação é fato a perguntar, sem afirmação de irregularidade | disponível |
| `simulador_orcamento_cidadao` | Simulador cidadão do orçamento: mover pontos percentuais entre áreas (ex.: `["Saúde:+2", "Urbanismo:-2"]`, somando zero) sobre a despesa liquidada exceto intra-orçamentárias do bimestre entregue (RREO Anexo 02, extrato decidindo; base, período e população declarados), com envelope em reais e por habitante e total constante; mínimos de educação/saúde só do Anexo 14, com efeito estimado sobre a base implícita do anexo na premissa declarada de que cada real movido na função conta integralmente para o mínimo — hipótese que fecha o exercício abaixo do mínimo é recusada com motivo, sem número maquiado, e bimestre intermediário é acompanhamento com compensação estimada; FUNDEB não verificável a partir da função; limites da LRF do RGF Anexo 06 mais recente encerrado até o fim do bimestre, com efeito indeterminado declarado; base não comparável recusa sem número no lugar, ausência nunca vira zero; cartão compartilhável rotulado como simulação hipotética sobre dado autodeclarado, roteiro para audiência pública, CSV dos movimentos e exportação Markdown/CSV; não é proposta oficial, previsão de arrecadação nem recomendação de gestão ou voto | disponível |
| `de_onde_vem_cada_real` | De onde vem cada real da minha cidade: de cada R$ 100 de receita exceto intra-orçamentárias do bimestre entregue (RREO Anexo 01, extrato decidindo; denominador e fórmula declarados), quanto é receita própria e outras correntes, transferências correntes, transferências de capital e demais receitas de capital, sem dupla contagem e com resíduo para fechar 100 declarado sem dono quando há grupo sem registro ou divergência, em valor absoluto e por habitante (população do próprio relatório); origem das transferências correntes e detalhe de 12 meses de IPTU, ISS, ITBI e IRRF contra FPM, ICMS, IPVA e FUNDEB (Anexo 03, base separada; FUNDEB é origem mista vinculada à educação e transferência de saúde não é detalhada nas linhas provadas), evolução no mesmo bimestre dos exercícios anteriores em pontos percentuais com quebra populacional sinalizada e mediana de cidades do mesmo porte sem ranking, cartão compartilhável de até 700 caracteres, roteiro de perguntas para audiência pública, CSV das fatias e exportação Markdown/CSV; ausência nunca vira zero e dependência de transferências é fato estrutural, não acusação | disponível |
| `custo_da_camara_cidade` | Quanto custa a Câmara da minha cidade: despesa liquidada da função Legislativa do bimestre entregue (RREO Anexo 02, extrato decidindo) por habitante (população do próprio relatório) e como fatia da despesa liquidada exceto intra-orçamentárias do mesmo recorte, com subfunções sem dupla contagem, evolução nos bimestres do exercício e no mesmo bimestre dos exercícios anteriores em valores nominais com quebra populacional sinalizada, e mediana de cidades do mesmo porte sem ranking, cartão compartilhável de até 700 caracteres, roteiro de perguntas para audiência/Câmara, CSV da evolução, exportação Markdown/CSV e painel visual em clientes MCP Apps; ausência nunca vira zero, sem salário individual de vereador, sem juízo de gasto excessivo e sem comparação com teto constitucional que a fonte não sustenta | disponível |
| `para_onde_foi_cada_real` | Para onde foi cada real da minha cidade: de cada R$ 100 de despesa liquidada exceto intra-orçamentárias do bimestre entregue (RREO Anexo 01, extrato decidindo; denominador e fórmula declarados), quanto foi para folha de pagamento, custeio, investimento e dívida (juros e amortização), sem dupla contagem e com resíduo para fechar 100 declarado sem dono quando há conta sem registro ou divergência, em valor absoluto e por habitante (população do próprio relatório); inversões financeiras sem registro são declaradas e só entram quando declaradas, com conferências contra despesas correntes e de capital do mesmo anexo, evolução no mesmo bimestre dos exercícios anteriores em pontos percentuais com quebra populacional sinalizada e mediana de cidades do mesmo porte sem ranking (folha e investimento), cartão compartilhável de até 700 caracteres, roteiro de perguntas para audiência pública, CSV das fatias e exportação Markdown/CSV; ausência nunca vira zero, folha do Anexo 01 não é a despesa com pessoal da LRF, custeio não é desperdício e investimento liquidado não é obra entregue | na `main`, próxima release |
| `cobertura_e_metodologia` | O que a fonte cobre, frescor, limites honestos e link oficial | **disponível** |

## Limites honestos

- **Dado autodeclarado pelo ente.** O SICONFI recebe o que a prefeitura ou o
  estado declara; não é auditoria. Divergência entre anexos é mostrada como
  está, com alerta — nunca corrigida em silêncio nem tratada como prova de
  irregularidade.
- **Atrasos, ausências e retificações.** Ente que não entregou aparece como
  “não entregou até a data da consulta”, nunca como zero. Retificação muda o
  número: a resposta declara a data da entrega usada.
- **Comparações injustas.** Valor absoluto entre cidades de portes distintos
  engana; toda comparação declara porte, ano da população e período. Ranking
  sai só com denominador declarado e cobertura (incluídos de quantos
  municípios da UF, excluídos com motivo) e é recusado com menos de dois
  municípios comparáveis; per capita alto de município pequeno é efeito de
  repartição e custo fixo, não qualidade. Pares do mesmo porte pareiam só
  por população — função regional, capitalidade e base econômica não são
  controladas — e a posição entre pares é por valor, sem ranking de mérito.
- **Jargão que vira manchete errada.** Empenhado ≠ liquidado ≠ pago; receita
  orçada ≠ arrecadada; restos a pagar não é “dívida escondida”; superávit de
  execução não é lucro. Nenhum alerta usa linguagem acusatória.
- **Frescor baixo.** RREO bimestral, RGF quadrimestral (semestral no
  simplificado), DCA anual. Ano corrente é execução em andamento e é marcado
  assim; nunca apresentar dado bimestral como “agora”.
- **Confronto entre fontes.** Transferência constitucional, convênio e
  emenda são coisas distintas, e gasto federal direto no território não
  passa pelo orçamento do ente. O confronto com um valor do Portal da
  Transparência só calcula diferença com recortes comparáveis (mesma
  natureza, destino, etapa e período acumulado); fora disso devolve
  `comparavel: false` com motivos e nenhum campo de diferença. Nenhum
  servidor chama o outro.
- **Cartão descritivo, não julgamento.** O cartão do cidadão resume o
  período entregue em linguagem comum e compara só pela mediana de cidades
  de porte parecido, com denominador declarado: não ordena cidades, não
  mede qualidade de serviço e mínimo em bimestre intermediário é
  acompanhamento — o mínimo constitucional é do exercício inteiro.
- **Valores nominais.** Série histórica em reais correntes superestima
  crescimento; corrigir exige índice e ano-base declarados.
- **Linha do tempo bimestral.** Os valores do RREO são acumulados de
  janeiro até o bimestre: contra o bimestre anterior vale o incremento
  dos dois meses (mesmo exercício); contra o mesmo bimestre do ano
  anterior, acumulados do mesmo tamanho em valores nominais. No 1º
  bimestre não há comparação com o fechamento do ano anterior. Base
  pequena infla percentual — a base vai sempre explícita — e variação
  é fato a perguntar, nunca conclusão de irregularidade.

## Onde o projeto aparece

- **Página dos projetos:** https://gersonfreire.github.io/ — vitrine dos quatro servidores MCP de dados abertos
- **Registro oficial de servidores MCP:** `io.github.gersonfreire/siconfi-mcp` (versão atual publicada)
- **Glama:** nota A na avaliação do diretório — https://glama.ai/mcp/servers/gersonfreire/siconfi-mcp
- **LightNow:** https://lightnow.ai/servers/io.github.gersonfreire/siconfi-mcp

Downloads e clones incluem automação de diretórios e instaladores;
não são contagem de usuários.


## Projetos irmãos

Este projeto faz parte de um conjunto de quatro conectores MCP de dados
públicos brasileiros, do mesmo mantenedor, que se citam mutuamente e usam o
**código IBGE do município** como chave comum de cruzamento:

| Projeto | Responde |
|---|---|
| **[Portal da Transparência](https://github.com/gersonfreire/mcp-portal-transparencia)** | Quanto o governo federal pagou, a quem, e quanto mandou para a minha cidade (CGU) |
| **SICONFI — minha cidade fiscal** (este) | Quanto a minha prefeitura/estado arrecadou e gastou no total, e se está dentro dos limites (Tesouro Nacional) |
| **[Preço na Bomba](https://github.com/gersonfreire/preco-na-bomba-mcp)** | Quanto custa viver na cidade: combustível e botijão por posto (ANP) |
| **[Escola da Minha Cidade](https://github.com/gersonfreire/escola-da-minha-cidade-mcp)** | Escolas, IDEB e infraestrutura da rede da minha cidade (INEP) |

Com os conectores instalados lado a lado, dá para responder perguntas que
nenhum responde sozinho:

- “A emenda que chegou à minha cidade virou gasto em quê?” (portal + SICONFI)
- “De tudo que minha prefeitura gastou, quanto veio do governo federal?”
  (portal + SICONFI)
- “A prefeitura gasta quanto por habitante com educação — e como está o IDEB
  da rede?” (SICONFI + Escola da Minha Cidade)
- “O gasto por habitante subiu — e o botijão, no mesmo período?” (SICONFI +
  Preço na Bomba, contexto de custo de vida, sem fingir causalidade)

Nenhum servidor chama o outro: as respostas com ente trazem o bloco
`cruzamento_sugerido` com os identificadores prontos, e quem cruza é o
assistente, com os conectores instalados.

## Instalação e clientes

```bash
uvx siconfi-mcp
```

Ou com Docker (stdio, rode com `-i`):

```bash
docker run -i --rm ghcr.io/gersonfreire/siconfi-mcp:latest
```

O transporte padrão é stdio e não há chave nem cadastro: a primeira
execução baixa o pacote do PyPI. O HTTP protegido é opcional (seção
abaixo). Configuração típica de cliente MCP:

```json
{
  "mcpServers": {
    "siconfi": {
      "command": "uvx",
      "args": ["siconfi-mcp"]
    }
  }
}
```

### Compatibilidade

Clientes efetivamente testados pelo projeto, com a versão publicada
0.5.0 via `uvx`:

| Cliente | Transporte | Versão e data do teste | O que foi provado | Limitações conhecidas |
|---|---|---|---|---|
| Codex | stdio | codex-cli 0.164.0-alpha.9, 26/12/2026 | Reconheceu a configuração `config.toml` abaixo (`codex mcp list`/`get`, servidor habilitado) | Sem sessão autenticada do modelo: a conversa completa não foi verificada (ver abaixo) |
| Cursor | stdio | Cursor CLI 2026.12.23-045d656, 26/12/2026 | Subiu o servidor pela configuração abaixo e listou as 12 ferramentas (`cursor-agent mcp list-tools`), mesmo sem login | Conversa completa com o modelo não verificada; a primeira execução baixa o pacote do PyPI |

A consulta real foi conferida em 26/12/2026 pelo protocolo MCP, com o
mesmo comando e argumentos das configurações abaixo: o servidor
(versão 0.5.0, via `uvx`) listou as 12 ferramentas e os 4 roteiros e
respondeu `buscar_ente` para Vitória/ES — código IBGE 3205309, com o
bloco `fonte`. Isso prova o servidor e a configuração; não prova a
conversa dentro de um cliente, que depende de sessão autenticada de
cada um.

O VS Code tem configuração pronta abaixo, seguindo o formato portátil
`mcpServers`, mas ainda **não foi testado** — sem sessão logada neste
ambiente, o servidor não foi subido por ele — e por isso não entra na
tabela. Se você usar um cliente fora da tabela, conte o resultado nas
issues: é assim que um cliente entra nela, com versão e data reais.

**Codex (stdio, testado).** Em `~/.codex/config.toml`:

```toml
[mcp_servers.siconfi]
command = "uvx"
args = ["siconfi-mcp"]
```

**Cursor (stdio, testado).** Em `~/.cursor/mcp.json` (todos os projetos) ou
`.cursor/mcp.json` (um projeto):

```json
{
  "mcpServers": {
    "siconfi": {
      "command": "uvx",
      "args": ["siconfi-mcp"]
    }
  }
}
```

**VS Code (stdio, não testado).** O VS Code atual lê o formato portátil
`mcpServers` de `~/.copilot/mcp-config.json` (todos os espaços de trabalho)
ou de `.mcp.json` na raiz do projeto (compartilhável com a equipe):

```json
{
  "mcpServers": {
    "siconfi": {
      "type": "stdio",
      "command": "uvx",
      "args": ["siconfi-mcp"]
    }
  }
}
```


## Modo HTTP protegido (opcional)

O padrão continua stdio, para clientes locais. Para expor o conector a
outras pessoas — por exemplo, um conector personalizado que fala
`streamable-http` —, suba o mesmo servidor em HTTP:

```bash
MCP_TRANSPORT=http siconfi-mcp
# equivalente: siconfi-mcp --transporte http
```

Por padrão ele escuta só em `127.0.0.1:8000`, com o endpoint MCP em
`/mcp` e a rota aberta `GET /health` (só status e versão — nunca
credencial, e sem consultar a fonte). As ferramentas respondem
igual ao stdio, consultando a API pública ao vivo; o cache de
consultas é do processo e compartilhado entre quem chama.

**Proteção.** Fora da máquina local (`MCP_HOST` diferente de
`127.0.0.1`), o servidor **se recusa a iniciar** sem uma destas
proteções, salvo dispensa explícita
(`MCP_PERMITIR_SEM_AUTENTICACAO=1`, para quem já protege de outro
jeito, como OAuth num proxy ou rede privada):

- `MCP_TOKENS_POR_USUARIO`: um token por pessoa, no formato
  `nome=token,outra=token`, exigido como
  `Authorization: Bearer <token>`. Cada nome identifica quem chamou
  dentro do processo (a contagem do pedido de estrela é por pessoa) e
  revogar alguém é tirar a entrada dela e reiniciar, sem trocar o
  token das outras. No máximo 100 tokens nomeados.
- `MCP_TOKEN`: um token compartilhado, também como
  `Authorization: Bearer <token>`, para clientes que permitem
  configurar cabeçalhos. Sem identidade por pessoa.
- `MCP_SEGREDO_URL`: caminho secreto; o endpoint passa a ser
  `/mcp/<segredo>`, para clientes que não enviam cabeçalho de
  autenticação próprio. Trate a URL completa como uma senha. Também
  sem identidade por pessoa.
- **OAuth 2.1** (`MCP_OAUTH_ISSUER` + `MCP_OAUTH_AUDIENCE`): este
  servidor como *resource server*, validando access tokens JWT de um
  provedor externo (assinatura contra o JWKS dele, emissor, audiência,
  validade e escopos opcionais de `MCP_OAUTH_ESCOPOS`), com descoberta
  em `/.well-known/oauth-protected-resource` (RFC 9728) apontada no
  desafio 401. Requer a dependência opcional
  (`pip install "siconfi-mcp[oauth]"`); `MCP_OAUTH_JWKS_URL` é
  opcional (sem ela, descobre pelo OIDC do emissor). Não há servidor
  de autorização, contas nem cobrança aqui: o provedor é de quem opera,
  nenhuma ferramenta é paga ou exclusiva, e o stdio local segue
  gratuito e completo, sem OAuth nenhum. Ainda não foi testado contra
  um provedor real nem num cliente MCP fazendo o fluxo completo —
  a validação é coberta por testes sem internet (`tests/test_oauth.py`).

Token e caminho secreto podem ser usados juntos; nesse caso, os dois
são exigidos. Cada valor precisa ter pelo menos 16 caracteres, mas
para uso público gere pelo menos 32 bytes aleatórios —
`python -c "import secrets; print(secrets.token_urlsafe(32))"` —;
valores mais curtos geram aviso na inicialização. Com caminho secreto,
o log de acesso do processo fica desligado para o segredo não ir parar
nos logs.

**Limites declarados:** no máximo 1.000 sessões HTTP, 30 minutos de
ociosidade por sessão, corpo de requisição MCP de até 4 MiB e 100
tokens nomeados. Fora do modo demonstração abaixo, não há limite de
taxa nem cota por pessoa, nem servidor de autorização próprio: quem
expõe o servidor publicamente termina HTTPS num proxy
confiável, aplica limite de taxa e alertas nele e define
`MCP_ALLOWED_HOSTS` com o domínio público (validação de Host/Origin
contra DNS rebinding). Atenção ao custo de quem chama:
`ranking_municipios_uf` numa UF grande faz centenas de consultas à API
do Tesouro na primeira vez; `cidades_do_mesmo_porte` consulta só a
cidade e os pares tentados, com teto declarado (no máximo 20 pares
incluídos e 30 tentados por chamada); `o_que_mudou_no_bimestre` sem
pares lê extrato de três exercícios e até 12 anexos, e com pares
(padrão) soma essa mesma coleta de pares no bimestre atual
(`incluir_pares=false` pula). O detalhe, com o plano de resposta a
incidentes, está em [docs/seguranca-http.md](docs/seguranca-http.md).

**Demonstração pública somente leitura (issue #17).** Para a primeira
experiência ser colar uma URL e perguntar, sem instalar nada, o modo
HTTP tem um modo demonstração opt-in (`MCP_MODO_DEMONSTRACAO=1` ou
`siconfi-mcp --transporte http --demonstracao`): endpoint público sem
chave nem conta, só métodos e ferramentas de leitura
(`ranking_municipios_uf` fica fora, pelo custo da varredura na fonte;
pares e anos com teto menor), limite de taxa por origem e global,
tetos diário/mensal de requisições e de chamadas à API do Tesouro,
teto de simultâneas, página de limites em `/demonstracao`, `/health`
aberto e desligamento simples (`MCP_DEMONSTRACAO_DESLIGADA=1`). Não
combina com token, caminho secreto nem OAuth, não cria contas, não
cobra e não substitui a instalação local gratuita e completa. Fora da
máquina local, só sobe com `MCP_ALLOWED_HOSTS` e teto mensal de custo
declarado (`MCP_DEMONSTRACAO_TETO_MENSAL_REAIS`, imposto também no
painel do provedor). **Nenhum endpoint de demonstração está hospedado
ainda**: o código está pronto e a decisão, os custos, os critérios de
desligamento e o checklist estão em
[docs/demonstracao-hospedada.md](docs/demonstracao-hospedada.md).

Com Docker, o HTTP é opt-in na mesma imagem (o padrão da imagem segue
stdio): publique a porta, escute em `0.0.0.0` dentro do contêiner e
defina a proteção:

```bash
docker run -d -p 8000:8000 \
  -e MCP_TRANSPORT=http -e MCP_HOST=0.0.0.0 \
  -e MCP_TOKENS_POR_USUARIO="ana=<token-longo-e-aleatorio>" \
  ghcr.io/gersonfreire/siconfi-mcp:latest
curl http://127.0.0.1:8000/health
```

Variáveis do modo HTTP: `MCP_TRANSPORT` (`stdio` padrão, ou `http`),
`MCP_HOST` (padrão `127.0.0.1`), `PORT` ou `MCP_PORT` (padrão 8000),
`MCP_HTTP_PATH` (padrão `/mcp`), `MCP_TOKENS_POR_USUARIO`, `MCP_TOKEN`,
`MCP_SEGREDO_URL`, `MCP_OAUTH_ISSUER`, `MCP_OAUTH_AUDIENCE`,
`MCP_OAUTH_JWKS_URL`, `MCP_OAUTH_ESCOPOS`, `MCP_OAUTH_ALGORITMOS`,
`MCP_OAUTH_RESOURCE_URL`, `MCP_ALLOWED_HOSTS`,
`MCP_PERMITIR_SEM_AUTENTICACAO`, `MCP_PROXIES_CONFIAVEIS` e, no modo
demonstração, `MCP_MODO_DEMONSTRACAO`,
`MCP_DEMONSTRACAO_TETO_MENSAL_REAIS`, `MCP_DEMONSTRACAO_DESLIGADA` e os
limites `MCP_DEMONSTRACAO_LIMITE_ORIGEM_MINUTO`,
`MCP_DEMONSTRACAO_LIMITE_GLOBAL_MINUTO`,
`MCP_DEMONSTRACAO_TETO_REQUISICOES_DIA`,
`MCP_DEMONSTRACAO_TETO_REQUISICOES_MES`,
`MCP_DEMONSTRACAO_TETO_FONTE_DIA`, `MCP_DEMONSTRACAO_TETO_FONTE_MES` e
`MCP_DEMONSTRACAO_MAX_SIMULTANEAS`.

## Documentação

- [ROADMAP.md](ROADMAP.md) — itens priorizados por valor e complexidade
- [CHANGELOG.md](CHANGELOG.md) — histórico de versões
- [docs/seguranca-http.md](docs/seguranca-http.md) — segurança do modo
  HTTP protegido, limites declarados e plano de resposta a incidentes
- [docs/demonstracao-hospedada.md](docs/demonstracao-hospedada.md) —
  decisão do endpoint de demonstração somente leitura (issue #17):
  código pronto, nada hospedado ainda, tetos, custo e checklist
- [docs/validacao-fonte-siconfi.md](docs/validacao-fonte-siconfi.md) — spike
  de validação da fonte, com o que foi medido e o que continua não provado
- [SECURITY.md](SECURITY.md) e [SUPPORT.md](SUPPORT.md)

## Licença

MIT. Veja [LICENSE](LICENSE).
