# Suporte e continuidade

Este é um projeto individual e de código aberto, mantido por uma pessoa, sem
suporte comercial e sem SLA. Esta página diz o que esperar de suporte e o que
acontece se o mantenedor ficar indisponível, para quem depende do servidor
poder decidir com essa informação.

## Versões com correção

Correções saem só na versão mais recente publicada. A tabela de versões com
suporte de segurança está em [SECURITY.md](SECURITY.md). Antes de relatar um
erro, atualize para a versão mais recente: é possível que ele já tenha sido
corrigido.

## Onde relatar

- **Erro ou sugestão:** abra uma issue neste repositório. Descreva o que você
  fez, o que esperava e o que aconteceu, sem incluir dados pessoais.
- **Falha de segurança:** não abra issue pública. Use o relato privado descrito
  em [SECURITY.md](SECURITY.md).
- **Problema na API ou nos dados do SICONFI:** é com a Secretaria do Tesouro
  Nacional, não com este projeto, que apenas lê a API pública. Dado errado de
  um ente específico é o que o ente declarou; divergência com a realidade não
  é erro do servidor, que declara período e data de entrega em toda resposta.

## Tempo de resposta esperado

Não há prazo garantido. Issues e pull requests são lidos e respondidos
conforme a disponibilidade do mantenedor, em geral em dias, não em horas;
períodos de férias ou de maior carga de trabalho podem alongar esse tempo. A
única expectativa registrada é a do relato privado de segurança, em
[SECURITY.md](SECURITY.md).

## Se o mantenedor ficar indisponível

- O código continua disponível sob a licença MIT, e as versões já publicadas
  continuam instaláveis. Quem usa o servidor localmente (stdio) não depende de
  nenhum serviço do projeto para continuar consultando a API pública.
- Sem mantenedor, ninguém publica correções nem novas versões: o servidor
  continua lendo a API como ela estiver, declarando período e fonte.

## Projetos irmãos

Este projeto faz parte de um conjunto de quatro conectores MCP de dados
públicos brasileiros, do mesmo mantenedor, que seguem as mesmas convenções de
suporte: [mcp-portal-transparencia](https://github.com/gersonfreire/mcp-portal-transparencia),
[preco-na-bomba-mcp](https://github.com/gersonfreire/preco-na-bomba-mcp) e
[escola-da-minha-cidade-mcp](https://github.com/gersonfreire/escola-da-minha-cidade-mcp).
