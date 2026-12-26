# SICONFI — minha cidade fiscal

<!-- mcp-name: io.github.gersonfreire/siconfi-mcp -->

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

> **Projeto independente e não oficial.** Sem vínculo com a Secretaria do
> Tesouro Nacional. Usa apenas a API pública de dados abertos do SICONFI.

## ⭐ Se você baixar ou usar, deixe uma estrela

Se este projeto for útil para você, **dê uma estrela no repositório no GitHub**:
<https://github.com/gersonfreire/siconfi-mcp>

É rápido, não custa nada e ajuda outras pessoas a encontrar o projeto — e quem
mantém a saber que ele está sendo usado.

## Estado do projeto e validação

**Versão 0.5.0 (26/12/2026)**, publicada no PyPI e no registro MCP: doze
ferramentas publicadas — as oito iniciais do MVP (0.1.0),
`comparar_cidades` (0.2.0), `dependencia_transferencias` (0.3.0),
`ranking_municipios_uf` (0.4.0) e `dinheiro_federal_na_cidade`. O spike de
validação da fonte foi concluído em 25/12/2026 com consultas reais sem chave: endpoints,
mapa anexo × pergunta, população para o per capita, retificação e ausência
provados em [docs/validacao-fonte-siconfi.md](docs/validacao-fonte-siconfi.md).
As ferramentas estão implementadas e as oito iniciais conferidas contra a API
real (Vitória/ES e Serra da Saudade/MG, o menor município do país, com
demonstrativo simplificado), com testes offline. O pacote genérico dos
projetos irmãos está ligado: `formato` Markdown/CSV com a fonte dentro do
conteúdo e parcialidade sinalizada, pedido de estrela na resposta (uma vez
por sessão, na quinta resposta com sucesso; `SICONFI_PEDIDO_ESTRELA=0`
desliga), `cruzamento_sugerido` estruturado pelo código IBGE e quatro
roteiros. Próximo passo: HTTP protegido
([ROADMAP.md](ROADMAP.md)).
- **Clientes testados em 26/12/2026**, depois da 0.5.0 (detalhes em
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

## Ferramentas

Doze ferramentas publicadas (as oito do MVP, `comparar_cidades`, da
0.2.0, `dependencia_transferencias`, da 0.3.0,
`ranking_municipios_uf`, da 0.4.0, e `dinheiro_federal_na_cidade`, da
0.5.0), no padrão dos projetos irmãos:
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
  repartição e custo fixo, não qualidade.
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
- **Valores nominais.** Série histórica em reais correntes superestima
  crescimento; corrigir exige índice e ano-base declarados.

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

O transporte é stdio e não há chave nem cadastro: a primeira execução
baixa o pacote do PyPI. Configuração típica de cliente MCP:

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


## Documentação

- [ROADMAP.md](ROADMAP.md) — itens priorizados por valor e complexidade
- [CHANGELOG.md](CHANGELOG.md) — histórico de versões
- [docs/validacao-fonte-siconfi.md](docs/validacao-fonte-siconfi.md) — spike
  de validação da fonte, com o que foi medido e o que continua não provado
- [SECURITY.md](SECURITY.md) e [SUPPORT.md](SUPPORT.md)

## Licença

MIT. Veja [LICENSE](LICENSE).
