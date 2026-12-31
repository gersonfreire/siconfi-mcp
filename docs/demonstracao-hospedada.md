# Demonstração hospedada somente leitura — decisão (issue #17)

Registro da decisão sobre um endpoint hospedado de demonstração, no
mesmo espírito do restante do projeto: dizer o que está pronto, o que
não está provado e o que continua dependendo de decisão de quem opera.

## Decisão

**Preparar o código agora; não hospedar ainda.** Esta mudança entrega o
modo demonstração no servidor (somente leitura, sem chave, com limite
de taxa e tetos), mas **nenhum provedor foi contratado, nenhum custo
foi assumido e nenhum endpoint público existe** por causa dela. O custo
atual da demonstração é **R$ 0**, porque ela não está no ar.

Hospedar continua sendo uma decisão separada de quem opera o projeto:
escolher o provedor, confirmar a cotação, declarar o teto mensal e só
então ligar. Sem essa decisão, nada é hospedado — e o código ajuda a
não ligar por acidente: fora da máquina local, o modo demonstração se
recusa a subir sem `MCP_ALLOWED_HOSTS` (domínio público validado) e sem
`MCP_DEMONSTRACAO_TETO_MENSAL_REAIS` (teto mensal de custo declarado).

Por que preparar antes de hospedar: na comparação com similares de
31/12/2026, o gargalo deste projeto é a primeira experiência e a
descoberta, não a profundidade. Quem experimenta um concorrente cola
uma URL e pergunta; aqui, a primeira resposta exige instalação local.
A demonstração ataca esse gargalo sem criar contas, sem cobrar e sem
substituir o modo local/stdio, que segue gratuito e completo.

## O que o código faz

Liga com `MCP_MODO_DEMONSTRACAO=1` ou `siconfi-mcp --transporte http
--demonstracao`. É opt-in do modo HTTP; o padrão continua stdio local.

- **Somente leitura, sem chave nem conta.** Quem experimenta cola a URL
  (endpoint `/mcp`, ou `MCP_HTTP_PATH`) num cliente MCP e pergunta. Não
  combina com token, caminho secreto nem OAuth: combinar é erro de
  configuração na subida. Todas as ferramentas já eram de leitura sobre
  dado público; na demonstração isso é imposto antes do servidor MCP,
  com lista de métodos JSON-RPC de leitura e lista de ferramentas
  permitidas. Ferramenta nova não entra na demonstração sozinha.
- **`ranking_municipios_uf` fica fora da demonstração.** A varredura de
  uma UF inteira faz centenas de chamadas à API do Tesouro numa UF
  grande; na demonstração ela é recusada com o caminho da instalação
  local, onde segue disponível. Pares (`limite_pares`) e anos têm teto
  menor na demonstração (5) que no modo local, e a recusa declara o
  teto em vez de cortar em silêncio.
- **Limite de taxa por origem e global**, por minuto, com
  `Retry-After`. A origem é o endereço de quem chama resumido em hash,
  só em memória e nunca em log; o log de acesso do processo fica
  desligado na demonstração. Atrás de proxy, defina
  `MCP_PROXIES_CONFIAVEIS` com os endereços/redes do proxy para o
  limite enxergar a origem real via `X-Forwarded-For`; confiar em
  qualquer origem (`*`, `0.0.0.0/0`) é recusado, porque o cabeçalho
  forjado furaria o limite. Sem proxy confiável, todas as origens
  dividem o balde do proxy e vale o limite global — seguro, mas
  injusto com quem divide endereço (NAT, rede móvel).
- **Tetos diário e mensal de requisições** (janelas em UTC) e **teto
  de chamadas simultâneas**. Ao atingir, responde 429 com
  `Retry-After` e o caminho da instalação local.
- **Teto diário e mensal de chamadas à API do Tesouro**, contado por
  página buscada na rede; acerto de cache não conta. O cache é o do
  processo, compartilhado, só com respostas públicas da fonte: entes
  24 h, extrato de entregas 1 h, anexos (RREO/RGF/DCA) 6 h;
  `SICONFI_CACHE_SEGUNDOS` sobrescreve. O extrato de entregas continua
  decidindo o estado (entregue, retificado, ausente) antes de qualquer
  número, igual ao modo local; ausência nunca vira zero.
