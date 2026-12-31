FROM python:3.12-slim

LABEL org.opencontainers.image.title="siconfi-mcp" \
      org.opencontainers.image.description="Servidor MCP para as finanças de estados e municípios do SICONFI, em linguagem cidadã" \
      org.opencontainers.image.source="https://github.com/gersonfreire/siconfi-mcp" \
      org.opencontainers.image.licenses="MIT"

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir . \
 && useradd --create-home --uid 10001 appuser
USER appuser

# Padrão stdio: rode com -i, sem -p. Sem chave nem cadastro: a API de
# dados abertos do SICONFI é consultada ao vivo, sem base local.
# HTTP protegido é opt-in na mesma imagem: -p 8000:8000
# -e MCP_TRANSPORT=http -e MCP_HOST=0.0.0.0 e a proteção
# (MCP_TOKENS_POR_USUARIO, MCP_TOKEN e/ou MCP_SEGREDO_URL); sem proteção
# o servidor se recusa a iniciar fora da máquina local. O modo
# demonstração público somente leitura (MCP_MODO_DEMONSTRACAO=1) é outro
# opt-in e exige MCP_ALLOWED_HOSTS e
# MCP_DEMONSTRACAO_TETO_MENSAL_REAIS fora da máquina local; nada está
# hospedado por esta imagem. Veja o README e
# docs/demonstracao-hospedada.md.
EXPOSE 8000
CMD ["siconfi-mcp"]
