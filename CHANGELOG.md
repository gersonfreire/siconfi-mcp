# Changelog

Todas as mudanças relevantes deste projeto são registradas aqui. O formato
segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o
versionamento é o [SemVer](https://semver.org/lang/pt-BR/): recurso visível
novo sobe a minor, correção e documentação sobem a patch.

## Não lançado

### Adicionado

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
  declara cobertura, frescor e limites da fonte com bloco `fonte`. As demais
  ferramentas do MVP ainda não foram anunciadas (item 2 do roadmap).
