# Changelog

Todas as mudanças relevantes deste projeto são registradas aqui. O formato
segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o
versionamento é o [SemVer](https://semver.org/lang/pt-BR/): recurso visível
novo sobe a minor, correção e documentação sobem a patch.

## Não lançado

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

[0.1.0]: https://github.com/gersonfreire/siconfi-mcp/releases/tag/v0.1.0
