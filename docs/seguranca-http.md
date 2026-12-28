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

O servidor não implementa OAuth próprio nem contas. No modo HTTP, o
acesso é protegido por token por usuário, por token compartilhado, por
caminho secreto, ou por combinação de token com caminho secreto. Quem
conhece um desses valores é tratado como autorizado. Para um grupo
maior, coloque autenticação por usuário — por exemplo, OAuth — num
proxy na frente e mantenha o servidor acessível somente por esse
proxy.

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
- Não há limite de taxa, cota por pessoa ou por endereço. Abuso por
  quem já tem acesso pode consumir CPU de quem opera e gerar volume
  contra a API pública do Tesouro — o ranking de uma UF grande é a
  chamada mais cara —; limite de taxa e cotas pertencem ao proxy
  quando o servidor é público.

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

- OAuth próprio, contas, papéis ou permissões por ferramenta.
- Auditoria de segurança independente.
- Garantia de disponibilidade, de limite de abuso por pessoa ou de
  identificação do autor de uma chamada além do nome do token
  nomeado, dentro do processo.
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

### Token ou caminho secreto vazado

Trate qualquer pessoa que viu o valor como autorizada até a rotação.
Gere um valor novo com pelo menos 32 bytes aleatórios, atualize o
ambiente, reinicie e redistribua somente para quem deve usar. Se token
e caminho secreto estiverem ativos e não der para saber qual vazou,
troque os dois. Revise onde o valor antigo pode ter ficado: histórico
de conversa, configuração do cliente, logs do proxy, capturas de tela,
arquivos `.env` e backups. Apagar a cópia visível não substitui a
rotação.
