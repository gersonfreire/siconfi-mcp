# Segurança do modo HTTP

Documento do modo HTTP protegido (item 9 do [ROADMAP](../ROADMAP.md)),
publicado na 0.6.0 (26/12/2026). Descreve as proteções
existentes, os limites conhecidos do desenho e o plano de resposta a
incidentes para quem opera o servidor. É uma revisão do próprio
projeto, **não uma auditoria de segurança independente**, no mesmo
padrão dos projetos irmãos
[mcp-portal-transparencia](https://github.com/gersonfreire/mcp-portal-transparencia)
e [preco-na-bomba-mcp](https://github.com/gersonfreire/preco-na-bomba-mcp).

O transporte padrão continua stdio, para clientes locais na mesma
máquina. O HTTP é opcional (`MCP_TRANSPORT=http` ou
`--transporte http`) e serve para expor o conector a outras pessoas. A
fonte (API de dados abertos do SICONFI) continua sem chave nem
cadastro: o token protege o servidor de quem opera, não é credencial
da fonte.

O servidor não implementa servidor de autorização OAuth nem contas.
No modo HTTP, o acesso é protegido por token por usuário, por token
compartilhado, por caminho secreto, por OAuth 2.1 de um provedor
externo (este servidor como *resource server*, issue #8), ou por
combinação dessas proteções. A exceção é o modo demonstração
(issue #17): endpoint público somente leitura, sem chave, com limite
de taxa e tetos próprios — seção própria abaixo e decisão completa em
[demonstracao-hospedada.md](demonstracao-hospedada.md). Nenhum endpoint
de demonstração está hospedado por esta mudança. Quem conhece um token estático ou o
caminho secreto é tratado como autorizado; no OAuth, quem apresenta um
access token JWT válido do provedor configurado, para esta audiência,
é tratado como autorizado. Não há cobrança nem ferramenta paga ou
exclusiva: o OAuth é só identidade para o HTTP hospedado, e o modo
local/stdio segue gratuito e completo, sem OAuth nenhum.

Todas as ferramentas são de leitura sobre dado público: não há
arquivo local de quem usa, nem estado por pessoa além da contagem do
pedido de estrela em memória. O cache de consultas à fonte é do
processo e compartilhado entre quem chama — ele guarda só respostas
públicas da API, nunca credencial — e reiniciar o processo o zera.

## Superfícies revisadas

### Token por usuário, token compartilhado e caminho secreto

- Fora da máquina local, o servidor se recusa a iniciar sem
  `MCP_TOKENS_POR_USUARIO`, `MCP_TOKEN` ou `MCP_SEGREDO_URL`, salvo se
  quem opera definir explicitamente `MCP_PERMITIR_SEM_AUTENTICACAO=1`
  por já ter outra proteção na frente. Nesse caso, quem souber a URL
  usa o servidor e consome a cota de consultas de quem opera.
- `MCP_TOKENS_POR_USUARIO` aceita um token por pessoa, no formato
  `nome=token,outra=token` (no máximo 100), exigido como
  `Authorization: Bearer <token>`. O nome identifica quem chamou dentro
  do processo: a contagem do pedido de estrela é por pessoa. Revogar
  uma pessoa é tirar a entrada dela e reiniciar, sem trocar o token
  das outras. Nome repetido, token repetido ou nome com caractere fora
  de letras, números, `.`, `-` e `_` são recusados na inicialização.
- `MCP_TOKEN` é um token compartilhado, também como
  `Authorization: Bearer <token>`. Não há identidade: quem compartilha
  o token compartilha também a contagem do pedido de estrela.
- `MCP_SEGREDO_URL` muda o endpoint para `/mcp/<segredo>` (ou o caminho
  base configurado mais o segredo), para clientes que não enviam
  cabeçalho de autenticação próprio. O caminho comum responde 404.
  Também não há identidade por pessoa. Token e caminho secreto podem
  ser usados juntos; nesse caso, os dois são exigidos.
- A comparação de token usa `hmac.compare_digest`, contra todos os
  tokens configurados, sem parar no primeiro acerto. A resposta 401
  não mostra token nenhum, não guarda cache e não detalha se o
  problema foi ausência, esquema ou valor do cabeçalho.
- Valores com menos de 16 caracteres são recusados. Valores entre 16 e
  31 caracteres são aceitos com aviso na inicialização. Para uso
  público, gere pelo menos 32 bytes aleatórios, por exemplo com
  `python -c "import secrets; print(secrets.token_urlsafe(32))"`, e não
  use palavra, nome do projeto ou valor reaproveitado de outro serviço.
- Não há papéis nem permissões por ferramenta: quem entra pode chamar
  todas as ferramentas, inclusive `ranking_municipios_uf`, cuja
  varredura consulta extrato e anexo por município — numa UF grande,
  centenas de chamadas à API do Tesouro na primeira vez, com
  concorrência limitada e cache longo depois — e
  `cidades_do_mesmo_porte`, que consulta só a cidade e os pares
  tentados, com teto declarado (no máximo 20 pares incluídos e 30
  tentados por chamada, até 4 consultas por cidade). Não há período de
  sobreposição na rotação: trocar um valor e reiniciar invalida o
  antigo na hora.
- O aplicativo não limita tentativas de autenticação nem de
  adivinhação do caminho. A entropia do valor gerado é a proteção
  principal; quem opera um servidor público deve aplicar limite de
  taxa e alertas no proxy ou na plataforma. Não registre o cabeçalho
  `Authorization` nem a URL completa com o segredo nos logs do proxy.
- O processo serve HTTP. Em produção, termine HTTPS num proxy
  confiável e impeça acesso direto à porta do aplicativo; sem isso,
  token e caminho secreto podem ser observados no caminho.

Verificação: `tests/test_http.py` cobre token ausente e errado, token
por usuário com contagem de estrela separada, caminho secreto, uso
cumulativo dos dois, recusa de exposição sem proteção, valores curtos
ou inválidos e avisos de configuração.

### OAuth 2.1 (resource server, issue #8)

- Liga com `MCP_OAUTH_ISSUER` (emissor do provedor, HTTPS; HTTP só em
  `localhost`) e `MCP_OAUTH_AUDIENCE` (identificador deste recurso, em
  geral a URL pública do endpoint MCP) — os dois obrigatórios juntos.
  Sem audiência, um token emitido para outro serviço do mesmo provedor
  entraria aqui; por isso a configuração incompleta recusa na subida.
- A validação confere assinatura contra o JWKS do provedor
  (`MCP_OAUTH_JWKS_URL`, ou descoberto em
  `<issuer>/.well-known/openid-configuration`), `iss` exato, `aud`
  contendo a audiência, `exp` obrigatório (tolerância de relógio de 60
  segundos) e, se `MCP_OAUTH_ESCOPOS` estiver definido, os escopos
  exigidos — token válido sem escopo responde 403
  `insufficient_scope`, o resto responde 401 sem detalhe. Algoritmos
  aceitos são só assimétricos (`MCP_OAUTH_ALGORITMOS`, padrão
  `RS256,ES256`); `none` e `HS*` são recusados na configuração.
- Descoberta RFC 9728 em `/.well-known/oauth-protected-resource` (e na
  variante com o caminho base do endpoint), com
  `authorization_servers` apontando o emissor; o 401 do endpoint traz
  `WWW-Authenticate: Bearer resource_metadata="..."` (e `scope=`,
  quando há escopos exigidos), como descreve a especificação de
  autorização do MCP.
- O JWKS fica em cache por 1 hora; `kid` desconhecido força recarga
  (rotação de chave), com intervalo mínimo de 60 segundos entre
  recargas. Provedor fora do ar ou JWKS ilegível recusa fechado: sem
  chave confiável, ninguém entra pelo OAuth (os tokens estáticos, se
  configurados, continuam valendo).
- A identidade dentro do processo é um resumo SHA-256 truncado do
  `sub` (contagem do pedido de estrela por pessoa); o `sub` em si, que
  pode ser e-mail, não fica em memória nem em log. Não há papéis nem
  permissão por ferramenta: escopo é tudo-ou-nada neste servidor.
- A validação usa PyJWT com criptografia, dependência opcional
  (`pip install "siconfi-mcp[oauth]"`); sem ela e com OAuth ligado, o
  servidor recusa na subida com a instrução de instalação. Quem usa
  stdio ou só tokens estáticos não instala nada a mais.
- Revogar uma pessoa é no provedor (desativar a conta ou o cliente);
  access token já emitido vale até expirar — prefira validade curta no
  provedor. Este servidor não guarda sessão nem lista de revogação.

Verificação: `tests/test_oauth.py` cobre JWT válido, expirado, de
outra audiência/emissor/chave, escopo insuficiente (403), descoberta
RFC 9728, desafio 401, coexistência com token estático, descoberta do
JWKS via OIDC com cache, provedor fora do ar recusando fechado e
configurações inválidas recusadas na subida — tudo sem internet, com
chaves geradas no teste. **Não provado:** um provedor real, um cliente
MCP fazendo o fluxo de autorização completo (redirect, PKCE, registro
de cliente) e conversa completa autenticada num cliente HTTP de
verdade.

### Host, Origin e DNS rebinding

Com `MCP_ALLOWED_HOSTS` definido, o SDK valida os cabeçalhos `Host` e
`Origin` do endpoint MCP contra os domínios informados e também aceita
a origem `https://claude.ai`. Em `127.0.0.1`, `localhost` ou `::1`, o
SDK ativa a proteção local padrão. Fora da máquina local e sem
`MCP_ALLOWED_HOSTS`, o servidor avisa na inicialização que essa
validação não está ativa; nesse caso, ela precisa ser feita pelo
proxy.

Essa proteção não substitui token, caminho secreto nem HTTPS. Ela
reduz o risco de um site ou nome inesperado alcançar o endpoint, mas
não identifica usuários.

### Limites declarados

- No máximo 1.000 sessões HTTP e 30 minutos de ociosidade por sessão.
- Corpo de requisição MCP de até 4 MiB.
- No máximo 100 tokens nomeados em `MCP_TOKENS_POR_USUARIO`.
- O app é stateless e responde JSON: cada requisição se basta e a
  identidade, quando há token nomeado, vem do cabeçalho de cada
  chamada. Reiniciar o processo zera a contagem do pedido de estrela e
  o cache de consultas.
- Fora do modo demonstração, não há limite de taxa, cota por pessoa
  ou por endereço. Abuso por quem já tem acesso pode consumir CPU de
  quem opera e gerar volume contra a API pública do Tesouro — o
  ranking de uma UF grande é a chamada mais cara —; limite de taxa e
  cotas pertencem ao proxy quando o servidor é público.

### Modo demonstração somente leitura (issue #17)

- Liga com `MCP_MODO_DEMONSTRACAO=1` ou `--demonstracao` (só HTTP).
  Público e sem chave: não combina com token, caminho secreto nem
  OAuth — combinar recusa na subida. Fora da máquina local, só sobe
  com `MCP_ALLOWED_HOSTS` e `MCP_DEMONSTRACAO_TETO_MENSAL_REAIS`
  (teto mensal de custo declarado; quem impõe em dinheiro é o painel
  do provedor).
- Somente leitura imposto antes do servidor MCP: só POST no endpoint,
  corpo até 64 KiB, métodos JSON-RPC de leitura e ferramentas da lista
  permitida. `ranking_municipios_uf` é recusado (varredura da UF
  inteira); `limite_pares` e `anos` têm teto 5 na demonstração.
- Limite de taxa por origem (endereço resumido em hash, só em memória,
  nunca em log; log de acesso desligado) e global por minuto, tetos
  diário/mensal de requisições (UTC), teto de simultâneas e teto
  diário/mensal de chamadas à API do Tesouro contado por página
  buscada (cache não conta). Padrões e variáveis na tabela de
  [demonstracao-hospedada.md](demonstracao-hospedada.md); nenhum teto
  aceita zero nem ilimitado.
- Atrás de proxy, `MCP_PROXIES_CONFIAVEIS` lista os endereços/redes
  cujo `X-Forwarded-For` define a origem; `*` e `0.0.0.0/0` são
  recusados. Sem isso, o limite por origem enxerga o proxy e vale o
  global. Contadores em memória: reiniciar zera dia/mês e várias
  instâncias somam tetos — rodar numa instância só.
- Página de limites em `/` e `/demonstracao`, `/health` aberto só com
  status e versão, desligamento com `MCP_DEMONSTRACAO_DESLIGADA=1`.
  Sem dado pessoal, sem conta, sem promessa de disponibilidade;
  requisição ao endpoint não é pessoa nem deve ser contada como
  usuário.

Verificação: `tests/test_demonstracao.py` cobre resposta sem chave,
página e `/health`, recusa de método/ferramenta fora da lista e do
ranking, tetos de argumentos, limite por origem, tetos diário/mensal,
desligamento, corpo grande, travas de subida pública, proxies
confiáveis e o orçamento de chamadas à fonte — sem internet. **Não
provado:** endpoint hospedado de verdade, cliente MCP real contra a
demonstração e limite por origem atrás de proxy de plataforma.

### Rota `/health`

`GET /health` fica aberta mesmo com token e caminho secreto, para
plataformas de deploy poderem verificar o processo. Ela devolve
somente status e versão — nunca token, segredo, nome de usuário ou
sessão — e não consulta a fonte. A resposta leva
`Cache-Control: no-store` e `X-Content-Type-Options: nosniff`.

Mesmo assim, ela revela a versão a quem alcançar o servidor. Se isso
não for aceitável no seu ambiente, restrinja `/health` no proxy à rede
da plataforma de monitoramento.

Verificação: `tests/test_http.py` confere a rota aberta com as
proteções ligadas e a ausência dos segredos na resposta.

### Logs e mensagens de erro

- O log de acesso do Uvicorn fica desligado quando há caminho secreto,
  para a URL com segredo não ir ao log do processo. Com somente token,
  o log de acesso pode ficar ligado; ele não deve registrar o
  cabeçalho `Authorization`.
- No modo HTTP, um filtro mascara nos logs do SDK e do servidor
  valores de `Authorization`, `mcp-session-id` e identificadores em
  formato UUID, inclusive em texto de exceção. O aviso de
  inicialização mascara o caminho secreto e mostra só a quantidade de
  tokens nomeados, nunca nomes nem valores. Isso não alcança logs de
  proxy, plataforma ou cliente.
- O projeto não mantém trilha de auditoria de quem chamou cada
  ferramenta. Isso reduz exposição de dados, mas limita a
  investigação: sem logs do proxy, o operador pode não conseguir saber
  quem usou o servidor, quantas chamadas fez ou quais consultas foram
  feitas.

## O que não existe

- Servidor de autorização OAuth próprio, contas, cobrança, papéis ou
  permissões por ferramenta. O OAuth existente é só validação de token
  de provedor externo no HTTP hospedado; nenhuma ferramenta é paga.
- Auditoria de segurança independente.
- Garantia de disponibilidade ou de identificação do autor de uma
  chamada além do nome do token nomeado, dentro do processo. Limite de
  abuso existe só no modo demonstração (por origem resumida e tetos);
  no HTTP protegido, continua sendo trabalho do proxy.
- Teste numa conversa completa dentro de um cliente HTTP de verdade: o
  modo HTTP foi verificado por testes sem internet sobre o app ASGI,
  não num cliente com sessão autenticada.
- Proteção contra quem já conhece um token ou o caminho secreto, além
  da revogação e dos limites descritos acima.

## Plano de resposta a incidentes

Este plano é para quem opera um servidor público ou compartilhado. Ele
assume acesso ao painel ou ambiente onde as variáveis são definidas e
capacidade de reiniciar o processo. Não cole segredos em issue, chat,
captura de tela ou registro do incidente.

### Primeiros passos, em qualquer suspeita

1. **Contenha.** Se houver uso indevido em andamento, retire o
   servidor do ar no proxy ou restrinja o acesso à sua rede. Não
   espere identificar o autor antes de conter.
2. **Preserve o mínimo de evidência.** Guarde horário, sinais
   observados, versão, contagens e trechos de log já mascarados. Não
   copie token, segredo ou identificador de sessão para o registro.
3. **Rotacione o acesso.** Com token por usuário, tire a entrada da
   pessoa suspeita (ou troque só o token dela) e reinicie; as outras
   não são afetadas. Com token compartilhado ou caminho secreto, gere
   valores novos, atualize o ambiente e reinicie: o valor antigo deixa
   de valer imediatamente, sem período de sobreposição. Atualize os
   clientes legítimos pelo canal já usado para distribuir a
   configuração.
4. **Verifique.** Confira `/health`, uma chamada legítima com a
   configuração nova e a recusa com a configuração antiga. Observe
   erros 401/404 e volume no proxy sem registrar segredos. Como as
   ferramentas são de leitura sobre dado público e não há estado por
   pessoa além da contagem de estrela e do cache em memória, não há
   arquivo de usuário para revisar; reiniciar zera os dois.
5. **Avise os usuários.** Diga o que foi trocado e o que cada pessoa
   precisa atualizar. Não afirme que "nada foi acessado" se os logs
   disponíveis não permitem provar isso.
6. **Registre e corrija.** Anote linha do tempo, impacto conhecido,
   impacto desconhecido, ações, comunicações e a mudança que evita
   repetição. Falha de segurança do projeto deve ser relatada pelo
   canal privado descrito em [SECURITY.md](../SECURITY.md), não em
   issue pública.

### Token OAuth comprometido

Revogue no provedor (conta, cliente ou sessão) e, se o vazamento for
do provedor inteiro, troque `MCP_OAUTH_ISSUER`/`MCP_OAUTH_AUDIENCE` ou
desligue o OAuth removendo as variáveis e reiniciando — os tokens
estáticos e o caminho secreto, se houver, não são afetados. Access
tokens já emitidos valem até expirar; não há lista de revogação neste
servidor.

### Token ou caminho secreto vazado

Trate qualquer pessoa que viu o valor como autorizada até a rotação.
Gere um valor novo com pelo menos 32 bytes aleatórios, atualize o
ambiente, reinicie e redistribua somente para quem deve usar. Se token
e caminho secreto estiverem ativos e não der para saber qual vazou,
troque os dois. Revise onde o valor antigo pode ter ficado: histórico
de conversa, configuração do cliente, logs do proxy, capturas de tela,
arquivos `.env` e backups. Apagar a cópia visível não substitui a
rotação.