- **Corpo de requisição menor** (64 KiB) e só POST no endpoint MCP.
- **Página de limites** em `GET /` e `GET /demonstracao`: o que é,
  limites e tetos vigentes, ferramenta fora, teto mensal declarado
  (quando definido), ausência de promessa de disponibilidade e o
  caminho da instalação local completa (`uvx siconfi-mcp`). Sem
  rastreamento, sem cookie, sem dado pessoal.
- **`GET /health`** aberto, só status e versão, sem consultar a fonte,
  para a plataforma verificar o processo.
- **Desligamento simples:** `MCP_DEMONSTRACAO_DESLIGADA=1` e reiniciar
  (endpoint responde 503, página avisa, `/health` segue), ou tirar o
  modo demonstração, ou parar o serviço no provedor. Quem opera deve
  saber fazer isso em minutos, sem depender de nova versão.
- **Nenhum segredo no repositório** e nenhum dado pessoal pedido ou
  guardado: sem conta, sem cadastro, sem estado por pessoa além dos
  contadores em memória e da contagem do pedido de estrela por origem
  resumida.

Padrões (todos ajustáveis por variável de ambiente, nenhum aceita zero
nem ilimitado):

| Limite | Padrão | Variável |
| --- | ---: | --- |
| Requisições/minuto por origem | 20 | `MCP_DEMONSTRACAO_LIMITE_ORIGEM_MINUTO` |
| Requisições/minuto no total | 120 | `MCP_DEMONSTRACAO_LIMITE_GLOBAL_MINUTO` |
| Requisições/dia | 2.000 | `MCP_DEMONSTRACAO_TETO_REQUISICOES_DIA` |
| Requisições/mês | 30.000 | `MCP_DEMONSTRACAO_TETO_REQUISICOES_MES` |
| Chamadas à API do Tesouro/dia | 5.000 | `MCP_DEMONSTRACAO_TETO_FONTE_DIA` |
| Chamadas à API do Tesouro/mês | 60.000 | `MCP_DEMONSTRACAO_TETO_FONTE_MES` |
| Chamadas simultâneas | 4 | `MCP_DEMONSTRACAO_MAX_SIMULTANEAS` |
| Teto mensal de custo declarado | — (obrigatório público) | `MCP_DEMONSTRACAO_TETO_MENSAL_REAIS` |
| Desligamento | desligado | `MCP_DEMONSTRACAO_DESLIGADA=1` |

Os contadores vivem em memória: reiniciar o processo zera dia/mês, e
várias instâncias somam os tetos. Por isso a demonstração deve rodar
**numa instância só**; se um dia escalar, o limite precisa ir também
para o proxy/plataforma, senão o teto declarado deixa de ser o teto
real.

## Custo e operação estimados

- **Hoje: R$ 0.** Nada contratado, nada no ar.
- **Dimensionamento para cotar:** uma instância pequena de contêiner
  (a imagem já existe), sem banco de dados, sem disco persistente,
  cache em memória, tráfego contido pelos tetos acima. Não há custo
  por chamada à fonte: a API do SICONFI é dado aberto, sem chave.
- **Estimativa em reais: preencher na escolha do provedor**, com a
  cotação do dia — este documento não inventa preço de provedor. O que
  fica decidido desde já é a forma do teto: um valor mensal declarado
  em `MCP_DEMONSTRACAO_TETO_MENSAL_REAIS` **e** o mesmo teto imposto no
  painel do provedor (limite duro de gasto ou, no mínimo, alerta antes
  do teto com desligamento manual imediato). O código declara e trava
  a subida pública sem o valor, mas **não controla fatura**: quem
  impõe o teto em dinheiro é o provedor e quem opera.
- **Operação:** acompanhar tetos atingidos, erros da fonte e o painel
  do provedor; atualizar a imagem a cada release semanal do projeto;
  saber desligar. Sem promessa de disponibilidade para quem usa: a
  página da demonstração declara isso.

Critérios para escolher onde hospedar (quando houver decisão):
HTTPS terminado na plataforma ou em proxy confiável, com o domínio em
`MCP_ALLOWED_HOSTS`; teto duro de gasto ou alerta confiável;
desligamento em minutos; uma instância só; logs sem endereço de quem
experimenta ou com retenção curta declarada; região e latência
aceitáveis para o Brasil; e preço fechado dentro do teto declarado,
sem custo variável escondido (tráfego, requisições) que fure o teto
justamente quando a demonstração fizer sucesso.

## Critérios de desligamento

Desligar (temporário ou definitivo) se qualquer um ocorrer:

- gasto projetado acima do teto mensal declarado;
- abuso que os limites não contêm, ou volume contra a API do Tesouro
  acima do razoável para uma demonstração;
- incidente de segurança ou dúvida sobre exposição de dado;
- manutenção virando custo de tempo maior que o ganho de descoberta
  medido abaixo;
- a fonte mudar de forma que a demonstração passe a responder errado
  sem correção rápida.

Desligar não afeta quem instalou localmente: stdio e HTTP protegido
seguem iguais.

## Medição honesta

Antes de ligar, registrar a linha de base das 4 semanas anteriores
(média semanal) e comparar com as 4 semanas seguintes:

- visitas únicas da vitrine dos projetos e origens;
- estrelas novas no repositório;
- downloads no PyPI, lembrando que boa parte é automação, não gente.

Requisições ao endpoint da demonstração **não são pessoas** e não devem
ser apresentadas como usuários, em nenhum relatório. Os contadores do
código servem para conter custo e volume na fonte, não para medir
audiência; a demonstração não coleta dado pessoal para medir melhor.
Se, ao fim das 4 semanas, vitrine e estrelas não se moverem acima da
linha de base, a conclusão honesta é que a demonstração não trouxe
descoberta — e desligar é uma saída legítima, não um fracasso a
esconder.

## Fora desta frente: Portal da Transparência

O projeto irmão mcp-portal-transparencia fica fora da demonstração
hospedada: ele exige a chave de API de cada usuário, e hospedar uma
chave própria mudaria o modelo (cota, responsabilidade e termos de uso
da chave de quem opera). Este servidor não tem esse problema porque a
fonte do SICONFI é dado aberto sem chave. Reabrir o Portal nesta frente
exige decisão nova registrada, não uma extensão silenciosa desta.

## Fora de escopo

Cobrança, contas próprias, ferramenta paga ou exclusiva, promessa de
disponibilidade e substituir a instalação local. O OAuth 2.1 resource
server existente continua valendo para HTTP hospedado com acesso
controlado; a demonstração é o caminho sem chave para experimentar, e
nenhuma ferramenta é exclusiva de um modo ou de outro — fora o
`ranking_municipios_uf`, recusado na demonstração pelo custo na fonte e
disponível no modo local gratuito.

## Checklist antes de hospedar de verdade

1. Provedor escolhido e cotação registrada aqui, com o teto mensal em
   reais decidido.
2. Teto duro/alerta de gasto ligado no painel do provedor, conferido
   com captura ou registro de quem opera.
3. Domínio público definido, HTTPS ativo e `MCP_ALLOWED_HOSTS` com o
   domínio; porta do aplicativo não acessível direto.
4. `MCP_DEMONSTRACAO_TETO_MENSAL_REAIS` definido com o mesmo teto;
   limites e tetos revisados para o tamanho esperado.
5. `MCP_PROXIES_CONFIAVEIS` definido se houver proxy na frente, só com
   os endereços/redes dele.
6. Uma instância só; healthcheck da plataforma em `GET /health`.
7. Página `/demonstracao` conferida no ar, com limites e caminho da
   instalação local.
8. Teste com um cliente MCP de verdade, de fora da rede de quem opera:
   colar a URL, perguntar por uma cidade, conferir limite e recusa do
   ranking.
9. Linha de base de 4 semanas registrada (vitrine, estrelas, PyPI)
   antes de divulgar a URL.
10. Desligamento ensaiado: `MCP_DEMONSTRACAO_DESLIGADA=1` e parar o
    serviço, com tempo medido.

## O que não está provado

- Nenhum endpoint hospedado: provedor, domínio, custo real e
  comportamento sob tráfego de verdade continuam por decidir e medir.
- Conversa completa num cliente MCP de verdade contra a demonstração
  (os testes são sem internet, sobre o app ASGI em processo).
- Limite por origem atrás de proxy real de plataforma, e o efeito de
  endereços compartilhados (NAT) em quem experimenta legitimamente.
- Contadores em memória: reinício zera tetos diário/mensal e várias
  instâncias somam tetos — mitigado pela regra de uma instância só e
  pelo teto de gasto no provedor, não eliminado pelo código.
